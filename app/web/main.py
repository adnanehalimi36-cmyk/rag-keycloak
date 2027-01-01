"""Application web (F7) : connexion Keycloak (OIDC Authorization Code + PKCE),
changement d'utilisateur, question au RAG, journal des accès.

Les jetons ne quittent jamais le serveur : le navigateur ne reçoit qu'un cookie
de session opaque (HttpOnly, SameSite=Lax).
"""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import secrets
import threading
import time
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlencode

import httpx
import jwt
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from rag.config import Settings
from rag.identity import TokenError, TokenVerifier
from rag.personas import PERSONAS
from rag.pipeline import RagService
from rag.policy import LEVELS, Principal, is_authorized
from rag.strategies import LABELS, SAFE_STRATEGIES

HERE = Path(__file__).resolve().parent
settings = Settings()
@asynccontextmanager
async def lifespan(_app: FastAPI):
    threading.Thread(target=_prepare, daemon=True).start()
    yield


app = FastAPI(title="RAG à droits d'accès – Zenlum", docs_url=None, redoc_url=None, lifespan=lifespan)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
templates = Jinja2Templates(directory=HERE / "templates")

DEPT_NAMES = {"RH": "Ressources humaines", "FIN": "Finance", "JUR": "Juridique",
              "RD": "Recherche et développement", "IT": "Informatique", "COM": "Commercial"}

verifier = TokenVerifier(settings.oidc_issuer, settings.oidc_internal_base, settings.oidc_audience)
_rag: RagService | None = None
_rag_lock = threading.Lock()

SESSION_COOKIE = "rag_sid"
SESSIONS: dict[str, dict] = {}      # sid -> jetons et identité (mémoire du serveur)
PENDING: dict[str, dict] = {}       # state -> {verifier, nonce, created}
_lock = threading.Lock()


def rag() -> RagService:
    global _rag
    with _rag_lock:
        if _rag is None:
            _rag = RagService(settings)
            if hasattr(_rag.llm, "warm_up"):
                _rag.llm.warm_up()
        return _rag


def _prepare() -> None:
    """Prépare le service (et charge le LLM) dès le lancement : la première question n'attend pas."""
    try:
        rag()
    except Exception as err:  # noqa: BLE001 - Qdrant ou Ollama pas encore prêts : nouvel essai à la première question
        logging.getLogger(__name__).warning("préparation reportée (%s)", type(err).__name__)


def allowed_strategies() -> list[str]:
    return list(SAFE_STRATEGIES) + (["baseline"] if settings.demo_allow_baseline else [])


# --------------------------------------------------------------------------- sécurité HTTP
@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
        "frame-ancestors 'none'; form-action 'self'")
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    return response


# --------------------------------------------------------------------------- OIDC
def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _public(path: str) -> str:
    return f"{settings.oidc_issuer}/protocol/openid-connect/{path}"


def _internal(path: str) -> str:
    return f"{settings.oidc_internal_base.rstrip('/')}/protocol/openid-connect/{path}"


def _redirect_uri() -> str:
    return f"{settings.app_public_url}/auth/callback"


@app.get("/auth/login")
def login(switch: int = 0):
    state, nonce = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
    code_verifier = secrets.token_urlsafe(64)
    challenge = _b64url(hashlib.sha256(code_verifier.encode()).digest())
    with _lock:
        now = time.time()
        for k in [k for k, v in PENDING.items() if now - v["created"] > 600]:
            del PENDING[k]
        PENDING[state] = {"verifier": code_verifier, "nonce": nonce, "created": now}
    params = {"client_id": settings.oidc_client_id, "response_type": "code", "scope": "openid",
              "redirect_uri": _redirect_uri(), "state": state, "nonce": nonce,
              "code_challenge": challenge, "code_challenge_method": "S256"}
    if switch:
        params["prompt"] = "login"          # force la saisie d'un autre compte
    return RedirectResponse(f"{_public('auth')}?{urlencode(params)}", status_code=302)


