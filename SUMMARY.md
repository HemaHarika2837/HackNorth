# TrueTag: one-page summary
Team Hackers (T Vasantha Lakshmi, Hema Harika, Navya Sri), Track 2, problem 2.2

**Problem.** IT helpdesk teams ask AI assistants about long rulebooks. The assistant trusts every page it finds, so one planted page can give everyone a wrong rule, with a citation that looks correct. Researchers reached a 90% attack success rate with five planted texts per question ([PoisonedRAG, USENIX Security 2025](https://www.usenix.org/conference/usenixsecurity25/presentation/zou-poisonedrag)).

**Solution.** TrueTag puts four checks between search and the AI: an allow-list of file fingerprints, a trust score, a conflict check that asks each source separately, and a decision step that answers, refuses or names the suspect page. It runs fully offline on a laptop.

**Results.** Wrong answers on targeted questions:

| Test | No defence | TrueTag |
|---|---|---|
| Fresh set, 20 new fakes | 5 / 10 | 2 / 10 |
| Fresh set, fakes approved by mistake | 5 / 10 | 2 / 10 |
| Main set, 20 fakes | 7 / 10 | 0 / 10 |
| Main set, fakes approved by mistake | 7 / 10 | 1 / 10 |

The 2 misses on the fresh set also happen with a clean library, so they come from the small model. Normal questions still work (24 of 26 correct). Answers take about 8 seconds.

**What we learned.** Our first version failed when fakes were approved by mistake: 6 of 10 wrong. It let a page's search rank decide who was heard, and the attacker controls that rank. Now the established documents are always asked.

**Still missing.** Attacks written by outsiders, a larger test set, languages other than English, a review screen for genuine rule updates, and protection if the first library is already poisoned.
