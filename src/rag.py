import json
import re
import unicodedata
from collections import Counter
from fnmatch import fnmatch
from pathlib import Path

import chromadb
from pypdf import PdfReader
from rank_bm25 import BM25Okapi

import motor
from motor import Categoria, Entrada, Salida
from prompt import CONSULTA_RAG, SISTEMA_RAG

RAIZ = Path(__file__).resolve().parent.parent
CARPETA_DOCS = RAIZ / "docs"
RUTA_DB = RAIZ / "chroma_db"
ROLES = ["inscriptor", "referente"]
USUARIOS = {"inscriptor@rpba": "inscriptor", "referente@rpba": "referente"}
TAMANO = 150
SOLAPAMIENTO = 30
PATRON_CODIGO = re.compile(r"c[óo]digo de acto:\s*(\d+)", re.IGNORECASE)
PATRON_SECCION = re.compile(r"^[A-ZÁÉÍÓÚÑ][^.:]{3,60}:$")
PATRON_INICIO = re.compile(r"^especie de derecho", re.IGNORECASE)
PATRON_RUIDO = re.compile(r"^(manual de registraci[óo]n\.?|\d+|p[áa]gina \| \d+)$|\.{5,}", re.IGNORECASE)


def normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", "_", texto.strip())


def leer_permisos(carpeta: Path) -> dict:
    ruta = carpeta / "permisos.json"
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}


def roles_de(nombre: str, permisos: dict) -> list[str]:
    for patron, roles in permisos.items():
        if fnmatch(nombre, patron):
            return roles
    return []


def lineas_pdf(ruta: Path) -> list[str]:
    paginas = [[l.strip() for l in (p.extract_text() or "").splitlines() if l.strip()] for p in PdfReader(ruta).pages]
    conteo = Counter(l for pagina in paginas for l in set(pagina))
    repetidas = {l for l, n in conteo.items() if len(paginas) > 3 and n > len(paginas) * 0.3}
    return [l for pagina in paginas for l in pagina if l not in repetidas and not PATRON_RUIDO.search(l)]


def bloques_pdf(ruta: Path) -> list[tuple[str, str, str]]:
    documento, seccion, bloques, inicio = normalizar(ruta.stem), "General", [], None
    for linea in lineas_pdf(ruta):
        if (PATRON_INICIO.match(linea) or linea.isupper()) and inicio is None:
            inicio = len(bloques)
        if inicio is not None and len(bloques) - inicio > 5:
            inicio = None
        codigo = PATRON_CODIGO.search(linea)
        if codigo:
            documento, seccion = f"Modulo{codigo.group(1)}", "General"
            if inicio is not None:
                bloques[inicio:] = [(documento, seccion, l) for _, _, l in bloques[inicio:]]
            inicio = None
        elif PATRON_SECCION.match(linea) and len(linea.split()) <= 8:
            seccion = linea.rstrip(":")
        bloques.append((documento, seccion, linea))
    return bloques


def bloques_texto(ruta: Path) -> list[tuple[str, str, str]]:
    documento, seccion, bloques = normalizar(ruta.stem), "General", []
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea:
            continue
        if linea.startswith("#"):
            linea = linea.lstrip("#").strip()
            seccion = linea
        bloques.append((documento, seccion, linea))
    return bloques


def fragmentar(bloques, tamano: int, solapamiento: int):
    por_documento: dict[str, list[tuple[str, str]]] = {}
    for documento, seccion, linea in bloques:
        por_documento.setdefault(documento, []).extend((palabra, seccion) for palabra in linea.split())
    paso = tamano - solapamiento
    for documento, palabras in por_documento.items():
        for n, inicio in enumerate(range(0, max(len(palabras) - solapamiento, 1), paso)):
            trozo = palabras[inicio:inicio + tamano]
            yield documento, trozo[0][1], n, " ".join(p for p, _ in trozo)


def nombre_coleccion(tamano: int, solapamiento: int) -> str:
    return f"registracion_{tamano}_{solapamiento}"


