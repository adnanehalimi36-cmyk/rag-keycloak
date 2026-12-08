# SPRINT — suivi des tâches

Mise à jour : 8 décembre 2026 · Prochain jalon : **jalon 2, jeudi 10 décembre** (MVP en direct) · dépôt final : 3 janvier 2027.

| Tâche | Responsable | État |
|---|---|---|
| Corpus fictif de 324 documents, faits uniques, matrice de droits | A. Halimi | ✅ Fait |
| Realm Keycloak (rôles, attribut `clearance`, mappers, clients) | A. Halimi | ✅ Fait |
| `policy.py` : règle unique + filtre Qdrant ; test d'équivalence exhaustif | A. Halimi | ✅ Fait |
| Ingestion Qdrant (fragments, index de charge utile) | A. Halimi | ✅ Fait |
| Stratégies A, B, B′ et baseline | A. Halimi | ✅ Fait |
| Garde-fou F5 + journal des accès F6 | A. Halimi | ✅ Fait |
| Interface web OIDC + changer d'utilisateur (F7) | A. Halimi | ✅ Fait |
| 1 320 questions (120 par rôle, dont 606 pièges) | A. Halimi | ✅ Fait |
| Banc d'évaluation tracé (A1, A2, A3) | A. Halimi | ✅ Fait |
| docker compose + `run.sh` | A. Halimi | ✅ Fait |
| Démo navigateur vérifiée contre Python (`webdemo/`, `scripts/check_web_engine.js`) | A. Halimi | ✅ Fait |
| Lancement Windows (`run.ps1`) et mode léger sans Ollama, `GUIDE_TEST.md` | A. Halimi | ✅ Fait (`run.ps1` à essayer sur un PC Windows) |
| Fiches d'avancement des séances 2 à 7 (`docs/fiches/`) | A. Halimi | ✅ 2 à 4 rédigées · 5 à 7 à compléter la veille de chaque séance |
| Interface web refaite : barre latérale d'identité, chemin de chaque requête (identité → recherche → filtre → garde-fou → modèle), fuites signalées, journal filtrable | A. Halimi | ✅ Fait |
| Agent minimal du jalon 1 (`scripts/agent_minimal.py`) et dossier `jalons/` (une fiche par jalon, suivant la fiche de la prof) | A. Halimi | ✅ Fait |
| Diaporama du jalon 1 (5 min, découpé comme la fiche, notes d'orateur) | A. Halimi | ✅ Fait |
| Diaporama de soutenance (15 min + annexes) | A. Halimi | ✅ Fait (chiffres à mettre à jour après le run Ollama) |
| **Lancer la pile complète sur ma machine avec Ollama** | A. Halimi | ⏳ Avant le 9 déc. |
| **Premier run d'évaluation avec bge-m3 / qwen2.5** | A. Halimi | ⏳ Avant le 9 déc. |
| Répétition de la démo du jalon 2 (`jalons/jalon2/JALON2.md`) | A. Halimi | ⏳ 9 déc. |
| Fidélité par LLM juge + grille manuelle de 30 réponses (code prêt, run avec qwen2.5 à faire) | A. Halimi | ⏳ Séance 5 |
| Expérience de montée en charge (10 000 et 40 000 distracteurs, HNSW vs exact, ef = 512) | A. Halimi | ✅ Fait |
| Tableau comparatif des stratégies (`docs/tableau_comparatif.md`) | A. Halimi | ✅ Fait |
| Vidéo de secours (`scripts/record_demo_video.py`) | A. Halimi | ✅ Fait (à réenregistrer avec Ollama) |
| Rapport final : rédigé, à compléter avec les chiffres bge-m3 / qwen2.5 | A. Halimi | ⏳ Séances 6–7 |
| Relancer `run_eval.py` et `scale_experiment.py` avec Ollama, mettre à jour rapport et diaporama | A. Halimi | ⏳ |
