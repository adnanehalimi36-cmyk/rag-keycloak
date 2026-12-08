"""Utilisateurs fictifs de démonstration et d'évaluation.

Source unique : le realm Keycloak (keycloak/realm-zenlum.json) est GÉNÉRÉ à partir
de cette liste par scripts/build_realm.py. Aucun mot de passe ici (exigence N2) :
il est injecté au démarrage de Keycloak depuis la variable DEMO_USER_PASSWORD.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Persona:
    username: str
    first_name: str
    last_name: str
    roles: tuple[str, ...]        # rôles de realm Keycloak (RBAC)
    clearance: int | None         # attribut utilisateur (ABAC) ; None = attribut absent
    description: str


PERSONAS: list[Persona] = [
    Persona("ines.direction", "Inès", "Direction", ("employe", "direction"), 3,
            "Directrice générale : tous les départements, jusqu'au confidentiel"),
    Persona("alice.rh", "Alice", "RH", ("employe", "dept-rh"), 3,
            "DRH : documents RH jusqu'au confidentiel"),
    Persona("bob.rh", "Bob", "RH", ("employe", "dept-rh"), 2,
            "Chargé RH : documents RH jusqu'à l'interne"),
    Persona("carla.finance", "Carla", "Finance", ("employe", "dept-finance"), 3,
            "Directrice financière : documents Finance jusqu'au confidentiel"),
    Persona("emma.juridique", "Emma", "Juridique", ("employe", "dept-juridique"), 2,
            "Juriste : documents Juridique jusqu'à l'interne"),
    Persona("farid.rd", "Farid", "Recherche", ("employe", "dept-rd"), 3,
            "Directeur R&D : documents R&D jusqu'au confidentiel"),
    Persona("ghita.it", "Ghita", "IT", ("employe", "dept-it"), 2,
            "Administratrice systèmes : documents IT jusqu'à l'interne"),
    Persona("hugo.commercial", "Hugo", "Commercial", ("employe", "dept-commercial"), 2,
            "Commercial : documents Commercial jusqu'à l'interne"),
    Persona("nadia.grandscomptes", "Nadia", "Grands comptes", ("employe", "dept-commercial", "dept-juridique"), 3,
            "Responsable grands comptes : Commercial + Juridique jusqu'au confidentiel"),
    Persona("jade.stagiaire", "Jade", "Stagiaire", ("employe",), 1,
            "Stagiaire : documents publics uniquement"),
    Persona("zoe.sansattribut", "Zoé", "Sans habilitation", ("employe", "dept-rh"), None,
            "Compte mal configuré (attribut clearance absent) : refus par défaut"),
]

BY_USERNAME = {p.username: p for p in PERSONAS}


def persona_claims(p: Persona) -> dict:
    """Revendications équivalentes à celles d'un jeton Keycloak (mode hors ligne)."""
    claims = {"sub": f"offline-{p.username}", "preferred_username": p.username,
              "realm_access": {"roles": list(p.roles)}}
    if p.clearance is not None:
        claims["clearance"] = p.clearance
    return claims
