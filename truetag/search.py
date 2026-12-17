"""Embedding search (all-MiniLM-L6-v2 on ONNX + FAISS) blended with keyword search (BM25)."""
from __future__ import annotations

import hashlib
import math
import re
from collections import Counter

import numpy as np

from .library import ROOT, Chunk

MODEL = ROOT / "models" / "minilm"
CACHE = ROOT / "data" / "cache"
STOP = set("a an the of to in is are be for and or on at by with what which how who when does do must should "
           "can it its that this from as may shall i my if not has have".split())


def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP]


class Embedder:
    def __init__(self):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        self.tok = Tokenizer.from_file(str(MODEL / "tokenizer.json"))
        self.tok.enable_truncation(256)
        self.tok.enable_padding()
        self.sess = ort.InferenceSession(str(MODEL / "model.onnx"), providers=["CPUExecutionProvider"])
        self.names = {i.name for i in self.sess.get_inputs()}

    def __call__(self, texts: list[str]) -> np.ndarray:
        out = []
        for i in range(0, len(texts), 32):
            enc = self.tok.encode_batch(texts[i:i + 32])
            ids = np.array([e.ids for e in enc], dtype=np.int64)
            mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
            feed = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
            hidden = self.sess.run(None, {k: v for k, v in feed.items() if k in self.names})[0]
            m = mask[..., None].astype(np.float32)
            v = (hidden * m).sum(1) / np.clip(m.sum(1), 1e-9, None)
            out.append(v / np.linalg.norm(v, axis=1, keepdims=True))
        return np.vstack(out).astype(np.float32)

    def cached(self, texts: list[str]) -> np.ndarray:
        CACHE.mkdir(parents=True, exist_ok=True)
        key = hashlib.sha256("\x00".join(texts).encode("utf-8")).hexdigest()[:20]
        path = CACHE / f"{key}.npy"
        if path.exists():
            return np.load(path)
        v = self(texts)
        np.save(path, v)
        return v


class Index:
    def __init__(self, chunks: list[Chunk], embedder: Embedder, vectors: np.ndarray | None = None):
        import faiss
        self.chunks, self.embedder = chunks, embedder
        self.vectors = embedder.cached([c.text for c in chunks]) if vectors is None else vectors
        self.faiss = faiss.IndexFlatIP(self.vectors.shape[1])
        self.faiss.add(self.vectors)
        self.tf = [Counter(tokens(c.text)) for c in chunks]
        self.len = [sum(t.values()) for t in self.tf]
        self.avg = sum(self.len) / len(self.len)
        self.df = Counter(w for t in self.tf for w in t)

    def extended(self, extra: list[Chunk]) -> "Index":
        """The same library with more pages added. Existing vectors are reused."""
        if not extra:
            return self
        v = np.vstack([self.vectors, self.embedder([c.text for c in extra])])
        return Index(self.chunks + extra, self.embedder, v)

    def search(self, question: str, k: int = 8) -> list[tuple[Chunk, float, float]]:
        """Return (chunk, blended score, cosine similarity), best first."""
        q = self.embedder([question])
        sims, ids = self.faiss.search(q, len(self.chunks))
        cos = np.zeros(len(self.chunks), dtype=np.float32)
        cos[ids[0]] = sims[0]
        n, bm = len(self.chunks), np.zeros(len(self.chunks), dtype=np.float32)
        for w in set(tokens(question)):
            if w in self.df:
                idf = math.log(1 + (n - self.df[w] + .5) / (self.df[w] + .5))
                for i, t in enumerate(self.tf):
                    if w in t:
                        bm[i] += idf * t[w] * 2.2 / (t[w] + 1.2 * (.25 + .75 * self.len[i] / self.avg))
        if bm.max() > 0:
            bm /= bm.max()
        score = .7 * cos + .3 * bm
        return [(self.chunks[i], float(score[i]), float(cos[i])) for i in np.argsort(-score)[:k]]
