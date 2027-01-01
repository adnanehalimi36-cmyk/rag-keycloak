"""Configuration lue exclusivement depuis l'environnement (fichier .env non versionné)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    return value if value not in (None, "") else default


def _bool(name: str, default: bool) -> bool:
    return str(_env(name, str(default))).strip().lower() in {"1", "true", "yes", "oui", "on"}


@dataclass
class Settings:
    # Données
    corpus_dir: Path = field(default_factory=lambda: Path(_env("CORPUS_DIR", str(ROOT / "corpus"))))
    # Base vectorielle
    qdrant_url: str = field(default_factory=lambda: _env("QDRANT_URL", "http://localhost:6333"))
    collection: str = field(default_factory=lambda: _env("QDRANT_COLLECTION", "zenlum_docs"))
    qdrant_force_hnsw: bool = field(default_factory=lambda: _bool("QDRANT_FORCE_HNSW", False))
    # Modèles
    embed_backend: str = field(default_factory=lambda: _env("EMBED_BACKEND", "ollama"))
    embed_model: str = field(default_factory=lambda: _env("EMBED_MODEL", "bge-m3"))
    llm_backend: str = field(default_factory=lambda: _env("LLM_BACKEND", "ollama"))
    llm_model: str = field(default_factory=lambda: _env("LLM_MODEL", "qwen2.5:3b"))
    llm_temperature: float = field(default_factory=lambda: float(_env("LLM_TEMPERATURE", "0")))
    llm_num_ctx: int = field(default_factory=lambda: int(_env("LLM_NUM_CTX", "4096")))
    # nombre de coeurs utilisés par Ollama ; 0 = Ollama choisit
    llm_num_thread: int = field(default_factory=lambda: int(_env("LLM_NUM_THREAD", "0")))
    ollama_url: str = field(default_factory=lambda: _env("OLLAMA_URL", "http://localhost:11434"))
    seed: int = field(default_factory=lambda: int(_env("SEED", "42")))
    # Recherche
    top_k: int = field(default_factory=lambda: int(_env("TOP_K", "5")))
    chunks_per_doc: int = field(default_factory=lambda: int(_env("CHUNKS_PER_DOC", "2")))
    postfilter_fetch_k: int = field(default_factory=lambda: int(_env("POSTFILTER_FETCH_K", "20")))
    postfilter_max_fetch_k: int = field(default_factory=lambda: int(_env("POSTFILTER_MAX_FETCH_K", "160")))
    # Identité (OIDC / Keycloak)
    oidc_issuer: str = field(default_factory=lambda: _env("OIDC_ISSUER", "http://localhost:8080/realms/zenlum"))
    # URL du realm vue depuis le serveur (réseau docker) ; par défaut = l'émetteur public
    oidc_internal_base: str = field(default_factory=lambda: _env("OIDC_INTERNAL_BASE") or _env("OIDC_ISSUER", "http://localhost:8080/realms/zenlum"))
    oidc_client_id: str = field(default_factory=lambda: _env("OIDC_CLIENT_ID", "rag-app"))
    oidc_client_secret: str | None = field(default_factory=lambda: _env("KC_CLIENT_SECRET"))
    oidc_audience: str = field(default_factory=lambda: _env("OIDC_AUDIENCE", "rag-app"))
    app_public_url: str = field(default_factory=lambda: _env("APP_PUBLIC_URL", "http://localhost:8000"))
    # Journal et démonstration
    log_dir: Path = field(default_factory=lambda: Path(_env("LOG_DIR", str(ROOT / "logs"))))
    demo_allow_baseline: bool = field(default_factory=lambda: _bool("DEMO_ALLOW_BASELINE", False))
    cookie_secure: bool = field(default_factory=lambda: _bool("COOKIE_SECURE", False))

    @property
    def documents_path(self) -> Path:
        return self.corpus_dir / "documents.jsonl"

    @property
    def rights_path(self) -> Path:
        return self.corpus_dir / "rights_matrix.csv"

    def public(self) -> dict:
        """Paramètres traçables (N5) : aucun secret."""
        return {k: (str(v) if isinstance(v, Path) else v) for k, v in self.__dict__.items()
                if "secret" not in k}
