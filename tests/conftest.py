import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from rag.config import Settings  # noqa: E402
from rag.policy import RightsRegistry  # noqa: E402


@pytest.fixture(scope="session")
def settings():
    return Settings()


@pytest.fixture(scope="session")
def registry(settings):
    return RightsRegistry.from_csv(settings.rights_path)


@pytest.fixture(scope="session")
def store(settings):
    """Qdrant réel. Les tests concernés sont ignorés si le service est absent."""
    from rag.vectorstore import VectorStore
    s = VectorStore(settings.qdrant_url, settings.collection)
    try:
        if not s.client.collection_exists(settings.collection):
            pytest.skip("collection absente : lancer l'ingestion d'abord")
    except Exception:  # noqa: BLE001
        pytest.skip("Qdrant injoignable")
    return s


def pytest_configure(config):
    os.environ.setdefault("EMBED_BACKEND", "hashing")
    os.environ.setdefault("LLM_BACKEND", "extractive")
