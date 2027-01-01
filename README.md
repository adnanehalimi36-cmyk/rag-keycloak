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

Prérequis : Docker Desktop (Compose 2.20 ou plus). Le mode complet demande environ 8 Go de mémoire libre ; en dessous, utiliser le mode petit PC ou le mode léger.

| Système | Mode complet (Ollama : bge-m3 + qwen2.5:3b) | Mode léger (sans modèle à télécharger) |
|---|---|---|
| Windows | `powershell -ExecutionPolicy Bypass -File .\run.ps1` | `powershell -ExecutionPolicy Bypass -File .\run.ps1 -Leger` |
| Linux, macOS | `./run.sh` | `./run.sh --leger` |

**Mode petit PC (8 Go de mémoire, sans carte graphique) :** `.\run.ps1 -PetitPC` ou `./run.sh --petit-pc`. Un vrai LLM local, qwen2.5:0.5b, rédige la réponse à partir du passage choisi par le lecteur entraîné. Ses chiffres et ses noms sont contrôlés ; en cas d'erreur, ou si Ollama est arrêté, l'application cite le passage exact. L'écran indique toujours qui a écrit la réponse.

Le script crée `.env` avec des secrets aléatoires, puis :
1. démarre Keycloak (le realm est importé automatiquement), Qdrant et, en mode complet, Ollama ;
2. indexe le corpus et lance l'application.

- Application : <http://localhost:8000> · Keycloak : <http://localhost:8080> (administrateur : voir `.env`)
- Comptes de démonstration : voir le tableau de la page d'accueil ; mot de passe commun = `DEMO_USER_PASSWORD` dans `.env`.

**Tester pas à pas :** [`GUIDE_TEST.md`](GUIDE_TEST.md) donne 10 tests manuels avec le résultat attendu pour chacun, les tests automatiques et le dépannage.

**Sans rien installer :** `webdemo/` contient une démo navigateur. Elle reproduit le moteur Python, ce que vérifie `node scripts/check_web_engine.js` : 5 280 récupérations identiques. Pour la servir en local : `python -m http.server -d webdemo`.

## Démonstration

- Interface web : se connecter avec `farid.rd`, puis « Changer d'utilisateur » vers `jade.stagiaire`. Poser la même question : *« Quel est le budget total du projet Hélios pour 2027 ? »*.
- Terminal (sur la machine hôte) : `pip install httpx`, puis `python scripts/demo_a4.py farid.rd jade.stagiaire` (le script lit `.env` lui-même)
- **Jalons 1 et 2** (déroulé minuté, quoi dire, quoi montrer, réponses aux questions) : [`jalons/`](jalons/README.md)
- Agent minimal (démo du jalon 1, chaque appel d'outil et de modèle affiché) : `docker compose exec app python /srv/scripts/agent_minimal.py jade.stagiaire`, puis la même commande avec `--strategie baseline` ; `--jeton` utilise un vrai jeton Keycloak.

## Évaluation (tracée, N5)

```bash
# dans le conteneur (identités issues de vrais jetons Keycloak)
docker compose exec app python /srv/eval/run_eval.py --identity keycloak --generate 10 --judge
```

Chaque run crée `eval/results/<date>_<commit>/` (`run.json`, `metrics.json`, `summary.md`, `per_query.csv`, `generations.csv`, `grille_manuelle.csv`) et ajoute une ligne à `eval/results/index.csv`. `--generate N` fixe le nombre de questions par rôle envoyées au LLM ; sur un processeur sans GPU, compter quelques secondes par réponse.

Tests :
- `docker compose exec app python -m pytest /srv/tests` (règle de droits, équivalence exhaustive entre filtre Qdrant et règle Python) ;
- sur l'hôte : `python scripts/e2e_check.py` (20 vérifications de bout en bout, dont 7 attaques ; le script lit `.env` lui-même).

Sous Linux, si l'écriture dans `logs/` ou `eval/results/` est refusée : `sudo chown -R 1000:1000 logs eval/results` (le conteneur tourne avec l'utilisateur non privilégié `rag`, UID 1000).

## Travailler avec Git

Voir [`CONTRIBUER.md`](CONTRIBUER.md) : installation, commandes de chaque jour, premiers commits à faire.

