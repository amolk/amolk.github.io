"""Sentence splitting shared by build.py (page markup), narrate.py (voice turns) and align.py (timings).

All three must cut a paragraph into the same sentences, or the read-along highlight drifts.
"""
import re

_SPLIT = re.compile(r'(?:(?<=[.?!])|(?<=[.?!]["”]))\s+(?=["“A-Z])')


def split(p):
    """Split a paragraph of plain or lightly marked-up text into sentences."""
    p = p.replace("a.m.", "a․m․").replace("p.m.", "p․m․")      # keep times in one sentence
    return [s.replace("․", ".") for s in _SPLIT.split(p) if s.strip()]


def blocks(body):
    """The spoken body blocks, in page order, as (kind, [sentences]).

    kind is "h3" for a bold one-line heading and "p" for a paragraph. Lists are
    left out: the story bodies have none, and they are not read aloud.
    """
    out = []
    for para in re.split(r"\n\s*\n", body.strip()):
        lines = [l for l in para.split("\n") if l.strip()]
        if not lines or all(l.lstrip().startswith("- ") for l in lines):
            continue
        if len(lines) == 1 and re.fullmatch(r"\*\*[^*]+\*\*", lines[0].strip()):
            out.append(("h3", [lines[0].strip()[2:-2]]))
        else:
            out.append(("p", split(" ".join(lines))))
    return out
