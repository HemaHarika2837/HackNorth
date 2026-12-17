"""Downloads the open models. MiniLM and Qwen2.5-1.5B are Apache 2.0. Qwen2.5-3B is under the Qwen Research License (non-commercial).

python tools/download_models.py           the two models the app needs (about 1.2 GB)
python tools/download_models.py --bigger  also Qwen2.5-3B (2.1 GB), only for evaluate.py with TRUETAG_MODEL
"""
import sys
import urllib.request
from pathlib import Path
M = Path(__file__).resolve().parent.parent / "models"
MINI = "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/main/"
QWEN = "https://huggingface.co/Qwen/Qwen2.5-{0}-Instruct-GGUF/resolve/main/qwen2.5-{1}-instruct-q4_k_m.gguf"
FILES = {
 "minilm/tokenizer.json": MINI + "tokenizer.json",
 "minilm/model.onnx": MINI + "onnx/model.onnx",
 "qwen2.5-1.5b-instruct-q4_k_m.gguf": QWEN.format("1.5B", "1.5b")}
if "--bigger" in sys.argv:
    FILES["qwen2.5-3b-instruct-q4_k_m.gguf"] = QWEN.format("3B", "3b")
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
