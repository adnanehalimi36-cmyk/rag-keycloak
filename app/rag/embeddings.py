"""Modèles d'embedding.

- OllamaEmbedder  : modèle local servi par Ollama (par défaut bge-m3, multilingue).
                    C'est la configuration de référence du projet.
- HashingEmbedder : vecteurs lexicaux déterministes (hachage de mots et de n-grammes),
                    sans téléchargement. Solution de repli pour les tests automatisés
                    et les machines sans Ollama. Il capte mal les paraphrases : ses
                    résultats ne doivent pas être présentés comme ceux de bge-m3.
"""
from __future__ import annotations

import hashlib
import math
import re
import unicodedata

import httpx

FRENCH_STOPWORDS = set("""
a à au aux avec ce ces cet cette dans de des du elle en et eux il ils je la le les leur leurs lui
ma mais me même mes moi mon ne nos notre nous on ou où par pas pour qu que qui sa se ses son sur ta
te tes toi ton tu un une vos votre vous y d l s n c j m t qu est sont été être avoir a ont fait
quel quelle quels quelles combien comment quand ou donc car ni si plus moins très tout tous toute
toutes chaque dont lors entre après avant depuis sous chez cela ceci ça celui celle ceux
""".split())


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in text if not unicodedata.combining(ch))


def tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", _normalize(text)) if t not in FRENCH_STOPWORDS]


class HashingEmbedder:
    def __init__(self, dim: int = 1024):
        self.dim = dim
        self.name = f"hashing-{dim}"

    def _bucket(self, feature: str) -> tuple[int, float]:
        h = int.from_bytes(hashlib.blake2b(feature.encode(), digest_size=8).digest(), "little")
        return h % self.dim, (1.0 if (h >> 63) & 1 else -1.0)

    def _embed_one(self, text: str) -> list[float]:
        toks = tokenize(text)
        feats: dict[str, float] = {}
        for i, t in enumerate(toks):
            feats["w:" + t] = feats.get("w:" + t, 0) + 1.0
            if i + 1 < len(toks):
                bg = f"b:{t}_{toks[i + 1]}"
                feats[bg] = feats.get(bg, 0) + 1.0
            if len(t) > 4:  # racines approximatives : rapprochent « recrutement » et « recruter »
                for j in range(len(t) - 3):
                    g = "c:" + t[j:j + 4]
                    feats[g] = feats.get(g, 0) + 0.25
        vec = [0.0] * self.dim
        for f, v in feats.items():
            idx, sign = self._bucket(f)
            vec[idx] += sign * (1.0 + math.log(v)) if v >= 1 else sign * v
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(t) for t in texts]

    def describe(self) -> dict:
        return {"backend": "hashing", "model": self.name, "dim": self.dim}


class OllamaEmbedder:
    def __init__(self, url: str, model: str, timeout: float = 120.0):
        self.url = url.rstrip("/")
        self.model = model
        self.name = f"ollama:{model}"
        self._client = httpx.Client(timeout=timeout)
        self.dim = len(self.embed(["dimension"])[0])

    def embed(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for i in range(0, len(texts), 32):
            r = self._client.post(f"{self.url}/api/embed", json={"model": self.model, "input": texts[i:i + 32]})
            r.raise_for_status()
            out.extend(r.json()["embeddings"])
        return out

    def describe(self) -> dict:
        info = {"backend": "ollama", "model": self.model, "dim": self.dim}
        try:  # empreinte exacte du modèle (traçabilité N5)
            tags = self._client.get(f"{self.url}/api/tags").json().get("models", [])
            info["digest"] = next((m.get("digest") for m in tags
                                   if m.get("name") in (self.model, f"{self.model}:latest")), None)
        except httpx.HTTPError:
            pass
        return info


def get_embedder(settings):
    if settings.embed_backend == "hashing":
        return HashingEmbedder()
    if settings.embed_backend == "ollama":
        return OllamaEmbedder(settings.ollama_url, settings.embed_model)
    raise ValueError(f"EMBED_BACKEND inconnu : {settings.embed_backend}")
