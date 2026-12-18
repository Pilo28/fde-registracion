import json
from collections import Counter

from rag import ingestar

coleccion = ingestar()
datos = coleccion.get(include=["metadatas"])
documentos = Counter(m["documento"] for m in datos["metadatas"])

print(f"Colección: {coleccion.name}")
print(f"Fragmentos: {coleccion.count()} | Documentos: {len(documentos)}")
for documento, cantidad in sorted(documentos.items()):
    print(f"  {documento}: {cantidad} fragmentos")

for documento in ("Modulo100", "criterios_internos"):
    ejemplo = coleccion.get(where={"documento": documento}, limit=1, include=["metadatas", "documents"])
    if ejemplo["ids"]:
        print(f"\nEjemplo de fragmento ({documento}):")
        print(json.dumps({"fragmento_id": ejemplo["ids"][0], "metadatos": ejemplo["metadatas"][0],
                          "texto": ejemplo["documents"][0][:200]}, ensure_ascii=False, indent=2))
