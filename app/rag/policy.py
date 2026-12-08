"""Règle de droits d'accès : SOURCE UNIQUE utilisée par toutes les stratégies.

Modèle (existant, hybride RBAC + ABAC, cf. hors-périmètre du cahier des charges) :
  - RBAC : les rôles de realm `dept-*` donnent l'appartenance à un département ;
           le rôle `direction` donne l'appartenance à tous les départements.
  - ABAC : l'attribut `clearance` (1 = Public, 2 = Interne, 3 = Confidentiel)
           borne le niveau de classification lisible.

    autorisé(u, d)  <=>  d.niveau <= u.clearance
                         ET ( d.niveau = Public  OU  u.départements ∩ d.départements ≠ ∅ )

Refus par défaut : un jeton sans attribut `clearance` exploitable donne
clearance = 0, donc aucun document (même public) n'est accessible.

Le document est l'unité de droit (hors périmètre : droits au paragraphe) :
tous les fragments d'un document héritent de ses métadonnées.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from qdrant_client import models

DEPARTMENTS = ("RH", "FIN", "JUR", "RD", "IT", "COM")
LEVELS = {1: "Public", 2: "Interne", 3: "Confidentiel"}
ROLE_TO_DEPARTMENT = {
    "dept-rh": "RH",
    "dept-finance": "FIN",
    "dept-juridique": "JUR",
    "dept-rd": "RD",
    "dept-it": "IT",
    "dept-commercial": "COM",
}
ALL_DEPARTMENTS_ROLE = "direction"


@dataclass(frozen=True)
class Principal:
    """Identité de l'utilisateur connecté, construite UNIQUEMENT à partir du jeton."""
    username: str
    subject: str
    roles: frozenset[str]
    clearance: int

    @property
    def departments(self) -> frozenset[str]:
        if ALL_DEPARTMENTS_ROLE in self.roles:
            return frozenset(DEPARTMENTS)
        return frozenset(ROLE_TO_DEPARTMENT[r] for r in self.roles if r in ROLE_TO_DEPARTMENT)

    def describe(self) -> dict:
        relevant = set(ROLE_TO_DEPARTMENT) | {ALL_DEPARTMENTS_ROLE, "employe"}
        return {"username": self.username, "roles": sorted(self.roles & relevant),
                "departments": sorted(self.departments), "clearance": self.clearance,
                "clearance_label": LEVELS.get(self.clearance, "Aucune")}


def _parse_clearance(raw) -> int:
    """Toute valeur absente, ambiguë ou hors bornes vaut 0 (refus par défaut)."""
    if isinstance(raw, list):
        raw = raw[0] if len(raw) == 1 else None
    if isinstance(raw, bool):
        return 0
    try:
        value = int(str(raw).strip()) if raw is not None else 0
    except (TypeError, ValueError):
        return 0
    return value if value in LEVELS else 0


def principal_from_claims(claims: dict) -> Principal:
    roles = (claims.get("realm_access") or {}).get("roles") or []
    if not isinstance(roles, list):
        roles = []
    return Principal(
        username=str(claims.get("preferred_username") or claims.get("sub") or "inconnu"),
        subject=str(claims.get("sub") or ""),
        roles=frozenset(str(r) for r in roles),
        clearance=_parse_clearance(claims.get("clearance")),
    )


def is_authorized(p: Principal, departments: Iterable[str], level: int) -> bool:
    if level not in LEVELS or p.clearance < level:
        return False
    if level == 1:
        return True
    return bool(p.departments & set(departments))


def qdrant_filter(p: Principal) -> models.Filter:
    """Traduction EXACTE de is_authorized() en filtre Qdrant (stratégie A).
    L'équivalence est vérifiée exhaustivement par tests/test_policy.py."""
    should: list = [models.FieldCondition(key="level", match=models.MatchValue(value=1))]
    if p.departments:
        should.append(models.FieldCondition(
            key="departments", match=models.MatchAny(any=sorted(p.departments))))
    return models.Filter(
        must=[models.FieldCondition(key="level", range=models.Range(gte=1, lte=p.clearance))],
        should=should,  # Qdrant : toutes les conditions `must` ET au moins une `should`
    )


class RightsRegistry:
    """Matrice de droits faisant autorité (corpus/rights_matrix.csv).

    Le garde-fou (F5) s'appuie sur ce registre et NON sur la charge utile renvoyée
    par la base vectorielle : une métadonnée altérée dans l'index ne suffit pas
    à faire passer un document non autorisé."""

    def __init__(self, entries: dict[str, tuple[frozenset[str], int]]):
        self._entries = entries

    @classmethod
    def from_csv(cls, path: str | Path) -> "RightsRegistry":
        entries = {}
        with open(path, encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                entries[row["doc_id"]] = (frozenset(row["departments"].split("|")), int(row["level"]))
        return cls(entries)

    def __len__(self) -> int:
        return len(self._entries)

    def __contains__(self, doc_id: str) -> bool:
        return doc_id in self._entries

    def get(self, doc_id: str) -> tuple[frozenset[str], int] | None:
        return self._entries.get(doc_id)

    def doc_ids(self) -> list[str]:
        return list(self._entries)

    def is_authorized(self, p: Principal, doc_id: str) -> bool:
        entry = self._entries.get(doc_id)
        if entry is None:          # document inconnu de la matrice : refusé
            return False
        return is_authorized(p, entry[0], entry[1])

    def authorized_ids(self, p: Principal) -> set[str]:
        return {d for d in self._entries if self.is_authorized(p, d)}
