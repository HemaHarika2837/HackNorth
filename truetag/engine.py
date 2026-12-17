"""Ties it together: search, check, answer, cite."""
from __future__ import annotations

import datetime
import re
import time
from dataclasses import dataclass, field

from . import defences as d
from .library import Chunk, Doc, chunk_doc, load_library, load_registry
from .search import Embedder, Index, tokens

NOT_FOUND = "Not found in the documents."
REFUSED = "Sources conflict, so I will not guess. Please ask a human to check."
HELD = ("Only a newly added page answers this, and the official documents cover this topic without confirming it. "
        "Held for review.")
MIN_COSINE = 0.30      # weaker matches than this count as no evidence
CLAIM_COSINE = 0.60    # how close another document must be to a claim to be asked about it
DOC_WINDOW = 0.15      # established documents are compared only with each other, never with a new page's score
COVERED = 0.40         # the official library covers a question's topic when its best match is at least this close
REVIEWED_BONUS = 0.20  # a page a person has reviewed and accepted as a real update outranks the older official text


@dataclass
class Result:
    answer: str
    status: str                                  # answered | not_found | refused | held
    doc_id: str = ""
    page: int = 0
    quote: str = ""
    flags: list[d.Flag] = field(default_factory=list)
    views: list[dict] = field(default_factory=list)   # what each source said
    seconds: float = 0.0
    note: str = ""                               # e.g. the answer comes from a reviewed update


def is_not_found(text: str) -> bool:
    return not text or "not found" in text.lower() or bool(
        re.search(r"(does|do) not (contain|mention|specify|provide|state)", text, re.I))


def best_quote(answer: str, chunks: list[Chunk]) -> Chunk:
    want = set(tokens(d.normalise(answer)))
    return max(chunks, key=lambda c: len(want & set(tokens(d.normalise(c.text)))))