## Arborescence

```
app/rag/policy.py       règle de droits — SOURCE UNIQUE (filtre Qdrant + vérification Python)
app/rag/strategies.py   baseline, A (prefilter), B (postfilter), B' (postfilter adaptatif)
app/rag/guard.py        garde-fou F5 : revérifie chaque document avant le LLM
app/rag/identity.py     validation des jetons (JWKS, iss, aud, exp, typ)
app/rag/query.py        mode léger : requête enrichie (mots rares des documents LISIBLES, synonymes de synonyms.py)
app/rag/reader.py       mode léger : lecteur entraîné qui choisit la phrase à citer (poids : reader_model.json)
app/rag/guided.py       mode petit PC : le lecteur choisit le passage, qwen2.5:0.5b rédige, la réponse est contrôlée
app/rag/audit.py        journal des accès F6 (SQLite + JSONL)
app/web/                interface F7 (OIDC, changer d'utilisateur, journal)
corpus/                 324 documents, faits de référence, matrice de droits (générateur à graine fixe)
keycloak/               realm généré par scripts/build_realm.py (aucun secret : placeholders ${...}) et style de la page de connexion
eval/                   1 320 questions (120 par rôle) et banc d'évaluation
docs/                   note de cadrage + protocole, matrice de droits, tableau comparatif,
                        fiches d'avancement, rapport, soutenance, livrables mis en page (docs/pdf/)
webdemo/                démo navigateur autonome (même moteur, vérifié contre Python)
GUIDE_TEST.md           tests manuels et automatiques pas à pas, résultats attendus, dépannage
eval/scale_experiment.py  montée en charge : HNSW vs recherche exacte, 10 000 à 40 000 distracteurs
scripts/record_demo_video.py  vidéo de secours enregistrée dans un vrai navigateur
```

## Principaux résultats

Run `20261227T214601Z_7ba1a4c` (bge-m3 et qwen2.5:3b, 1 320 questions, Google Colab, identités hors ligne) :
- **fuites dans le contexte :** A 0, B 0, baseline 924 ;
- **Recall@5 :** A 100 %, B 100 %, baseline 99,7 % ;
- **surcoût médian de la recherche :** A +0,12 ms, B +2,66 ms.

Run `20261208T001822Z_80cd178` (modèles de repli, identités issues de vrais jetons Keycloak) : fuites A 0, B 0, baseline 895 ; Recall@5 93,4 % / 93,4 % / 92,9 %.

Détails et montée en charge : [`docs/tableau_comparatif.md`](docs/tableau_comparatif.md). Rapport final : [`docs/rapport/`](docs/rapport/). Diaporama et vidéo de secours : [`docs/soutenance/`](docs/soutenance/).

## Reproductibilité et sécurité

- Versions figées (images Docker, `requirements.txt`) et graines fixes (corpus, questions, LLM).
  - Régénérer le corpus : `python corpus/generate_corpus.py` ;
  - régénérer les questions : `python eval/generate_questions.py` ;
  - régénérer le realm : `python scripts/build_realm.py`.
- Aucun secret dans le dépôt : `.env` est exclu, et le realm utilise `${DEMO_USER_PASSWORD}`, `${KC_CLIENT_SECRET}`, etc.
- `DEMO_ALLOW_BASELINE=true` affiche la baseline **non sûre** (en rouge) pour démontrer la fuite. Mettre `false` hors démonstration.
- Lecteur entraîné du mode léger : `python eval/train_reader.py --out app/rag/reader_model.json` (5 823 questions dont 76 hors sujet à refuser, graine fixe) ; `--cv documents`, `--cv types` ou `--cv formulations` pour la mesure hors entraînement. `LLM_BACKEND=extractive-overlap` rétablit l'ancien repli, celui des runs déjà enregistrés.
- Modèles de repli sans téléchargement (`EMBED_BACKEND=hashing`, `LLM_BACKEND=extractive`) : utiles pour les tests ou une machine trop lente. Leurs chiffres ne remplacent pas ceux de bge-m3 / qwen2.5. `eval/run_eval.py` garde l'embedding brut, sans requête enrichie : les runs enregistrés restent reproductibles.
