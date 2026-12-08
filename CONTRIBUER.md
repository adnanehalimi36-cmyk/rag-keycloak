# Travailler avec Git à deux

Le jalon 1 note le dépôt Git (2 pts) : **chaque membre doit avoir ses propres commits**, faits depuis son propre compte GitHub.

## Une seule fois, par chaque membre

1. Installer Git : https://git-scm.com/download/win (Windows) — garder les options par défaut.
2. Accepter l'invitation au dépôt (le membre 2 la reçoit par e-mail, envoyée depuis *Settings → Collaborators* du dépôt).
3. Ouvrir PowerShell et cloner :
   ```
   git clone https://github.com/<compte>/rag-keycloak.git
   cd rag-keycloak
   ```
4. Dire à Git qui vous êtes (le même e-mail que votre compte GitHub, sinon le commit ne vous est pas attribué) :
   ```
   git config user.name "Prénom Nom"
   git config user.email "votre-email-github@exemple.com"
   ```

## À chaque modification

```
git pull                       # récupérer le travail de l'autre
# … modifier des fichiers …
git status                     # voir ce qui a changé
git add <fichiers modifiés>
git commit -m "Ce que j'ai fait, en une phrase"
git push                       # envoyer sur GitHub
```

Règles simples :
- **Toujours `git pull` avant de commencer**, pour éviter les conflits.
- Un commit = une modification claire (« Matrice de droits : ajout du compte nadia », pas « modifs »).
- Ne jamais commiter le fichier `.env` (il contient les mots de passe ; il est déjà exclu par `.gitignore`).
- Chacun commite **sa partie** : M1 identité et sécurité (`app/rag/identity.py`, `policy.py`, `guard.py`, `audit.py`, `app/web/`, `keycloak/`), M2 RAG et évaluation (`corpus/`, `app/rag/strategies.py`, `ingest.py`, `eval/`).

## Premiers commits à faire (avant le jalon 2)

| Qui | Fichier | Modification | Message de commit |
|---|---|---|---|
| M1 | `docs/note_de_cadrage.md` | Mettre son nom à la place de « Membre 1 » | `Note de cadrage : nom du membre 1` |
| M2 | `docs/note_de_cadrage.md` | Mettre son nom à la place de « Membre 2 » | `Note de cadrage : nom du membre 2` |
| M1 | `SPRINT.md` | Cocher ses tâches faites cette semaine | `SPRINT : avancement M1` |
| M2 | `SPRINT.md` | Cocher ses tâches faites cette semaine | `SPRINT : avancement M2` |
| M1 + M2 | `docs/fiches/fiche_seance5.md` | Remplir la fiche de la séance (la veille) | `Fiche d'avancement séance 5` |

Vérifier sur GitHub, onglet **Insights → Contributors** : les deux noms doivent apparaître.

## En cas de problème

- `git push` refusé (« rejected ») : faire `git pull`, puis `git push`.
- Conflit après `git pull` : ouvrir le fichier indiqué, garder la bonne version entre `<<<<<<<` et `>>>>>>>`, supprimer ces marqueurs, puis `git add <fichier>`, `git commit`, `git push`.
