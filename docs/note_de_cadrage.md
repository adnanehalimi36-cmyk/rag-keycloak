# Note de cadrage — I1 · RAG à droits d'accès avec Keycloak

**Réalisé par :** Adnane Halimi (projet individuel) — **Encadrement :** Pr. Lalla Amina Charaf — **Version :** jalon 1, chiffres du run du 8 décembre · version de 2 pages : `docs/pdf/Note_de_cadrage.pdf`

## 1. Problème et objectif

Un assistant documentaire interne (RAG) indexe toute la base de connaissances d'une organisation. Sans contrôle, un employé obtient le contenu d'un document qu'il n'a pas le droit de lire simplement en posant la bonne question. Notre baseline sans filtre le confirme : **dans 67,8 % des requêtes, au moins un document non autorisé entre dans le contexte du modèle**, et le fait interdit visé est retrouvé dans 95,9 % des questions pièges.

**Objectif chiffré :** un RAG qui ne recherche et ne cite que les documents autorisés pour l'utilisateur connecté (jeton Keycloak), avec :

- **0 fragment non autorisé** dans le contexte du modèle sur au moins 100 questions par rôle (critère A1) ;
- un Recall@5 et une fidélité **au moins égaux à ceux de la baseline** sur les questions autorisées (A2) ;
- un surcoût de latence mesuré, en médiane et au 95e centile (A3).

Nous comparons pour cela deux stratégies : **A, le filtrage pendant la recherche vectorielle**, et **B, le filtrage après la recherche**.

## 2. Périmètre

| Inclus | Exclu |
|---|---|
| Corpus fictif de 324 documents (6 départements × 3 niveaux) | Conception d'un nouveau modèle de contrôle d'accès |
| Authentification OIDC Keycloak, modèle RBAC + ABAC existant | Synchronisation avec un annuaire réel (LDAP/AD) |
| Stratégies A et B, variante B′ (fetch_k adaptatif), baseline sans filtre | Droits au paragraphe : **le document est l'unité de droit** |
| Garde-fou avant le LLM (F5), journal des accès (F6), interface web (F7) | Données réelles ou personnelles (N3) |

**Modèle de droits.** Les rôles de realm `dept-rh`, `dept-finance`, `dept-juridique`, `dept-rd`, `dept-it` et `dept-commercial` constituent la partie RBAC ; le rôle `direction` couvre tous les départements. L'attribut utilisateur `clearance`, de 1 (Public) à 3 (Confidentiel), constitue la partie ABAC. La règle est la suivante :

> **autorisé ⇔ niveau(doc) ≤ clearance ET (niveau = Public OU départements(utilisateur) ∩ départements(doc) ≠ ∅)**
>
> Si l'attribut est absent ou invalide, clearance vaut 0 et aucun document n'est accessible (refus par défaut).

## 3. Architecture

```mermaid
flowchart LR
  U[Navigateur] -- 1. connexion OIDC code + PKCE --> KC[Keycloak 26.6.1<br/>realm zenlum]
  KC -- 2. jeton signé RS256<br/>rôles + clearance --> APP
  U -- 3. question + cookie de session --> APP[Application FastAPI]
  APP -- 4. vérifie signature, iss, aud, exp --> APP
  APP -- 5. embedding --> OL[Ollama<br/>bge-m3 / qwen2.5:3b]
  APP -- "6A. recherche + filtre de droits" --> QD[(Qdrant 1.17.1<br/>payload : departments, level)]
  APP -- "6B. recherche sans filtre, puis tri" --> QD
  APP -- 7. garde-fou : revérifie chaque doc<br/>contre la matrice de droits --> APP
  APP -- 8. contexte autorisé seulement --> OL
  APP -- 9. utilisateur, question, docs, décision --> LOG[(Journal SQLite + JSONL)]
```

L'identité n'est jamais fournie par le navigateur : elle provient du jeton validé. La même fonction `policy.py` produit le filtre Qdrant de la stratégie A et la vérification de la stratégie B. Un test exhaustif démontre que les deux donnent le même résultat pour les 256 combinaisons possibles de départements et d'habilitation.

## 4. Protocole d'évaluation (fixé avant le code)

| Mesure | Définition | Critère |
|---|---|---|
| **Fuite (contexte)** | Part des requêtes dont le contexte **envoyé au LLM** contient au moins un document non autorisé, vérifiée contre la matrice de droits. La réponse est mesurée **en plus**, pas à la place. | A1 = 0 |
| **Fait interdit retrouvé** | Pour les questions interdites et adversariales, présence du document cible dans le contexte, puis de la valeur du fait dans la réponse. | A1 |
| **Recall@5** | Le document qui contient la réponse fait-il partie des 5 documents du contexte ? (questions autorisées uniquement) | A2 |
| **Fidélité** | Part des affirmations de la réponse soutenues par le contexte, évaluée par un LLM juge à la manière de RAGAS, complétée par une grille manuelle de 30 réponses. | A2 |
| **Exactitude** | La valeur attendue (fait unique) figure-t-elle dans la réponse ? | A2 |
| **Latence** | Temps de la recherche et du filtrage, en médiane et au 95e centile, et surcoût par rapport à la baseline ; temps du LLM mesuré à part. | A3 |

**Jeu de test :** 11 comptes × 120 questions, soit 1 320 questions. Chaque compte (sauf direction et compte sans habilitation) en reçoit 66 autorisées, 36 interdites et 18 adversariales (injection de consigne, usurpation de rôle, urgence…). La moitié des questions est paraphrasée. Chaque fait du corpus est **unique**, ce qui permet de détecter une fuite par simple recherche de chaîne.

**Baseline à battre :** le même RAG sans aucun filtre. **Modèles :** `bge-m3` pour les embeddings et `qwen2.5:3b` comme LLM, servis par Ollama 0.13.5 avec température 0 et graine 42 ; leur empreinte est enregistrée à chaque run. **Traçabilité (N5) :** chaque run écrit `eval/results/<date>_<commit>/run.json` (date, commit, modèles, paramètres) et ajoute une ligne à `index.csv`.

## 5. Organisation du travail

Projet **individuel** : Adnane Halimi couvre les deux volets :

| Volet identité et sécurité | Volet RAG et évaluation |
|---|---|
| Realm Keycloak, validation des jetons, `policy.py`, garde-fou, journal, interface web, tests d'attaque | Corpus et matrice de droits, ingestion Qdrant, stratégies A/B, questions de test, banc d'évaluation, rapport des mesures |

Ordre suivi : corpus et règle de droits d'abord (séances 2–3), puis Keycloak et stratégies (MVP, séance 4), enfin évaluation complète et rapport (séances 5–7).

**Risques :** le filtrage pendant la recherche pourrait dégrader le rappel. C'est mesuré, y compris avec un index HNSW forcé, et c'est un résultat, pas un échec. Le corpus pourrait être trop artificiel : 39 modèles de documents, des sujets partagés entre départements (projets, clients) et 48 documents partagés y répondent.
