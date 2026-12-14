import sys
from recuperador import recuperar

p = " ".join(sys.argv[1:])
for modo in ("denso", "bm25", "hibrido"):
    print(f"\n== {modo}")
    for i, c in enumerate(recuperar(p, k=10, modo=modo), 1):
        m = c["metadatos"]
        print(f"{i:>2} {m['norma']} · {m['unidad'][:45]} · {m.get('bloque', '')} (parte {m['parte']}/{m['partes_total']})")