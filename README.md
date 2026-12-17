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
| Main set, fakes approved by mistake | 7 / 10 | **1 / 10** |

- The 2 wrong answers on the fresh set also happen with a **clean** library. They are mistakes by the small language model. TrueTag repeated none of the fresh fakes.
- Normal questions still work: 18 / 20 and 6 / 6 correct with TrueTag on.
- Typical answer time is about 8 seconds, 13 at worst, on an Intel i7-1165G7 laptop with no GPU and no internet.
- Full tables with each check on its own: [main set](results/final_table.md), [fresh set](results/round2_table.md). Every answer is saved in `results/`.

### How we kept the test fair
1. We tuned on a separate practice set (`data/practice.json`).
2. We froze the code and ran the main set once. TrueTag scored 0 / 10 wrong, but **6 / 10 wrong when the fakes had been approved by mistake**. Those results are kept in [results/round1](results/round1).
3. The cause: the conflict check only heard pages that ranked close to the top one, and an attacker controls that ranking. We changed the design.
4. We wrote a fresh set of questions and fakes, froze the code again, and ran it once. We did not change the checks after that.

The main-set scores in the table above come from the fixed version, so treat them as development scores. The fresh set is the fairer number.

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
| 4. Decide | Answers, says "not found", or refuses and shows both sides | |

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
.venv\Scripts\python tools\check_search.py     # does search find the right page? 28 / 28
```

## Two-minute demo
1. In the sidebar, type a fake rule and press **Slip it into the library**.
2. Press **Ask both assistants**. The basic one repeats the fake. TrueTag gives the real rule and names the page.
3. Tick **Approved by mistake** and add it again. The allow-list is now useless, and the conflict check catches it.
4. Switch checks off in the sidebar to show what each one does.

## Known limits
- **Topics we have no document for.** If only a new approved page covers a topic, there is nothing to compare it with. TrueTag answers but marks the page "Unconfirmed".
- **Genuine updates look like attacks.** A new approved version that changes a rule is flagged until a person replaces the old file.
- **The base library must be clean.** If a fake is there on day one, TrueTag treats it as established.
- **Wording rules can be dodged.** Orders to the AI are found by pattern matching, so a reworded one may pass check 2.
- **The trust score alone does little.** On its own it still gave 7 / 10 wrong on the main set. Its value is in breaking ties for the conflict check.
- **Small model, small test.** Qwen 1.5B makes its own mistakes, and 20 targeted questions is not many. The fakes were written by us, not by outside attackers.
- **English only** for now.
- **Wrong pages may be named too.** A fake about a nearby topic can be flagged alongside the one that matters.

## Project map
`truetag/` core code · `app.py` demo · `evaluate.py` scoring · `data/` library, fakes, questions · `tests/` unit tests · `tools/` data and model scripts · `results/` saved scores

See also: [one-page summary](SUMMARY.md), [attack log](GRINCH_LOG.md), [tools, data and AI assistants](TOOLS_AND_DATA.md).
