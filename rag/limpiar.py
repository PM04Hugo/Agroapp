import re
from pathlib import Path

BASE = Path(__file__).resolve().parent
ORIGEN = BASE / "markdown"
DESTINO = BASE / "markdown_limpio"
DESTINO.mkdir(exist_ok=True)


def limpiar_comun(texto: str) -> str:
    # 1. Basura de página (consolidados)
    texto = re.sub(r"^Página \d+\s*$", "", texto, flags=re.MULTILINE)
    texto = re.sub(r"^BOLETÍN OFICIAL DEL ESTADO LEGISLACIÓN CONSOLIDADA\s*$", "", texto, flags=re.MULTILINE)
    texto = re.sub(r"^Este (documento es de carácter informativo|texto consolidado no tiene valor jurídico).*$",
                   "", texto, flags=re.MULTILINE)

    # Basura de página (BOE original)
    texto = re.sub(r"^\*\*BOLETÍN OFICIAL DEL ESTADO\*\*\s*$", "", texto, flags=re.MULTILINE)
    texto = re.sub(r"^\*\*Núm\. \d+\*\*\s*$", "", texto, flags=re.MULTILINE)
    texto = re.sub(r"^\*\*(Lunes|Martes|Miércoles|Jueves|Viernes|Sábado|Domingo) \d+ de \w+ de \d{4}\*\*\s*$",
                   "", texto, flags=re.MULTILINE)
    texto = re.sub(r"^\*\*Sec\. [IVX]+\.\s+Pág\. \d+\*\*\s*$", "", texto, flags=re.MULTILINE)
    texto = re.sub(r"^\*\*https://www\.boe\.es\*\*\s*$", "", texto, flags=re.MULTILINE)
    texto = re.sub(r"^\*\*D\. L\.:.*$", "", texto, flags=re.MULTILINE)

    # Índice
    texto = re.sub(r"# ÍNDICE.*?(?=# TEXTO CONSOLIDADO)", "", texto, flags=re.DOTALL)

    # 2. Títulos
    def limpiar_titulo(m):
        t = m.group(2).replace("**", "").replace("_", "")
        return f"{m.group(1)} {t.strip()}"
    texto = re.sub(r"^(#{1,6})\s+(.+)$", limpiar_titulo, texto, flags=re.MULTILINE)

    def a_encabezado(m):
        t = (m.group(1) + " " + m.group(2)).replace("**", "").replace("_", "")
        return "## " + re.sub(r"\s+", " ", t).strip()
    texto = re.sub(r"^\*\*((?:Artículo|Disposición)[^*]*)\*\*\s*_?(.*?)_?\s*$",
                   a_encabezado, texto, flags=re.MULTILINE)
    texto = re.sub(r"^_((?:I|II|III|IV)\.\s[^_]+)_\s*$", r"### \1", texto, flags=re.MULTILINE)

    

    # 4. Viñetas rotas
    texto = re.sub(r"^- (?=«|[a-zñáéíóú])", "", texto, flags=re.MULTILINE)

    # 5. Unir párrafos cortados por salto de página
    texto = re.sub(r"([^\.\:\;\n\|])[ \t]*\n\n+(?=[a-zñáéíóú«(])", r"\1 ", texto)

    # 6. Dobles espacios dentro de frases (después del paso 3)
    texto = re.sub(r"(?<=\S)  +(?=\S)", " ", texto)
    
    # 3. Separar apartados a), b), c)... y 1.º, 2.º pegados en una línea
    texto = re.sub(r"(?<=[\.;:»])[ \t]+(?=(?:[a-zñ]\)|\d+\.º)\s+[A-ZÁÉÍÓÚ(«*])", "\n\n", texto)

    # 7. Línea en blanco tras encabezados y saltos
    texto = re.sub(r"^(##[^\n]+)\n(?=\S)", r"\1\n\n", texto, flags=re.MULTILINE)
    texto = re.sub(r"-\n(\w)", r"\1", texto)
    texto = re.sub(r"[ \t]+\n", "\n", texto)
    texto = re.sub(r"\n{3,}", "\n\n", texto)
    
    
    # 8. Casos específicos
    texto = texto.replace("**(Suprimido)**", "(Suprimido)")

    # Separar apartados tras ";" o tras "(Suprimido)", con letra en minúscula
    texto = re.sub(r"(?<=[;\)])[ \t]+(?=[a-zñ]\)\s)", "\n\n", texto)

    # Unir líneas cortadas cuando la anterior acaba en palabra de enlace
    texto = re.sub(r"\b(de|del|por|y|en|la|el|los|las|con|para|base de datos|Asociaciones de)[ \t]*\n\n+(?=\S)",
                   r"\1 ", texto)
    
    texto = re.sub(r"^## (\d+\. )", r"\1", texto, flags=re.MULTILINE)
    texto = re.sub(r"^## ((?:I|II|III|IV)\. )", r"### \1", texto, flags=re.MULTILINE)
    
    return texto.strip() + "\n"


def anadir_meta(texto: str, nombre: str) -> str:
    cuerpo = re.sub(r"\A-{2,3}\s*fuente:.*?\n---\n", "", texto, count=1, flags=re.DOTALL)
    lineas = ["---", f"fuente: {nombre}.pdf", "tipo: pdf"]
    if nombre in META:
        lineas.append(META[nombre])
    lineas.append("---")
    return "\n".join(lineas) + "\n\n" + cuerpo.lstrip()

META = {
    "BOE-A-2022-23054-consolidado": "norma: Real Decreto 1054/2022\nrango: consolidado\nvigente: true",
    "BOE-A-2023-5699-consolidado":  "norma: Orden APA/204/2023\nrango: consolidado\nvigente: true",
    "BOE-A-2025-998":               "norma: Real Decreto 34/2025\nrango: modificacion\nvigente: false",
}


for archivo in ORIGEN.glob("*.md"):
    texto = archivo.read_text(encoding="utf-8")
    resultado = anadir_meta(limpiar_comun(texto), archivo.stem)
    (DESTINO / archivo.name).write_text(resultado, encoding="utf-8")
    print(f"Limpio: {archivo.name}")