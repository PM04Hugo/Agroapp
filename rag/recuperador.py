import json
import re
import unicodedata
from collections import Counter
from functools import lru_cache
from math import log
from pathlib import Path

import numpy as np
from fastembed import TextEmbedding

BASE = Path(__file__).resolve().parent

K = 6
MODO = "hibrido"
N_CANDIDATOS = 30
RRF_K = 60
PESO_DENSO = 1.0       # peso de los embeddings en la fusión (solo híbrido)
PESO_BM25 = 1.0        # peso de BM25 en la fusión (solo híbrido)
PENAL_MODIF = 0.97
PENAL_PREAMBULO = 0.9  # 1.0 = desactivado
PENAL_DENSO = 0.015
USAR_GLOSARIO = True   # False = desactivado
TITULO_X2 = True       # False = BM25 sobre el texto sin repetir la cabecera


try:
    from py_rust_stemmers import SnowballStemmer
    _stem = SnowballStemmer("spanish").stem_word
except Exception:
    import snowballstemmer  # pip install snowballstemmer
    _stem = snowballstemmer.stemmer("spanish").stemWord

stem = lru_cache(maxsize=None)(_stem)
STOP = {"de", "la", "el", "los", "las", "y", "en", "a", "del", "se", "por",
        "con", "para", "un", "una", "al", "lo", "su", "o"}
STOP |= {"que", "cual", "cuales", "quien", "cuando", "como", "donde", "cuanto", "cuantos",
         "hasta", "desde", "puedo", "puede", "pueden", "tengo", "tiene", "tienen", "hay",
         "es", "son", "ser", "esta", "estoy", "me", "mi", "si", "no", "ya", "porque", "toca"}



def tokenizar(texto: str):
    t = unicodedata.normalize("NFKC", texto).lower()   # NFKC convierte \u00a0 y \u202f en espacio
    t = "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")  # sin tildes
    return [stem(w) for w in re.findall(r"\w+", t) if w not in STOP]



class BM25:
    def __init__(self, docs, k1=1.5, b=0.75):
        self.k1, self.b = k1, b
        self.tf = [Counter(d) for d in docs]
        self.len = np.array([len(d) for d in docs], dtype=np.float32)
        self.avg = float(self.len.mean())
        df = Counter()
        for tf in self.tf:
            df.update(tf.keys())
        n = len(docs)
        self.idf = {t: log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def scores(self, consulta):
        s = np.zeros(len(self.tf), dtype=np.float32)
        for t in set(consulta):
            idf = self.idf.get(t)
            if idf is None:
                continue
            for i, tf in enumerate(self.tf):
                f = tf.get(t, 0)
                if f:
                    s[i] += idf * f * (self.k1 + 1) / (
                        f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
        return s


chunks = json.loads((BASE / "chunks.json").read_text(encoding="utf-8"))
vectores = np.load(BASE / "embeddings.npy")
embedder = TextEmbedding(model_name="intfloat/multilingual-e5-large")

es_modif = np.array([c["metadatos"]["vigente"] == "false" for c in chunks])
PENAL_PREAMBULO = 0.9
es_preambulo = np.array([c["metadatos"]["unidad"] == "Preámbulo" for c in chunks])


def texto_indexable(c):
    if not TITULO_X2:
        return c["texto"]
    cabecera = c["texto"].split("]", 1)[0]
    return f"{cabecera} {cabecera} {c['texto']}"

bm25 = BM25([tokenizar(texto_indexable(c)) for c in chunks])

def _densa(pregunta: str):
    q = np.array(list(embedder.embed([f"query: {pregunta}"])), dtype=np.float32)[0]
    q /= np.linalg.norm(q)
    return vectores @ q

def texto_indexable(c):
    cabecera = c["texto"].split("]", 1)[0]
    return f"{cabecera} {cabecera} {c['texto']}"

bm25 = BM25([tokenizar(texto_indexable(c)) for c in chunks])

GLOSARIO = {
    "rea": "registro autonómico de explotaciones agrícolas",
    "cue": "cuaderno digital de explotación agrícola",
    "siex": "sistema de información de explotaciones agrícolas ganaderas",
    "rega": "registro general de explotaciones ganaderas",
    "pac": "política agrícola común",
    "dgc": "delimitación gráfica de cultivo",
    "uhc": "unidad homogénea de cultivo",
    "ropo": "registro oficial de productores y operadores de medios de defensa fitosanitaria",
}

def expandir(pregunta: str) -> str:
    extra = [v for k, v in GLOSARIO.items() if re.search(rf"\b{k}\b", pregunta.lower())]
    return pregunta + " " + " ".join(extra)

def recuperar(pregunta: str, k: int = K, modo: str = None):
    modo = modo or MODO

    if modo == "denso":
        s = _densa(pregunta) - PENAL_DENSO * es_modif
        return [chunks[i] for i in np.argsort(-s)[:k]]

    consulta = expandir(pregunta) if USAR_GLOSARIO else pregunta
    lex = bm25.scores(tokenizar(consulta))
    if modo == "bm25":
        return [chunks[i] for i in np.argsort(-lex)[:k] if lex[i] > 0]

    denso = _densa(pregunta)     # el glosario NO se aplica a los embeddings
    rrf = np.zeros(len(chunks), dtype=np.float32)
    for pos, i in enumerate(np.argsort(-denso)[:N_CANDIDATOS], 1):
        rrf[i] += PESO_DENSO / (RRF_K + pos)
    for pos, i in enumerate([i for i in np.argsort(-lex)[:N_CANDIDATOS] if lex[i] > 0], 1):
        rrf[i] += PESO_BM25 / (RRF_K + pos)

    rrf = np.where(es_modif, rrf * PENAL_MODIF, rrf)
    rrf = np.where(es_preambulo, rrf * PENAL_PREAMBULO, rrf)
    return [chunks[i] for i in np.argsort(-rrf)[:k] if rrf[i] > 0]

