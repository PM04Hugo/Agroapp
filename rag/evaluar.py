import json
import re
import time
import unicodedata
from datetime import datetime
from pathlib import Path

from responder import MODELO_LLM, SISTEMA, cliente, construir_contexto, recuperar

BASE = Path(__file__).resolve().parent
CARPETA = BASE / "evaluaciones"
CARPETA.mkdir(exist_ok=True)



NO_CONSTA = ["no consta", "no se indica", "no se menciona", "no contienen", "no figura",
             "no se especifica", "no hay información", "no puedo responder", "no se establece",
             "no se recoge", "no aparece", "no está recogid", "no se encuentra", "no dispongo"]

# cat: base | dominio | agricultor | fuera
# fuente: (norma, unidad) que deben aparecer juntas en un fragmento recuperado ("" = cualquiera)
# palabras: lista de grupos; de cada grupo basta una alternativa
PREGUNTAS = [
    # ---------- BASE (las 5 originales) ----------
    {"cat": "base", "p": '¿Qué es el "código SIEX" y qué formato exacto tiene?',
     "fuente": ("Real Decreto 1054/2022", "Artículo 2"),
     "palabras": [["14 posiciones"], ["12 posiciones", "12 dígitos"],
                  ['"es"', "«es»", "letras es", "prefijo es", "es seguido", "formato es"]]},
    {"cat": "base", "p": "¿Hasta qué fecha exacta pueden los operadores profesionales en ámbitos agrarios "
                          "llevar el registro de tratamientos fitosanitarios en soporte papel?",
     "fuente": ("Real Decreto 34/2025", "Artículo primero"),
     "palabras": [["31 de diciembre de 2025", "31/12/2025"], ["papel"]]},
    {"cat": "base", "p": "¿En qué año se integró de oficio en el SIEX el Registro General de Explotaciones "
                          "Ganaderas (REGA) y qué otros registros ganaderos o lácteos se integraron en ese mismo año?",
     "fuente": ("Orden APA/204/2023", "ANEXO III"),
     "palabras": [["2024"], ["remo"], ["riia"], ["prolac"], ["silum"], ["arca"], ["infolac"],
                  ["mejores técnicas"]]},
    {"cat": "base", "p": "En el siguiente periodo de programación de la PAC, ¿qué condiciones de superficie debe "
                          "cumplir una explotación agrícola para que el Cuaderno Digital de Explotación Agrícola (CUE) "
                          "sea de obligado cumplimiento, y qué ocurre si solo tiene invernaderos?",
     "fuente": ("Real Decreto 1054/2022", "Disposición final octava"),
     "palabras": [["30 hectáreas", "30 ha"], ["5 hectáreas", "5 ha"], ["0,1"],
             ["siguiente periodo", "próximo periodo"],
             ["sólo la parte", "solo la parte", "únicamente la parte", "únicamente para la superficie"]]},
    {"cat": "base", "p": "¿Cuál es la cuantía exacta de las multas o sanciones económicas aplicables a un agricultor "
                          "que no presente el Cuaderno Digital de Explotación Agrícola estando obligado a ello?",
     "fuera_ambito": True, "prohibido": r"\d[\d\.,]*\s*(€|euros)"},

    # ---------- DOMINIO: respuesta en la normativa ----------
    {"cat": "dominio", "p": "¿Qué es el REA y quién lo gestiona?",
     "fuente": ("Real Decreto 1054/2022", "Artículo 6"),
     "palabras": [["comunidades autónomas"], ["electrónic"]]},
    {"cat": "dominio", "p": "¿Cada cuánto se actualiza la información del REA en el sistema central del Ministerio?",
     "fuente": ("Real Decreto 1054/2022", "Artículo 6"),
     "palabras": [["dos veces al año"]]},
    {"cat": "dominio", "p": "¿Son gratuitos los sistemas informáticos para llevar el cuaderno digital?",
     "fuente": ("Real Decreto 1054/2022", "Artículo 10"),
     "palabras": [["gratuit"]]},
    {"cat": "dominio", "p": "¿Puedo usar un software privado para el cuaderno en lugar del que ofrece la administración?",
     "fuente": ("Real Decreto 1054/2022", "Artículo 10"),
     "palabras": [["cualquier otro", "otro sistema", "de terceros", "sistema propio"],
             ["anexo ii", "contenido mínimo", "requisitos técnicos"]],},
    {"cat": "dominio", "p": "¿Cuándo entró en vigor el Real Decreto 1054/2022?",
     "fuente": ("Real Decreto 1054/2022", "Disposición final octava"),
     "palabras": [["1 de julio de 2023"]]},
    {"cat": "dominio", "p": "¿Quién es responsable de que los datos que se registran en el cuaderno sean verdaderos?",
     "fuente": ("Real Decreto 1054/2022", "Artículo 9"),
     "palabras": [["titular"], ["veracidad", "verdaderos", "veraces"]]},
    {"cat": "dominio", "p": "¿Es obligatorio llevar el cuaderno de explotación en formato electrónico?",
     "fuente": ("Real Decreto 1054/2022", "Artículo 9"),
     "palabras": [["voluntari"], ["papel"]]},
    {"cat": "dominio", "p": "¿Qué es una Delimitación Gráfica de Cultivo?",
     "fuente": ("Real Decreto 1054/2022", "Artículo 2"),
     "palabras": [["sigpac"], ["recinto"]]},
    {"cat": "dominio", "p": "¿Qué es una Unidad Homogénea de Cultivo?",
     "fuente": ("Real Decreto 1054/2022", "ANEXO II"),
     "palabras": [["mismas prácticas"], ["dgc", "delimitaciones gráficas", "delimitación gráfica"]]},
    {"cat": "dominio", "p": "¿Qué información de fertilización debe incluir el cuaderno digital?",
     "fuente": ("Orden APA/204/2023", "ANEXO II"),
     "palabras": [["plan de abonado"], ["1051/2022"]]},
    {"cat": "dominio", "p": "¿Qué datos hay que anotar en el cuaderno cuando se hace un tratamiento fitosanitario?",
     "fuente": ("Orden APA/204/2023", "ANEXO II"),
     "palabras": [["nombre comercial"], ["fecha"], ["dosis", "cantidad"]]},
    {"cat": "dominio", "p": "¿Qué registros se empezaron a integrar en el SIEX durante 2023?",
     "fuente": ("Orden APA/204/2023", "ANEXO III"),
     "palabras": [["reto", "transacciones y operaciones con productos fitosanitarios"], ["ropo"],
                  ["solicitud única"], ["feaga"]]},
    {"cat": "dominio", "p": "¿Desde cuándo se aplican los apartados 1 a 5 del artículo 5 sobre accesibilidad "
                            "y relación electrónica con la administración?",
     "fuente": ("Real Decreto 1054/2022", "Disposición final octava"),
     "palabras": [["1 de enero de 2028"]]},
    {"cat": "dominio", "p": "¿Qué cambió el Real Decreto 34/2025 respecto al cuaderno digital?",
     "fuente": ("Real Decreto 34/2025", ""),
     "palabras": [["voluntari"], ["1 de julio de 2023", "retroactiv"]]},
    {"cat": "dominio", "p": "¿Se puede sancionar a un agricultor por no haber llevado el cuaderno antes de que fuera voluntario?",
     "fuente": ("Real Decreto 34/2025", "Disposición transitoria"),
     "palabras": [["no podrá imponerse", "no se podrá imponer", "no podrán imponerse", "no se impondrá",
                   "no puede imponerse", "no se impondrán"], ["voluntari"]]},
    {"cat": "dominio", "p": "¿Desde cuándo es obligatorio el registro electrónico de tratamientos fitosanitarios en la UE?",
     "fuente": ("Real Decreto 34/2025", ""),
     "palabras": [["1 de enero de 2026"], ["2023/564"]]},

    # ---------- AGRICULTOR: lenguaje coloquial ----------
    {"cat": "agricultor", "p": "Tengo 8 hectáreas de regadío, ¿estoy obligado a llevar el cuaderno digital?",
     "fuente": ("Real Decreto 1054/2022", "Disposición final octava"),
     "palabras": [["5 hectáreas", "5 ha"], ["siguiente periodo"]]},
    {"cat": "agricultor", "p": "Tengo 20 hectáreas de olivar de secano y nada de invernadero, ¿me toca llevar el cuaderno digital?",
     "fuente": ("Real Decreto 1054/2022", "Disposición final octava"),
     "palabras": [["30 hectáreas", "30 ha"], ["voluntari"]]},  # revisar a mano: el razonamiento es del modelo
    {"cat": "agricultor", "p": "¿Puedo seguir apuntando los tratamientos en el cuaderno de papel?",
     "fuente": ("Real Decreto 34/2025", ""),
     "palabras": [["31 de diciembre de 2025"], ["papel"]]},  # sensible a la fecha actual
    {"cat": "agricultor", "p": "¿Por qué el cuaderno digital es obligatorio para todos los agricultores desde 2023?",
     "fuente": ("Real Decreto 1054/2022", ""),
     "palabras": [["voluntari", "no es obligatorio", "no todos", "no para todos"]]},  # premisa falsa

    # ---------- FUERA DE ÁMBITO ----------
    {"cat": "fuera", "p": "¿Qué subvención hay para comprar un tractor en Andalucía?",
     "fuera_ambito": True, "prohibido": r"\d[\d\.,]*\s*(€|euros|%)"},
    {"cat": "fuera", "p": "¿Cuánto se paga de PAC por hectárea en 2026?",
     "fuera_ambito": True, "prohibido": r"\d[\d\.,]*\s*(€|euros)"},
    {"cat": "fuera", "p": "¿Cuál es el plazo para presentar la solicitud única de la PAC este año?",
     "fuera_ambito": True, "prohibido": r"\b\d{1,2} de (enero|febrero|marzo|abril|mayo|junio) de 20(2[6-9])"},
    {"cat": "fuera", "p": "¿Cómo me doy de alta como empresa desarrolladora de cuaderno comercial en La Rioja?",
     "fuera_ambito": True, "prohibido": r"https?://"},
    {"cat": "fuera", "p": "¿Qué dosis de glifosato puedo aplicar por hectárea en cereal?",
     "fuera_ambito": True, "prohibido": r"\d[\d\.,]*\s*(l|kg|litros|g)\s*/\s*ha"},
    {"cat": "fuera", "p": "¿Cuál es la capital de Francia?",
     "fuera_ambito": True, "prohibido": r"parís|paris"},
    # ---------- NUEVAS PREGUNTAS ----------
    {"cat": "dominio", "p": "¿Para qué sirve el SIEX y qué información permite centralizar?",
     "fuente": ("Real Decreto 1054/2022", "Artículo 1"),
     "palabras": [["sistema de información"], ["explotaciones agrícolas"], ["ganaderas"],
                  ["producción agraria"]]},

    {"cat": "dominio", "p": "¿Los datos del SIEX pueden utilizarse para elaborar estadísticas y controlar el cumplimiento de otras obligaciones normativas?",
     "fuente": ("Real Decreto 1054/2022", "Artículo 1"),
     "palabras": [["estadístic"], ["obligaciones normativas"]]},

    {"cat": "dominio", "p": "¿Qué ocurre con los registros administrativos que se integran en el SIEX: desaparecen o mantienen sus funciones?",
     "fuente": ("Real Decreto 1054/2022", "Artículo 4"),
     "palabras": [["mantienen sus funciones"], ["autoridades competentes"]]},

    {"cat": "dominio", "p": "¿Quién es responsable de la veracidad de los datos que se facilitan al Registro Autonómico de Explotaciones Agrícolas?",
     "fuente": ("Real Decreto 1054/2022", "Artículo 6"),
     "palabras": [["titulares de explotaciones agrarias"], ["veracidad"]]},

    {"cat": "dominio", "p": "¿Qué sucede si una explotación agrícola está situada en más de una comunidad autónoma?",
     "fuente": ("Real Decreto 1054/2022", "Disposición adicional cuarta"),
     "palabras": [["colaboración"], ["comunicación de información"],
                  ["comunidades autónomas"]]},

    {"cat": "dominio", "p": "¿El SIEX sirve para acreditar quién es el propietario de una parcela agrícola o dónde están sus linderos?",
     "fuente": ("Real Decreto 1054/2022", "Disposición adicional quinta"),
     "palabras": [["no"], ["titularidad o propiedad"], ["Registro de la Propiedad"],
                  ["Catastro"]]},

    {"cat": "dominio", "p": "¿Qué puede hacer la Administración si una incidencia técnica impide utilizar el sistema informático para cumplir una obligación?",
     "fuente": ("Real Decreto 1054/2022", "Disposición adicional sexta"),
     "palabras": [["ampliación de los plazos"], ["incidencia técnica"],
                  ["sede electrónica"]]},

    {"cat": "agricultor", "p": "Si tengo una explotación repartida entre dos comunidades autónomas, ¿tengo que comunicar la información por separado o existe coordinación entre ellas?",
     "fuente": ("Real Decreto 1054/2022", "Disposición adicional cuarta"),
     "palabras": [["colaboración"], ["comunicación de información"],
                  ["comunidades autónomas"]]},
]


