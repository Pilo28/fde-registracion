from motor import Entrada, motor

CONSULTAS = [
    Entrada(consulta="¿Qué requisitos tengo que controlar en una compraventa?", codigo_acto="100"),
    Entrada(consulta="Me llegó un oficio de embargo, ¿qué tengo que controlar antes de anotarlo?"),
    Entrada(consulta="¿Cómo se cancela una hipoteca por escritura pública?", codigo_acto="311"),
    Entrada(consulta="tengo un documento que habla de usufructo pero también de una donación, no sé qué hago"),
    Entrada(consulta="¿Cuál es el horario de atención del registro y dónde se puede estacionar?"),
]

filas = []
for i, entrada in enumerate(CONSULTAS, start=1):
    r = motor(entrada)
    filas.append(r)
    print(
        f"| {i} | {entrada.consulta[:50]} | {'Sí' if r['ok'] else 'No'} | "
        f"{r['tokens']['entrada']} / {r['tokens']['salida']} | {r['costo_usd']:.6f} | {r['latencia_ms']} |"
    )

n = len(filas)
print(
    f"\nPromedios -> tokens: {sum(f['tokens']['entrada'] for f in filas) / n:.0f} / "
    f"{sum(f['tokens']['salida'] for f in filas) / n:.0f} | "
    f"costo: {sum(f['costo_usd'] for f in filas) / n:.6f} USD | "
    f"latencia: {sum(f['latencia_ms'] for f in filas) / n:.0f} ms | "
    f"validaron: {sum(f['ok'] for f in filas)}/{n}"
)
