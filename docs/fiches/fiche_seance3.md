# Fiche d'avancement — séance 3

*Fiche rédigée a posteriori à partir du travail livré : à relire et adapter.*

| | |
|---|---|
| **Étudiante / sujet** | Adnane Halimi · I1 — RAG à droits d'accès avec Keycloak |
| **Séance n°** | 3 (squelette de bout en bout, 30 nov.–5 déc. 2026) |
| **Fait cette semaine** | Realm `zenlum` généré depuis `personas.py` (11 comptes, secrets par variables `${…}`). Attribut `clearance` déclaré dans le profil utilisateur, modifiable par l'administrateur seulement. Validation des jetons (RS256 via JWKS, iss, aud, exp, typ). Ingestion Qdrant (353 fragments, index `departments`, `level`, `doc_id`). Stratégie A. Interface avec connexion OIDC (code + PKCE). |
| **Non fait, et pourquoi** | Stratégie B, garde-fou et journal : planifiés pour le MVP (séance 4). |
| **Point de blocage** | Keycloak ≥ 24 ignore un attribut non déclaré dans le profil utilisateur : `clearance` n'apparaissait pas dans le jeton. Résolu en déclarant l'attribut dans le realm. |
| **Dernière mesure obtenue** | Test d'équivalence : le filtre Qdrant renvoie exactement les documents autorisés par la règle Python, pour les 256 combinaisons départements × habilitation. |
| **Lien vers le code (commit)** | `80cd178` (8 déc. 2026) : premier commit du dépôt, il regroupe le travail des séances 2 à 4 |
| **Tâches fixées pour la semaine suivante** | Stratégie B et variante adaptative. Garde-fou. Journal des accès. Changement d'utilisateur. Jeu de 1 320 questions. Banc d'évaluation tracé. |
