# SPRINT — suivi des tâches

Mise à jour : 8 décembre 2026 · Prochain jalon : **jalon 2, jeudi 10 décembre** (MVP en direct).

| Tâche | Responsable | État |
|---|---|---|
| Corpus fictif de 324 documents, faits uniques, matrice de droits | M2 | ✅ Fait |
| Realm Keycloak (rôles, attribut `clearance`, mappers, clients) | M1 | ✅ Fait |
| `policy.py` : règle unique + filtre Qdrant ; test d'équivalence exhaustif | M1 | ✅ Fait |
| Ingestion Qdrant (fragments, index de charge utile) | M2 | ✅ Fait |
| Stratégies A, B, B′ et baseline | M2 | ✅ Fait |
| Garde-fou F5 + journal des accès F6 | M1 | ✅ Fait |
| Interface web OIDC + changer d'utilisateur (F7) | M1 | ✅ Fait |
| 1 320 questions (120 par rôle, dont 606 pièges) | M2 | ✅ Fait |
| Banc d'évaluation tracé (A1, A2, A3) | M2 | ✅ Fait |
| docker compose + `run.sh` | M1 | ✅ Fait |
| **Lancer la pile complète sur nos machines avec Ollama** | M1 + M2 | ⏳ Avant le 9 déc. |
| **Premier run d'évaluation avec bge-m3 / qwen2.5** | M2 | ⏳ Avant le 9 déc. |
| Répétition de la démo du jalon 2 (`docs/jalon2_demo.md`) | M1 + M2 | ⏳ 9 déc. |
| Fidélité par LLM juge + grille manuelle de 30 réponses (code prêt, run avec qwen2.5 à faire) | M2 | ⏳ Séance 5 |
| Expérience de montée en charge (10 000 et 40 000 distracteurs, HNSW vs exact, ef = 512) | M2 | ✅ Fait |
| Tableau comparatif des stratégies (`docs/tableau_comparatif.md`) | M2 | ✅ Fait |
| Vidéo de secours (`scripts/record_demo_video.py`) | M1 | ✅ Fait (à réenregistrer avec Ollama) |
| Rapport final : rédigé, à compléter avec les chiffres bge-m3 / qwen2.5 | M1 + M2 | ⏳ Séances 6–7 |
| Relancer `run_eval.py` et `scale_experiment.py` avec Ollama, mettre à jour rapport et diaporama | M1 + M2 | ⏳ |
