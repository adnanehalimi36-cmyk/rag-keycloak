# SPRINT — suivi des tâches

Mise à jour : 27 décembre 2026 · Prochaine échéance : **dépôt final, 3 janvier 2027** · soutenance : du 4 au 7 janvier 2027.

« À confirmer » : l'état réel n'est pas vérifiable dans ce dépôt.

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
| Fiches d'avancement des séances 2 à 7 (`docs/fiches/`) | A. Halimi | ✅ 2 à 6 rédigées · ⏳ 7 à compléter après la répétition générale |
| Interface web refaite : barre latérale d'identité, chemin de chaque requête (identité → recherche → filtre → garde-fou → modèle), fuites signalées, journal filtrable | A. Halimi | ✅ Fait |
| Agent minimal du jalon 1 (`scripts/agent_minimal.py`) et dossier `jalons/` (une fiche par jalon, suivant la fiche de la prof) | A. Halimi | ✅ Fait |
| Diaporama du jalon 1 (5 min, découpé comme la fiche, notes d'orateur) | A. Halimi | ❔ À confirmer (fichier absent du dépôt) |
| Diaporama de soutenance (15 min + annexes) | A. Halimi | ✅ Fait le 27 déc., avec les chiffres du run final (`docs/soutenance/`) · ⏳ à répéter avec un chronomètre |
| Lancer la pile en mode léger sur ma machine (Keycloak, Qdrant, application) | A. Halimi | ✅ Fait le 27 déc. : 16 tests sur 16, 20 vérifications de bout en bout sur 20 |
| Affichage corrigé sur les écrans étroits et les petits portables (menu, page d'accueil, colonne « Décision » du journal) | A. Halimi | ✅ Fait le 27 déc. |
| **Lancer la pile complète sur ma machine avec Ollama** | A. Halimi | Remplacé : mon PC a 7,7 Go de mémoire au total, il en faut environ 8 Go de libres. Les modèles de référence ont tourné sur Google Colab le 27 déc. |
| **Premier run d'évaluation avec bge-m3 / qwen2.5** | A. Halimi | ✅ Fait le 27 déc. sur Google Colab (`20261227T214601Z_7ba1a4c`, identités hors ligne : Keycloak n'y était pas installé) |
| Répétition de la démo du jalon 2 (`jalons/jalon2/JALON2.md`) | A. Halimi | ❔ À confirmer (prévue le 9 déc.) |
| Fidélité par LLM juge + grille manuelle de 30 réponses | A. Halimi | ✅ Juge : fait le 27 déc. (0,90) · ⏳ grille de 30 réponses préparée (`grille_manuelle_a_valider.csv`), à valider à la main |
| Expérience de montée en charge (10 000 et 40 000 distracteurs, HNSW vs exact, ef = 512) | A. Halimi | ✅ Fait |
| Tableau comparatif des stratégies (`docs/tableau_comparatif.md`) | A. Halimi | ✅ Fait |
| Vidéo de secours (`scripts/record_demo_video.py`) | A. Halimi | ✅ Fait le 27 déc. : `docs/soutenance/demo_secours.mp4` (moins de 3 min, application en mode léger) |
| Rapport final (20 à 30 pages) | A. Halimi | ✅ Fait le 27 déc. (`docs/rapport/`) |
| Relancer `run_eval.py` et `scale_experiment.py` avec Ollama, mettre à jour rapport et diaporama | A. Halimi | ✅ Fait le 27 déc. |
| Mettre le projet sur GitHub depuis mon compte (`CONTRIBUER.md`) | A. Halimi | ✅ En ligne depuis le 9 déc., mis à jour le 27 déc. |
