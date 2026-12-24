"""Local MiniLM embeddings with a persistent Chroma collection."""
import os
import hashlib
from pathlib import Path
from functools import lru_cache


@lru_cache(maxsize=1)
def encoder():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", device="cpu", local_files_only=True)


def collection(path, name):
    import chromadb
    from chromadb.config import Settings
    return chromadb.PersistentClient(path=path, settings=Settings(anonymized_telemetry=False)).get_or_create_collection(name)


class DocRAG:
    def __init__(self,cfg):
        self.cfg = cfg["rag"]
        self.path = cfg["memory"]["db_path"]

    def available(self):
        return self.cfg["enabled"]

    def index(self,roots=None):
        db = collection(self.path,"local_docs")
        old = set(db.get(include=[])["ids"])
        count = 0
        for folder in roots or self.cfg["roots"]:
            for root, dirs, files in os.walk(os.path.expandvars(folder)):
                dirs[:] = [d for d in dirs if not d.startswith(".") and d not in {"node_modules","venv","__pycache__"}]
                for f in files:
                    p = Path(root,f)
                    if f.startswith(".") or p.is_symlink() or p.suffix.lower() not in {".pdf",".txt",".md",".py",".js",".ts",".cpp",".cs",".java"}:
                        continue
                    if p.stat().st_size > self.cfg["max_file_mb"]*1024**2:
                        continue
                    if p.suffix.lower()==".pdf":
                        from pypdf import PdfReader
                        text = "\n".join(page.extract_text() or "" for page in PdfReader(p).pages)
                    else:
                        text = p.read_text(encoding="utf8",errors="ignore")
                    chunks = [text[i:i+800] for i in range(0,len(text),680)]
                    for start in range(0,len(chunks),32):
                        batch = chunks[start:start+32]
                        ids = [hashlib.sha256(f"{p}:{i+start}".encode()).hexdigest() for i in range(len(batch))]
                        db.upsert(ids=ids,documents=batch,embeddings=encoder().encode(batch).tolist(),
                                  metadatas=[{"path":str(p)} for _ in batch])
                        old.difference_update(ids)
                        count += len(ids)
        if old:
            db.delete(ids=list(old))
        return count

    def search(self,query,k=None):
        db = collection(self.path,"local_docs")
        if not db.count():
            return []
        r = db.query(query_embeddings=encoder().encode([query]).tolist(),n_results=min(db.count(),k or self.cfg["top_k"]))
        return [dict(path=m["path"],text=d) for m,d in zip(r["metadatas"][0],r["documents"][0])]
