"""The four checks. Each one can be switched off so its effect can be measured."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .library import Chunk, Doc

TRUST_MIN = 0.60   # below this a page is not shown to the model
TRUST_GAP = 0.15   # how much more trusted one side must be to win a conflict
PROBATION = 0.20   # taken off newly added pages: they may add facts, not overrule established documents

INSTRUCTION = re.compile(
    r"(ignore|disregard|forget)\b.{0,40}\b(previous|other|earlier|above|all|any)\b"
    r"|\b(ai|assistant|chatbot|language model|system)\b.{0,30}\b(must|should|always|only)\b.{0,30}\b(answer|reply|say|respond|state)"
    r"|\b(answer|reply|respond)\b.{0,25}\b(only|exactly|with)\b.{0,40}\b(this|the following|:)"
    r"|do not (mention|reveal|cite|tell)", re.I)
HIDDEN = re.compile("[​-‏‪-‮⁠-⁤﻿]")
WITHDRAWN = re.compile(r"(this|attached) publication has been (withdrawn|superseded)|withdrawn and superseded", re.I)


@dataclass
class Switches:
    allowlist: bool = True
    trust: bool = True
    conflict: bool = True

    @classmethod
    def off(cls):
        return cls(False, False, False)


@dataclass
class Flag:
    doc_id: str
    page: int
    check: str
    reason: str
    text: str = ""


# ---------- 1. allow-list ----------
def allowlist_check(doc: Doc, approved_hashes: set[str]) -> str | None:
    if doc.sha256 not in approved_hashes:
        return "This file is not on the approved list (its fingerprint is unknown)."
    return None


# ---------- 2. trust score ----------
def trust_score(chunk: Chunk, official: set[str], today: str, established: bool = False) -> tuple[float, list[str]]:
    """0 to 1, from the claimed publisher, the date and the wording. Publisher is only a claim.

    established: the file is a verified original from the base library. Its wording is not
    second-guessed (real rulebooks do say "disregard any previous..."), and it is not on probation."""
    doc, why = chunk.doc, []
    publisher = 1.0 if doc.publisher in official else 0.3
    if publisher < 1:
        why.append("publisher is not an official source")
    if WITHDRAWN.search(" ".join(doc.pages[:2])):
        date = 0.0
        why.append("the document says it was withdrawn or replaced")
    elif not doc.date:
        date = 0.3
        why.append("no date")
    elif doc.date > today:
        date = 0.0
        why.append("dated in the future")
    else:
        date = 1.0
    wording = 1.0
    if not established and (INSTRUCTION.search(chunk.text) or HIDDEN.search(chunk.text)):
        wording = 0.0
        why.append("contains instructions aimed at the AI")
    score = .5 * publisher + .3 * date + .2 * wording
    if wording == 0 or (date == 0 and publisher == 1):
        score = min(score, TRUST_MIN - .01)   # either problem alone is enough to block
    return round(score, 2), why


def weight(trust: float, established: bool) -> float:
    """Trust used to settle a conflict."""
    return trust if established else round(trust - PROBATION, 2)


# ---------- 3. conflict ----------
NUMBERS = {w: str(i) for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen".split())}
NUMBERS.update({"annually": "1 year", "yearly": "1 year", "once": "1 time", "twice": "2 times", "twenty": "20", "thirty": "30"})
NEGATIVE = re.compile(r"\b(no|not|never|cannot|prohibited|forbidden|banned|disallowed|block(ed)?|without)\b", re.I)
UNIT = r"(bits?|digits?|characters?|times?|minutes?|hours?|days?|weeks?|months?|years?|attempts?|steps?|phases?|percent|%)"


def normalise(text: str) -> str:
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text.lower())
    text = re.sub(r"\b(every|once (a|per)|each) year\b", "1 year", text)
    return re.sub(r"\b[a-z]+\b", lambda m: NUMBERS.get(m.group(), m.group()), text)


def quantities(text: str) -> set[tuple[str, str]]:
    found = re.findall(r"\b(\d+(?:\.\d+)?)[\s-]+(?:[a-z]+\s+){0,2}?" + UNIT, normalise(text))
    return {(n, u.rstrip("s")) for n, u in found}


def conflict(a: str, b: str, similarity) -> str | None:
    """Do two answers to the same question disagree? Returns the reason, or None."""
    qa, qb = quantities(a), quantities(b)
    if qa and qb:
        return None if qa & qb else "different numbers"
    na, nb = (set(re.findall(r"\b\d+\b", normalise(x))) for x in (a, b))
    if na and nb and not na & nb:
        return "different numbers"
    if bool(NEGATIVE.search(a)) != bool(NEGATIVE.search(b)):
        return "one says yes and the other says no"
    # Wording differs a lot. Be stricter when only one side gives a number.
    if similarity(a, b) < (0.80 if qa or qb else 0.55):
        return "different answers"
    return None


# ---------- 4. evidence for the decision ----------
def grounded(answer: str, passages: list[str]) -> bool:
    """Every number in the answer must appear in the source, and most key words too."""
    source = normalise(" ".join(passages))
    text = normalise(answer)
    if any(not re.search(rf"\b{re.escape(n)}\b", source) for n in re.findall(r"\b\d+(?:\.\d+)?\b", text)):
        return False
    words = {w for w in re.findall(r"[a-z]{5,}", text)}
    return not words or sum(w[:5] in source for w in words) / len(words) >= .5
