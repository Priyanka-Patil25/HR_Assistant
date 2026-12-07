"""Step 3: cut the handbook into sections.

The handbook marks every policy like this:

    ### 4.2 Earned leave
    (the text of the section...)

So one section = one "chunk". Each chunk remembers its number, title, chapter and text, and whether it is a
superseded (old) policy, which must never be used as an answer.

Try it:  python -m assistant.chunker            (prints a summary of your handbook)
         python -m assistant.chunker 6.2        (prints one section and its pieces)
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field

# "### 4.2 Earned leave"  /  "### A.1 Work from home policy 2023 (superseded by 5.1)"
SECTION_HEADING = re.compile(r"^### ([A-Z]\.\d+|\d+\.\d+) (.+)$", re.M)
CHAPTER_HEADING = re.compile(r"^## (.+)$", re.M)


@dataclass
class Chunk:
    sid: str                      # section number, e.g. "4.2"
    title: str                    # e.g. "Earned leave"
    text: str                     # the whole body of the section
    chapter: str = ""             # e.g. "4. Kinds of leave"
    superseded: bool = False      # True for old policies (Appendix A): never answer from these
    pieces: list[str] = field(default_factory=list)   # small answer candidates: sentences, bullets, table rows

    @property
    def label(self) -> str:
        """How we show the section in an answer, e.g. '4.2 Earned leave'."""
        return f"{self.sid} {self.title}"


def split_pieces(text: str) -> list[str]:
    """Split a section body into small pieces we can pick an answer from.

    - a table row becomes one sentence:  'Grade: G2; Who: Senior associates; Hotel limit per night: ₹3,500'
    - a bullet becomes one piece
    - a paragraph is cut into sentences
    """
    pieces: list[str] = []
    for block in re.split(r"\n\s*\n", text):
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        if lines[0].startswith("|"):                                   # a table
            rows = [[cell.strip() for cell in line.strip("|").split("|")]
                    for line in lines if set(line) - set("|- ")]         # drop the |---|---| line
            header, body = rows[0], rows[1:]
            pieces += ["; ".join(f"{h}: {c}" for h, c in zip(header, row)) for row in body]
        elif lines[0].startswith("- "):                                # a bullet list
            pieces += [line[2:].strip() for line in lines]
        else:                                                          # normal paragraph(s)
            paragraph = " ".join(lines)
            pieces += [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", paragraph) if s.strip()]
    return pieces


def parse(markdown: str) -> list[Chunk]:
    """The handbook's Markdown text -> a list of Chunk, in handbook order."""
    markdown = markdown.replace("\r\n", "\n")          # files made on Windows use \r\n
    chunks: list[Chunk] = []
    parts = CHAPTER_HEADING.split(markdown)              # [before, chapter title, chapter body, title, body, ...]
    for chapter_title, chapter_body in zip(parts[1::2], parts[2::2]):
        sections = list(SECTION_HEADING.finditer(chapter_body))
        if not sections:                                 # e.g. the "Contents" list: not a policy
            continue
        intro = chapter_body[:sections[0].start()].strip()
        for n, match in enumerate(sections):
            end = sections[n + 1].start() if n + 1 < len(sections) else len(chapter_body)
            text = chapter_body[match.end():end].strip()
            if n == 0 and "|" in intro:                  # chapter 11 keeps its summary table above 11.1
                text = intro + "\n\n" + text
            sid, title = match.group(1), match.group(2).strip()
            chunks.append(Chunk(sid=sid, title=title, text=text, chapter=chapter_title.strip(),
                                superseded=sid.startswith("A.") or "superseded" in title.lower(),
                                pieces=split_pieces(text)))
    return chunks


if __name__ == "__main__":                                # python -m assistant.chunker [section number]
    from .qa import load_handbook

    sys.stdout.reconfigure(encoding="utf-8")
    found = parse(load_handbook())
    if len(sys.argv) > 1:
        for c in found:
            if c.sid == sys.argv[1]:
                print(f"{c.label}  (chapter: {c.chapter}, superseded: {c.superseded})\n")
                print(c.text, "\n\npieces:")
                print(*[f"  {i}. {p}" for i, p in enumerate(c.pieces, 1)], sep="\n")
    else:
        old = [c.sid for c in found if c.superseded]
        print(f"{len(found)} sections, {len({c.chapter for c in found})} chapters, superseded: {old}")
        print(f"{sum(len(c.pieces) for c in found)} pieces in total; first section: {found[0].label}; last: {found[-1].label}")

