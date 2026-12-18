import json

from motor import Entrada
from rag import responder

CONSULTAS = [
    ("¿El embargo admite inscripción provisional?", "inscriptor@rpba"),
    ("¿Cuál es el horario de atención de la delegación de Mar del Plata?", "inscriptor@rpba"),
]

for consulta, usuario in CONSULTAS:
    print(f"\nConsulta: {consulta} | usuario: {usuario}")
    print(json.dumps(responder(Entrada(consulta=consulta), usuario), ensure_ascii=False, indent=2))
