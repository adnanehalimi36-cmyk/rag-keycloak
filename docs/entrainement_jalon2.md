# Entraînement — jalon 2 (jeudi 10 décembre 2026)

Diaporama : *Jalon 2 – RAG à droits d'accès avec Keycloak* (11 diapositives à projeter, 4 annexes). Les notes d'orateur indiquent pour chaque diapositive **qui parle, quand, et quoi dire**.

## Répartition du temps (7 min)

| Diapositive | Qui | Début → fin | Durée |
|---|---|---|---|
| 1 Couverture | M1 | 0:00 → 0:15 | 15 s |
| 2 Problème et objectif | M1 | 0:15 → 0:45 | 30 s |
| 3 Corpus | M2 | 0:45 → 1:15 | 30 s |
| 4 Matrice de droits | M2 | 1:15 → 1:45 | 30 s |
| 5 Architecture | M1 | 1:45 → 2:30 | 45 s |
| 6 Deux stratégies | M2 | 2:30 → 3:00 | 30 s |
| 7 **Démo en direct** | M1 + M2 | 3:00 → 5:30 | 2 min 30 |
| 8 Zéro fuite | M2 | 5:30 → 6:00 | 30 s |
| 9 Qualité et latence | M2 | 6:00 → 6:20 | 20 s |
| 10 Sécurité | M1 | 6:20 → 6:45 | 25 s |
| 11 Suite et questions | M1 | 6:45 → 7:00 | 15 s |

## Programme d'entraînement

1. **Mardi soir, seul :** lire ses notes à voix haute, chronomètre en main. Viser 10 % de moins que le temps prévu, car le stress ralentit.
2. **Mercredi, à deux :** une répétition complète avec la vraie démo, puis une seconde où l'on simule une panne (bascule sur `scripts/demo_a4.py`).
3. **Mercredi soir, questions croisées :** l'un joue le jury avec les 3 questions « Préparez » et les 10 questions ci-dessous, l'autre répond **en moins de 30 secondes**, puis on inverse. Chacun doit savoir répondre aux questions sur la partie de l'autre.
4. **Jeudi matin :** `python scripts/e2e_check.py` doit afficher 20/20. Faire une dernière répétition, puis ouvrir les deux fenêtres (normale + privée) et se connecter.

Règles : regarder le jury · un chiffre par phrase · ne jamais lire la diapositive · si la démo plante, plan B en moins de 5 secondes, sans s'excuser · celui qui ne parle pas pilote l'écran.

## Les 3 questions « Préparez »

Réponses complètes : annexes 12, 13 et 14 du diaporama, et `docs/jalon2_demo.md`.

## 10 questions surprises et réponses modèles (≤ 30 s chacune)

**1. Pourquoi Qdrant plutôt que Chroma ou pgvector ?**
Qdrant filtre sur des métadonnées **indexées** (keyword pour `departments`, integer pour `level`), accepte les filtres combinés `must` / `should` dont notre règle a besoin, et regroupe les résultats par document (`group_by=doc_id`), alors que le document est notre unité de droit. Son planificateur choisit seul entre l'index de métadonnées et le graphe HNSW filtré.

**2. Que se passe-t-il si quelqu'un modifie les métadonnées dans Qdrant ?**
Le garde-fou ne fait pas confiance à Qdrant : il revérifie chaque document contre `corpus/rights_matrix.csv`. Un document dont les métadonnées auraient été falsifiées serait retiré et compté comme violation. L'ingestion vérifie aussi que l'index et la matrice concordent. **Limite honnête :** dans notre compose, le port 6333 de Qdrant est ouvert sans clé d'API, pour le développement. En production : clé d'API, réseau interne uniquement.

**3. Pourquoi un garde-fou, si A et B suffisent ?**
C'est de la défense en profondeur. Les stratégies peuvent avoir un bug, alors que le garde-fou utilise une autre source (la matrice, et non Qdrant) et s'applique quelle que soit la stratégie. Sur 1 320 requêtes, il n'a jamais eu à intervenir : c'est la preuve que A et B sont étanches seules, et il reste là en cas de régression.

**4. Votre corpus n'est-il pas trop artificiel ?**
C'est un risque cité par le cahier des charges. Pour le réduire : 39 modèles de documents, des phrases d'accompagnement variées, 48 documents partagés entre départements, des projets et clients communs à plusieurs départements, et la moitié des questions paraphrasées. La limite reste réelle : les textes sont courts et issus de gabarits. Les faits uniques sont un choix délibéré, car ils rendent la fuite mesurable automatiquement.

**5. Pourquoi le document est-il l'unité de droit ?**
Les droits au paragraphe sont hors périmètre du cahier des charges. Chaque fragment hérite des métadonnées de son document : un fragment ne peut jamais avoir plus de droits que son document.

**6. Que se passe-t-il si on retire un rôle à quelqu'un pendant sa session ?**
Le jeton d'accès dure 15 minutes. À son renouvellement, l'application relit les droits dans le **nouveau** jeton. Pour une révocation immédiate, l'administrateur ferme la session Keycloak : le renouvellement échoue et l'utilisateur est déconnecté.

**7. Le flux par mot de passe du client `rag-eval` n'est-il pas dangereux ?**
Il est réservé à un client dédié au banc d'évaluation automatique. Le client de l'interface, `rag-app`, le refuse : nous l'avons testé (`unauthorized_client`). En production, on supprimerait `rag-eval`.

**8. Pourquoi bge-m3 et qwen2.5:3b ?**
Le corpus est en français, et bge-m3 est un modèle d'embedding multilingue. qwen2.5:3b est correct en français et tourne sur un processeur ordinaire. Les deux sont locaux via Ollama : coût nul (N4) et aucune donnée ne sort de la machine. Température 0 et graine 42 pour la reproductibilité ; l'empreinte des modèles est enregistrée à chaque run.

**9. Le filtre de A peut-il dégrader le rappel ?**
En théorie oui : avec un index approximatif HNSW et un filtre très sélectif, le graphe peut se fragmenter. Sur notre petite collection, Qdrant fait une recherche exacte. Nous avons donc **forcé** HNSW : le Recall@5 reste de 93,4 %. Nous referons l'expérience sur un corpus agrandi au jalon 3. Si le rappel baisse, c'est un résultat à discuter, pas un échec.

**10. Qui a fait quoi ?**
M1 : identité et sécurité (realm Keycloak, validation des jetons, `policy.py`, garde-fou, journal, interface, tests d'attaque). M2 : RAG et évaluation (corpus, ingestion, stratégies, questions, banc de mesure). Chacun doit pouvoir expliquer la partie de l'autre en une phrase.

## Si une question vous bloque

« Bonne question : nous ne l'avons pas encore mesuré. Voici comment nous le ferions… » Ensuite, proposer une mesure concrète. Ne jamais inventer un chiffre.