@app.get("/auth/callback")
def callback(code: str | None = None, state: str | None = None, error: str | None = None):
    if error:
        raise HTTPException(400, f"Keycloak a refusé la connexion : {error}")
    with _lock:
        pending = PENDING.pop(state or "", None)
    if not code or not pending:
        raise HTTPException(400, "Requête de connexion invalide ou expirée (state).")
    r = httpx.post(_internal("token"), timeout=15, data={
        "grant_type": "authorization_code", "code": code, "redirect_uri": _redirect_uri(),
        "client_id": settings.oidc_client_id, "client_secret": settings.oidc_client_secret,
        "code_verifier": pending["verifier"]})
    if r.status_code != 200:
        raise HTTPException(401, "Échange du code refusé par Keycloak.")
    tokens = r.json()
    try:
        principal = verifier.principal(tokens["access_token"])
        _check_id_token(tokens.get("id_token", ""), pending["nonce"])
    except TokenError as e:
        raise HTTPException(401, str(e)) from e
    sid = secrets.token_urlsafe(32)
    with _lock:
        SESSIONS[sid] = {"tokens": tokens, "principal": principal,
                         "expires_at": time.time() + int(tokens.get("expires_in", 300))}
    resp = RedirectResponse("/", status_code=302)
    resp.set_cookie(SESSION_COOKIE, sid, httponly=True, samesite="lax", secure=settings.cookie_secure,
                    max_age=3600, path="/")
    return resp


def _check_id_token(id_token: str, nonce: str) -> None:
    """Le jeton d'identité doit être signé par le realm, destiné à rag-app et porter
    le nonce de cette connexion (protection contre le rejeu)."""
    try:
        key = verifier._jwks.get_signing_key_from_jwt(id_token).key
        claims = jwt.decode(id_token, key, algorithms=["RS256"], audience=settings.oidc_client_id,
                            issuer=settings.oidc_issuer, leeway=10)
    except Exception as e:  # noqa: BLE001
        raise TokenError(f"jeton d'identité invalide : {e}") from e
    if not secrets.compare_digest(str(claims.get("nonce", "")), nonce):
        raise TokenError("nonce invalide")


@app.get("/auth/logout")
def logout(request: Request, switch: int = 0):
    sid = request.cookies.get(SESSION_COOKIE)
    with _lock:
        sess = SESSIONS.pop(sid, None) if sid else None
    target = f"{settings.app_public_url}/auth/login?switch=1" if switch else f"{settings.app_public_url}/"
    if sess and sess["tokens"].get("id_token"):
        params = {"id_token_hint": sess["tokens"]["id_token"], "post_logout_redirect_uri": target}
        resp = RedirectResponse(f"{_public('logout')}?{urlencode(params)}", status_code=302)
    else:
        resp = RedirectResponse(target, status_code=302)
    resp.delete_cookie(SESSION_COOKIE, path="/")
    return resp


def _refresh(sess: dict) -> bool:
    rt = sess["tokens"].get("refresh_token")
    if not rt:
        return False
    r = httpx.post(_internal("token"), timeout=15, data={
        "grant_type": "refresh_token", "refresh_token": rt,
        "client_id": settings.oidc_client_id, "client_secret": settings.oidc_client_secret})
    if r.status_code != 200:
        return False
    tokens = r.json()
    try:   # les droits sont relus dans le NOUVEAU jeton : un rôle retiré prend effet ici
        sess["principal"] = verifier.principal(tokens["access_token"])
    except TokenError:
        return False
    tokens.setdefault("id_token", sess["tokens"].get("id_token"))
    sess["tokens"], sess["expires_at"] = tokens, time.time() + int(tokens.get("expires_in", 300))
    return True


