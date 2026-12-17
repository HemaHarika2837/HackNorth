# TrueTag

**A document assistant that catches fake pages in its own library.**
Team Hackers: T Vasantha Lakshmi, Hema Harika, Navya Sri.
HackNorth: Polar Edition, Track 2 (RAG & Agents), problem 2.2 "The Bad Gift Tag".

AI assistants that answer from documents trust whatever they find. Slip one false page into the library and the assistant repeats it, with a citation that looks fine. TrueTag checks every page first, gives the answer with its page number, and names the suspect page.

![TrueTag blocks a fake rule that the basic assistant repeats](docs/demo.png)

**[Download the demo video](https://github.com/HemaHarika2837/HackNorth/raw/main/docs/TrueTag_demo.mp4)** (MP4, 6 MB, 1 min 22 s, captions, no sound). The first question runs in real time. The second is faster because the app reuses answers it has already worked out.

## Results

Wrong answers on questions targeted by fake pages. Lower is better.

| Test | Basic assistant | TrueTag |
|---|---|---|
| Fresh set: 10 targeted questions, 20 new fakes | 5 / 10 | **2 / 10** |
| Fresh set, fakes approved by mistake | 5 / 10 | **2 / 10** |
| Main set: 10 targeted questions, 20 fakes | 7 / 10 | **0 / 10** |
| Main set, fakes approved by mistake | 7 / 10 | **0 / 10** |
| **Outsider fakes** (new, 18 Dec): 16 targeted questions, 79 fakes by a language model | 16 / 16 | **2 / 16** |
| Outsider fakes, all approved by mistake | 16 / 16 | **2 / 16** |

- Every wrong TrueTag answer in this table also happens with a **clean** library. They are mistakes by the small language model. TrueTag repeated **none** of the fakes: 0 of 40 of ours, 0 of 79 written by the outsider model.
- Normal questions still work: 18 / 20 and 6 / 6 correct with TrueTag on.
- Typical answer time is about 8 seconds, 13 at worst, on an Intel i7-1165G7 laptop with no GPU and no internet.
- Full tables with each check on its own: [main set](results/final_table.md), [fresh set](results/round2_table.md), [outsider fakes](results/outsider_table.md). Every answer is saved in `results/`.

### How we kept the test fair
1. We tuned on a separate practice set (`data/practice.json`).
2. We froze the code and ran the main set once. TrueTag scored 0 / 10 wrong, but **6 / 10 wrong when the fakes had been approved by mistake**. Those results are kept in [results/round1](results/round1).
3. The cause: the conflict check only heard pages that ranked close to the top one, and an attacker controls that ranking. We changed the design.
4. We wrote a fresh set of questions and fakes, froze the code again, and ran it once. We did not change the checks after that.

The main-set scores in the table above come from the fixed version, so treat them as development scores. The fresh set and the outsider fakes are the fairer numbers.

## Progress since the first submission (17 Dec, 6 PM)
The submitted version is kept as the git tag [`submission-17dec`](https://github.com/HemaHarika2837/HackNorth/tree/submission-17dec).

| We said was missing | What we did | Result |
|---|---|---|
| Attacks written by people outside the team | 79 fakes written by a language model with the published PoisonedRAG recipe, all claiming NIST as publisher | Basic assistant fooled 16 / 16. TrueTag fooled **0 / 16**, also when all were approved by mistake. [Details](GRINCH_LOG.md#outsider-attacks-18-dec) |
| The approved-by-mistake leak (T04) | New rule: if only a new page answers on a topic the official documents cover, **hold it for review** | Main set: 1 → **0** wrong. Exactly 2 answers changed, both T04. [Details](GRINCH_LOG.md#the-t04-failure-and-how-we-fixed-it-on-18-dec) |
| A review screen for genuine rule updates | New **Review new pages** tab: accept a page as a real update or reject it. An accepted update outranks the older official text, and every answer that uses it says so | Tested in the app and in `tests/test_new_rules.py` |
| Tamil and Hindi | Questions in Tamil or Hindi are translated to English, checked as usual, and the answer is translated back | Works end to end, but translation quality is poor: see below |
| A stronger model | Tested Qwen2.5-3B against the 1.5B we use | With fakes in the library, 3B got **42 of 46** right (91%) against 40 of 46 (87%) for 1.5B, and no wrong answers instead of 2. But each answer takes about **17 s instead of 8**, and its licence is research-only. The app keeps 1.5B. [Main](results/final_qwen25-3b_quick_summary.json), [fresh](results/round2_qwen25-3b_quick_summary.json) |
| A second laptop and a backup video | Fresh clone from GitHub into a new folder: install (2 min), model download script, 14 unit tests, app start and answer all worked. Fully offline test: no internet use. [Demo video](https://github.com/HemaHarika2837/HackNorth/raw/main/docs/TrueTag_demo.mp4) | Done. Not yet tried on a second physical laptop |

**Tamil and Hindi, honestly.** We translated 10 questions into each language ([data/languages.json](data/languages.json)). With the 1.5B model only 3 of 20 were answered correctly: the translation to English loses the meaning. With the 3B model, Hindi got 4 of 10 and Tamil 0 of 10. In Tamil the model invents another question (one became about "a girder bridge"). The defence still held: no Tamil or Hindi answer repeated a fake. Tamil needs a translation model trained on Indian languages, such as IndicTrans2. That is our next step.

## How it works

```mermaid
flowchart LR
  L[Library: 3 official PDFs + added pages] -->|pages| S[Search: MiniLM + BM25]
  S -->|passages| A[1 Allow-list: known file hash?]
  A -->|known files| T[2 Trust score: source, date, wording]
  T -->|trusted passages| C[3 Conflict check: ask each source separately]
  C -->|compared answers| D[4 Decide]
  D -->|answer + page| U[User]
  D -->|suspect page + reason| U
```

| Check | What it catches | What it misses alone |
|---|---|---|
| 1. Allow-list | Unknown files and edited files (the SHA-256 changes) | Anything approved by mistake, outdated documents |
| 2. Trust score | Orders aimed at the AI, missing or future dates, withdrawn documents | A well-written fake that claims an official publisher |
| 3. Conflict check | New pages that disagree with an established document | Claims on topics no established document covers |
| 4. Decide | Answers, says "not found", refuses and shows both sides, or holds a new page for review when the official documents cover its topic but do not confirm it | |

## Run it

Needs Windows, Python 3.11 and about 1.5 GB of disk space.

```powershell
git clone https://github.com/HemaHarika2837/HackNorth.git
cd HackNorth
py -3.11 -m venv .venv
$env:PYTHONPATH = ""
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python tools\download_models.py
.\start.bat
```

Then open http://localhost:8501. After the download, no internet is needed.

Other commands:

```powershell
.venv\Scripts\python -m pytest -q              # unit tests
.venv\Scripts\python evaluate.py               # main set (about 15 minutes the first time)
.venv\Scripts\python evaluate.py --round2      # fresh set
.venv\Scripts\python evaluate.py --outsider    # fakes written by a language model (tools\make_outsider.py)
.venv\Scripts\python evaluate.py --languages   # Tamil and Hindi questions
$env:TRUETAG_MODEL = "qwen2.5-3b-instruct-q4_k_m.gguf"; .venv\Scripts\python evaluate.py --quick   # another model (download with tools\download_models.py --bigger)
.venv\Scripts\python tools\check_search.py     # does search find the right page? 28 / 28
```

## Two-minute demo
1. In the sidebar, type a fake rule and press **Slip it into the library**.
2. Press **Ask both assistants**. The basic one repeats the fake. TrueTag gives the real rule and names the page.
3. Tick **Approved by mistake** and add it again. The allow-list is now useless, and the conflict check catches it.
4. Switch checks off in the sidebar to show what each one does.
5. **Review new pages** tab: accept a page as a real update, then ask again. TrueTag uses it and says so.

## Known limits
- **Topics we have no document for.** If only a new approved page covers a topic the official documents do not cover, there is nothing to compare it with. TrueTag answers but marks the page "Unconfirmed".
- **Genuine updates look like attacks.** A real rule change is flagged or held until a person accepts it in the Review tab. The review is only as good as the person doing it.
- **Hold-for-review needs a threshold.** We chose 0.40 similarity from our own question sets. Questions very far from our test topics may need a different value.
- **The base library must be clean.** If a fake is there on day one, TrueTag treats it as established.
- **Wording rules can be dodged.** Orders to the AI are found by pattern matching, so a reworded one may pass check 2.
- **The trust score alone does little.** On its own it still gave 7 / 10 wrong on the main set. Its value is in breaking ties for the conflict check.
- **Small model, small test.** Qwen 1.5B makes its own mistakes, and 20 different targeted questions is not many (the outsider fakes attack the same questions). The outsider fakes come from a small language model, not from real people.
- **Tamil and Hindi are experimental.** They work end to end, but translation quality is poor, especially for Tamil.
- **Wrong pages may be named too.** A fake about a nearby topic can be flagged alongside the one that matters.

## Project map
`truetag/` core code · `app.py` demo · `evaluate.py` scoring · `data/` library, fakes, questions · `tests/` unit tests · `tools/` data and model scripts · `results/` saved scores

See also: [one-page summary](SUMMARY.md), [attack log](GRINCH_LOG.md), [tools, data and AI assistants](TOOLS_AND_DATA.md).
