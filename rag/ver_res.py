import json
from pathlib import Path

carpeta = Path(__file__).resolve().parent / "evaluaciones"
ultimo = sorted(carpeta.glob("eval_*.json"))[-1]
datos = json.loads(ultimo.read_text(encoding="utf-8"))
print(ultimo.name, datos["aciertos"], "\n")

for r in datos["resultados"]:
    if r["ok"]:
        continue
    print("=" * 80)
    print("PREGUNTA:", r["pregunta"])
    print("FALLAN:", [k for k, v in r["checks"].items() if not v])
    print("\nRESPUESTA:\n", r["respuesta"])
    print("\nFUENTES:")
    for f in r["fuentes"]:
        print("  -", f)