#!/usr/bin/env bash
# Installation et lancement en une commande (exigence N1).
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -f .env ]; then
  gen() { python3 -c 'import secrets;print(secrets.token_urlsafe(18))' 2>/dev/null || openssl rand -base64 18 | tr -d '/+='; }
  sed -e "s|^KC_ADMIN_PASSWORD=.*|KC_ADMIN_PASSWORD=$(gen)|" \
      -e "s|^DEMO_USER_PASSWORD=.*|DEMO_USER_PASSWORD=$(gen)|" \
      -e "s|^KC_CLIENT_SECRET=.*|KC_CLIENT_SECRET=$(gen)|" \
      -e "s|^KC_EVAL_CLIENT_SECRET=.*|KC_EVAL_CLIENT_SECRET=$(gen)|" .env.example > .env
  echo ".env créé avec des secrets aléatoires."
fi
mkdir -p logs eval/results
export GIT_COMMIT="$(git rev-parse HEAD 2>/dev/null || echo inconnu)"

docker compose up -d --build
echo "Premier lancement : téléchargement des modèles (~3 Go), puis indexation. Suivi : docker compose logs -f ingest"
until [ "$(docker compose ps -a --format '{{.Service}} {{.State}}' | awk '$1=="app"{print $2}')" = "running" ]; do sleep 5; done
echo
echo "Application : http://localhost:8000   Keycloak : http://localhost:8080"
echo "Mot de passe des comptes de démonstration : $(grep ^DEMO_USER_PASSWORD .env | cut -d= -f2)"
