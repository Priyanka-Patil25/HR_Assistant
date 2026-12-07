
"""Safety tests for the LLM fallback.

These tests use mocked LLM responses.
They do not require Ollama to be running.
"""

import json

import pytest

from assistant import qa
from assistant.chunker import parse
from assistant.search import Index


@pytest.fixture
def index():
    """Create a small handbook for independent safety tests."""

    handbook = """
## 4. Leave

### 4.2 Earned leave

Employees receive 24 days of earned leave each year.

## Appendix A

### A.1 Old leave policy (superseded)

Employees receive 12 days of old leave each year.
"""

    return Index(parse(handbook))


def refusal():
    return {
        "answer": qa.ASK_HR,
        "section": None
    }


def mock_response(monkeypatch, response):
    """Replace the real LLM call with a predictable response."""

    monkeypatch.setattr(
        qa,
        "chat",
        lambda messages: response
    )


def test_valid_exact_evidence(index, monkeypatch):
    """Accept an exact answer from the correct section."""

    evidence = "Employees receive 24 days of earned leave each year."

    response = json.dumps({
        "answer": evidence,
        "section": "4.2 Earned leave"
    })

    mock_response(monkeypatch, response)

    result = qa.llm_fallback(
        "How many earned leave days do employees receive?",
        index
    )

    assert result["answer"] == evidence
    assert result["section"] == "4.2 Earned leave"


def test_unsupported_question_returns_hr(index, monkeypatch):
    """Do not call the LLM when no relevant evidence exists."""

    def unexpected_call(messages):
        pytest.fail("LLM should not be called for an unsupported question")

    monkeypatch.setattr(qa, "chat", unexpected_call)

    result = qa.llm_fallback(
        "Does the company pay for my gym?",
        index
    )

    assert result == refusal()


def test_wrong_section_is_rejected(index, monkeypatch):
    """Reject an answer that names a section not in the candidates."""

    response = json.dumps({
        "answer": "Employees receive 24 days of earned leave each year.",
        "section": "99.9 Fake section"
    })

    mock_response(monkeypatch, response)

    result = qa.llm_fallback(
        "How many earned leave days do employees receive?",
        index
    )

    assert result == refusal()


def test_answer_not_in_evidence_is_rejected(index, monkeypatch):
    """Reject invented or modified handbook sentences."""

    response = json.dumps({
        "answer": "Employees receive 30 days of earned leave each year.",
        "section": "4.2 Earned leave"
    })

    mock_response(monkeypatch, response)

    result = qa.llm_fallback(
        "How many earned leave days do employees receive?",
        index
    )

    assert result == refusal()


def test_invalid_json_is_rejected(index, monkeypatch):
    """Reject malformed JSON from the LLM."""

    mock_response(monkeypatch, "{invalid json")

    result = qa.llm_fallback(
        "How many earned leave days do employees receive?",
        index
    )

    assert result == refusal()


def test_json_list_is_rejected(index, monkeypatch):
    """Reject valid JSON that is not an object."""

    mock_response(
        monkeypatch,
        json.dumps(["answer", "section"])
    )

    result = qa.llm_fallback(
        "How many earned leave days do employees receive?",
        index
    )

    assert result == refusal()


def test_connection_failure_returns_hr(index, monkeypatch):
    """Simulate Ollama being unavailable."""

    def connection_error(messages):
        raise RuntimeError("Ollama connection failed")

    monkeypatch.setattr(qa, "chat", connection_error)

    result = qa.llm_fallback(
        "How many earned leave days do employees receive?",
        index
    )

    assert result == refusal()


def test_superseded_section_is_rejected(index, monkeypatch):
    """Never accept an answer from an old policy section."""

    response = json.dumps({
        "answer": "Employees receive 12 days of old leave each year.",
        "section": "A.1 Old leave policy (superseded)"
    })

    mock_response(monkeypatch, response)

    result = qa.llm_fallback(
        "How many earned leave days do employees receive?",
        index
    )

    assert result == refusal()


def test_llm_explicit_refusal_is_accepted(index, monkeypatch):
    """Handle a valid refusal response from the LLM."""

    response = json.dumps({
        "answer": qa.ASK_HR,
        "section": None
    })

    mock_response(monkeypatch, response)

    result = qa.llm_fallback(
        "How many earned leave days do employees receive?",
        index
    )

    assert result == refusal()
