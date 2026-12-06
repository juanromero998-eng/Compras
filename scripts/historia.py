"""Historial de precios por cadena, partido en 100 archivos según los 2 últimos dígitos del EAN.

data/hist/NN.json = {"c": [cadenas], "d": [fechas ISO], "p": {ean: [[precio por cadena, en el orden de "c"] o 0 si ese día no hubo dato, ...]}}
Se guarda un punto por día los últimos 60 días y, más atrás, uno por semana (el último de cada semana).
Si cambia la lista de cadenas, los datos viejos se reacomodan por nombre.
"""
import datetime, json, os

DIR = "data/hist"
VIEJAS = ["Carrefour", "Coto", "Día", "Vea", "La Anónima", "ChangoMâs"]   # orden de los archivos sin "c"
ALIAS = {"Changomas": "ChangoMâs"}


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


def agregar(fecha, precios, cadenas=None):
    """precios: {ean: [precio por cadena]} en el orden de `cadenas`. Reemplaza ese día solo para esas cadenas; las demás columnas se conservan."""
    cadenas = cadenas or VIEJAS
    os.makedirs(DIR, exist_ok=True)
    grupos = {}
    for e, a in precios.items():
        grupos.setdefault(int(e[-2:]), {})[e] = a
    for n in range(100):
        h = _carga(n)
        viejas = [ALIAS.get(c, c) for c in h.get("c", VIEJAS)]
        # se suman columnas, nunca se pierden: así SEPA y precios web conviven en el mismo archivo
        final = (viejas + [c for c in cadenas if c not in viejas]) if h["p"] else list(cadenas)
        remap = [viejas.index(c) if c in viejas else -1 for c in final]
        pos = [final.index(c) for c in cadenas]
        nuevos = grupos.get(n, {})
        fechas = sorted(set(h["d"]) | {fecha})
        viejo = {d: i for i, d in enumerate(h["d"])}
        keep = _poda(fechas)
        p = {}
        for e in set(h["p"]) | set(nuevos):
            serie = []
            for d in keep:
                i = viejo.get(d)
                a = h["p"][e][i] if i is not None and e in h["p"] else 0
                v = [a[j] if j >= 0 and j < len(a) else 0 for j in remap] if a else [0] * len(final)
                if d == fecha:  # el día se reemplaza solo en las cadenas que trae esta carga
                    nv = nuevos.get(e, 0) or [0] * len(cadenas)
                    for k, j in enumerate(pos):
                        v[j] = nv[k] if k < len(nv) else 0
                serie.append(v if v and any(v) else 0)
            if any(serie):
                p[e] = serie
        with open(f"{DIR}/{n:02d}.json", "w", encoding="utf-8") as f:
            json.dump({"c": final, "d": keep, "p": p}, f, separators=(",", ":"))
