"""Actualiza data/catalogo.json y data/precios.json con los datos más recientes de SEPA.

Fuente: release diaria de https://github.com/ignachor/sepita-comida_bebidas-dataset
(armada a partir del volcado oficial de SEPA / Precios Claros, CC BY 4.0).
data/base.json guarda nombres de otras fuentes (Carrefour, limpieza, etc.) que no cambian.
"""
import csv, io, json, re, sys, urllib.request

REL = "https://github.com/ignachor/sepita-comida_bebidas-dataset/releases/latest/download/"
CADENAS = [("Hipermercado Carrefour", "Carrefour"), ("COTO CICSA", "Coto"), ("Supermercados DIA", "Día"),
           ("Vea", "Vea"), ("La Anonima", "La Anónima"), ("SuperChangomas", "Changomas")]


SECCIONES = ["Frescos", "Almacén", "Desayuno y snacks", "Bebidas", "Limpieza", "Perfumería", "Bebés", "Mascotas", "Otros"]
POR_SUBCAT = {
    "Lácteos y huevos": 0, "Carnes, pescados y fiambres": 0, "Frutas y verduras": 0,
    "Pastas, arroz y cereales": 1,
    "Panificados y galletitas": 2, "Dulces, golosinas y snacks": 2, "Infusiones": 2,
    "Gaseosas y jugos": 3, "Aguas": 3, "Cervezas": 3, "Vinos y espumantes": 3, "Aperitivos y destilados": 3,
}
CLAVES = [  # (sección, palabras) para productos sin categoría de SEPA; gana la primera que coincide
    (7, r"\b(perro|gato|mascota|dog chow|cat chow|pedigree|whiskas|excellent|eukanuba|piedras sanit|arena sanit|purina)"),
    (6, r"\b(panal|panales|toallitas humedas|babysec|huggies|pampers|estrella baby|mamadera|chupete|bebe)"),
    (5, r"\b(desod\.? ?corp|shampoo|shamp|acondicionador|enjuague cap|crema de enjuague|desodorante (?!de amb)|antitransp|jabon de tocador|jabon tocador|"
        r"pasta dent|crema dent|cepillo dent|enjuague buc|toalla(s)? (fem|higien)|protector(es)? (diar|solar)|tampon|afeit|gillette|"
        r"maquinita|prestobarba|algodon|hisopo|colonia|perfume|tintura|coloracion|crema (corp|facial|de manos)|gel (de ducha|fijador|intimo)|"
        r"talco|preservativo|dove|rexona|axe|sedal|pantene|head & shoulders|colgate|oral-?b|plusbelle|suave|lux)\b"),
    (4, r"\b(inodoro|pato |detergente|lavandina|limpiador|limp\.|limpia|desinfect|jabon (liq|en polvo|para ropa|blanco)|suavizante|lavavaj|esponja|"
        r"rejilla|trapo|bolsa(s)? (de )?(residuo|consorcio)|papel higien|rollo de cocina|servilleta|insecticida|aromatizante|"
        r"desodorante de amb|quitamanchas|cera |virulana|virutex|fosforo|film|papel aluminio|cif|ayudin|mr\.? musculo|procenex|"
        r"skip|ala |magistral|glade|poett|raid|fuyi|off |higienol|elite|campanita)"),
]


def seccion(nombre, subcat=""):
    if subcat in POR_SUBCAT:
        return POR_SUBCAT[subcat]
    n = nombre.lower()
    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"), ("ñ", "n")):
        n = n.replace(a, b)
    for sec, pat in CLAVES:
        if re.search(pat, n):
            return sec
    return 8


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
            cat[e] = [n, p, seccion(n, r.get("subcategoria", ""))]
    if len(cat) < 10000:
        sys.exit(f"Muy pocos productos ({len(cat)}): no actualizo")

    with open("data/base.json", encoding="utf-8") as f:
        for e, n in json.load(f).items():
            if e not in cat:
                cat[e] = [n, 0, seccion(n)]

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

    if fecha:
        from historia import agregar
        agregar("-".join(reversed(fecha.split("/"))), precios)

    with open("data/catalogo.json", "w", encoding="utf-8") as f:
        json.dump(cat, f, ensure_ascii=False, separators=(",", ":"))
    with open("data/precios.json", "w", encoding="utf-8") as f:
        json.dump({"cadenas": [n for _, n in CADENAS], "secciones": SECCIONES, "fecha": fecha, "p": precios}, f,
                  ensure_ascii=False, separators=(",", ":"))
    print(f"catálogo {len(cat)} · precios {len(precios)} · fecha {fecha}")


if __name__ == "__main__":
    main()
