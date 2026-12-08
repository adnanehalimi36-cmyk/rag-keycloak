"""La règle de droits et sa traduction en filtre Qdrant."""
import itertools

import pytest

from rag.personas import PERSONAS, persona_claims
from rag.policy import (ALL_DEPARTMENTS_ROLE, ROLE_TO_DEPARTMENT, Principal, is_authorized,
                        principal_from_claims, qdrant_filter)

ALL_ROLES = sorted(ROLE_TO_DEPARTMENT) + [ALL_DEPARTMENTS_ROLE, "employe"]


def all_principals():
    """Toutes les identités possibles : 2^8 combinaisons de rôles x clearance 0..4."""
    for n in range(len(ALL_ROLES) + 1):
        for roles in itertools.combinations(ALL_ROLES, n):
            for clearance in range(0, 5):
                yield Principal(f"u{n}", "s", frozenset(roles), clearance if clearance <= 3 else 0)


# ------------------------------------------------------------ lecture du jeton
@pytest.mark.parametrize("raw,expected", [
    (3, 3), ("2", 2), (["1"], 1), (None, 0), ("", 0), ("abc", 0), (4, 0), (0, 0), (-1, 0),
    (["1", "3"], 0), (True, 0),
])
def test_clearance_parsing_is_default_deny(raw, expected):
    claims = {"sub": "x", "preferred_username": "x", "realm_access": {"roles": ["dept-rh"]}}
    if raw is not None:
        claims["clearance"] = raw
    assert principal_from_claims(claims).clearance == expected


def test_missing_or_malformed_roles():
    assert principal_from_claims({"sub": "x"}).departments == frozenset()
    assert principal_from_claims({"sub": "x", "realm_access": {"roles": "dept-rh"}}).roles == frozenset()


def test_direction_sees_all_departments():
    p = principal_from_claims({"sub": "x", "realm_access": {"roles": ["direction"]}, "clearance": 3})
    assert len(p.departments) == 6


# ------------------------------------------------------------ règle métier
def test_rule_examples():
    rh2 = Principal("bob", "s", frozenset({"dept-rh"}), 2)
    assert is_authorized(rh2, ["FIN"], 1)          # public : tout le monde
    assert is_authorized(rh2, ["RH"], 2)           # interne de son département
    assert not is_authorized(rh2, ["RH"], 3)       # confidentiel : habilitation insuffisante
    assert not is_authorized(rh2, ["FIN"], 2)      # interne d'un autre département
    assert is_authorized(rh2, ["FIN", "RH"], 2)    # document partagé avec son département
    zero = Principal("zoe", "s", frozenset({"dept-rh"}), 0)
    assert not is_authorized(zero, ["RH"], 1)      # refus par défaut, même le public
    assert not is_authorized(rh2, ["RH"], 7)       # niveau inconnu : refusé


def test_registry_matches_personas(registry):
    expected_public = {d for d in registry.doc_ids() if registry.get(d)[1] == 1}
    for p in PERSONAS:
        principal = principal_from_claims(persona_claims(p))
        ids = registry.authorized_ids(principal)
        if p.clearance is None:
            assert ids == set()
        else:
            assert expected_public <= ids
    ines = principal_from_claims(persona_claims(PERSONAS[0]))
    assert registry.authorized_ids(ines) == set(registry.doc_ids())


# ------------------------------------------------------------ équivalence A <=> B
def test_qdrant_filter_is_exactly_the_rule(store, registry):
    """Pour CHAQUE identité possible, le filtre Qdrant renvoie exactement
    l'ensemble des documents que la règle Python autorise."""
    checked = 0
    seen = {}
    for p in all_principals():
        key = (p.departments, p.clearance)
        if key in seen:
            continue
        seen[key] = True
        via_qdrant = store.doc_ids(qdrant_filter(p))
        via_rule = registry.authorized_ids(p)
        assert via_qdrant == via_rule, (sorted(p.roles), p.clearance)
        checked += 1
    assert checked > 100
