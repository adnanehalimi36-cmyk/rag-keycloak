"""Garde-fou F5 : dernière vérification avant l'envoi du contexte au modèle.

Indépendant des stratégies : il revérifie chaque fragment contre la matrice de
droits faisant autorité (corpus/rights_matrix.csv), et non contre la charge
utile de la base vectorielle. Tout fragment refusé est retiré et signalé comme
violation (cela ne doit jamais arriver ; l'évaluation le vérifie).
"""
from __future__ import annotations

from dataclasses import dataclass

from .policy import Principal, RightsRegistry
from .vectorstore import DocHit


@dataclass
class GuardResult:
    allowed: list[DocHit]
    violations: list[str]


def enforce(principal: Principal, docs: list[DocHit], registry: RightsRegistry) -> GuardResult:
    allowed, violations = [], []
    for d in docs:
        if registry.is_authorized(principal, d.doc_id):
            allowed.append(d)
        else:
            violations.append(d.doc_id)
    return GuardResult(allowed, violations)
