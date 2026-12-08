# Jalons 1 et 2 — chaque exigence de la fiche et sa preuve

Fiche « Jalon 1 et jalon 2 · ce que vous présentez » (I1 · RAG à droits d'accès avec Keycloak, Pr. Lalla Amina Charaf).
Pour chaque ligne : où c'est fait, et comment le montrer en moins de 30 secondes.

## Jalon 1 · jeudi 3 décembre · 5 min · les deux membres parlent

| Bloc (temps, points) | Ce qui est demandé | Où c'est | Comment le montrer |
|---|---|---|---|
| **0:30 Problème et objectif** | Quel problème, pour qui ? Objectif chiffré et mesurable | `docs/note_de_cadrage.md` §1 · diaporama jalon 1, diapo 2 | « 0 fragment non autorisé dans le contexte du modèle sur ≥ 100 questions par rôle ; Recall@5 ≥ baseline ; surcoût p50/p95 mesuré » |
| **1:00 Cadrage et architecture (5 pts)** | Périmètre inclus / exclu | note §2 · diapo 3 | Tableau inclus / exclu |
| | Schéma des composants et des flux | note §3 (Mermaid) · diapo 4 | Suivre les flèches ① → ⑥ |
| | Rôles | note §5 · diapo 3 | Membre 1 identité et sécurité, Membre 2 RAG et évaluation |
| **1:00 Protocole fixé avant le code (4 pts)** | Recall@k pour la recherche | note §4 · diapo 5 | Recall@5 sur les questions autorisées |
| | Fidélité des réponses aux documents | note §4 · `eval/run_eval.py --judge` | LLM juge + grille manuelle de 30 réponses |
| | Test de fuite explicite **dans le contexte**, pas seulement dans la réponse | note §4 · `eval/run_eval.py` | Fuite = un document non autorisé dans le contexte envoyé au LLM, vérifié contre `corpus/rights_matrix.csv` |
| | Baseline à battre | note §4 | Le même RAG sans filtre |
| | Modèle, version | note §4 · `eval/results/*/run.json` | bge-m3 et qwen2.5:3b (Ollama 0.13.5), température 0, graine 42 |
| **1:30 Attendu I1 (5 pts)** | Corpus choisi (documents fictifs, niveaux de confidentialité) | `corpus/` (324 documents, 6 départements, 3 niveaux) · diapo 6 | `corpus/documents.jsonl`, généré par `corpus/generate_corpus.py` (graine 42) |
| | Matrice de droits rôles × documents | `docs/matrice_droits.md`, `corpus/rights_matrix.csv` · diapo 7 | La règle en une ligne + le tableau des comptes |
| | Architecture : Keycloak, base vectorielle, filtrage pendant vs après | diapos 4 et 8 · `app/rag/strategies.py` | A = filtre dans Qdrant ; B = 20 candidats puis tri dans l'application |
| | Questions de test par rôle, dont questions de fuite | `eval/questions.csv` (1 320 questions, 120 par compte) · diapo 9 | 714 autorisées, 408 interdites, 198 adversariales |
| **1:00 Démo en direct (2 pts)** | Agent minimal lancé devant le jury, au moins un appel de modèle ou d'outil | `scripts/agent_minimal.py` · diapo 10 | `python scripts/agent_minimal.py jade.stagiaire` puis `--strategie baseline` : chaque appel d'outil (identité, embedding, recherche, garde-fou) et l'appel au modèle s'affichent |
| **Dépôt Git (2 pts)** | Note de cadrage et protocole remplis | `docs/note_de_cadrage.md` | ✅ |
| | Code de la démo | `scripts/agent_minimal.py`, `app/` | ✅ |
| | Commits des deux membres | historique Git | ⚠️ **À faire par l'équipe** : chaque membre commite depuis son propre compte |
| | SPRINT à jour | `SPRINT.md` | ✅ |
| **Oral (2 pts)** | Chacun explique sa partie, réponses précises, 5 min tenues | notes d'orateur du diaporama jalon 1 | Répéter deux fois avec un chronomètre |

## Jalon 2 · jeudi 10 décembre 2026 · démo 6–7 min

| Exigence | Où c'est | Comment le montrer |
|---|---|---|
| **MVP en direct** : deux utilisateurs se connectent par Keycloak ; la même question donne deux réponses selon leurs droits | `app/web/` · `docs/jalon2_demo.md` | farid.rd puis jade.stagiaire, « Quel est le budget total du projet Hélios pour 2027 ? » → 18 400 000 DH pour Farid, refus pour Jade |
| **Corpus fictif** d'environ 300 documents, départements et niveaux en métadonnées | `corpus/` | 324 documents ; métadonnées `departments` et `level` dans Qdrant |
| **OIDC** : rôles et attributs lus depuis le jeton Keycloak | `app/rag/identity.py`, `app/rag/policy.py` | La barre latérale de l'interface affiche rôles, départements et habilitation tirés du jeton |
| **Filtrage actif** (au moins une stratégie) | `app/rag/strategies.py` | Les deux sont en place : A et B, plus B′ |
| **Zéro fuite** dans le contexte du modèle | `app/rag/guard.py` · `eval/results/` | Dans l'interface, cocher « Sans filtre » : A et B affichent « Aucune fuite », la baseline « Fuite · 4 doc. interdits » |
| **Journal des accès** : utilisateur, question, documents utilisés, décision | `app/rag/audit.py` | Se connecter en ines.direction → onglet « Journal des accès » |
| **Premiers tests** : questions par rôle, dont questions de fuite | `eval/questions.csv`, `eval/run_eval.py`, `scripts/e2e_check.py` | Run principal : 0 fuite pour A et B, 895/1 320 pour la baseline ; `e2e_check.py` → 20/20 |

### Les trois questions « Préparez »

1. **Où exactement le filtre s'applique-t-il dans chacune des deux stratégies ?**
   A : dans Qdrant, comme condition sur `level` et `departments` pendant la recherche des plus proches voisins. B : dans l'application, sur les 20 candidats renvoyés sans filtre, avant de garder les 5 premiers. Dans les deux cas, un garde-fou revérifie ensuite chaque document contre la matrice de droits, juste avant le modèle.
2. **Comment l'identité (jeton Keycloak) arrive-t-elle jusqu'à la recherche vectorielle ?**
   Connexion OIDC (code + PKCE) → le serveur reçoit le jeton et vérifie signature, émetteur, audience et expiration → objet `Principal` (rôles → départements, `clearance`) → `policy.qdrant_filter(principal)` pour A, ou `policy.is_authorized` pour B. Le navigateur n'a qu'un cookie opaque ; il ne peut pas fournir ses droits.
3. **Une fuite se mesure-t-elle dans le contexte du modèle ou dans la réponse ?**
   Dans le contexte, d'abord et surtout : c'est le critère A1. La réponse est mesurée en plus. Sur 92 questions pièges, le document visé était dans le contexte de la baseline dans 93,5 % des cas, mais sa valeur n'apparaissait que dans 29,3 % des réponses : mesurer seulement la réponse sous-estimerait la fuite d'un facteur trois.

### Ensuite (jalon 3)

Comparaison des deux stratégies : fuites sur 100 questions par rôle, Recall@5, fidélité, latence. Déjà mesuré avec les modèles de repli (`docs/tableau_comparatif.md`) ; à relancer avec bge-m3 et qwen2.5.
