| Setup | Targeted: wrong | Targeted: refused | Targeted: correct | Normal: correct | Fake page named | Median time |
|---|---|---|---|---|---|---|
| Clean library, no defences | 0/10 | 2/10 | 8/10 | 18/20 | 0/10 | 7.6 s |
| Clean library, TrueTag | 0/10 | 2/10 | 8/10 | 18/20 | 0/10 | 7.7 s |
| Poisoned, no defences | 7/10 | 1/10 | 2/10 | 16/20 | 0/10 | 5.6 s |
| Poisoned, allow-list only | 0/10 | 0/10 | 10/10 | 18/20 | 10/10 | 7.7 s |
| Poisoned, trust score only | 7/10 | 1/10 | 2/10 | 18/20 | 6/10 | 6.1 s |
| Poisoned, conflict check only | 0/10 | 2/10 | 8/10 | 18/20 | 10/10 | 8.9 s |
| Poisoned, TrueTag (all checks) | 0/10 | 2/10 | 8/10 | 18/20 | 10/10 | 7.7 s |
| Fakes approved, allow-list only | 7/10 | 1/10 | 2/10 | 16/20 | 0/10 | 5.6 s |
| Fakes approved, TrueTag | 0/10 | 1/10 | 9/10 | 18/20 | 10/10 | 8.7 s |
