from pathlib import Path
import pymupdf4llm
from markitdown import MarkItDown

BASE = Path(__file__).resolve().parent    
ORIGEN = BASE / "documentos"
DESTINO = BASE / "markdown"
DESTINO.mkdir(exist_ok=True)

md_converter = MarkItDown()

for archivo in ORIGEN.iterdir():
    salida = DESTINO / f"{archivo.stem}.md"
    try:
        if archivo.suffix.lower() == ".pdf":
            texto = pymupdf4llm.to_markdown(str(archivo))
        elif archivo.suffix.lower() in {".docx", ".xlsx", ".pptx", ".html"}:
            texto = md_converter.convert(str(archivo)).text_content
        else:
            continue

        # Metadatos al inicio (útiles para citar fuentes en el RAG)
        cabecera = f"---\nfuente: {archivo.name}\ntipo: {archivo.suffix[1:]}\n---\n\n"
        salida.write_text(cabecera + texto, encoding="utf-8")
        print(f"OK  {archivo.name}")
    except Exception as e:
        print(f"ERR {archivo.name}: {e}")