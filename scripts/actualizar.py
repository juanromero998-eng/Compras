"""Actualiza data/catalogo.json y data/precios.json con los datos más recientes de SEPA.

Fuente: release diaria de https://github.com/ignachor/sepita-comida_bebidas-dataset
(armada a partir del volcado oficial de SEPA / Precios Claros, CC BY 4.0).
data/base.json guarda nombres de otras fuentes (Carrefour, limpieza, etc.) que no cambian.
"""
import csv, io, json, re, sys, urllib.request

REL = "https://github.com/ignachor/sepita-comida_bebidas-dataset/releases/latest/download/"
CADENAS = [("Hipermercado Carrefour", "Carrefour"), ("COTO CICSA", "Coto"), ("Supermercados DIA", "Día"),
           ("Vea", "Vea"), ("La Anonima", "La Anónima"), ("SuperChangomas", "Changomas")]


def bajar(nombre):
    with urllib.request.urlopen(REL + nombre, timeout=120) as r:
        return r.read().decode("utf-8-sig")


def ean_ok(e):
    return re.fullmatch(r"\d{8,14}", e) and not e.startswith("00000") and not (len(e) == 13 and e[0] == "2")


def main():
    meta = json.loads(bajar("metadata.json"))
    fecha = meta.get("fuente_actualizada", "")[:10]
    fecha = "/".join(reversed(fecha.split("-"))) if fecha else ""

    cat = {}
    for r in csv.DictReader(io.StringIO(bajar("productos.csv"))):
        e = r["ean"].strip()
        if not ean_ok(e):
            continue
        n = (r.get("nombre_normalizado") or r.get("nombre") or "").strip()
        m = (r.get("marca_normalizada") or r.get("marca") or "").strip()
        if m and m.lower() not in n.lower():
            n += " " + m
        try:
            p = round(float(r.get("precio_mediano") or 0))
        except ValueError:
            p = 0
        if n:
            cat[e] = [n, p]
    if len(cat) < 10000:
        sys.exit(f"Muy pocos productos ({len(cat)}): no actualizo")

    with open("data/base.json", encoding="utf-8") as f:
        for e, n in json.load(f).items():
            cat.setdefault(e, [n, 0])

    idx = {k: i for i, (k, _) in enumerate(CADENAS)}
    precios = {}
    for r in csv.DictReader(io.StringIO(bajar("precios.csv"))):
        c, e = r["cadena"], r["ean"].strip()
        if c not in idx or not ean_ok(e):
            continue
        try:
            v = round(float(r["precio_promedio"]))
        except (ValueError, KeyError):
            continue
        if v > 0:
            precios.setdefault(e, [0] * len(CADENAS))[idx[c]] = v

    with open("data/catalogo.json", "w", encoding="utf-8") as f:
        json.dump(cat, f, ensure_ascii=False, separators=(",", ":"))
    with open("data/precios.json", "w", encoding="utf-8") as f:
        json.dump({"cadenas": [n for _, n in CADENAS], "fecha": fecha, "p": precios}, f,
                  ensure_ascii=False, separators=(",", ":"))
    print(f"catálogo {len(cat)} · precios {len(precios)} · fecha {fecha}")


if __name__ == "__main__":
    main()
