from evaluar import PREGUNTAS
from recuperador import recuperar

MODOS = ["denso", "bm25", "hibrido"]


def posicion(item, modo):
    norma, unidad = (s.lower() for s in item["fuente"])
    for i, c in enumerate(recuperar(item["p"], k=20, modo=modo), 1):
        m = c["metadatos"]
        if norma in m["norma"].lower() and unidad in m["unidad"].lower():
            return i
    return None


res = {m: {"top6": 0, "rr": 0.0, "n": 0} for m in MODOS}
print(f"{'#':<3}{'cat':<11}" + "".join(f"{m:<9}" for m in MODOS) + "pregunta")
for n, item in enumerate(PREGUNTAS, 1):
    if item.get("fuera_ambito"):
        continue
    pos = {m: posicion(item, m) for m in MODOS}
    for m, p in pos.items():
        res[m]["n"] += 1
        res[m]["top6"] += bool(p and p <= 6)
        res[m]["rr"] += 1 / p if p else 0
    print(f"{n:<3}{item.get('cat', ''):<11}" + "".join(f"{str(pos[m] or '>20'):<9}" for m in MODOS)
          + item["p"][:55])

print("\n           en top 6   posición media inversa (1 = siempre primero)")
for m, r in res.items():
    print(f"{m:<9}  {r['top6']}/{r['n']:<8} {r['rr'] / r['n']:.2f}")