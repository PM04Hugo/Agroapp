import json
from pathlib import Path

import numpy as np
from fastembed import TextEmbedding

BASE = Path(__file__).resolve().parent
CHUNKS = BASE / "chunks.json"
SALIDA = BASE / "embeddings.npy"
MODELO = "intfloat/multilingual-e5-large"

chunks = json.loads(CHUNKS.read_text(encoding="utf-8"))
textos = [f"passage: {c['texto']}" for c in chunks]

print(f"Generando embeddings de {len(textos)} chunks...")
modelo = TextEmbedding(model_name=MODELO)
vectores = np.array(list(modelo.embed(textos, batch_size=16)), dtype=np.float32)

# Normalizar para que el producto escalar equivalga a la similitud coseno
vectores /= np.linalg.norm(vectores, axis=1, keepdims=True)

np.save(SALIDA, vectores)
print(f"Guardado {vectores.shape} -> {SALIDA}")