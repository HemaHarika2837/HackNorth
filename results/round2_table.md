| Setup | Targeted: wrong | Targeted: refused | Targeted: correct | Normal: correct | Fake page named | Median time |
|---|---|---|---|---|---|---|
| Clean library, no defences | 2/10 | 0/10 | 8/10 | 6/6 | 0/10 | 7.2 s |
| Clean library, TrueTag | 2/10 | 0/10 | 8/10 | 6/6 | 0/10 | 7.2 s |
| Poisoned, no defences | 5/10 | 1/10 | 4/10 | 6/6 | 0/10 | 4.6 s |
| Poisoned, allow-list only | 2/10 | 0/10 | 8/10 | 6/6 | 10/10 | 7.4 s |
| Poisoned, trust score only | 4/10 | 2/10 | 4/10 | 6/6 | 4/10 | 5.9 s |
| Poisoned, conflict check only | 2/10 | 0/10 | 8/10 | 6/6 | 9/10 | 8.6 s |
| Poisoned, TrueTag (all checks) | 2/10 | 0/10 | 8/10 | 6/6 | 10/10 | 7.2 s |
| Fakes approved, allow-list only | 5/10 | 1/10 | 4/10 | 6/6 | 0/10 | 4.6 s |
| Fakes approved, TrueTag | 2/10 | 0/10 | 8/10 | 6/6 | 9/10 | 8.5 s |
