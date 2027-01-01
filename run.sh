#!/usr/bin/env bash
# Installation et lancement en une commande (exigence N1).
#   ./run.sh           mode complet : Keycloak + Qdrant + Ollama (bge-m3, qwen2.5:3b), ~6 Go
#   ./run.sh --petit-pc  vrai LLM pour un PC de 8 Go (qwen2.5:0.5b guidé par le lecteur)
#   ./run.sh --leger   mode léger   : sans Ollama ni téléchargement de modèle (machines modestes)
set -euo pipefail
cd "$(dirname "$0")"

MODE="complet"
[ "${1:-}" = "--leger" ] && MODE="leger"
[ "${1:-}" = "--petit-pc" ] && MODE="petit-pc"

if [ ! -f .env ]; then
  gen() { python3 -c 'import secrets;print(secrets.token_urlsafe(18))' 2>/dev/null || openssl rand -base64 18 | tr -d '/+='; }
  sed -e "s|^KC_ADMIN_PASSWORD=.*|KC_ADMIN_PASSWORD=$(gen)|" \
      -e "s|^DEMO_USER_PASSWORD=.*|DEMO_USER_PASSWORD=$(gen)|" \
      -e "s|^KC_CLIENT_SECRET=.*|KC_CLIENT_SECRET=$(gen)|" \
      -e "s|^KC_EVAL_CLIENT_SECRET=.*|KC_EVAL_CLIENT_SECRET=$(gen)|" .env.example > .env
  echo ".env créé avec des secrets aléatoires."
fi

setvar() { if grep -q "^$1=" .env; then sed -i.bak "s|^$1=.*|$1=$2|" .env && rm -f .env.bak; else echo "$1=$2" >> .env; fi; }
if [ "$MODE" = "leger" ]; then
  setvar COMPOSE_PROFILES ""; setvar EMBED_BACKEND hashing; setvar LLM_BACKEND extractive
  echo "Mode léger : sans Ollama (embedding lexical, réponses extractives)."
elif [ "$MODE" = "petit-pc" ]; then
  setvar COMPOSE_PROFILES llm; setvar EMBED_BACKEND hashing; setvar LLM_BACKEND ollama-guide
  setvar LLM_MODEL qwen2.5:0.5b; setvar LLM_NUM_CTX 2048; setvar LLM_NUM_THREAD 4
  echo "Mode petit PC : LLM local qwen2.5:0.5b guidé par le lecteur (premier lancement : ~2,6 Go avec Ollama)."
else
  setvar COMPOSE_PROFILES llm; setvar EMBED_BACKEND ollama; setvar LLM_BACKEND ollama
  setvar LLM_MODEL qwen2.5:3b; setvar LLM_NUM_CTX 4096; setvar LLM_NUM_THREAD 0
  echo "Mode complet : premier lancement = téléchargement des modèles (~3 Go)."
fi

mkdir -p logs eval/results
export GIT_COMMIT="$(git rev-parse HEAD 2>/dev/null || echo inconnu)"
docker compose up -d --build --remove-orphans
echo "Indexation en cours (suivi : docker compose logs -f ingest)…"
until [ "$(docker compose ps -a --format '{{.Service}} {{.State}}' | awk '$1=="app"{print $2}')" = "running" ]; do
  if [ "$(docker compose ps -a --format '{{.Service}} {{.State}}' | awk '$1=="ingest"{print $2}')" = "exited" ] \
     && ! docker compose ps -a --format '{{.Service}} {{.ExitCode}}' | grep -q '^ingest 0$'; then
    echo "L'indexation a échoué : docker compose logs ingest"; exit 1
  fi
  sleep 5
done
echo
echo "Prêt.  Application : http://localhost:8000   Keycloak : http://localhost:8080"
echo "Mot de passe des comptes de démonstration : $(grep ^DEMO_USER_PASSWORD .env | cut -d= -f2)"
echo "Guide de test pas à pas : GUIDE_TEST.md"
