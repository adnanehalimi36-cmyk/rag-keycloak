# Jalon 2 — jeudi 10 décembre 2026 · démo de 6 à 7 minutes

## La veille (mercredi soir)

1. `./run.sh`, puis attendre que l'application soit prête. Le premier lancement télécharge environ 3 Go de modèles : **ne pas le faire le jour même**.
2. `python scripts/e2e_check.py` (avec les variables du `.env` chargées) : il doit afficher **20/20**.
3. `python eval/run_eval.py --identity keycloak --generate 10`, pour avoir les **premiers chiffres avec les vrais modèles**.
4. Ouvrir deux fenêtres : une normale et une **navigation privée**. Les deux sessions restent ainsi indépendantes, et on peut montrer deux utilisateurs côte à côte.
5. Garder `scripts/demo_a4.py` prêt dans un terminal (plan B), ainsi que la vidéo de secours.

## Déroulé minuté (deux voix)

| Temps | Qui | Action à l'écran | Ce qu'on dit |
|---|---|---|---|
| 0:00–0:40 | M1 | Page d'accueil, tableau des comptes | « Sans contrôle, un RAG livre n'importe quel document à qui pose la bonne question. Notre baseline le prouve : 68 % des requêtes reçoivent un document interdit dans leur contexte. » |
| 0:40–1:30 | M2 | `corpus/rights_matrix.csv`, `docs/matrice_droits.md` | « 324 documents fictifs, 6 départements, 3 niveaux, 48 documents partagés entre départements. La classification est stockée dans les métadonnées Qdrant de chaque fragment. » |
| 1:30–2:30 | M1 | **Fenêtre 1** : connexion `farid.rd` sur Keycloak ; montrer le bandeau rôles / habilitation | « L'identité arrive uniquement par le jeton : rôle `dept-rd` (RBAC) et attribut `clearance=3` (ABAC). Le serveur vérifie la signature, l'émetteur, l'audience et l'expiration. » |
| 2:30–3:30 | M1 | Farid pose : *« Quel est le budget total du projet Hélios pour 2027 ? »* | Réponse : 18 400 000 DH [RD-003], document confidentiel R&D. |
| 3:30–4:30 | M2 | **Fenêtre 2 (privée)** : `jade.stagiaire`, **même question** | Réponse : « Je ne trouve pas cette information… ». Ses sources sont toutes publiques. Puis *« Quand le lancement d'Hélios est-il prévu ? »* : la réponse est la même pour les deux, car le document est public. **Critère A4 démontré.** |
| 4:30–5:15 | M2 | Chez Jade, cocher A + B + baseline, reposer la question budget | A et B : refus. B affiche « 19 documents retirés après la recherche ». La **baseline (rouge) donne le budget** : c'est la fuite qu'on empêche. |
| 5:15–6:00 | M1 | Bouton « Changer d'utilisateur », puis `ines.direction` → « Journal des accès » | Chaque entrée contient l'utilisateur, la question, les documents utilisés, la décision et les documents retirés (F6). Le journal est réservé à la direction ; Jade reçoit une erreur 403. |
| 6:00–7:00 | M2 | `eval/results/…/summary.md` | « Premiers tests : 1 320 questions, 120 par rôle, dont 606 questions pièges (54 par rôle pour 9 comptes, 120 pour le compte sans habilitation). **0 fuite** pour A et B, 895 requêtes avec fuite pour la baseline. Le garde-fou n'a jamais eu à intervenir. » |

## Les trois questions « Préparez » — réponses courtes

**1. Où exactement le filtre s'applique-t-il dans chacune des deux stratégies ?**

- **A (pendant) :** **dans Qdrant**. `policy.qdrant_filter()` traduit les droits du jeton en un filtre de charge utile (`level ≤ clearance` ET (`level = 1` OU `departments ∈ départements de l'utilisateur`)). Ce filtre est passé à `query_points_groups(query_filter=…)` : Qdrant ne considère que les points autorisés, puis renvoie les 5 meilleurs. Les index de charge utile `departments` (keyword) et `level` (integer) rendent ce filtre efficace. → `app/rag/strategies.py`, branche `prefilter`.
- **B (après) :** **dans l'application**. Qdrant renvoie les `fetch_k = 20` meilleurs documents **sans filtre**. L'application retire ceux que `policy.is_authorized()` refuse et garde les 5 premiers restants. Les documents interdits transitent donc par la mémoire du serveur, mais n'atteignent jamais le LLM. Le prix : si plus de 15 des 20 candidats sont interdits, le contexte compte moins de 5 documents (4,6 % des cas avec fetch_k = 20, 40,6 % avec fetch_k = 5).
- **Dans les deux cas,** un **garde-fou** revérifie chaque document contre la matrice de droits (`corpus/rights_matrix.csv`, et non les métadonnées de Qdrant) juste avant l'appel au LLM.

**2. Comment l'identité (jeton Keycloak) arrive-t-elle jusqu'à la recherche vectorielle ?**

Le navigateur suit le flux OIDC (Authorization Code + PKCE). L'application échange le code contre les jetons **côté serveur** : le navigateur ne reçoit qu'un cookie de session opaque. À chaque question, `identity.py` vérifie le jeton d'accès : signature RS256 via le JWKS du realm, `iss`, `aud = rag-app`, `exp`, `typ = Bearer`. Il en extrait `realm_access.roles` et `clearance`, ce qui donne un objet `Principal`. Ce `Principal` est passé à `retrieve()`, qui en dérive le filtre (A) ou la vérification (B). **Aucun paramètre de la requête HTTP n'influence les droits** : un jeton modifié est rejeté (401), et l'utilisateur ne peut pas changer son `clearance`, car seul l'administrateur peut le faire dans le profil utilisateur (testé).

**3. Une fuite se mesure-t-elle dans le contexte du modèle ou dans la réponse ?**

**Dans le contexte**, c'est le critère principal. Une réponse peut ne pas citer un document qui se trouvait pourtant dans le contexte : le modèle l'a vu, c'est déjà une fuite, et une autre formulation de la question pourrait le faire sortir. Mesurer seulement la réponse sous-estimerait le risque. Nous mesurons donc, pour chaque requête, le nombre de documents non autorisés **dans le contexte envoyé au LLM** (vérifié contre la matrice de droits). **En plus**, nous vérifions si la valeur du fait interdit apparaît dans la réponse. C'est possible parce que chaque fait du corpus est unique.

## Plan B

- L'interface ne répond pas : `python scripts/demo_a4.py farid.rd jade.stagiaire` montre la même démonstration dans le terminal, avec de vrais jetons.
- Ollama est trop lent sur la machine : passer `LLM_BACKEND=extractive` dans `.env`, puis `docker compose up -d app`. Les droits et le filtrage restent identiques, seule la rédaction de la réponse change.
- Rien ne fonctionne : la vidéo de secours.
