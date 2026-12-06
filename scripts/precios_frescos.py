"""Precios web de frescos sueltos (por kg o por unidad) en Carrefour y Jumbo (catálogos VTEX públicos).

data/frescos_precios.json = {"fecha": "AAAA-MM-DD", "cadenas": [...], "p": {id: [[precio, nombre encontrado] o null por cadena]}}
data/hist/frescos.json    = historial por día (mismo formato que data/hist/NN.json, con "c" = cadenas)
"""
import datetime, json, re, sys, unicodedata, urllib.parse, urllib.request
sys.path.insert(0, "scripts")
from historia import _poda

UA = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Mobile Safari/537.36"
TIENDAS = [("Carrefour", "https://www.carrefour.com.ar"), ("Jumbo", "https://www.jumbo.com.ar")]
EXCLUIR = re.compile(r"rostiz|al horno|congelad|licuad|cocid|rebozad|salsa|jugo|deshidrat|glasead|glaceado|lata|enlatad|en almibar|pure|"
                     r"mermelada|dulce|snack|helado|bebida|sabor|chips|pickles|escabeche|relleno|raviol|medallon|vegano|ahumad|"
                     r"en fetas|feteado|para mascota|al vacio|bombon|deshuesad|en polvo|en bolsa|bolsa|tipo casero|candelario|en rodajas|"
                     r"oferta|organic|orgánic|a la pizza|espa[nñ]ol|riojan|curad|seco|ahumad|relleno|arrollad|a la provenzal|marinad|saborizad", re.I)
OTRO_ANIMAL = {"Carne vacuna": r"cerdo|pollo|pavita|cordero", "Cerdo": r"novill|vacun|pollo", "Pollo": r"cerdo|novill"}
ENVASADO = re.compile(r"\b\d+([.,]\d+)?\s*(g|gr|grs|cc|ml|cm3|uni|un)\b\.?", re.I)


def norm(t):
    t = unicodedata.normalize("NFD", t.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def buscar(base, q, item):
    url = f"{base}/api/io/_v/api/intelligent-search/product_search/?count=8&query=" + urllib.parse.quote(q)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=25) as r:
        j = json.loads(r.read().decode("utf-8"))
    clave = norm(item["n"].split(" (")[0])
    primera = clave.split()[0]
    for p in j.get("products", []):
        nombre = p.get("productName", "")
        nn = norm(nombre)
        if not nn.startswith(primera) or EXCLUIR.search(nombre):
            continue
        if len(clave.split()) > 1 and not all(w in nn for w in clave.split() if len(w) > 2):
            continue
        oa = OTRO_ANIMAL.get(item.get("g"))
        if oa and re.search(oa, nn):
            continue
        if item.get("req") and not re.search(item["req"], nombre, re.I):
            continue
        if item["u"] == "u" and not item.get("req") and ENVASADO.search(nombre):
            continue
        for it in p.get("items", []):
            mu = (it.get("measurementUnit") or "").lower()
            if item["u"] == "kg" and mu != "kg":
                continue
            if item["u"] == "u" and mu == "kg":
                continue
            for s in it.get("sellers", []):
                o = s.get("commertialOffer") or {}
                pr = o.get("Price") or 0
                if pr > 0 and (o.get("AvailableQuantity") or 0) > 0:
                    return [round(pr), nombre.strip()]
    return None


def main():
    items = json.load(open("data/frescos.json", encoding="utf-8"))
    hoy = datetime.date.today().isoformat()
    out = {"fecha": hoy, "cadenas": [t for t, _ in TIENDAS], "p": {}}
    for it in items:
        fila = []
        for _, base in TIENDAS:
            q = it["n"].split(" (")[0] + (" x kg" if it["u"] == "kg" else "")
            try:
                fila.append(buscar(base, q, it))
            except Exception as e:
                print("error", it["n"], base, repr(e)[:80])
                fila.append(None)
        if any(fila):
            out["p"][it["id"]] = fila
        print(it["n"], "->", fila)
    if len(out["p"]) < 20:
        sys.exit(f"Muy pocos precios ({len(out['p'])}): no actualizo")
    json.dump(out, open("data/frescos_precios.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    # historial
    try:
        h = json.load(open("data/hist/frescos.json", encoding="utf-8"))
    except FileNotFoundError:
        h = {"c": out["cadenas"], "d": [], "p": {}}
    fechas = sorted(set(h["d"]) | {hoy})
    keep = _poda(fechas)
    viejo = {d: i for i, d in enumerate(h["d"])}
    p = {}
    for k in set(h["p"]) | set(out["p"]):
        serie = []
        for d in keep:
            if d == hoy:
                v = [x[0] if x else 0 for x in out["p"].get(k, [None, None])]
            else:
                i = viejo.get(d)
                v = h["p"].get(k, [])[i] if i is not None and k in h["p"] else 0
            serie.append(v or 0)
        if any(serie):
            p[k] = serie
    json.dump({"c": out["cadenas"], "d": keep, "p": p}, open("data/hist/frescos.json", "w", encoding="utf-8"), separators=(",", ":"))
    print(f"{len(out['p'])}/{len(items)} frescos con precio web")


if __name__ == "__main__":
    main()
