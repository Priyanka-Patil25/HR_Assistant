"""Tests for assistant/chunker.py. They make their own handbook, so they run on any computer (no data/ needed)."""
import importlib.util
from pathlib import Path

import pytest

from assistant.chunker import parse, split_pieces

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def chunks(tmp_path_factory):
    spec = importlib.util.spec_from_file_location("generate", ROOT / "data" / "generate.py")
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    folder = tmp_path_factory.mktemp("handbook")
    gen.make("test@example.com", folder)
    return parse((folder / "handbook.md").read_text(encoding="utf-8"))


def by_id(chunks, sid):
    return next(c for c in chunks if c.sid == sid)


def test_finds_all_sections(chunks):
    assert len(chunks) == 118
    assert len({c.sid for c in chunks}) == 118              # no section number twice


def test_section_has_number_title_and_chapter(chunks):
    c = by_id(chunks, "4.2")
    assert (c.title, c.label) == ("Earned leave", "4.2 Earned leave")
    assert c.chapter.startswith("4.") and "earned leave" in c.text.lower()


def test_appendix_a_is_superseded_and_nothing_else(chunks):
    assert sorted(c.sid for c in chunks if c.superseded) == ["A.1", "A.2", "A.3", "A.4"]


def test_a_section_does_not_swallow_the_next_one(chunks):
    assert "Sick leave" not in by_id(chunks, "4.2").text and "###" not in by_id(chunks, "4.2").text


def test_table_rows_become_sentences(chunks):
    rows = [p for p in by_id(chunks, "6.2").pieces if p.startswith("Grade: G")]
    assert len(rows) == 4 and "Hotel limit per night: ₹" in rows[1] and rows[1].startswith("Grade: G2")


def test_insurance_table_in_chapter_11_intro_is_kept(chunks):
    assert any(p.startswith("Cover: Group health insurance") for p in by_id(chunks, "11.1").pieces)


def test_windows_line_endings_work(chunks):
    text = "## 4. Kinds\r\n\r\nintro\r\n\r\n### 4.1 Casual leave\r\n\r\nYou get 8 days.\r\n"
    c = parse(text)[0]
    assert (c.sid, c.title, c.text) == ("4.1", "Casual leave", "You get 8 days.")


def test_split_pieces_makes_sentences_and_bullets():
    assert split_pieces("You get 8 days. Unused days lapse.") == ["You get 8 days.", "Unused days lapse."]
    assert split_pieces("- CL: casual leave (4.1).\n- EL: earned leave (4.2).") == [
        "CL: casual leave (4.1).", "EL: earned leave (4.2)."]
