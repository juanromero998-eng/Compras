"""Historial de precios por cadena, partido en 100 archivos según los 2 últimos dígitos del EAN.

data/hist/NN.json = {"d": [fechas ISO], "p": {ean: [[precio por cadena] o 0 si ese día no hubo dato, ...]}}
Se guarda un punto por día los últimos 60 días y, más atrás, uno por semana (el último de cada semana).
"""
import json, os, datetime

DIR = "data/hist"


def _carga(n):
    try:
        with open(f"{DIR}/{n:02d}.json", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"d": [], "p": {}}


def _poda(fechas):
    hoy = datetime.date.fromisoformat(max(fechas))
    keep, semanas = set(), {}
    for d in fechas:
        f = datetime.date.fromisoformat(d)
        if (hoy - f).days <= 60:
            keep.add(d)
        else:
            k = f.isocalendar()[:2]
            if d > semanas.get(k, ""):
                semanas[k] = d
    return sorted(keep | set(semanas.values()))


def agregar(fecha, precios):
    """precios: {ean: [precio por cadena]}. Reemplaza el día si ya estaba."""
    os.makedirs(DIR, exist_ok=True)
    grupos = {}
    for e, a in precios.items():
        grupos.setdefault(int(e[-2:]), {})[e] = a
    for n in range(100):
        h = _carga(n)
        nuevos = grupos.get(n, {})
        fechas = sorted(set(h["d"]) | {fecha})
        viejo = {d: i for i, d in enumerate(h["d"])}
        keep = _poda(fechas)
        p = {}
        for e in set(h["p"]) | set(nuevos):
            serie = []
            for d in keep:
                if d == fecha:
                    v = nuevos.get(e, 0)
                else:
                    i = viejo.get(d)
                    v = h["p"].get(e, [])[i] if i is not None and e in h["p"] else 0
                serie.append(v or 0)
            if any(serie):
                p[e] = serie
        with open(f"{DIR}/{n:02d}.json", "w", encoding="utf-8") as f:
            json.dump({"d": keep, "p": p}, f, separators=(",", ":"))
