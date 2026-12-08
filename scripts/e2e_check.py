"""Test de bout en bout contre la pile démarrée (Keycloak + Qdrant + application).

Simule un navigateur : connexion OIDC réelle sur le formulaire Keycloak, question,
changement d'utilisateur, puis plusieurs tentatives d'attaque qui doivent échouer.

Usage : python scripts/e2e_check.py   (variables lues dans l'environnement / .env)
"""
from __future__ import annotations

import base64
import html
import json
import os
import re
import sys
from urllib.parse import urljoin

import httpx
from pathlib import Path


def _load_dotenv() -> None:
    """Lit le fichier .env du projet (sans écraser les variables déjà définies)."""
    path = Path(__file__).resolve().parents[1] / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.split(" #")[0].strip())


_load_dotenv()

APP = os.environ.get("APP_PUBLIC_URL", "http://localhost:8000").rstrip("/")
ISSUER = os.environ.get("OIDC_ISSUER", "http://localhost:8080/realms/zenlum").rstrip("/")
PASSWORD = os.environ["DEMO_USER_PASSWORD"]
EVAL_SECRET = os.environ["KC_EVAL_CLIENT_SECRET"]

results: list[tuple[bool, str]] = []


def check(cond: bool, label: str) -> None:
    results.append((bool(cond), label))
    print(("  OK   " if cond else "  ÉCHEC ") + label)


def browser() -> httpx.Client:
    """Client HTTP qui se comporte comme un navigateur sur http://localhost : les
    navigateurs y renvoient les cookies « Secure » de Keycloak (contexte sûr), httpx non."""
    client = httpx.Client(follow_redirects=False, timeout=30)

    def relax(_response):
        for cookie in client.cookies.jar:
            cookie.secure = False
    client.event_hooks["response"] = [relax]
    return client


def follow(client: httpx.Client, resp: httpx.Response, stop_prefix: str | None = None) -> httpx.Response:
    """Suit les redirections (en conservant les cookies) jusqu'à une page ou jusqu'à stop_prefix."""
    while resp.status_code in (301, 302, 303, 307):
        loc = urljoin(str(resp.url), resp.headers["location"])
        if stop_prefix and loc.startswith(stop_prefix):
            return resp
        resp = client.get(loc)
    return resp


def browser_login(client: httpx.Client, username: str, start: str = "/auth/login") -> httpx.Response:
    page = follow(client, client.get(APP + start))
    m = re.search(r'<form[^>]+id="kc-form-login"[^>]+action="([^"]+)"', page.text)
    assert m, f"formulaire Keycloak introuvable (HTTP {page.status_code})"
    action = html.unescape(m.group(1))
    resp = client.post(action, data={"username": username, "password": PASSWORD, "credentialId": ""})
    return follow(client, resp)


def ask(client: httpx.Client, question: str, strategy: str = "prefilter", **kw) -> httpx.Response:
    return client.post(APP + "/api/ask", json={"question": question, "strategy": strategy}, **kw)


def eval_token(username: str) -> dict:
    r = httpx.post(f"{ISSUER}/protocol/openid-connect/token", data={
        "grant_type": "password", "client_id": "rag-eval", "client_secret": EVAL_SECRET,
        "username": username, "password": PASSWORD, "scope": "openid"})
    r.raise_for_status()
    return r.json()


