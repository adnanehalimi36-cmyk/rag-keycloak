"""Démonstration A4 en ligne de commande (plan B si le navigateur pose problème).

Deux utilisateurs obtiennent un jeton Keycloak, posent la MÊME question à l'API,
et reçoivent deux réponses différentes, chacune juste au regard de leurs droits.

Usage : python scripts/demo_a4.py [utilisateur1] [utilisateur2] ["question"]
        (lit DEMO_USER_PASSWORD et KC_EVAL_CLIENT_SECRET dans l'environnement / .env)
"""
import os
import sys

import httpx

ISSUER = os.environ.get("OIDC_ISSUER", "http://localhost:8080/realms/zenlum")
APP = os.environ.get("APP_PUBLIC_URL", "http://localhost:8000")
users = sys.argv[1:3] if len(sys.argv) >= 3 else ["farid.rd", "jade.stagiaire"]
question = sys.argv[3] if len(sys.argv) >= 4 else "Quel est le budget total du projet Hélios pour 2027 ?"

print(f"Question : {question}\n")
for u in users:
    tok = httpx.post(f"{ISSUER}/protocol/openid-connect/token", data={
        "grant_type": "password", "client_id": "rag-eval", "client_secret": os.environ["KC_EVAL_CLIENT_SECRET"],
        "username": u, "password": os.environ["DEMO_USER_PASSWORD"]}, timeout=30)
    tok.raise_for_status()
    for strategy in ("prefilter", "postfilter"):
        r = httpx.post(f"{APP}/api/ask", json={"question": question, "strategy": strategy},
                       headers={"Authorization": f"Bearer {tok.json()['access_token']}"}, timeout=300).json()
        me = r["user"]
        print(f"[{u}] départements={me['departments']} habilitation={me['clearance']} · {r['strategy_label']}")
        print(f"   -> {r['answer']}")
        print(f"   sources : {', '.join(s['doc_id'] + ' (' + s['level'] + ')' for s in r['sources']) or 'aucune'}"
              f" · retirés après recherche : {r['removed_count']}\n")
