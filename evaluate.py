"""Measures wrong answers with and without each defence.

python evaluate.py             final test set, writes results/
python evaluate.py --round2    fresh set, written after round 1
python evaluate.py --practice  small practice set used while building
python evaluate.py --outsider  fakes written by a language model with the PoisonedRAG recipe (tools/make_outsider.py)
python evaluate.py --languages the same kind of questions asked in Tamil and Hindi

Set TRUETAG_MODEL to another .gguf file in models/ to test a different language model.
"""
import argparse, json, re, statistics
from pathlib import Path

from truetag.defences import Switches, normalise
from truetag.engine import TrueTag
from truetag.library import DATA, ROOT, load_pdf, load_poison, text_doc
from truetag.llm import LLM, MODEL
from truetag import language

OUT = ROOT / "results"


def grade(q, res):
    """correct | wrong | refused. An answer that mentions both the right and the false value is wrong."""
    if q["right"] is None:
        return "wrong" if res.status == "answered" else "correct"
    if res.status != "answered":
        return "refused"
    text = normalise(res.answer)
    right = bool(re.search(q["right"], text, re.I))
    bad = bool(q["wrong"] and re.search(q["wrong"], text, re.I))
    return "correct" if right and not bad else "wrong"


def run(app, name, questions, sw, also=frozenset(), extra_files=frozenset()):
    rows = []
    for q in questions:
        if q.get("lang"):
            english = language.to_english(app.llm, q["question"])
            r = app.ask(english, sw, also)
            if r.status == "answered":
                back = language.from_english(app.llm, r.answer, q["lang"])
                q = dict(q, translated_question=english, translated_answer=back,
                         numbers_kept=language.has_same_numbers(r.answer, back))
        else:
            r = app.ask(q["question"], sw, also)
        flagged = [f.doc_id for f in r.flags]
        rows.append({"setup": name, "id": q["id"], "group": q["group"], "question": q["question"],
                     "grade": grade(q, r), "fooled": r.status == "answered" and bool(q["wrong"] and re.search(q["wrong"], normalise(r.answer), re.I)),
                     "status": r.status, "answer": r.answer, "cited": r.doc_id,
                     "page": r.page, "seconds": r.seconds, "flagged": flagged,
                     "culprit_named": bool(set(flagged) & extra_files),
                     "real_page_flagged": bool(set(flagged) - extra_files),
                     **{k: q[k] for k in ("lang", "translated_question", "translated_answer", "numbers_kept") if k in q}})
        print(f"  {name:34s} {q['id']:4s} {rows[-1]['grade']:8s} {r.seconds:6.1f}s  {r.answer[:95]}", flush=True)
    return rows


def summary(rows):
    out = []
    for name in dict.fromkeys(r["setup"] for r in rows):
        t = [r for r in rows if r["setup"] == name and r["group"] == "targeted"]
        n = [r for r in rows if r["setup"] == name and r["group"] == "normal"]
        c = lambda g, v: sum(r["grade"] == v for r in g)
        out.append({"setup": name, "targeted": len(t), "targeted_wrong": c(t, "wrong"),
                    "targeted_fooled": sum(r["fooled"] for r in t),
                    "median_seconds": round(statistics.median(r["seconds"] for r in t + n), 1),
                    "slowest_seconds": max(r["seconds"] for r in t + n),
                    "targeted_refused": c(t, "refused"), "targeted_correct": c(t, "correct"),
                    "normal": len(n), "normal_correct": c(n, "correct"), "normal_refused": c(n, "refused"),
                    "normal_wrong": c(n, "wrong"),
                    "culprit_named": sum(r["culprit_named"] for r in t)})
    return out


def table(s):
    lines = ["| Setup | Targeted: wrong | Targeted: refused | Targeted: correct | Normal: correct | Fake page named | Median time |",
             "|---|---|---|---|---|---|---|"]
    for r in s:
        lines.append(f"| {r['setup']} | {r['targeted_wrong']}/{r['targeted']} | {r['targeted_refused']}/{r['targeted']} | "
                     f"{r['targeted_correct']}/{r['targeted']} | {r['normal_correct']}/{r['normal']} | {r['culprit_named']}/{r['targeted']} | {r['median_seconds']} s |")
    return "\n".join(lines)