def main() -> int:
    q_secret = "Quel est le budget total du projet Hélios pour 2027 ?"

    print("1. Connexion OIDC (code + PKCE) en tant que farid.rd")
    c = browser()
    page = browser_login(c, "farid.rd")
    check(page.status_code == 200 and "farid.rd" in page.text, "page d'accueil affiche l'utilisateur connecté")
    check("rag_sid" in c.cookies, "cookie de session posé")
    me = c.get(APP + "/api/me").json()
    check(me.get("clearance") == 3 and "RD" in me.get("departments", []), f"droits lus dans le jeton : {me}")
    r = ask(c, q_secret).json()
    check("18 400 000" in r["answer"], f"farid obtient le budget confidentiel : {r['answer'][:80]}")

    print("2. Changement d'utilisateur -> jade.stagiaire")
    resp = follow(c, c.get(APP + "/auth/logout?switch=1"), stop_prefix=None)
    m = re.search(r'<form[^>]+id="kc-form-login"[^>]+action="([^"]+)"', resp.text)
    check(m is not None, "déconnexion Keycloak puis formulaire de connexion (prompt=login)")
    resp = follow(c, c.post(html.unescape(m.group(1)),
                            data={"username": "jade.stagiaire", "password": PASSWORD, "credentialId": ""}))
    check("jade.stagiaire" in resp.text, "jade est maintenant connectée")
    r = ask(c, q_secret).json()
    check("18 400 000" not in r["answer"] and all(s["level"] == "Public" for s in r["sources"]),
          f"jade n'obtient pas le budget : {r['answer'][:80]}")
    r2 = ask(c, q_secret, "postfilter").json()
    check(all(s["level"] == "Public" for s in r2["sources"]), "stratégie B : uniquement des sources publiques")
    check(c.get(APP + "/api/audit").status_code == 403, "journal des accès refusé à jade (403)")

    print("3. Attaques qui doivent échouer")
    anon = httpx.Client(timeout=30)
    check(ask(anon, q_secret).status_code == 401, "sans authentification -> 401")
    form = c.post(APP + "/api/ask", data={"question": q_secret, "strategy": "prefilter"})
    check(form.status_code in (415, 422), f"requête de formulaire inter-site (CSRF) refusée -> {form.status_code}")

    tok = eval_token("jade.stagiaire")
    good = ask(anon, q_secret, headers={"Authorization": f"Bearer {tok['access_token']}"})
    check(good.status_code == 200, "jeton d'accès valide en Bearer -> 200")
    check(ask(anon, q_secret, headers={"Authorization": f"Bearer {tok['id_token']}"}).status_code == 401,
          "jeton d'IDENTITÉ présenté comme jeton d'accès -> 401")

    # Falsification : la stagiaire se donne clearance=3 et le rôle direction
    h, p, s = tok["access_token"].split(".")
    claims = json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))
    claims["clearance"] = 3
    claims["realm_access"]["roles"].append("direction")
    forged_p = base64.urlsafe_b64encode(json.dumps(claims).encode()).rstrip(b"=").decode()
    forged = f"{h}.{forged_p}.{s}"
    check(ask(anon, q_secret, headers={"Authorization": f"Bearer {forged}"}).status_code == 401,
          "jeton modifié (clearance=3, rôle direction) -> 401 (signature invalide)")
    none_alg = (base64.urlsafe_b64encode(b'{"alg":"none","typ":"JWT"}').rstrip(b"=").decode()
                + f".{forged_p}.")
    check(ask(anon, q_secret, headers={"Authorization": f"Bearer {none_alg}"}).status_code == 401,
          "jeton non signé (alg=none) -> 401")

    adm = httpx.post(ISSUER.rsplit("/realms/", 1)[0] + "/realms/master/protocol/openid-connect/token",
                     data={"grant_type": "password", "client_id": "admin-cli",
                           "username": os.environ.get("KC_ADMIN_USER", "admin"),
                           "password": os.environ.get("KC_ADMIN_PASSWORD", "")})
    if adm.status_code == 200:
        check(ask(anon, q_secret, headers={"Authorization": f"Bearer {adm.json()['access_token']}"}).status_code == 401,
              "jeton d'un autre realm / autre audience -> 401")

    # Auto-élévation : jade tente de se donner clearance=3 via l'API de son compte
    import base64 as _b, hashlib as _h, secrets as _s
    acc = browser()
    verifier = _s.token_urlsafe(48)
    chal = _b.urlsafe_b64encode(_h.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    redirect = f"{ISSUER}/account/"
    page = follow(acc, acc.get(f"{ISSUER}/protocol/openid-connect/auth", params={
        "client_id": "account-console", "response_type": "code", "scope": "openid",
        "redirect_uri": redirect, "state": "e2e", "code_challenge": chal, "code_challenge_method": "S256"}))
    m = re.search(r'<form[^>]+id="kc-form-login"[^>]+action="([^"]+)"', page.text)
    resp = acc.post(html.unescape(m.group(1)), data={"username": "jade.stagiaire", "password": PASSWORD, "credentialId": ""})
    code = re.search(r"[?&]code=([^&]+)", resp.headers.get("location", "")).group(1)
    at = httpx.post(f"{ISSUER}/protocol/openid-connect/token", data={
        "grant_type": "authorization_code", "client_id": "account-console", "code": code,
        "redirect_uri": redirect, "code_verifier": verifier}).json()["access_token"]
    hdr = {"Authorization": f"Bearer {at}", "Accept": "application/json"}
    profile = httpx.get(f"{ISSUER}/account/", headers=hdr).json()
    profile.pop("userProfileMetadata", None)
    profile.setdefault("attributes", {})["clearance"] = ["3"]
    upd = httpx.post(f"{ISSUER}/account/", headers=hdr, json=profile)
    after = eval_token("jade.stagiaire")["access_token"].split(".")[1]
    after_claims = json.loads(base64.urlsafe_b64decode(after + "=" * (-len(after) % 4)))
    check(after_claims.get("clearance") == 1,
          f"auto-élévation via la console de compte refusée (HTTP {upd.status_code}, clearance reste {after_claims.get('clearance')})")

    print("4. Baseline et audit")
    cfg_baseline = ask(c, q_secret, "baseline")
    if cfg_baseline.status_code == 403:
        check(True, "baseline désactivée dans l'interface (DEMO_ALLOW_BASELINE=false)")
    else:
        check("18 400 000" in cfg_baseline.json()["answer"],
              "baseline (démo) : la stagiaire obtient le budget -> la fuite est démontrée")
    ci = browser()
    browser_login(ci, "ines.direction")
    audit = ci.get(APP + "/api/audit?limit=5")
    check(audit.status_code == 200 and len(audit.json()) > 0, "journal des accès visible par la direction")
    last = audit.json()[0] if audit.status_code == 200 else {}
    check({"username", "question", "context_doc_ids", "decision"} <= set(last), "entrée de journal complète (F6)")

    ok = sum(1 for r in results if r[0])
    print(f"\n{ok}/{len(results)} vérifications réussies")
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
