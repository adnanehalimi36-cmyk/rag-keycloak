# Fiche d'avancement — séance 2

*Fiche rédigée a posteriori à partir du travail livré : à relire et adapter par l'équipe.*

| | |
|---|---|
| **Équipe / sujet** | [Membre 1], [Membre 2] · I1 — RAG à droits d'accès avec Keycloak |
| **Séance n°** | 2 (jalon 1 : cadrage validé, 16–21 nov. 2026) |
| **Fait cette semaine** | Note de cadrage et protocole d'évaluation (`docs/note_de_cadrage.md`). Choix d'architecture : Keycloak 26.6.1, Qdrant 1.17.1, Ollama, FastAPI, sans framework RAG. Modèle de droits : rôles `dept-*` (RBAC) + attribut `clearance` (ABAC), refus par défaut. Générateur de corpus déterministe : 324 documents, 6 départements, 3 niveaux, 48 documents partagés. Matrice de droits `corpus/rights_matrix.csv`. |
| **Non fait, et pourquoi** | Realm Keycloak : prévu pour la séance 3, une fois les comptes de démonstration fixés. |
| **Point de blocage** | Aucun. |
| **Dernière mesure obtenue** | Corpus : 324 documents, 342 faits uniques (contrôle automatique d'unicité, sous-chaînes comprises) ; deux générations successives donnent des fichiers identiques. |
| **Lien vers le code (commit)** | _à compléter : commit du corpus dans le dépôt de l'équipe_ |
| **Tâches fixées pour la semaine suivante** | Realm Keycloak (rôles, attribut, mappers). Validation des jetons. Ingestion Qdrant. Stratégie A. Squelette d'interface avec connexion OIDC. |
