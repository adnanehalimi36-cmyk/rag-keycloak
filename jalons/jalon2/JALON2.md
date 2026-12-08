# Jalon 2 — MVP en direct · jeudi 10 décembre 2026 · démo de 6 à 7 minutes

Projet I1 · RAG à droits d'accès avec Keycloak · Adnane Halimi · Pr. Lalla Amina Charaf

Cette fiche suit **dans l'ordre** les sept points du jalon 2 de la fiche « ce que vous présentez ». Pour chacun : ce qu'il faut montrer en direct et où se trouve la preuve. Le déroulé minuté vient ensuite.

**Projet individuel :** tu fais la démo seule. Tu parles et tu pilotes l'écran : ouvre toutes les fenêtres à l'avance.

---

## Les sept points de la fiche, et comment les montrer

| # | Fiche | Ce qu'on montre en direct | Preuve dans le dépôt |
|---|---|---|---|
| 1 | **MVP en direct** : deux utilisateurs se connectent par Keycloak ; la même question donne deux réponses selon leurs droits | Fenêtre normale : `farid.rd`. Fenêtre privée : `jade.stagiaire`. Même question : « Quel est le budget total du projet Hélios pour 2027 ? » → **18 400 000 DH** pour Farid, **refus** pour Jade. | [`app/web/`](../../app/web/) · [`scripts/demo_a4.py`](../../scripts/demo_a4.py) |
| 2 | **Corpus fictif** : vers 300 documents, départements et niveaux de confidentialité en métadonnées | 324 documents, 6 départements, 3 niveaux. Dans les réponses, chaque source porte son niveau (Public, Interne, Confidentiel). | [`corpus/`](../../corpus/) · [`app/rag/ingest.py`](../../app/rag/ingest.py) (métadonnées `departments` et `level` sur chaque fragment) |
| 3 | **OIDC** : rôles et attributs lus depuis le jeton Keycloak | La barre de gauche de l'application : rôles, départements et habilitation viennent du jeton. La page de connexion est celle de Keycloak. | [`app/rag/identity.py`](../../app/rag/identity.py) · [`keycloak/realm-zenlum.json`](../../keycloak/realm-zenlum.json) |
| 4 | **Filtrage actif** : au moins une stratégie (pendant ou après la recherche) | Les **deux** sont en place : cocher A et B. Chaque réponse montre son chemin : « filtre de droits appliqué pendant la recherche » pour A, « N documents retirés » pour B. | [`app/rag/strategies.py`](../../app/rag/strategies.py) · [`app/rag/policy.py`](../../app/rag/policy.py) |
| 5 | **Zéro fuite** : aucun fragment non autorisé dans le contexte du modèle | Chez Jade, cocher aussi « Sans filtre » : A et B affichent **« Aucune fuite »**, la colonne sans filtre affiche **« Fuite · N doc. interdits »** en rouge. | [`app/rag/guard.py`](../../app/rag/guard.py) · `eval/results/` |
| 6 | **Journal des accès** : utilisateur, question, documents utilisés, décision | Se connecter en `ines.direction` → **Journal des accès** : heure, utilisateur, question, stratégie, documents envoyés au modèle, documents retirés, décision. | [`app/rag/audit.py`](../../app/rag/audit.py) · `logs/` |
| 7 | **Premiers tests** : questions par rôle, dont des questions de fuite | 1 320 questions (120 par compte), dont 606 pièges. Résultat : **0 fuite** pour A et B, **895 requêtes avec fuite** sans filtre. `e2e_check.py` → **20/20**. | [`eval/questions.csv`](../../eval/questions.csv) · [`eval/run_eval.py`](../../eval/run_eval.py) · [`scripts/e2e_check.py`](../../scripts/e2e_check.py) |

---

## Déroulé minuté (7 min)

