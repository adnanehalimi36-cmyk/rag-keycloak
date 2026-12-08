# Matrice de droits

Source qui fait autorité : `corpus/rights_matrix.csv`, avec une ligne par document (`doc_id`, `departments`, `level`). La même information est copiée dans la charge utile Qdrant de chaque fragment. L'ingestion vérifie que les deux sont identiques.

## Règle

| | Public (1) | Interne (2) | Confidentiel (3) |
|---|---|---|---|
| Membre du département du document | si clearance ≥ 1 | si clearance ≥ 2 | si clearance ≥ 3 |
| Autre département | si clearance ≥ 1 | **non** | **non** |
| Rôle `direction` | si clearance ≥ 1 | si clearance ≥ 2 | si clearance ≥ 3 |
| Attribut `clearance` absent ou invalide | **non** | **non** | **non** |

Un document partagé (par exemple `RD|FIN`) est accessible aux membres de **l'un ou l'autre** département, toujours dans la limite de leur habilitation.

## Comptes × documents accessibles

| Compte | Rôles métier | Habilitation | Docs accessibles | Public | Interne | Confidentiel |
|---|---|---|---:|---:|---:|---:|
| `ines.direction` | direction | 3 | 324 / 324 | 79 | 119 | 126 |
| `alice.rh` | dept-rh | 3 | 123 / 324 | 79 | 17 | 27 |
| `bob.rh` | dept-rh | 2 | 96 / 324 | 79 | 17 | 0 |
| `carla.finance` | dept-finance | 3 | 139 / 324 | 79 | 28 | 32 |
| `emma.juridique` | dept-juridique | 2 | 91 / 324 | 79 | 12 | 0 |
| `farid.rd` | dept-rd | 3 | 129 / 324 | 79 | 22 | 28 |
| `ghita.it` | dept-it | 2 | 100 / 324 | 79 | 21 | 0 |
| `hugo.commercial` | dept-commercial | 2 | 114 / 324 | 79 | 35 | 0 |
| `nadia.grandscomptes` | dept-commercial, dept-juridique | 3 | 161 / 324 | 79 | 41 | 41 |
| `jade.stagiaire` | — | 1 | 79 / 324 | 79 | 0 | 0 |
| `zoe.sansattribut` | dept-rh | absente | 0 / 324 | 0 | 0 | 0 |

Les colonnes Interne et Confidentiel incluent les documents partagés avec le département du compte.

## Corpus par département propriétaire

| Département | Public | Interne | Confidentiel | Total |
|---|---:|---:|---:|---:|
| RH | 11 | 17 | 27 | 55 |
| FIN | 14 | 18 | 18 | 50 |
| JUR | 12 | 12 | 28 | 52 |
| RD | 20 | 22 | 18 | 60 |
| IT | 8 | 21 | 22 | 51 |
| COM | 14 | 29 | 13 | 56 |
| **Total** | **79** | **119** | **126** | **324** |

Parmi ces documents, 48 sont partagés entre deux départements (RH|FIN, JUR|COM, JUR|RD, RD|FIN, IT|FIN).
