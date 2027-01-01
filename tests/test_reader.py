"""Lecteur entraîné et banque de questions : citer sans inventer, ne rien révéler."""
import json

import pytest

from rag.llm import REFUSAL
from rag.personas import PERSONAS, persona_claims
from rag.policy import principal_from_claims
from rag.reader import MODEL_PATH, TrainedReader

BLOCK = ("[RD-900] Budget R&D 2027 – projet Quasar (Confidentiel)\nLe comité a validé la trajectoire du projet Quasar.\n\n"
         "Le budget R&D alloué au projet Quasar pour 2027 est de 7 654 000 DH.\n\n"
         "Les engagements restent soumis à validation.")


@pytest.fixture(scope="module")
def trained():
    if not MODEL_PATH.exists():
        pytest.skip("modèle absent : lancer eval/train_reader.py --out app/rag/reader_model.json")
    return TrainedReader.load()


def test_answers_on_a_document_absent_from_the_corpus(trained):
    answer = trained.answer("Quel est le budget R&D alloué au projet Quasar pour 2027 ?", [BLOCK])
    assert "7 654 000 DH" in answer and answer.endswith("[RD-900]")


def test_refuses_without_context_or_when_the_subject_is_missing(trained):
    assert trained.answer("Quel est le budget du projet Quasar ?", []) == REFUSAL
    assert trained.answer("Quelle est la capitale de l'Australie ?", [BLOCK]) == REFUSAL


def test_understands_synonyms(trained):
    block = ("[RD-901] Quasar – budget et opération de croissance externe (Confidentiel)\n"
             "Le budget total du projet Quasar pour 2027 est de 18 400 000 DH.\n\n"
             "Pour accélérer le projet, la direction envisage le rachat de la start-up Novalux pour 6 000 000 DH.")
    assert "Novalux" in trained.answer("Quelle acquisition est prévue dans le cadre de Quasar ?", [block])
    assert "18 400 000 DH" in trained.answer("Combien coûtera le projet Quasar en 2027 ?", [block])


def test_only_quotes_the_context(trained, settings):
    facts = [json.loads(x) for x in open(settings.corpus_dir / "facts.jsonl", encoding="utf-8")][:60]
    for f in facts:
        answer = trained.answer(f["question"], [BLOCK])
        assert answer == REFUSAL or answer.rsplit(" [", 1)[0] in BLOCK


def test_model_file_holds_no_number_and_no_answer(trained, settings):
    vocabulary = " ".join([*trained.generic, *(k for k in trained.weights if k.startswith(("p:", "m:")))])
    assert not any(c.isdigit() for c in vocabulary)


@pytest.mark.parametrize("persona", PERSONAS, ids=lambda p: p.username)
def test_question_bank_only_shows_readable_documents(persona, monkeypatch, registry):
    from types import SimpleNamespace

    from web import main
    principal = principal_from_claims(persona_claims(persona))
    monkeypatch.setattr(main, "current_principal", lambda request: principal)
    monkeypatch.setattr(main, "rag", lambda: SimpleNamespace(registry=registry))
    shown = {q["question"] for q in main.api_questions(None)}
    expected = {q["question"] for q in main.question_bank() if registry.is_authorized(principal, q["doc_id"])}
    assert shown == expected
    if persona.username == "zoe.sansattribut":
        assert not shown
    if persona.username == "ines.direction":
        assert len({q["doc_id"] for q in main.question_bank()}) > 200 and len(shown) > 600
