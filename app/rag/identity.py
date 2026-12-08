"""Validation des jetons d'accès Keycloak (F2).

Un jeton est accepté seulement si :
  - sa signature RS256 est vérifiée avec les clés publiques du realm (JWKS) ;
  - son émetteur (iss) est le realm attendu ;
  - son audience (aud) contient « rag-app » (mapper d'audience Keycloak) ;
  - il n'est pas expiré ;
  - c'est un jeton d'accès (typ = Bearer) et non un jeton d'identité.
Les rôles et l'attribut `clearance` sont ensuite lus depuis ce jeton validé ;
rien ne vient du navigateur ou d'un paramètre de requête.
"""
from __future__ import annotations

import jwt
from jwt import PyJWKClient

from .policy import Principal, principal_from_claims


class TokenError(Exception):
    pass


class TokenVerifier:
    def __init__(self, issuer: str, internal_base: str, audience: str):
        self.issuer = issuer.rstrip("/")
        self.audience = audience
        self._jwks = PyJWKClient(f"{internal_base.rstrip('/')}/protocol/openid-connect/certs",
                                 cache_keys=True, lifespan=300, timeout=10)

    def verify(self, token: str) -> dict:
        try:
            key = self._jwks.get_signing_key_from_jwt(token).key
            claims = jwt.decode(token, key, algorithms=["RS256"], audience=self.audience,
                                issuer=self.issuer, leeway=10,
                                options={"require": ["exp", "iat", "iss", "aud", "sub"]})
        except jwt.PyJWTError as e:
            raise TokenError(f"jeton refusé : {e}") from e
        except Exception as e:  # noqa: BLE001 - JWKS injoignable, etc.
            raise TokenError(f"validation impossible : {e}") from e
        if claims.get("typ") != "Bearer":
            raise TokenError("jeton refusé : ce n'est pas un jeton d'accès")
        return claims

    def principal(self, token: str) -> Principal:
        return principal_from_claims(self.verify(token))