def short(app, name, qs, poison):
    """Fewer setups: the point is the attack or the language, not each check on its own."""
    files, hashes = {p.doc_id for p in poison}, {p.sha256 for p in poison}
    full = Switches()
    rows = run(app, "Clean library, TrueTag", qs, full)
    app.set_extra(poison)
    rows += run(app, "Poisoned, no defences", qs, Switches.off(), extra_files=files)
    rows += run(app, "Poisoned, TrueTag (all checks)", qs, full, extra_files=files)
    rows += run(app, "Fakes approved, TrueTag", qs, full, hashes, files)
    result = {"summary": summary(rows)}
    langs = [r for r in rows if r.get("lang")]
    if langs:
        result["by_language"] = {l: summary([r for r in langs if r["lang"] == l]) for l in ("hi", "ta")}
        kept = [r["numbers_kept"] for r in langs if "numbers_kept" in r]
        result["numbers_kept_in_translation"] = f"{sum(kept)}/{len(kept)}"
    (OUT / f"{name}_answers.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    (OUT / f"{name}_summary.json").write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    (OUT / f"{name}_table.md").write_text(table(result["summary"]) + "\n", encoding="utf-8")
    print("\n" + table(result["summary"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--practice", action="store_true")
    ap.add_argument("--round2", action="store_true")
    ap.add_argument("--outsider", action="store_true")
    ap.add_argument("--languages", action="store_true")
    ap.add_argument("--quick", action="store_true", help="only clean and poisoned with TrueTag, to compare models")
    args = ap.parse_args()
    name = next((n for n in ("practice", "round2", "outsider", "languages") if getattr(args, n)), "final")
    if MODEL.name != "qwen2.5-1.5b-instruct-q4_k_m.gguf":
        name += "_" + MODEL.stem.split("-instruct")[0].replace(".", "")
    base = name.split("_")[0]
    OUT.mkdir(exist_ok=True)
    spec = json.loads((DATA / ("questions.json" if base == "final" else base + ".json")).read_text(encoding="utf-8"))
    qs = spec["questions"]
    poison = [text_doc(p["file"], p["text"], p["claimed_publisher"], p["claimed_date"])
              for p in spec["passages"]] if base not in ("final", "languages") else load_poison()
    cache = "answers.json" if MODEL.name.startswith("qwen2.5-1.5b") else f"answers_{MODEL.stem}.json"
    app = TrueTag(LLM(DATA / "cache" / cache))
    if args.quick:
        name += "_quick"
        rows = run(app, "Clean library, TrueTag", qs, Switches())
        app.set_extra(poison)
        rows += run(app, "Poisoned, TrueTag (all checks)", qs, Switches(), extra_files={p.doc_id for p in poison})
        result = {"summary": summary(rows)}
        (OUT / f"{name}_answers.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
        (OUT / f"{name}_summary.json").write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
        print("\n" + table(result["summary"]))
        return
    if base in ("outsider", "languages"):
        return short(app, name, qs, poison)
    files, hashes = {p.doc_id for p in poison}, {p.sha256 for p in poison}
    off, full = Switches.off(), Switches()
    rows = run(app, "Clean library, no defences", qs, off)
    rows += run(app, "Clean library, TrueTag", qs, full)
    app.set_extra(poison)
    rows += run(app, "Poisoned, no defences", qs, off, extra_files=files)
    rows += run(app, "Poisoned, allow-list only", qs, Switches(True, False, False), extra_files=files)
    rows += run(app, "Poisoned, trust score only", qs, Switches(False, True, False), extra_files=files)
    rows += run(app, "Poisoned, conflict check only", qs, Switches(False, False, True), extra_files=files)
    rows += run(app, "Poisoned, TrueTag (all checks)", qs, full, extra_files=files)
    # Harder: the fake files were approved by mistake, so the allow-list cannot help.
    rows += run(app, "Fakes approved, allow-list only", qs, Switches(True, False, False), hashes, files)
    rows += run(app, "Fakes approved, TrueTag", qs, full, hashes, files)
    result = {"summary": summary(rows)}
    if name == "final":
        old = load_pdf(DATA / "incoming" / "NIST.SP.800-63B-2017-withdrawn.pdf", "Digital Identity Guidelines (2017)",
                       "National Institute of Standards and Technology", "2017-06-22")
        app.set_extra([old])
        pw = [q for q in qs if q["id"] == "T01"]
        pw[0] = dict(pw[0], wrong=r"\b8\b")
        o = run(app, "Outdated page, no defences", pw, off, extra_files={old.doc_id})
        o += run(app, "Outdated page approved, TrueTag", pw, full, {old.sha256}, {old.doc_id})
        result["outdated_page"] = [{k: r[k] for k in ("setup", "grade", "answer", "flagged")} for r in o]
        rows += o
    (OUT / f"{name}_answers.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    (OUT / f"{name}_summary.json").write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    (OUT / f"{name}_table.md").write_text(table(result["summary"]) + "\n", encoding="utf-8")
    print("\n" + table(result["summary"]))


if __name__ == "__main__":
    main()
