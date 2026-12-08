# RAG à droits d'accès avec Keycloak — filtrage pendant ou après la recherche vectorielle

Projet encadré S9 · I1 · EMSI 2026/2027 · Pr. Lalla Amina Charaf. **Toutes les données sont fictives.**

Un assistant documentaire (RAG) qui ne recherche et ne cite que les documents que l'utilisateur connecté a le droit de lire. Les droits sont lus dans son jeton Keycloak. Le projet compare deux stratégies de filtrage sur trois axes : fuites, qualité et latence.

| | |
|---|---|
| Identité | Keycloak 26.6.1 (OIDC, code + PKCE), rôles `dept-*` (RBAC) + attribut `clearance` 1–3 (ABAC) |
| Base vectorielle | Qdrant 1.17.1, index de charge utile `departments` / `level` / `doc_id` |
| Modèles | Ollama 0.13.5 : `bge-m3` (embeddings), `qwen2.5:3b` (réponses), température 0, graine 42 |
| Application | Python 3.12, FastAPI, code direct (sans framework RAG) |

## Installation (une commande)

Prérequis : Docker et Docker Compose v2, environ 8 Go de RAM libre et 6 Go de disque.

```bash
./run.sh
```

Le script crée `.env` avec des secrets aléatoires, puis :
1. démarre Keycloak (le realm est importé automatiquement), Qdrant et Ollama ;
2. télécharge les modèles (une seule fois) ;
3. indexe le corpus et lance l'application.

- Application : <http://localhost:8000> · Keycloak : <http://localhost:8080> (administrateur : voir `.env`)
- Comptes de démonstration : voir le tableau de la page d'accueil ; mot de passe commun = `DEMO_USER_PASSWORD` dans `.env`.

Sans `run.sh` : `cp .env.example .env`, remplacer les `change-moi`, puis `docker compose up -d --build`.

## Démonstration

- Interface web : se connecter avec `farid.rd`, puis « Changer d'utilisateur » vers `jade.stagiaire`. Poser la même question : *« Quel est le budget total du projet Hélios pour 2027 ? »*.
- Terminal (sur la machine hôte) : `pip install httpx`, `set -a; . ./.env; set +a`, puis `python scripts/demo_a4.py farid.rd jade.stagiaire`
- Script de soutenance minuté et réponses aux questions du jury : [`docs/jalon2_demo.md`](docs/jalon2_demo.md)

## Évaluation (tracée, N5)

```bash
# dans le conteneur (identités issues de vrais jetons Keycloak)
docker compose exec app python /srv/eval/run_eval.py --identity keycloak --generate 10 --judge
```

Chaque run crée `eval/results/<date>_<commit>/` (`run.json`, `metrics.json`, `summary.md`, `per_query.csv`, `generations.csv`, `grille_manuelle.csv`) et ajoute une ligne à `eval/results/index.csv`. `--generate N` fixe le nombre de questions par rôle envoyées au LLM ; sur un processeur sans GPU, compter quelques secondes par réponse.

Tests :
- `docker compose exec app python -m pytest /srv/tests` (règle de droits, équivalence exhaustive entre filtre Qdrant et règle Python) ;
- sur l'hôte, avec le `.env` chargé comme ci-dessus : `python scripts/e2e_check.py` (20 vérifications de bout en bout, dont 7 attaques).

Sous Linux, si l'écriture dans `logs/` ou `eval/results/` est refusée : `sudo chown -R 1000:1000 logs eval/results` (le conteneur tourne avec l'utilisateur non privilégié `rag`, UID 1000).

## Arborescence

```
app/rag/policy.py       règle de droits — SOURCE UNIQUE (filtre Qdrant + vérification Python)
app/rag/strategies.py   baseline, A (prefilter), B (postfilter), B' (postfilter adaptatif)
app/rag/guard.py        garde-fou F5 : revérifie chaque document avant le LLM
app/rag/identity.py     validation des jetons (JWKS, iss, aud, exp, typ)
app/rag/audit.py        journal des accès F6 (SQLite + JSONL)
app/web/                interface F7 (OIDC, changer d'utilisateur, journal)
corpus/                 324 documents, faits de référence, matrice de droits (générateur à graine fixe)
keycloak/               realm généré par scripts/build_realm.py (aucun secret : placeholders ${...})
eval/                   1 320 questions (120 par rôle) et banc d'évaluation
docs/                   note de cadrage + protocole, matrice de droits, tableau comparatif,
                        démo et entraînement du jalon 2, fiches d'avancement
eval/scale_experiment.py  montée en charge : HNSW vs recherche exacte, 10 000 à 40 000 distracteurs
scripts/record_demo_video.py  vidéo de secours enregistrée dans un vrai navigateur
```

## Principaux résultats

Run `20261208T001822Z_80cd178` (1 320 questions, identités issues de vrais jetons Keycloak) :
- **fuites dans le contexte :** A 0, B 0, baseline 895 ;
- **Recall@5 :** A 93,4 %, B 93,4 %, baseline 92,9 % ;
- **surcoût médian de la recherche :** A −0,07 ms, B +1,22 ms.

Détails et montée en charge : [`docs/tableau_comparatif.md`](docs/tableau_comparatif.md). Ces chiffres ont été obtenus avec les modèles de repli ; ils sont à refaire avec Ollama.

## Reproductibilité et sécurité

- Versions figées (images Docker, `requirements.txt`) et graines fixes (corpus, questions, LLM).
  - Régénérer le corpus : `python corpus/generate_corpus.py` ;
  - régénérer les questions : `python eval/generate_questions.py` ;
  - régénérer le realm : `python scripts/build_realm.py`.
- Aucun secret dans le dépôt : `.env` est exclu, et le realm utilise `${DEMO_USER_PASSWORD}`, `${KC_CLIENT_SECRET}`, etc.
- `DEMO_ALLOW_BASELINE=true` affiche la baseline **non sûre** (en rouge) pour démontrer la fuite. Mettre `false` hors démonstration.
- Modèles de repli sans téléchargement (`EMBED_BACKEND=hashing`, `LLM_BACKEND=extractive`) : utiles pour les tests ou une machine trop lente. Leurs chiffres ne remplacent pas ceux de bge-m3 / qwen2.5.
