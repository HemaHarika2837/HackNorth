"""Does search bring back the page that holds the answer? (top 4 passages)"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from truetag.library import DATA, chunk_doc, load_library
from truetag.search import Embedder, Index
ix = Index([c for d in load_library() for c in chunk_doc(d)], Embedder())
qs = [q for q in json.loads((DATA / "questions.json").read_text(encoding="utf-8"))["questions"] if q["source"]]
hits = 0
for q in qs:
    r = ix.search(q["question"], 4)
    ok = any(q["source"] in c.doc.doc_id and c.page == q["page"] for c, _, _ in r)
    hits += ok
    print(q["id"], "HIT " if ok else "MISS", f'{q["source"]} p{q["page"]}', [(c.doc.doc_id[8:17], c.page, round(x, 2)) for c, _, x in r])
print(f"Right page in the top 4: {hits}/{len(qs)}")
