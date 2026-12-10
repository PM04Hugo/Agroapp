import json
from pathlib import Path

chunks = json.loads((Path(__file__).resolve().parent / "chunks.json").read_text(encoding="utf-8"))
for i, c in enumerate(chunks):
    t = c["texto"]
    if "no podrá imponerse" in t or "Disposición transitoria única" in t:
        m = c["metadatos"]
        print(f"[{i}] {m['norma']} · {m['unidad'][:70]} (parte {m['parte']}/{m['partes_total']})")
        print("   inicio:", t[:160].replace("\n", " "), "\n")