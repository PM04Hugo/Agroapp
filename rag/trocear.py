import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent
ORIGEN = BASE / "markdown_limpio"
SALIDA = BASE / "chunks.json"

MAX_CHARS = 2000
MAX_BLOQUE = 3500  
RE_BLOQUE = re.compile(r"^(Durante el \d{4} se integrar[^\n]*)$", re.MULTILINE)

RE_UNIDAD = re.compile(r"^(Artículo|Disposición|ANEXO)\b", re.IGNORECASE)
RE_CAPITULO = re.compile(r"^CAPÍTULO\b", re.IGNORECASE)
RE_SECCION = re.compile(r"^Sección\b", re.IGNORECASE)


def partir_en_bloques(texto: str):
    """Devuelve [(etiqueta, texto)]. Sin bloques por año: [("", texto)]."""
    marcas = list(RE_BLOQUE.finditer(texto))
    if not marcas:
        return [("", texto)]
    bloques = []
    intro = texto[:marcas[0].start()].strip()
    if intro:
        bloques.append(("", intro))
    for i, m in enumerate(marcas):
        fin = marcas[i + 1].start() if i + 1 < len(marcas) else len(texto)
        bloques.append((m.group(1).strip(), texto[m.end():fin].strip()))
    return bloques

def leer_front_matter(texto: str):
    m = re.match(r"\A---\n(.*?)\n---\n", texto, flags=re.DOTALL)
    meta = {}
    if m:
        for linea in m.group(1).splitlines():
            if ":" in linea:
                k, v = linea.split(":", 1)
                meta[k.strip()] = v.strip()
        texto = texto[m.end():]
    return meta, texto


def dividir_en_unidades(cuerpo: str):
    """Devuelve lista de dicts: capitulo, seccion, titulo, texto."""
    unidades = []
    capitulo = seccion = ""
    actual = {"capitulo": "", "seccion": "", "titulo": "Preámbulo", "lineas": []}
    ultimo_tipo = "preambulo"  # para fusionar subtítulos (CAPÍTULO I + nombre)

    def cerrar():
        texto = "\n".join(actual["lineas"]).strip()
        if texto:
            unidades.append({**actual, "texto": texto})

    for linea in cuerpo.splitlines():
        es_h2 = linea.startswith("## ")
        es_h3_unidad = linea.startswith("### ") and RE_UNIDAD.match(linea[4:].strip())
        if es_h2 or es_h3_unidad:
            titulo = linea.lstrip("#").strip()

            if RE_CAPITULO.match(titulo):
                cerrar()
                capitulo, seccion = titulo, ""
                actual = {"capitulo": capitulo, "seccion": "", "titulo": "", "lineas": []}
                ultimo_tipo = "capitulo"
            elif RE_SECCION.match(titulo):
                cerrar()
                seccion = titulo
                actual = {"capitulo": capitulo, "seccion": seccion, "titulo": "", "lineas": []}
                ultimo_tipo = "seccion"
            elif RE_UNIDAD.match(titulo):
                cerrar()
                es_anexo = titulo.upper().startswith("ANEXO")
                es_disposicion = titulo.upper().startswith("DISPOSICIÓN")
                if es_anexo or es_disposicion:
                    capitulo = seccion = ""
                actual = {"capitulo": capitulo, "seccion": seccion, "titulo": titulo, "lineas": []}
                ultimo_tipo = "anexo" if es_anexo else "unidad"
            else:
                # Subtítulo: "Disposiciones generales" (tras CAPÍTULO) o "Contenido mínimo..." (tras ANEXO)
                if ultimo_tipo == "capitulo":
                    capitulo = f"{capitulo}. {titulo}"
                    actual["capitulo"] = capitulo
                elif ultimo_tipo == "anexo" and not any(l.strip() for l in actual["lineas"]):
                    actual["titulo"] += f". {titulo}"
                else:
                    actual["lineas"].append(linea)
                ultimo_tipo = "subtitulo"
        elif linea.startswith("# "):
            continue  # títulos de portada (LEGISLACIÓN CONSOLIDADA, etc.)
        else: 
            actual["lineas"].append(linea)
            if linea.strip():
                ultimo_tipo = "texto"
    cerrar()
    for u in unidades:
        if not u["titulo"]:
            u["titulo"] = u["seccion"] or u["capitulo"]
    return unidades


def partir_parrafo_largo(parrafo: str, maximo: int):
    frases = re.split(r"(?<=[\.;:])\s+", parrafo)
    trozos, acum = [], ""
    for f in frases:
        if acum and len(acum) + len(f) + 1 > maximo:
            trozos.append(acum)
            acum = f
        else:
            acum = f"{acum} {f}".strip()
    if acum:
        trozos.append(acum)
    return trozos


def partir_texto(texto: str, maximo: int):
    if len(texto) <= maximo:
        return [texto]
    parrafos = []
    for p in re.split(r"\n\s*\n", texto):
        p = p.strip()
        if not p:
            continue
        parrafos.extend(partir_parrafo_largo(p, maximo) if len(p) > maximo else [p])
    trozos, acum = [], ""
    for p in parrafos:
        if acum and len(acum) + len(p) + 2 > maximo:
            trozos.append(acum)
            acum = p
        else:
            acum = f"{acum}\n\n{p}".strip()
    if acum:
        trozos.append(acum)
    return trozos


def main():
    chunks = []
    for archivo in sorted(ORIGEN.glob("*.md")):
        meta, cuerpo = leer_front_matter(archivo.read_text(encoding="utf-8"))
        norma = meta.get("norma", archivo.stem)
        for u_idx, u in enumerate(dividir_en_unidades(cuerpo)):
            trozos = []  # (etiqueta, texto)
            for etiqueta, cuerpo_bloque in partir_en_bloques(u["texto"]):
                limite = MAX_BLOQUE if etiqueta else MAX_CHARS
                for p in partir_texto(cuerpo_bloque, limite):
                    trozos.append((etiqueta, p))

            for i, (etiqueta, parte) in enumerate(trozos, 1):
                sufijo = f" (parte {i}/{len(trozos)})" if len(trozos) > 1 else ""
                contexto = " · ".join(x for x in [norma, u["capitulo"], u["seccion"],
                                                  u["titulo"], etiqueta.rstrip(":")] if x)
                m_anio = re.search(r"\d{4}", etiqueta)
                if m_anio:
                    contexto += (f" · Registros que se integran de oficio en el SIEX "
                                 f"en el año {m_anio.group(0)}")
                texto_chunk = f"{etiqueta}\n{parte}" if etiqueta else parte
                chunks.append({
                    "id": f"{archivo.stem}-{u_idx:03d}-{i}",
                    "texto": f"[{contexto}{sufijo}]\n{texto_chunk}",
                    "metadatos": {
                        "fuente": meta.get("fuente", archivo.name),
                        "norma": norma,
                        "rango": meta.get("rango", ""),
                        "vigente": meta.get("vigente", ""),
                        "capitulo": u["capitulo"],
                        "seccion": u["seccion"],
                        "unidad": u["titulo"],
                        "bloque": etiqueta,
                        "parte": i,
                        "partes_total": len(trozos),
                    },
                })
        print(f"OK {archivo.name}")

    with SALIDA.open("w", encoding="utf-8") as f:
        json.dump(chunks, f, ensure_ascii=False, indent=2)

    print(f"\nChunks generados: {len(chunks)} -> {SALIDA}")


if __name__ == "__main__":
    main()