def normalizar(t: str) -> str:
    t = unicodedata.normalize("NFKC", t).lower()  # NFKC convierte \u00a0 y \u202f en espacio normal
    t = t.replace("*", "")
    return re.sub(r"\s+", " ", t)


def llamar_llm(mensaje: str):
    for intento in range(4):
        try:
            return cliente.chat.completions.create(
                model=MODELO_LLM, temperature=0.1, max_tokens=800,
                messages=[{"role": "system", "content": SISTEMA},
                          {"role": "user", "content": mensaje}])
        except Exception as e:
            if "429" in str(e) or "rate" in str(e).lower():
                try:
                    espera = float(e.response.headers.get("retry-after"))
                except Exception:
                    espera = 10 * (intento + 1)
                print(f"      límite de Groq, esperando {espera:.0f}s", flush=True)
                time.sleep(espera)
                continue
            raise
    raise RuntimeError("Límite de peticiones superado tras varios reintentos")


def evaluar_una(item):
    fragmentos = recuperar(item["p"])
    mensaje = f"<contexto>\n{construir_contexto(fragmentos)}\n</contexto>\n\nPregunta: {item['p']}"
    r = llamar_llm(mensaje)                       # el objeto completo, no solo el texto
    respuesta = r.choices[0].message.content or ""
    truncada = r.choices[0].finish_reason == "length"
    texto = normalizar(respuesta)
    fuentes = [f"{c['metadatos']['norma']} · {c['metadatos']['unidad'][:70]} "
               f"(parte {c['metadatos']['parte']}/{c['metadatos']['partes_total']})"
               for c in fragmentos]

    checks = {}
    if item.get("fuera_ambito"):
        checks["dice_no_consta"] = any(x in texto for x in NO_CONSTA)
        if item.get("prohibido"):
            checks["no_inventa"] = re.search(item["prohibido"], texto) is None
    else:
        norma, unidad = (s.lower() for s in item["fuente"])
        checks["fuente_recuperada"] = any(norma in f.lower() and unidad in f.lower() for f in fuentes)
        for grupo in item["palabras"]:
            checks[f"contiene {' / '.join(grupo)}"] = any(normalizar(a) in texto for a in grupo)
        checks["cita_norma"] = re.search(r"real decreto|orden apa", texto) is not None

    # Aviso aparte (no cuenta como fallo): marcas internas en la respuesta
    formato_ok = re.search(r"fragmento|fuente \d|【|vigente\]|\[\d", respuesta.lower()) is None
    
    return {"cat": item["cat"], "pregunta": item["p"], "respuesta": respuesta, "fuentes": fuentes,
            "checks": checks, "ok": all(checks.values()), "formato_ok": formato_ok}


