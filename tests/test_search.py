"""Tests for assistant/search.py. They make their own handbook, so they run anywhere."""
import importlib.util
from pathlib import Path

import pytest

from assistant.chunker import parse
from assistant.search import Index, stem, tokens

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def index(tmp_path_factory):
    spec = importlib.util.spec_from_file_location("generate", ROOT / "data" / "generate.py")
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    folder = tmp_path_factory.mktemp("handbook")
    gen.make("test@example.com", folder)
    return Index(parse((folder / "handbook.md").read_text(encoding="utf-8")))


def best(index, question):
    return index.search(question)[0][1].sid


def test_tokens_drop_filler_and_plurals():
    assert tokens("How many Casual Leaves do I get?") == ["casual", "leav"]
    assert stem("leaves") == stem("leave") == stem("leaving")
    assert stem("policies") == "policy" and stem("class") == "class"

@pytest.mark.parametrize("question, section", [
    ("How many casual leaves do I get in a year?", "4.1"),
    ("How many days a week can I work from home?", "5.1"),
    ("What is the hotel limit per night for grade G3?", "6.2"),
    ("What is the notice period for a manager?", "8.1"),
    ("How much is the employee referral bonus?", "13.3"),
    ("How much is the joining bonus?", "22.4"),
    ("What is the sum insured for my parents?", "11.2"),
])
def test_finds_the_right_section(index, question, section):
    assert best(index, question) == section


def test_abbreviations_come_from_appendix_b(index):
    assert index.abbreviations["cl"] == "casual leave"
    assert best(index, "how many CL do i have") == "4.1"


def test_synonyms_and_phrases(index):
    assert best(index, "How many days off do I get if my father passes away?") == "4.6"
    assert best(index, "how many days of leave for my wedding") == "4.7"


def test_superseded_sections_are_never_returned(index):
    for q in ["What was the old work from home policy?", "old mobile phone reimbursement 2021", "notice period 2020"]:
        assert not any(c.superseded for _, c in index.search(q, top=10))
    assert best(index, "What was the old work from home policy?") == "5.1"


def test_nonsense_finds_nothing(index):
    assert index.search("xyzzy qwerty") == []
