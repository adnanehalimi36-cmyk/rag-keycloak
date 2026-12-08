# Travailler avec Git

Projet individuel d'**Adnane Halimi** · dépôt : https://github.com/adnanehalimi36-cmyk/rag-keycloak

Le jalon 1 note le dépôt Git (2 pts) : les commits doivent venir **de ton compte GitHub**, sur du vrai travail, et `SPRINT.md` doit être à jour.

## Une seule fois

1. Installer Git : https://git-scm.com/download/win (options par défaut).
2. Ouvrir PowerShell, aller dans le dossier du projet, puis dire à Git qui tu es (l'e-mail de ton compte GitHub, sinon les commits ne te sont pas attribués) :
   ```
   git config user.name "Adnane Halimi"
   git config user.email "email-de-ton-compte-github"
   ```
3. Relier le dossier à ton dépôt et envoyer le projet :
   ```
   git remote add origin https://github.com/adnanehalimi36-cmyk/rag-keycloak.git
   git push -u origin master
   ```
   Une fenêtre de connexion GitHub s'ouvre la première fois : connecte-toi.

## À chaque modification

```
git status                     # voir ce qui a changé
git add <fichiers modifiés>
git commit -m "Ce que j'ai fait, en une phrase"
git push                       # envoyer sur GitHub
```

Règles simples :
- Un commit = une modification claire (« Fiche d'avancement séance 5 », pas « modifs »).
- Plusieurs petits commits répartis sur les séances valent mieux qu'un gros commit la veille.
- Ne jamais commiter le fichier `.env` (il contient les mots de passe ; il est déjà exclu par `.gitignore`).

## Premiers commits à faire (avant le jalon 2)

| Fichier | Modification | Message de commit |
|---|---|---|
| `docs/fiches/fiche_seance5.md` | Remplir la fiche de la séance (la veille) | `Fiche d'avancement séance 5` |
| `SPRINT.md` | Mettre à jour l'état de tes tâches | `SPRINT : avancement de la semaine` |
| `eval/results/` | Lancer l'évaluation avec les vrais modèles (`run_eval.py`) et commiter le dossier du run | `Évaluation avec bge-m3 et qwen2.5` |

Vérifier sur GitHub : onglet **Insights → Contributors**, ton compte doit apparaître.

## En cas de problème

- `git push` refusé (« rejected ») : faire `git pull`, puis `git push`.
- « remote origin already exists » : remplacer `git remote add` par `git remote set-url origin https://github.com/adnanehalimi36-cmyk/rag-keycloak.git`.
