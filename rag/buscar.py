import json
import sys
from pathlib import Path

import numpy as np
from fastembed import TextEmbedding

BASE = Path(__file__).resolve().parent
chunks = json.loads((BASE / "chunks.json").read_text(encoding="utf-8"))
vectores = np.load(BASE / "embeddings.npy")
modelo = TextEmbedding(model_name="intfloat/multilingual-e5-large")

pregunta = " ".join(sys.argv[1:]) or "¿Es obligatorio el cuaderno digital de explotación?"
q = np.array(list(modelo.embed([f"query: {pregunta}"])), dtype=np.float32)[0]
q /= np.linalg.norm(q)

puntuaciones = vectores @ q
for i in np.argsort(-puntuaciones)[:5]:
    c = chunks[i]
    print(f"{puntuaciones[i]:.3f}  {c['metadatos']['norma']} · {c['metadatos']['unidad']}")