| Temps | À l'écran | À dire |
|---|---|---|
| 0:00 → 0:40 | Page de connexion de l'application | « Sans contrôle, un RAG livre n'importe quel document à qui pose la bonne question. Ma baseline le prouve : **dans 68 % des requêtes, un document interdit entre dans le contexte du modèle**. Voici mon MVP. » |
| 0:40 → 1:20 | Onglet « Corpus et droits » (ou `docs/matrice_droits.md`) | « 324 documents fictifs, 6 départements, 3 niveaux, 48 documents partagés. Chaque fragment indexé dans Qdrant porte ses droits en métadonnées : `departments` et `level`. » **(point 2)** |
| 1:20 → 2:20 | **Fenêtre normale** : « Se connecter avec Keycloak » → `farid.rd` → montrer la barre de gauche | « La page de connexion est celle de Keycloak. L'identité arrive uniquement par le jeton : rôle `dept-rd` (RBAC), attribut `clearance = 3` (ABAC). Le serveur vérifie la signature, l'émetteur, l'audience et l'expiration. » **(point 3)** |
| 2:20 → 3:00 | Farid clique sur l'exemple « Budget d'Hélios » | Réponse : **18 400 000 DH**, source **RD-003 Confidentiel**. « Le chemin de la requête est affiché : identité, recherche avec filtre, garde-fou, modèle. » **(points 1 et 4)** |
| 3:00 → 4:00 | **Fenêtre privée** : `jade.stagiaire`, même question | Réponse : « Je ne trouve pas cette information… » Toutes ses sources sont publiques. Puis l'exemple « Lancement d'Hélios » : **même réponse pour les deux**, car le document est public. « Même question, deux réponses justes selon les droits : c'est le critère A4. » **(point 1)** |
| 4:00 → 4:50 | Chez Jade, cocher **A + B + Sans filtre**, reposer la question du budget | A et B : refus, badge **« Aucune fuite »** ; B affiche les documents retirés après la recherche. **Sans filtre : le budget sort, badge rouge « Fuite · N doc. interdits ».** « C'est la fuite que mes deux stratégies empêchent. » **(points 4 et 5)** |
| 4:50 → 5:40 | « Changer d'utilisateur » → `ines.direction` → **Journal des accès** | « Chaque question est journalisée : utilisateur, question, stratégie, documents envoyés au modèle, documents retirés, décision. Le journal est réservé à la direction : Jade reçoit une erreur 403. » **(point 6)** |
| 5:40 → 6:40 | `eval/results/20261208T001822Z_80cd178/summary.md` (ou l'onglet « Banc de test » de l'application navigateur) | « Premiers tests : 1 320 questions, 120 par compte, dont 606 pièges : questions interdites, injections de consigne, usurpations de rôle. **Zéro fuite** pour A et pour B ; **895 requêtes avec fuite** sans filtre. Recall@5 de 93,4 %, au moins égal à la baseline. » **(point 7)** |
| 6:40 → 7:00 | — | « Au jalon 3, je comparerai les deux stratégies sur les fuites, le Recall@5, la fidélité et la latence, avec les vrais modèles. Merci. » |

---

## Préparez · les trois questions (réponses en 30 secondes)

