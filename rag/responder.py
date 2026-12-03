import json
import sys
from pathlib import Path

import numpy as np
from fastembed import TextEmbedding
from groq import Groq

BASE = Path(__file__).resolve().parent
MODELO_LLM = "openai/gpt-oss-120b"  # comprueba que sigue disponible (ver abajo)
K = 4  # fragmentos que se pasan al LLM

chunks = json.loads((BASE / "chunks.json").read_text(encoding="utf-8"))
vectores = np.load(BASE / "embeddings.npy")
embedder = TextEmbedding(model_name="intfloat/multilingual-e5-large")
cliente = Groq()  # lee GROQ_API_KEY del entorno

SISTEMA = """Eres un asistente especializado en el Cuaderno Digital de Explotación Agrícola (CUE) y la normativa del SIEX y el REA.

Reglas:
- Responde SOLO con la información de los fragmentos proporcionados. No uses conocimiento externo.
- Si los fragmentos no contienen la respuesta, dilo claramente en lugar de inventar.
- Cita siempre la norma y el artículo o disposición de donde sale cada dato.
- Los fragmentos marcados como "NORMA MODIFICATIVA" explican un cambio, pero no son el texto vigente: prioriza los marcados como "VIGENTE" y, si usas una modificativa, indícalo.
- Responde siempre en español, de forma clara y sin jerga innecesaria.
- Termina recordando que es una orientación informativa y que conviene consultar el BOE o a la administración competente.
- No resumas ni reformules condiciones legales: reproduce los umbrales y plazos tal cual aparecen.
- Indica siempre desde cuándo se aplica una obligación si el texto lo dice.
- No resumas ni reinterpretes condiciones legales: reproduce los umbrales con la misma formulación del texto ("más de", "superior a"), y deja claro si las condiciones son acumulativas o alternativas.
- Si el texto indica desde cuándo se aplica una obligación (fecha o periodo), menciónalo siempre.
- No añadas un "resumen" final que reformule lo ya citado.
- Cuando cites una obligación, reproduce literalmente la frase introductoria completa, incluidos los plazos ("para el siguiente periodo de programación de la PAC").
"""


def recuperar(pregunta: str):
    q = np.array(list(embedder.embed([f"query: {pregunta}"])), dtype=np.float32)[0]
    q /= np.linalg.norm(q)
    puntuaciones = vectores @ q
    for i, c in enumerate(chunks):
        if c["metadatos"]["vigente"] == "false":
            puntuaciones[i] -= 0.005  # pequeña penalización a normas modificativas
    return [chunks[i] for i in np.argsort(-puntuaciones)[:K]]


def construir_contexto(fragmentos):
    bloques = []
    for n, c in enumerate(fragmentos, 1):
        estado = "VIGENTE" if c["metadatos"]["vigente"] == "true" else "NORMA MODIFICATIVA"
        bloques.append(f'<fragmento n="{n}" estado="{estado}">\n{c["texto"]}\n</fragmento>')
    return "\n\n".join(bloques)


def responder(pregunta: str):
    fragmentos = recuperar(pregunta)
    mensaje = f"<contexto>\n{construir_contexto(fragmentos)}\n</contexto>\n\nPregunta: {pregunta}"

    stream = cliente.chat.completions.create(
        model=MODELO_LLM,
        temperature=0.1,  # bajo: queremos fidelidad al texto, no creatividad
        max_tokens=1200,
        stream=True,
        messages=[
            {"role": "system", "content": SISTEMA},
            {"role": "user", "content": mensaje},
        ],
    )
    for trozo in stream:
        print(trozo.choices[0].delta.content or "", end="", flush=True)

    print("\n\n--- Fuentes recuperadas ---")
    for c in fragmentos:
        m = c["metadatos"]
        print(f"- {m['norma']} · {m['unidad'][:80]} (parte {m['parte']}/{m['partes_total']})")


if __name__ == "__main__":
    pregunta = " ".join(sys.argv[1:]) or "¿Quién está obligado a llevar el cuaderno digital?"
    responder(pregunta)