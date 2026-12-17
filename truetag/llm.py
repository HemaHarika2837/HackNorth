"""Qwen2.5-1.5B-Instruct running on the laptop through llama.cpp. No internet is used."""
from __future__ import annotations

import hashlib
import json
import os
import time

from .library import ROOT

MODEL = ROOT / "models" / os.environ.get("TRUETAG_MODEL", "qwen2.5-1.5b-instruct-q4_k_m.gguf")
SYSTEM = ("You answer questions using only the passages given. Reply with one short sentence. "
          "Copy numbers and units exactly. If the passages do not contain the answer, reply exactly: NOT FOUND")


class LLM:
    def __init__(self, cache_file=None):
        from llama_cpp import Llama
        self.llm = Llama(str(MODEL), n_ctx=4096, n_threads=max(2, (os.cpu_count() or 4) // 2),
                         seed=7, verbose=False)
        self.cache_file = cache_file
        self.saved = 0.0   # model seconds skipped by the cache, added back so reported times stay honest
        self.cache = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file and cache_file.exists() else {}

    def answer(self, question: str, passages: list[str]) -> str:
        context = "\n\n".join(f"Passage {i}: {p}" for i, p in enumerate(passages, 1))
        return self.chat(SYSTEM, f"{context}\n\nQuestion: {question}\nAnswer:")

    def chat(self, system: str, user: str, max_tokens: int = 70) -> str:
        key = hashlib.sha256((system + user).encode("utf-8")).hexdigest()
        if key in self.cache:
            text, seconds = self.cache[key]
            self.saved += seconds
            return text
        t0 = time.perf_counter()
        r = self.llm.create_chat_completion(
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            max_tokens=max_tokens, temperature=0)
        text = " ".join(r["choices"][0]["message"]["content"].split())
        self.cache[key] = [text, round(time.perf_counter() - t0, 2)]
        if self.cache_file:
            self.cache_file.parent.mkdir(parents=True, exist_ok=True)
            self.cache_file.write_text(json.dumps(self.cache, ensure_ascii=False, indent=0), encoding="utf-8")
        return text
