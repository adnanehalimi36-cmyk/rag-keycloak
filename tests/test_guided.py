"""Petit LLM guidé : il rédige, mais rien d'inventé n'arrive à l'écran."""
import httpx
import pytest

from rag.guided import GuidedLLM, faithful
from rag.llm import REFUSAL
from rag.reader import MODEL_PATH, TrainedReader

BLOCK = ("[RD-900] Budget R&D 2027 – projet Quasar (Confidentiel)\nLe comité a validé la trajectoire du projet Quasar.\n\n"
         "Le budget R&D alloué au projet Quasar pour 2027 est de 7 654 000 DH.")
OTHER = "[RH-901] Politique de télétravail – site de Rabat (Public)\nLe télétravail est limité à 8 jours par mois."
QUESTION = "Quel est le budget R&D alloué au projet Quasar pour 2027 ?"


@pytest.fixture()
def llm():
    if not MODEL_PATH.exists():
        pytest.skip("modèle absent")
    return GuidedLLM("http://ollama.invalid", "petit-llm", TrainedReader.load())


def says(llm, text):
    seen = []
    llm.draft = lambda *sent: seen.append(" ".join(sent)) or text
    return seen


def test_llm_writes_and_the_reference_is_added(llm):
    seen = says(llm, "Le projet Quasar dispose de 7 654 000 DH pour la R&D en 2027. [RH-001]")
    answer, author = llm.write(QUESTION, [OTHER, BLOCK])
    assert answer == "Le projet Quasar dispose de 7 654 000 DH pour la R&D en 2027. [RD-900]" and author == "petit-llm"
    assert "télétravail" not in seen[0]            # seul le passage utile est envoyé


@pytest.mark.parametrize("invented", [
    "Le budget est de 9 999 000 DH.", "Le budget du projet Quasar est géré par Microsoft : 7 654 000 DH.",
    "Le budget du projet Quasar est défini.", "预算是 7 654 000 DH", ""])
def test_invented_or_empty_answers_are_replaced_by_the_passage(llm, invented):
    says(llm, invented)
    answer, author = llm.write(QUESTION, [BLOCK])
    assert answer == "Le budget R&D alloué au projet Quasar pour 2027 est de 7 654 000 DH. [RD-900]" and author == "lecteur"


def test_still_answers_when_ollama_is_down(llm):
    def down(*_a, **_k):
        raise httpx.ConnectError("arrêté")
    llm.draft = down
    answer, author = llm.write(QUESTION, [BLOCK])
    assert "7 654 000 DH" in answer and author == "lecteur"


def test_same_question_and_passage_are_written_once(llm):
    seen = says(llm, "Le projet Quasar dispose de 7 654 000 DH pour la R&D en 2027.")
    first, again = llm.write(QUESTION, [BLOCK]), llm.write(QUESTION, [BLOCK, OTHER])
    assert first[0] == again[0] and len(seen) == 1 and "mémoire" in again[1]
    assert llm.write(QUESTION, [OTHER]) == (REFUSAL, "refus")      # sans le document, pas de réponse


def test_refusal_never_reaches_the_llm(llm):
    seen = says(llm, "Canberra.")
    assert llm.write("Quelle est la capitale de l'Australie ?", [BLOCK]) == (REFUSAL, "refus") and not seen


def test_numbers_are_compared_without_their_spaces():
    assert faithful("Il est de 7654000 DH.", "Le budget est de 7 654 000 DH.", BLOCK, QUESTION)
