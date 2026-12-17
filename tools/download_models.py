"""Downloads the two open models (about 1.2 GB). Both are Apache 2.0."""
import urllib.request
from pathlib import Path
M = Path(__file__).resolve().parent.parent / "models"
MINI = "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/main/"
FILES = {
 "minilm/tokenizer.json": MINI + "tokenizer.json",
 "minilm/model.onnx": MINI + "onnx/model.onnx",
 "qwen2.5-1.5b-instruct-q4_k_m.gguf":
   "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf"}
for name, url in FILES.items():
    path = M / name
    if path.exists():
        print("already here:", name); continue
    path.parent.mkdir(parents=True, exist_ok=True)
    print("downloading:", name)
    part = path.with_suffix(".part")
    urllib.request.urlretrieve(url, part)
    part.rename(path)
print("done")
