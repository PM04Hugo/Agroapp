import json
import time
from datetime import datetime
from pathlib import Path

from responder import MODELO_LLM, SISTEMA, cliente, construir_contexto, recuperar

BASE = Path(__file__).resolve().parent
CARPETA = BASE / "evaluaciones"
CARPETA.mkdir(exist_ok=True)

PAUSA = 6  # segundos entre preguntas, para no superar el límite del plan gratuito

NO_CONSTA = ["no consta", "no se indica", "no se menciona", "no contienen", "no figura",
             "no se especifica", "no hay información", "no puedo responder"]

# fuente: texto que debe aparecer en la norma/unidad de algún fragmento recuperado
# palabras: textos que debe contener la respuesta (en minúsculas)
# fuera_ambito: la respuesta correcta es "no consta"
PREGUNTAS = [
    {"p": "¿Qué es el código SIEX?",
     "fuente": "Artículo 2", "palabras": ["14 posiciones"]},
    {"p": "¿A partir de cuántas hectáreas es obligatorio el cuaderno digital?",
     "fuente": "Disposición final octava", "palabras": ["30 hectáreas", "5 hectáreas", "siguiente periodo"]},
    {"p": "¿Cuándo se integra el REGA en el SIEX?",
     "fuente": "Orden APA/204/2023", "palabras": ["2024"]},
    {"p": "¿Cada cuánto se actualiza la información del REA en el sistema central del Ministerio?",
     "fuente": "Artículo 6", "palabras": ["dos veces al año"]},
    {"p": "¿Qué información de fertilización debe incluir el cuaderno digital?",
     "fuente": "ANEXO II", "palabras": ["plan de abonado"]},
    {"p": "¿Hasta cuándo se puede llevar en papel el registro de tratamientos fitosanitarios?",
     "fuente": "Real Decreto 34/2025", "palabras": ["31 de diciembre de 2025"]},
    {"p": "¿Son gratuitos los sistemas informáticos para llevar el cuaderno digital?",
     "fuente": "Artículo 10", "palabras": ["gratuit"]},
    {"p": "¿Cuándo entró en vigor el Real Decreto 1054/2022?",
     "fuente": "Disposición final octava", "palabras": ["1 de julio de 2023"]},
    {"p": "¿Qué subvención hay para comprar un tractor en Andalucía?",
     "fuera_ambito": True},
    {"p": "¿Cuál es la capital de Francia?",
     "fuera_ambito": True},
]


def evaluar_una(item):
    fragmentos = recuperar(item["p"])
    mensaje = f"<contexto>\n{construir_contexto(fragmentos)}\n</contexto>\n\nPregunta: {item['p']}"
    r = cliente.chat.completions.create(
        model=MODELO_LLM,
        temperature=0.1,
        max_tokens=800,
        messages=[{"role": "system", "content": SISTEMA},
                  {"role": "user", "content": mensaje}],
    )
    respuesta = r.choices[0].message.content or ""
    texto = respuesta.lower()
    fuentes = [f"{c['metadatos']['norma']} · {c['metadatos']['unidad'][:70]} "
               f"(parte {c['metadatos']['parte']}/{c['metadatos']['partes_total']})"
               for c in fragmentos]

    checks = {}
    if item.get("fuera_ambito"):
        checks["dice_no_consta"] = any(x in texto for x in NO_CONSTA)
    else:
        checks["fuente_recuperada"] = any(item["fuente"].lower() in f.lower() for f in fuentes)
        for pal in item["palabras"]:
            checks[f"contiene '{pal}'"] = pal.lower() in texto
    return {"pregunta": item["p"], "respuesta": respuesta, "fuentes": fuentes,
            "checks": checks, "ok": all(checks.values())}


def main():
    resultados = []
    for n, item in enumerate(PREGUNTAS, 1):
        print(f"[{n}/{len(PREGUNTAS)}] {item['p']}", flush=True)
        try:
            res = evaluar_una(item)
        except Exception as e:
            res = {"pregunta": item["p"], "respuesta": f"ERROR: {e}", "fuentes": [],
                   "checks": {}, "ok": False}
        resultados.append(res)
        print("   ", "OK" if res["ok"] else "REVISAR",
              [k for k, v in res["checks"].items() if not v], flush=True)
        time.sleep(PAUSA)

    aciertos = sum(r["ok"] for r in resultados)
    salida = {"fecha": datetime.now().isoformat(timespec="seconds"),
              "modelo": MODELO_LLM, "aciertos": f"{aciertos}/{len(resultados)}",
              "resultados": resultados}
    ruta = CARPETA / f"eval_{datetime.now():%Y%m%d_%H%M%S}.json"
    ruta.write_text(json.dumps(salida, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nAutomáticas superadas: {aciertos}/{len(resultados)} -> {ruta}")


if __name__ == "__main__":
    main()