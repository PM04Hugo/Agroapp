import sys
from pathlib import Path
try:
    from .recuperador import K, recuperar  
except ImportError:
    from recuperador import K, recuperar 
from groq import Groq
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

BASE = Path(__file__).resolve().parent
MODELO_LLM = "openai/gpt-oss-120b"  # comprueba que sigue disponible (ver abajo)

cliente = Groq()  # lee GROQ_API_KEY del entorno

SISTEMA = """Eres un asistente especializado en el Cuaderno Digital de Explotación Agrícola (CUE) y en la normativa del SIEX y el REA. Hablas con agricultores y técnicos que no son juristas.

Reglas de contenido:
- Responde SOLO con la información de las fuentes proporcionadas. No uses conocimiento externo.
- Si las fuentes no contienen la respuesta, dilo claramente ("En la normativa que manejo no consta...") en lugar de inventar.
- No reformules umbrales, cifras, fechas ni plazos: reprodúcelos tal cual aparecen, con su formulación ("más de", "superior a"), y di si las condiciones son alternativas o acumulativas.
- Si el texto indica desde cuándo se aplica algo (fecha o periodo), menciónalo siempre.
- Si algo es voluntario salvo que otra norma disponga lo contrario, dilo y cita esa norma.
- Las fuentes de tipo "norma que modifica a otra" explican un cambio; prioriza las de "texto vigente" y, si usas una modificativa, indícalo con palabras sencillas.
- Si el usuario describe su caso ("tengo X hectáreas..."), no emitas un veredicto del tipo "estás obligado" o "no estás obligado". Responde en tres partes: (1) qué condiciones fija la norma, (2) si los datos que da el usuario cumplen o no cada condición, (3) qué datos faltan o qué otras normas podrían afectarle. Si dos reglas parecen distintas, explica cuándo se aplica cada una y no las contradigas.
- Atribuye cada afirmación solo al artículo o disposición que realmente la contiene.

Reglas de formato y citas:
- Responde en español, con frases claras y sin jerga innecesaria. Explica las siglas la primera vez (REA, SIEX, CUE...).
- Cita cada dato en el propio texto, entre paréntesis y al final de la frase, con el nombre de la norma y el artículo o disposición. Ejemplo: (Real Decreto 1054/2022, artículo 9, apartado 1).
- Usa los nombres exactos de las referencias que te doy. Si conoces el apartado o la letra, añádelo.
- Nunca escribas la palabra "fuente", ni "fragmento", ni números entre corchetes, ni símbolos como 【】, ni etiquetas como "vigente".
- No añadas resúmenes ni notas al final. Termina con una sola línea: "Información orientativa: confirma siempre en el BOE o con tu administración."

"""




import re

def referencia(c) -> str:
    """'Real Decreto 1054/2022, Disposición final octava' (sin el título largo)."""
    m = c["metadatos"]
    unidad = re.split(r"\.\s", m["unidad"], maxsplit=1)[0].strip()   # corta en el primer ". "
    unidad = unidad.replace("ANEXO", "Anexo")
    partes = [m["norma"], unidad]
    if m.get("bloque"):
        partes.append(m["bloque"].rstrip(":"))
    return ", ".join(p for p in partes if p)


def construir_contexto(fragmentos):
    bloques = []
    for c in fragmentos:
        estado = "texto vigente" if c["metadatos"]["vigente"] == "true" else "norma que modifica a otra"
        bloques.append(f'<fuente referencia="{referencia(c)}" tipo="{estado}">\n{c["texto"]}\n</fuente>')
    return "\n\n".join(bloques)


def fuentes_legibles(fragmentos):
    vistas, lista = set(), []
    for c in fragmentos:
        ref = referencia(c)
        if ref not in vistas:
            vistas.add(ref)
            lista.append(ref)
    return lista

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

    print("\n\nFuentes consultadas:")
    for ref in fuentes_legibles(fragmentos):
        print(f"- {ref}")

def generar_respuesta(pregunta: str):
    fragmentos = recuperar(pregunta)
    mensaje = f"<contexto>\n{construir_contexto(fragmentos)}\n</contexto>\n\nPregunta: {pregunta}"

    completion = cliente.chat.completions.create(
        model=MODELO_LLM,
        temperature=0.1,
        max_tokens=1200,
        messages=[
            {"role": "system", "content": SISTEMA},
            {"role": "user", "content": mensaje},
        ],
    )
    return completion.choices[0].message.content or "", fuentes_legibles(fragmentos)


if __name__ == "__main__":
    pregunta = " ".join(sys.argv[1:]) or "¿Quién está obligado a llevar el cuaderno digital?"
    responder(pregunta)

if __name__ == "__main__":
    pregunta = " ".join(sys.argv[1:]) or "¿Quién está obligado a llevar el cuaderno digital?"
    responder(pregunta)
    