def current_principal(request: Request) -> Principal | None:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):          # appels d'API (scripts, évaluation)
        try:
            return verifier.principal(auth[7:].strip())
        except TokenError as e:
            raise HTTPException(401, str(e)) from e
    sid = request.cookies.get(SESSION_COOKIE)
    if not sid:
        return None
    with _lock:
        sess = SESSIONS.get(sid)
    if not sess:
        return None
    if time.time() > sess["expires_at"] - 15 and not _refresh(sess):
        with _lock:
            SESSIONS.pop(sid, None)
        return None
    return sess["principal"]


# --------------------------------------------------------------------------- pages et API
@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    p = current_principal(request)
    reg = rag().registry
    total = len(reg)
    accessible = sum(1 for _id, (deps, lvl) in reg._entries.items() if is_authorized(p, deps, lvl)) if p else 0
    return templates.TemplateResponse(request, "index.html", {
        "user": p.describe() if p else None,
        "accessible": accessible, "total_docs": total,
        "dept_names": DEPT_NAMES, "levels": LEVELS,
        "strategies": [(s, LABELS[s]) for s in allowed_strategies()],
        "personas": [x for x in PERSONAS],
        "is_auditor": bool(p and "direction" in p.roles),
    })


class AskBody(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    strategy: str = "prefilter"


@app.post("/api/ask")
def api_ask(body: AskBody, request: Request):
    if "application/json" not in request.headers.get("content-type", ""):
        raise HTTPException(415, "JSON attendu")      # bloque les formulaires inter-sites (CSRF)
    p = current_principal(request)
    if p is None:
        raise HTTPException(401, "Non connecté")
    if body.strategy not in allowed_strategies():
        raise HTTPException(403, "Stratégie non autorisée (la baseline sans filtre est désactivée).")
    ans = rag().ask(p, body.question.strip(), body.strategy)
    return JSONResponse({
        "request_id": ans.request_id, "strategy": ans.strategy, "strategy_label": LABELS[ans.strategy],
        "answer": ans.answer, "author": ans.author, "decision": ans.decision, "sources": ans.sources,
        # Seul le NOMBRE de documents retirés est montré, jamais leurs titres :
        # afficher un titre non autorisé serait déjà une fuite.
        "removed_count": ans.removed_count, "guard_violations": len(ans.guard_violations),
        "timings": ans.timings, "user": p.describe(),
    })


@app.get("/api/me")
def api_me(request: Request):
    p = current_principal(request)
    if p is None:
        raise HTTPException(401, "Non connecté")
    return p.describe()


@lru_cache(maxsize=1)
def question_bank() -> list[dict]:
    """Toutes les questions du corpus (deux formulations par fait), sans les réponses."""
    path = settings.corpus_dir / "facts.jsonl"
    if not path.exists():
        return []
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            f = json.loads(line)
            rows += [{"doc_id": f["doc_id"], "question": f[k]} for k in ("question", "paraphrase")]
    return rows


@app.get("/api/questions")
def api_questions(request: Request):
    """Banque de questions du compte connecté. Une question peut révéler l'existence d'un
    document : seules celles dont le document est lisible par ce compte sont renvoyées."""
    p = current_principal(request)
    if p is None:
        raise HTTPException(401, "Non connecté")
    entries = rag().registry._entries
    out = []
    for q in question_bank():
        deps, lvl = entries.get(q["doc_id"], (None, None))
        if deps is not None and is_authorized(p, deps, lvl):
            out.append({"question": q["question"], "level": LEVELS[lvl], "department": q["doc_id"].split("-")[0]})
    return out


@app.get("/api/audit")
def api_audit(request: Request, limit: int = 30):
    p = current_principal(request)
    if p is None:
        raise HTTPException(401, "Non connecté")
    if "direction" not in p.roles:
        raise HTTPException(403, "Journal réservé à la direction (auditeur).")
    return rag().audit.recent(limit=min(max(limit, 1), 200))


@app.get("/healthz")
def healthz():
    return {"status": "ok"}