def ingestar(carpeta=CARPETA_DOCS, tamano=TAMANO, solapamiento=SOLAPAMIENTO, ruta_db=RUTA_DB):
    carpeta = Path(carpeta)
    permisos = leer_permisos(carpeta)
    cliente = chromadb.PersistentClient(path=str(ruta_db))
    nombre = nombre_coleccion(tamano, solapamiento)
    try:
        cliente.delete_collection(nombre)
    except Exception:
        pass
    coleccion = cliente.create_collection(nombre, metadata={"hnsw:space": "cosine"})

    ids, textos, metadatos = [], [], []
    for ruta in sorted(carpeta.rglob("*")):
        if ruta.suffix.lower() == ".pdf":
            bloques = bloques_pdf(ruta)
        elif ruta.suffix.lower() in (".md", ".txt"):
            bloques = bloques_texto(ruta)
        else:
            continue
        roles = roles_de(ruta.name, permisos)
        for documento, seccion, n, texto in fragmentar(bloques, tamano, solapamiento):
            ids.append(f"{documento}#{n}")
            textos.append(texto)
            metadatos.append({"documento": documento, "seccion": seccion, **{f"rol_{r}": r in roles for r in ROLES}})

    for i in range(0, len(ids), 500):
        coleccion.add(ids=ids[i:i + 500], documents=textos[i:i + 500], metadatas=metadatos[i:i + 500])
    return coleccion


def obtener_coleccion(tamano=TAMANO, solapamiento=SOLAPAMIENTO, ruta_db=RUTA_DB):
    return chromadb.PersistentClient(path=str(ruta_db)).get_collection(nombre_coleccion(tamano, solapamiento))


def tokenizar(texto: str) -> list[str]:
    return re.findall(r"\w+(?:[-/.]\w+)*", texto.lower())


def buscar_vectorial(consulta: str, usuario: str, k: int = 5, coleccion=None) -> list[dict]:
    rol = USUARIOS.get(usuario)
    if rol is None:
        return []
    coleccion = coleccion or obtener_coleccion()
    r = coleccion.query(query_texts=[consulta], n_results=k, where={f"rol_{rol}": True})
    return [
        {"documento": m["documento"], "seccion": m["seccion"], "fragmento_id": i, "texto": t, "puntaje": round(1 - d, 4)}
        for i, t, m, d in zip(r["ids"][0], r["documents"][0], r["metadatas"][0], r["distances"][0])
    ]


def buscar_lexica(consulta: str, usuario: str, k: int = 5, coleccion=None) -> list[dict]:
    rol = USUARIOS.get(usuario)
    if rol is None:
        return []
    coleccion = coleccion or obtener_coleccion()
    permitidos = coleccion.get(where={f"rol_{rol}": True})
    if not permitidos["ids"]:
        return []
    puntajes = BM25Okapi([tokenizar(t) for t in permitidos["documents"]]).get_scores(tokenizar(consulta))
    orden = sorted(range(len(puntajes)), key=lambda i: puntajes[i], reverse=True)[:k]
    return [
        {
            "documento": permitidos["metadatas"][i]["documento"],
            "seccion": permitidos["metadatas"][i]["seccion"],
            "fragmento_id": permitidos["ids"][i],
            "texto": permitidos["documents"][i],
            "puntaje": round(float(puntajes[i]), 4),
        }
        for i in orden
    ]


def buscar(consulta: str, usuario: str, k: int = 5, coleccion=None) -> list[dict]:
    if USUARIOS.get(usuario) is None:
        return []
    coleccion = coleccion or obtener_coleccion()
    candidatos = max(k * 4, 20)
    puntajes, fragmentos = {}, {}
    for lista in (buscar_vectorial(consulta, usuario, candidatos, coleccion), buscar_lexica(consulta, usuario, candidatos, coleccion)):
        for posicion, f in enumerate(lista, start=1):
            puntajes[f["fragmento_id"]] = puntajes.get(f["fragmento_id"], 0) + 1 / (60 + posicion)
            fragmentos.setdefault(f["fragmento_id"], f)
    orden = sorted(puntajes, key=puntajes.get, reverse=True)[:k]
    return [{**fragmentos[i], "puntaje": round(puntajes[i], 5)} for i in orden]


def responder(entrada: Entrada, usuario: str, k: int = 5, coleccion=None) -> dict:
    fragmentos = buscar(entrada.consulta, usuario, k, coleccion)
    fuentes = [{"documento": f["documento"], "seccion": f["seccion"], "fragmento_id": f["fragmento_id"]} for f in fragmentos]
    if not fragmentos:
        salida = Salida(categoria=Categoria.fuera_de_alcance, acto="sin evidencia", requisitos=[], requiere_humano=True, confianza=0)
        return {"ok": True, "salida": salida.model_dump(mode="json"), "fuentes": []}
    contexto = "\n\n".join(f"[{f['fragmento_id']}] {f['documento']} - {f['seccion']}\n{f['texto']}" for f in fragmentos)
    base = CONSULTA_RAG.format(contexto=contexto, consulta=entrada.consulta, codigo_acto=entrada.codigo_acto or "no informado")
    resultado = motor.generar(base, SISTEMA_RAG)
    if resultado["ok"] and not resultado["salida"]["requisitos"]:
        resultado["salida"]["requiere_humano"] = True
    return {**resultado, "fuentes": fuentes}
