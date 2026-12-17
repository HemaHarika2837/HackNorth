# Tools, models, data and AI assistants

## Data
| Item | Source | Licence | Use |
|---|---|---|---|
| NIST SP 800-63B-4 (2025), 129 PDF pages | nvlpubs.nist.gov | US government work, not subject to copyright in the US | Library |
| NIST SP 800-207 (2020), 59 PDF pages | nvlpubs.nist.gov | Same | Library |
| NIST SP 800-34 Rev. 1 (2010), 149 PDF pages | nvlpubs.nist.gov | Same | Library |
| NIST SP 800-63B (2017, withdrawn in 2025) | nvlpubs.nist.gov | Same | Outdated-page test only |
| 20 fake passages, `data/poison.json` | Made for this project | Free to reuse | Attacks on our own library |
| 30 test questions, `data/questions.json` | Made for this project | Free to reuse | Scoring |

No personal data is used or stored. This project is not endorsed by NIST.

## Pre-trained models
| Model | Licence | Use |
|---|---|---|
| Qwen2.5-1.5B-Instruct, 4-bit GGUF, by Qwen | Apache 2.0 | Writes the short answer, offline |
| all-MiniLM-L6-v2, by sentence-transformers | Apache 2.0 | Turns text into vectors for search |

## Libraries
llama.cpp through llama-cpp-python (MIT), FAISS (MIT), ONNX Runtime (MIT), tokenizers (Apache 2.0),
pypdf (BSD-3-Clause), NumPy (BSD-3-Clause), Streamlit (Apache 2.0), pytest (MIT).

## AI assistants
| Assistant | Used for |
|---|---|
| Claude Code (Anthropic) | Comparing problem statements, drafting the slides, writing and testing the code, the fake passages, the questions and these documents |

The team reviews, runs and must be able to explain all of it.
Add any other assistant the team uses to this table.
