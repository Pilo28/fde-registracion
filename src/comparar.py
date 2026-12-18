from rag import buscar, buscar_vectorial

CASOS = [
    ("criterio CI-03", "referente@rpba", "criterios_internos"),
    ("código de acto 712", "inscriptor@rpba", "Modulo712"),
    ("DTR 14/2016", "inscriptor@rpba", "Modulo38"),
    ("Ley 24.374", "inscriptor@rpba", "Modulo703"),
]

for consulta, usuario, esperado in CASOS:
    vectorial = [f["documento"] for f in buscar_vectorial(consulta, usuario, 3)]
    hibrida = [f["documento"] for f in buscar(consulta, usuario, 3)]
    print(f"\nConsulta: {consulta} | esperado: {esperado}")
    print(f"  Solo vectorial: {vectorial} -> {'acierta' if esperado in vectorial else 'falla'}")
    print(f"  Híbrida:        {hibrida} -> {'acierta' if esperado in hibrida else 'falla'}")