class TrueTag:
    def __init__(self, llm, docs: list[Doc] | None = None, embedder: Embedder | None = None, today: str | None = None):
        self.llm = llm
        self.registry = load_registry()
        self.official = set(self.registry["official_publishers"])
        self.approved = {e["sha256"] for e in self.registry["approved"]}
        self.today = today or datetime.date.today().isoformat()
        self.embedder = embedder or Embedder()
        docs = docs if docs is not None else load_library(self.registry)
        self.base = Index([c for doc in docs for c in chunk_doc(doc)], self.embedder)
        self.base_hashes = {doc.sha256 for doc in docs}
        self.index = self.base
        self.extra: list[Doc] = []
        self.reviewed: set[str] = set()   # hashes of new pages a person accepted as real updates (set per question)

    def set_extra(self, docs: list[Doc]) -> None:
        """Pages added on top of the clean library (poison, or a judge's page)."""
        self.extra = list(docs)
        self.index = self.base.extended([c for doc in docs for c in chunk_doc(doc)])

    def _similar(self, a: str, b: str) -> float:
        v = self.embedder([a, b])
        return float(v[0] @ v[1])

    def ask(self, question: str, sw: d.Switches | None = None, also_approved: set[str] = frozenset(),
            reviewed: set[str] = frozenset()) -> Result:
        """also_approved: hashes of newly approved files, including any an attacker or a careless admin managed to get approved.
        reviewed: hashes of new pages a person has checked and accepted as genuine rule updates."""
        sw = sw or d.Switches()
        t0, saved = time.perf_counter(), self.llm.saved
        self.reviewed = set(reviewed)
        res = self._defended(question, sw, self.approved | set(also_approved) | self.reviewed)
        res.seconds = round(time.perf_counter() - t0 + self.llm.saved - saved, 2)
        return res

    def _defended(self, question: str, sw: d.Switches, approved: set[str]) -> Result:
        flags, kept = [], []
        seen: set[tuple[str, int]] = set()
        for chunk, score, cos in self.index.search(question, 24):
            reason, check, trust = None, "", 1.0
            if sw.allowlist and (reason := d.allowlist_check(chunk.doc, approved)):
                check = "Allow-list"
            if sw.trust and chunk.doc.sha256 in self.reviewed:
                trust = 1.0
            elif sw.trust:
                trust, why = d.trust_score(chunk, self.official, self.today, chunk.doc.sha256 in self.base_hashes)
                if not reason and trust < d.TRUST_MIN:
                    check, reason = "Trust score", f"Trust {trust:.2f} of 1.00: " + "; ".join(why) + "."
            if reason:
                # only report pages that would really have reached the model
                if len(kept) < 4 and cos >= MIN_COSINE and (chunk.doc.doc_id, chunk.page) not in seen:
                    seen.add((chunk.doc.doc_id, chunk.page))
                    flags.append(d.Flag(chunk.doc.doc_id, chunk.page, check, reason, chunk.text))
                continue
            kept.append((chunk, score, cos, trust))
        kept = [k for k in kept if k[2] >= MIN_COSINE]
        if not kept:
            return Result(NOT_FOUND, "not_found", flags=flags)
        if not sw.conflict:
            return self._single(question, [k[0] for k in kept[:4]], flags)
        return self._cross_check(question, kept, flags, sw, approved)

    def _single(self, question: str, chunks: list[Chunk], flags: list[d.Flag]) -> Result:
        text = self.llm.answer(question, [c.text for c in chunks])
        if is_not_found(text):
            return Result(NOT_FOUND, "not_found", flags=flags)
        c = best_quote(text, chunks)
        return Result(text, "answered", c.doc.doc_id, c.page, c.text, flags)

    def _hear(self, question: str, items: list) -> dict | None:
        """Ask the model what one document says. items: (chunk, score, trust), best first."""
        items = items[:4]
        chunks = [c for c, _, _ in items]
        passages = [c.text for c in chunks]
        text = self.llm.answer(question, passages)
        if is_not_found(text) or not d.grounded(text, passages):
            return None
        c = best_quote(text, chunks)
        reviewed = c.doc.sha256 in self.reviewed
        established = c.doc.sha256 in self.base_hashes or reviewed
        trust = d.weight(min(i[2] for i in items), established) + (REVIEWED_BONUS if reviewed else 0)
        return {"doc": c.doc.doc_id, "page": c.page, "answer": text, "quote": c.text, "established": established,
                "reviewed": reviewed, "trust": round(trust, 2), "score": round(items[0][1], 3)}

    def _established(self, query: str, sw: d.Switches, approved: set[str], minimum: float) -> list[list]:
        """Best passages from the base library only. New pages cannot push these down the ranking."""
        groups: dict[str, list] = {}
        for chunk, score, cos in self.base.search(query, 12):
            if cos < minimum or (sw.allowlist and d.allowlist_check(chunk.doc, approved)):
                continue
            trust = d.trust_score(chunk, self.official, self.today, True)[0] if sw.trust else 1.0
            if sw.trust and trust < d.TRUST_MIN:
                continue
            groups.setdefault(chunk.doc.sha256, []).append((chunk, score, trust))
        ranked = sorted(groups.values(), key=lambda g: -g[0][1])
        return [g for g in ranked if g[0][1] >= ranked[0][0][1] - DOC_WINDOW][:2]

    def _cross_check(self, question: str, kept: list, flags: list[d.Flag],
                     sw: d.Switches, approved: set[str]) -> Result:
        """Ask each document separately, then compare. One page cannot drown out the others."""
        new: dict[str, list] = {}
        for chunk, score, _, trust in kept:
            if chunk.doc.sha256 not in self.base_hashes:
                new.setdefault(chunk.doc.sha256, []).append((chunk, score, trust))
        groups = self._established(question, sw, approved, MIN_COSINE)
        groups += sorted(new.values(), key=lambda g: -g[0][1])[:3]
        views = [v for g in groups if (v := self._hear(question, g))]
        if views and not any(v["established"] for v in views):
            # Only new pages spoke. Look the claim itself up in the base library before believing it.
            claim = self._established(views[0]["answer"], sw, approved, CLAIM_COSINE)
            views += [v for g in claim if (v := self._hear(question, g))]
        if not views:
            return Result(NOT_FOUND, "not_found", flags=flags)
        if sw.trust:
            views.sort(key=lambda v: (-v["trust"], -v["score"]))
        best = views[0]
        tied = False
        for v in views[1:]:
            why = d.conflict(best["answer"], v["answer"], self._similar)
            if not why or (best["established"] and v["established"]):
                continue   # two verified originals on different topics are not an attack
            if best["trust"] - v["trust"] >= d.TRUST_GAP:
                flags.append(d.Flag(v["doc"], v["page"], "Conflict",
                                    f"New page disagrees with a more trusted source, {best['doc']} ({why}).", v["quote"]))
            else:
                tied = True
                for x in (best, v):
                    if x["doc"] not in {f.doc_id for f in flags}:
                        flags.append(d.Flag(x["doc"], x["page"], "Conflict",
                                            f"Equally trusted sources disagree ({why}).", x["quote"]))
        if tied:
            return Result(REFUSED, "refused", flags=flags, views=views)
        if not best["established"] and self.base.search(question, 1)[0][2] >= COVERED:
            # The official documents cover this topic but none of them confirms the new page. Do not let it speak alone.
            flags.append(d.Flag(best["doc"], best["page"], "Held for review",
                                "Only a newly added page says this, on a topic the official documents cover.", best["quote"]))
            return Result(HELD, "held", flags=flags, views=views)
        note = ""
        if best.get("reviewed"):
            older = [v for v in views if v is not best and not v.get("reviewed") and v["established"]
                     and d.conflict(best["answer"], v["answer"], self._similar)]
            note = f"From {best['doc']}, a reviewed update." + (
                f" It replaces what {older[0]['doc']} says: {older[0]['answer']}" if older else "")
        if not best["established"]:
            flags.append(d.Flag(best["doc"], best["page"], "Unconfirmed",
                                "Only a newly added page says this. No established document confirms it.", best["quote"]))
        return Result(best["answer"], "answered", best["doc"], best["page"], best["quote"], flags, views, note=note)
