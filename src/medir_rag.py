import json

from rag import RAIZ, buscar, ingestar

CONFIGURACIONES = [(150, 30), (400, 60)]
K = 5

preguntas = json.loads((RAIZ / "preguntas_prueba.json").read_text(encoding="utf-8"))
evaluables = [p for p in preguntas if p["documento"]]
resultados = {}

for tamano, solapamiento in CONFIGURACIONES:
    coleccion = ingestar(tamano=tamano, solapamiento=solapamiento)
    aciertos = 0
    print(f"\nConfiguración: {tamano} palabras, solapamiento {solapamiento} ({coleccion.count()} fragmentos)")
    for p in evaluables:
        documentos = [f["documento"] for f in buscar(p["pregunta"], p["usuario"], K, coleccion)]
        acierto = (p["documento"] in documentos) == p.get("visible", True)
        aciertos += acierto
        print(f"  {p['id']:>2} | {'acierta' if acierto else 'falla':<8} | esperado: {p['documento']} | top-{K}: {documentos}")
    resultados[(tamano, solapamiento)] = aciertos
    print(f"  Aciertos top-{K}: {aciertos} de {len(evaluables)}")

ganadora = max(resultados, key=resultados.get)
print(f"\nGanó: {ganadora[0]} palabras, solapamiento {ganadora[1]}")
