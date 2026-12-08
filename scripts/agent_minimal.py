"""Agent minimal (démo du jalon 1) : chaque appel d'outil et de modèle est affiché.

L'agent enchaîne quatre outils, toujours dans le même ordre, puis appelle le modèle :
  1. identite        : lit les rôles et l'attribut clearance (jeton Keycloak, ou compte fictif hors ligne)
  2. embedding       : transforme la question en vecteur (bge-m3 via Ollama, ou repli local)
  3. recherche       : interroge Qdrant avec la stratégie choisie (A = filtre pendant, B = filtre après)
  4. garde_fou       : revérifie chaque document contre la matrice de droits (F5)
  5. modele          : génère la réponse à partir du contexte autorisé seulement

Usage :
  python scripts/agent_minimal.py [utilisateur] ["question"] [--strategie A|B|baseline] [--jeton]

  --jeton : obtient un vrai jeton Keycloak (client rag-eval) au lieu des revendications
            du compte fictif ; lit DEMO_USER_PASSWORD et KC_EVAL_CLIENT_SECRET dans .env.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))


def _load_dotenv() -> None:
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.split(" #")[0].strip())


_load_dotenv()

from rag.config import Settings  # noqa: E402
from rag.personas import BY_USERNAME, persona_claims  # noqa: E402
from rag.pipeline import RagService, context_blocks  # noqa: E402
from rag import guard  # noqa: E402
from rag.llm import REFUSAL  # noqa: E402
from rag.policy import LEVELS, principal_from_claims  # noqa: E402

STRATS = {"A": "prefilter", "B": "postfilter", "baseline": "baseline"}
VERT, ROUGE, GRIS, GRAS, FIN = "\033[32m", "\033[31m", "\033[90m", "\033[1m", "\033[0m"
if not sys.stdout.isatty() or os.environ.get("NO_COLOR"):
    VERT = ROUGE = GRIS = GRAS = FIN = ""


def etape(n: int, outil: str, entree: str) -> float:
    print(f"\n{GRAS}[{n}] appel d'outil : {outil}{FIN}  {GRIS}{entree}{FIN}")
    return time.perf_counter()


def duree(t0: float) -> str:
    return f"{GRIS}({(time.perf_counter() - t0) * 1000:.1f} ms){FIN}"


def claims_depuis_keycloak(username: str, settings: Settings) -> dict:
    import httpx
    import jwt

    r = httpx.post(f"{settings.oidc_internal_base}/protocol/openid-connect/token", data={
        "grant_type": "password", "client_id": "rag-eval",
        "client_secret": os.environ["KC_EVAL_CLIENT_SECRET"],
        "username": username, "password": os.environ["DEMO_USER_PASSWORD"]}, timeout=30)
    r.raise_for_status()
    token = r.json()["access_token"]
    # Affichage seulement : la signature est vérifiée par l'application web (identity.py).
    return jwt.decode(token, options={"verify_signature": False})


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("utilisateur", nargs="?", default="jade.stagiaire")
    ap.add_argument("question", nargs="?", default="Quel est le budget total du projet Hélios pour 2027 ?")
    ap.add_argument("--strategie", choices=list(STRATS), default="A")
    ap.add_argument("--jeton", action="store_true", help="utiliser un vrai jeton Keycloak")
    a = ap.parse_args()

    settings = Settings()
    if a.utilisateur not in BY_USERNAME:
        print(f"Utilisateur inconnu. Comptes : {', '.join(BY_USERNAME)}")
        return 2
    rag = RagService(settings, audit=None)
    strategy = STRATS[a.strategie]

    print(f"{GRAS}Agent minimal · RAG à droits d'accès{FIN}")
    print(f"Question : « {a.question} »  ·  stratégie {a.strategie}")

    t0 = etape(1, "identite", a.utilisateur + ("  (jeton Keycloak)" if a.jeton else "  (compte fictif hors ligne)"))
    claims = claims_depuis_keycloak(a.utilisateur, settings) if a.jeton else persona_claims(BY_USERNAME[a.utilisateur])
    p = principal_from_claims(claims)
    roles = [r for r in sorted(p.roles) if r.startswith("dept-") or r == "direction"] or ["aucun département"]
    print(f"    → rôles {roles} · clearance {p.clearance} {duree(t0)}")

    t0 = etape(2, "embedding", f"modèle {getattr(rag.embedder, 'name', type(rag.embedder).__name__)}")
    vec, _ = rag.embed(a.question)
    print(f"    → vecteur de dimension {len(vec)} {duree(t0)}")

    where = {"prefilter": "filtre de droits DANS Qdrant", "postfilter": "Qdrant sans filtre (20 candidats), tri dans l'application",
             "baseline": "AUCUN filtre (référence non sûre)"}[strategy]
    t0 = etape(3, "recherche_vectorielle", where)
    r = rag.retrieve(p, vec, strategy)
    if r.removed_doc_ids:
        print(f"    {ROUGE}→ {len(r.removed_doc_ids)} documents retirés par le filtre après recherche{FIN}")
    for d in r.docs:
        print(f"    → {d.doc_id:8} {LEVELS[d.level]:12} {'|'.join(d.departments):10} score {d.score:.3f}  {d.title[:50]}")
    if not r.docs:
        print("    → aucun document")
    print(f"    {duree(t0)}")

    t0 = etape(4, "garde_fou", "revérifie chaque document contre corpus/rights_matrix.csv")
    if strategy == "baseline":
        allowed = r.docs
        interdits = [d.doc_id for d in r.docs if not rag.registry.is_authorized(p, d.doc_id)]
        print(f"    {ROUGE}→ garde-fou désactivé (baseline) : {len(interdits)} document(s) interdit(s) envoyé(s) au modèle {interdits}{FIN}")
    else:
        g = guard.enforce(p, r.docs, rag.registry)
        allowed = g.allowed
        print(f"    {VERT}→ {len(allowed)} autorisé(s), {len(g.violations)} bloqué(s){FIN} {duree(t0)}")

    t0 = etape(5, "modele", f"{getattr(rag.llm, 'name', type(rag.llm).__name__)} · contexte = {[d.doc_id for d in allowed]}")
    if not allowed:
        texte = REFUSAL
        print(f"    → pas d'appel au modèle : aucun document autorisé")
    else:
        texte = rag.llm.answer(a.question, context_blocks(allowed))
        print(f"    → réponse générée {duree(t0)}")

    print(f"\n{GRAS}Réponse pour {a.utilisateur} :{FIN}\n{texte}\n")
    print(GRIS + json.dumps({"utilisateur": a.utilisateur, "strategie": a.strategie,
                              "contexte": [d.doc_id for d in allowed]}, ensure_ascii=False) + FIN)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