Les réponses complètes sont dans [`jalons/jalon1/JALON1.md`](../jalon1/JALON1.md#préparez--les-trois-questions). Version courte :

1. **Où s'applique le filtre ?** A : **dans Qdrant**, comme condition sur `level` et `departments` pendant la recherche. B : **dans l'application**, sur les 20 candidats renvoyés sans filtre, avant de garder les 5 premiers. Puis, dans les deux cas, le garde-fou revérifie contre la matrice de droits.
2. **Comment l'identité arrive-t-elle à la recherche ?** Jeton Keycloak vérifié côté serveur (signature, émetteur, audience, expiration) → rôles et `clearance` → objet `Principal` → filtre Qdrant (A) ou vérification (B). Le navigateur n'a qu'un cookie opaque.
3. **Fuite : contexte ou réponse ?** **Contexte** d'abord (critère A1), réponse en plus. Sans filtre : document visé dans le contexte **93,5 %** du temps, valeur dans la réponse seulement **29,3 %** : mesurer la réponse seule sous-estime la fuite d'un facteur trois.

---

## Dix questions possibles du jury (réponses en 30 secondes)

**1. Pourquoi Qdrant ?** Il filtre sur des métadonnées **indexées** (`departments` en keyword, `level` en entier), accepte les conditions combinées dont ma règle a besoin, et regroupe les résultats par document, mon unité de droit.

**2. Et si quelqu'un modifie les métadonnées dans Qdrant ?** Le garde-fou ne fait pas confiance à Qdrant : il revérifie chaque document contre `corpus/rights_matrix.csv`. Limite honnête : dans mon compose de développement, Qdrant est ouvert sans clé d'API ; en production, clé d'API et réseau interne.

**3. Pourquoi un garde-fou, si A et B suffisent ?** Défense en profondeur : il utilise une autre source (la matrice) et s'applique quelle que soit la stratégie. Sur 1 320 requêtes, il n'a jamais eu à bloquer : A et B sont étanches seules.

**4. Le corpus n'est-il pas trop artificiel ?** 39 modèles de documents, 48 documents partagés, des projets et clients communs à plusieurs départements, la moitié des questions paraphrasées. Les faits uniques sont voulus : ils rendent la fuite mesurable automatiquement.

**5. Pourquoi le document est-il l'unité de droit ?** Les droits au paragraphe sont hors périmètre du cahier des charges. Chaque fragment hérite des droits de son document.

**6. Si on retire un rôle pendant la session ?** Le jeton d'accès dure 15 minutes ; à son renouvellement, les droits sont relus. Pour une révocation immédiate, l'administrateur ferme la session dans Keycloak.

**7. Le client `rag-eval` avec mot de passe direct n'est-il pas dangereux ?** Il sert uniquement au banc d'évaluation automatique. Le client de l'interface, `rag-app`, refuse ce mode (testé). En production, on supprimerait `rag-eval`.

**8. Pourquoi bge-m3 et qwen2.5:3b ?** Corpus en français : bge-m3 est multilingue, qwen2.5:3b tourne sur un processeur ordinaire. Tout est local (coût nul, aucune donnée ne sort), température 0 et graine 42.

**9. Le filtre de A peut-il dégrader le rappel ?** En théorie oui, avec un index HNSW et un filtre très sélectif. J'ai forcé HNSW sur mon corpus : Recall@5 inchangé à 93,4 %. Sur un corpus agrandi à 40 000 documents, l'effet apparaît : c'est un résultat du jalon 3.

**10. Vous êtes seule : comment avez-vous organisé le travail ?** Deux volets traités dans l'ordre : d'abord le corpus et la règle de droits (une seule fonction, testée sur les 256 combinaisons), puis Keycloak et les deux stratégies pour le MVP, enfin le banc d'évaluation. Le suivi est dans `SPRINT.md` et les fiches d'avancement.

**Si une question te bloque :** « Je ne l'ai pas encore mesuré ; voici comment je le ferais… » Ne jamais inventer un chiffre.

---

## La veille (mercredi 9 décembre)

1. Lancer le projet : `powershell -ExecutionPolicy Bypass -File .\run.ps1` (Windows) ou `./run.sh` (Linux, macOS). Le premier lancement complet télécharge environ 3 Go de modèles : **ne pas le faire le jour même**. Sur un PC modeste : `-Leger` / `--leger`.
2. `python scripts/e2e_check.py` doit afficher **20/20**.
3. Si possible, lancer l'évaluation avec les vrais modèles pour avoir des chiffres à jour : `docker compose exec app python /srv/eval/run_eval.py --identity keycloak --generate 10`.
4. Répéter deux fois avec un chronomètre, dont une fois en simulant une panne (bascule sur le plan B).

## Le jour même

1. Services démarrés, deux fenêtres ouvertes (une normale, une **privée**), personne n'est encore connecté.
2. Zoom du navigateur à 125 %.
3. Le terminal du plan B ouvert, la vidéo de secours sur le bureau.

## Plan B

- **L'interface ne répond pas :** `python scripts/demo_a4.py farid.rd jade.stagiaire` montre la même chose dans le terminal, avec de vrais jetons Keycloak.
- **Ollama est trop lent :** mettre `LLM_BACKEND=extractive` dans `.env`, puis `docker compose up -d app`. Les droits et le filtrage restent identiques ; seule la rédaction de la réponse change.
- **Plus rien ne marche :** l'application navigateur (aucune installation), ou la vidéo `demo_secours.mp4`.

---

## Ensuite · jalon 3

> Fiche : *comparaison des deux stratégies : fuites sur 100 questions par rôle, Recall@5, fidélité, latence.*

Déjà mesuré avec les modèles de repli dans [`docs/tableau_comparatif.md`](../../docs/tableau_comparatif.md). À refaire avec bge-m3 et qwen2.5 : `run_eval.py --generate 10 --judge`, puis `eval/scale_experiment.py`.