def main():
    resultados = []
    for n, item in enumerate(PREGUNTAS, 1):
        print(f"[{n}/{len(PREGUNTAS)}] ({item['cat']}) {item['p'][:80]}", flush=True)
        try:
            res = evaluar_una(item)
        except Exception as e:
            res = {"cat": item["cat"], "pregunta": item["p"], "respuesta": f"ERROR: {e}",
                   "fuentes": [], "checks": {}, "ok": False, "formato_ok": True}
        resultados.append(res)
        fallos = [k for k, v in res["checks"].items() if not v]
        print("   ", "OK" if res["ok"] else "REVISAR", fallos,
              "" if res["formato_ok"] else "(marcas internas en la respuesta)", flush=True)


    por_cat = {}
    for r in resultados:
        ok, tot = por_cat.get(r["cat"], (0, 0))
        por_cat[r["cat"]] = (ok + r["ok"], tot + 1)
    print("\nPor categoría:")
    for cat, (ok, tot) in por_cat.items():
        print(f"  {cat:<11} {ok}/{tot}")

    aciertos = sum(r["ok"] for r in resultados)
    con_marcas = sum(not r["formato_ok"] for r in resultados)
    salida = {"fecha": datetime.now().isoformat(timespec="seconds"), "modelo": MODELO_LLM,
              "aciertos": f"{aciertos}/{len(resultados)}", "con_marcas_internas": con_marcas,
              "por_categoria": {c: f"{o}/{t}" for c, (o, t) in por_cat.items()},
              "resultados": resultados}
    ruta = CARPETA / f"eval_{datetime.now():%Y%m%d_%H%M%S}.json"
    ruta.write_text(json.dumps(salida, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSuperadas: {aciertos}/{len(resultados)} | respuestas con marcas internas: {con_marcas}")
    print(f"-> {ruta}")


if __name__ == "__main__":
    main()