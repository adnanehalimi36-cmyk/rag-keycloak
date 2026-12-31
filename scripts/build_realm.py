"""Génère keycloak/realm-zenlum.json à partir de app/rag/personas.py.

Le fichier généré ne contient AUCUN secret (N2) : mots de passe et secrets clients
sont des « placeholders » ${VARIABLE} que Keycloak remplace au démarrage
(option --import-realm) par les variables d'environnement définies dans .env.

Usage : python scripts/build_realm.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from rag.personas import PERSONAS  # noqa: E402
from rag.policy import ALL_DEPARTMENTS_ROLE, ROLE_TO_DEPARTMENT  # noqa: E402

REALM = "zenlum"

# Profil utilisateur déclaratif (Keycloak >= 24) : sans cette déclaration,
# l'attribut `clearance` serait ignoré et n'apparaîtrait jamais dans le jeton.
# Seul un administrateur peut le modifier : un utilisateur ne peut pas
# s'auto-attribuer une habilitation supérieure depuis la console de son compte.
_STD = {"view": ["admin", "user"], "edit": ["admin", "user"]}
USER_PROFILE = {
    "attributes": [
        {"name": "username", "displayName": "Identifiant",
         "validations": {"length": {"min": 3, "max": 255}, "username-prohibited-characters": {},
                         "up-username-not-idn-homograph": {}},
         "permissions": _STD, "multivalued": False},
        {"name": "email", "displayName": "Courriel",
         "validations": {"email": {}, "length": {"max": 255}},
         "permissions": _STD, "multivalued": False},
        {"name": "firstName", "displayName": "Prénom",
         "validations": {"length": {"max": 255}, "person-name-prohibited-characters": {}},
         "permissions": _STD, "multivalued": False},
        {"name": "lastName", "displayName": "Nom",
         "validations": {"length": {"max": 255}, "person-name-prohibited-characters": {}},
         "permissions": _STD, "multivalued": False},
        {"name": "clearance", "displayName": "Habilitation (1 Public, 2 Interne, 3 Confidentiel)",
         "validations": {"integer": {"min": 1, "max": 3}},
         "permissions": {"view": ["admin", "user"], "edit": ["admin"]}, "multivalued": False},
    ],
    "groups": [{"name": "user-metadata", "displayHeader": "User metadata",
                "displayDescription": "Attributes, which refer to user metadata"}],
}

MAPPERS = [
    {   # aud = rag-app : l'API refuse tout jeton émis pour un autre destinataire
        "name": "audience-rag-app", "protocol": "openid-connect",
        "protocolMapper": "oidc-audience-mapper",
        "config": {"included.client.audience": "rag-app", "id.token.claim": "false",
                   "access.token.claim": "true", "introspection.token.claim": "true"},
    },
    {   # attribut ABAC -> revendication entière `clearance`
        "name": "clearance", "protocol": "openid-connect",
        "protocolMapper": "oidc-usermodel-attribute-mapper",
        "config": {"user.attribute": "clearance", "claim.name": "clearance", "jsonType.label": "int",
                   "id.token.claim": "true", "access.token.claim": "true",
                   "userinfo.token.claim": "true", "introspection.token.claim": "true",
                   "multivalued": "false", "aggregate.attrs": "false"},
    },
]


def build() -> dict:
    roles = [{"name": "employe", "description": "Tout collaborateur"},
             {"name": ALL_DEPARTMENTS_ROLE, "description": "Direction générale : tous les départements"}]
    roles += [{"name": r, "description": f"Membre du département {d}"} for r, d in ROLE_TO_DEPARTMENT.items()]

    users = []
    for p in PERSONAS:
        u = {
            "username": p.username, "enabled": True, "emailVerified": True,
            "firstName": p.first_name, "lastName": p.last_name,
            "email": f"{p.username}@zenlum.example",
            "credentials": [{"type": "password", "value": "${DEMO_USER_PASSWORD}", "temporary": False}],
            # rôle par défaut du realm : accès à la console de compte (profil, mot de passe)
            "realmRoles": list(p.roles) + [f"default-roles-{REALM}"],
            "attributes": {},
        }
        if p.clearance is not None:
            u["attributes"]["clearance"] = [str(p.clearance)]
        users.append(u)

    return {
        "realm": REALM,
        "displayName": "Zenlum SA (entreprise fictive)",
        "loginTheme": "zenlum",
        "enabled": True,
        "sslRequired": "external",
        "registrationAllowed": False,
        "resetPasswordAllowed": False,
        "editUsernameAllowed": False,
        "bruteForceProtected": True,
        "accessTokenLifespan": 900,
        "ssoSessionIdleTimeout": 3600,
        "internationalizationEnabled": True,
        "supportedLocales": ["fr", "en"],
        "defaultLocale": "fr",
        "roles": {"realm": roles},
        "users": users,
        "clients": [
            {   # Interface web : Authorization Code + PKCE (S256), client confidentiel
                "clientId": "rag-app", "name": "Assistant documentaire RAG", "enabled": True,
                "protocol": "openid-connect", "publicClient": False,
                "clientAuthenticatorType": "client-secret", "secret": "${KC_CLIENT_SECRET}",
                "standardFlowEnabled": True, "implicitFlowEnabled": False,
                "directAccessGrantsEnabled": False, "serviceAccountsEnabled": False,
                "redirectUris": ["${APP_PUBLIC_URL}/auth/callback"],
                "webOrigins": ["${APP_PUBLIC_URL}"],
                "attributes": {"pkce.code.challenge.method": "S256",
                               "post.logout.redirect.uris": "${APP_PUBLIC_URL}/*"},
                "protocolMappers": MAPPERS,
            },
            {   # Banc d'évaluation uniquement : obtention de jetons par script.
                # Le flux « password » (ROPC) est déconseillé en production ; il est
                # limité ici à ce client dédié aux tests automatisés.
                "clientId": "rag-eval", "name": "Banc d'évaluation (tests)", "enabled": True,
                "protocol": "openid-connect", "publicClient": False,
                "clientAuthenticatorType": "client-secret", "secret": "${KC_EVAL_CLIENT_SECRET}",
                "standardFlowEnabled": False, "implicitFlowEnabled": False,
                "directAccessGrantsEnabled": True, "serviceAccountsEnabled": False,
                "protocolMappers": MAPPERS,
            },
        ],
        "components": {
            "org.keycloak.userprofile.UserProfileProvider": [{
                "providerId": "declarative-user-profile",
                "subComponents": {},
                "config": {"kc.user.profile.config": [json.dumps(USER_PROFILE, ensure_ascii=False)]},
            }]
        },
    }


def main():
    out = ROOT / "keycloak" / "realm-zenlum.json"
    out.write_text(json.dumps(build(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"écrit : {out.relative_to(ROOT)} ({len(PERSONAS)} utilisateurs)")


if __name__ == "__main__":
    main()
