"""Precios ONLINE de todo el catálogo de las webs de supermercados (VTEX), recorriendo categoría por categoría.

Salida:
  data/online/NN.json   (NN = 2 últimos dígitos del EAN)
    {"c": [cadenas], "f": "AAAA-MM-DD", "p": {ean: [ [precio, precio_lista, "promo", "link"] | 0 , ... ]}}
  data/online/index.json  {"c": [...], "f": ..., "n": {cadena: productos}}
También:
  - suma al catálogo los EAN que no estaban (nombre + sección)
  - completa fotos que faltaban en data/fotos/NN.json
  - agrega el precio online al historial (data/hist) con prefijo "web " en el nombre de la cadena
Variables: ONLINE_MAX_CAT (límite de categorías por súper, para pruebas), ONLINE_SOLO (lista de cadenas).
"""
import concurrent.futures as cf
import datetime, json, os, re, sys, threading, time, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(__file__))

SUPERS = {
    "Carrefour": "https://www.carrefour.com.ar",
    "Jumbo": "https://www.jumbo.com.ar",
    "Disco": "https://www.disco.com.ar",
    "Vea": "https://www.vea.com.ar",
    "ChangoMâs": "https://www.masonline.com.ar",
    "Día": "https://diaonline.supermercadosdia.com.ar",
    "Toledo": "https://www.toledodigital.com.ar",
    "Josimar": "https://www.josimar.com.ar",
}
UA = "Mozilla/5.0 (compatible; MisComprasApp/1.0; +https://miscompras-ar.github.io)"
MAX_CAT = int(os.environ.get("ONLINE_MAX_CAT", "0"))
SOLO = [x.strip() for x in os.environ.get("ONLINE_SOLO", "").split(",") if x.strip()]
OUT = "data/online"
HOY = datetime.date.today().isoformat()
PASO = 50
NO_ALIMENTOS = re.compile(r"electro|tecnolog|televis|celular|inform[aá]tic|bazar|hogar|muebl|jard[ií]n|ferreter|automotor|"
                          r"textil|indumentaria|ropa|calzado|juguet|deporte|camping|librer|colchon|bicicl|aire libre|herramient", re.I)


def get_json(url, intentos=3):
    for k in range(intentos):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                return None
            time.sleep(1.5 * (k + 1))
        except Exception:
            time.sleep(1.5 * (k + 1))
    return None


def hojas(base):
    arbol = get_json(base + "/api/catalog_system/pub/category/tree/3") or []
    out = []

    def rec(n, camino, nombre):
        camino = camino + [str(n["id"])]
        nombre = nombre + [n.get("name", "")]
        if NO_ALIMENTOS.search(nombre[0] or ""):
            return
        if n.get("children"):
            for h in n["children"]:
                rec(h, camino, nombre)
        else:
            out.append(("/".join(camino), " > ".join(nombre)))

    for n in arbol:
        rec(n, [], [])
    return out


def promo_txt(of, precio, lista):
    t = []
    for k in ("PromotionTeasers", "Teasers"):
        for x in of.get(k) or []:
            n = x.get("Name") or x.get("<Name>k__BackingField") or ""
            m = re.search(r"(\d\s*x\s*\d|\d+\s*%|2(?:do|da)\b[^,;]{0,18}|segund[oa][^,;]{0,18}|llev[aá]\s*\d[^,;]{0,12})", n, re.I)
            if m:
                t.append(re.sub(r"\s+", " ", m.group(1)).strip())
    t = [("-" + x if re.fullmatch(r"\d+\s*%", x) else x) for x in t]
    if not t and lista and precio * 1.02 < lista < precio * 3:
        t.append(f"-{round((1 - precio / lista) * 100)}%")
    return (t[0] if t else "")[:24]


def miniatura(url):
    return re.sub(r"/ids/(\d+)(?:-\d+-\d+)?/", r"/ids/\1-300-auto/", url or "", count=1)


def bajar(nombre, base):
    cats = hojas(base)
    if MAX_CAT:
        cats = cats[:MAX_CAT]
    res, lock, cons = {}, threading.Lock(), [0]

    def cat(c):
        ruta, _ = c
        desde = 0
        while desde < 2500:
            url = f"{base}/api/catalog_system/pub/products/search?fq=C:/{ruta}/&_from={desde}&_to={desde + PASO - 1}"
            data = get_json(url)
            cons[0] += 1
            if not data:
                break
            for p in data:
                for it in p.get("items") or []:
                    ean = re.sub(r"\D", "", str(it.get("ean") or ""))
                    if not (8 <= len(ean) <= 14):
                        continue
                    sel = (it.get("sellers") or [{}])[0]
                    of = sel.get("commertialOffer") or {}
                    precio = float(of.get("Price") or 0)
                    if precio <= 0 or not of.get("AvailableQuantity", 1):
                        continue
                    lista = float(of.get("ListPrice") or 0)
                    img = ((it.get("images") or [{}])[0]).get("imageUrl") or ""
                    with lock:
                        res[ean] = {
                            "v": round(precio), "l": round(lista) if precio * 1.02 < lista < precio * 3 else 0,
                            "pr": promo_txt(of, precio, lista), "u": p.get("linkText") or "",
                            "n": (p.get("productName") or it.get("name") or "").strip(),
                            "m": (p.get("brand") or "").strip(), "img": miniatura(img),
                        }
            if len(data) < PASO:
                break
            desde += PASO

    with cf.ThreadPoolExecutor(6) as ex:
        list(ex.map(cat, cats))
    print(f"{nombre}: {len(cats)} categorías, {cons[0]} consultas, {len(res)} productos", flush=True)
    return res


def main():
    supers = {k: v for k, v in SUPERS.items() if not SOLO or k in SOLO}
    todo = {}
    with cf.ThreadPoolExecutor(len(supers)) as ex:
        fut = {ex.submit(bajar, n, b): n for n, b in supers.items()}
        for f in cf.as_completed(fut):
            try:
                todo[fut[f]] = f.result()
            except Exception as e:
                print("falló", fut[f], e)
    cad = [c for c in supers if todo.get(c)]
    if not cad:
        sys.exit("No se pudo bajar ninguna web")
    eans = set()
    for c in cad:
        eans |= set(todo[c])
    os.makedirs(OUT, exist_ok=True)
    shards = {}
    for e in eans:
        fila = []
        for c in cad:
            x = todo[c].get(e)
            fila.append([x["v"], x["l"], x["pr"], x["u"]] if x else 0)
        shards.setdefault(e[-2:], {})[e] = fila
    for k in [f"{i:02d}" for i in range(100)]:
        json.dump({"c": cad, "f": HOY, "p": shards.get(k, {})}, open(f"{OUT}/{k}.json", "w"), ensure_ascii=False, separators=(",", ":"))
    json.dump({"c": cad, "f": HOY, "n": {c: len(todo[c]) for c in cad}, "total": len(eans)},
              open(f"{OUT}/index.json", "w"), ensure_ascii=False, separators=(",", ":"))
    print("online:", len(eans), "EAN")

    # catálogo: sumar los que faltan
    try:
        from actualizar import seccion, SECCIONES
        from sepa import bonito
        cp = "data/catalogo.json"
        cat = json.load(open(cp)) if os.path.exists(cp) else {}
        nuevos = 0
        for e in eans:
            if e in cat or "0" + e in cat or e.lstrip("0") in cat:
                continue
            x = next(todo[c][e] for c in cad if e in todo[c])
            nom = bonito(x["n"], x["m"]) if x["n"] else ""
            if not nom:
                continue
            vs = sorted(todo[c][e]["v"] for c in cad if e in todo[c])
            cat[e] = [nom, vs[len(vs) // 2], seccion(nom + " " + x["m"])]
            nuevos += 1
        json.dump(cat, open(cp, "w"), ensure_ascii=False, separators=(",", ":"))
        print("catálogo: +", nuevos)
    except Exception as ex:
        print("catálogo: no se pudo actualizar", ex)

    # fotos que faltaban
    try:
        n = 0
        porshard = {}
        for c in cad:
            for e, x in todo[c].items():
                if x["img"]:
                    porshard.setdefault(e[-2:], {}).setdefault(e, x["img"])
        for k, d in porshard.items():
            fp = f"data/fotos/{k}.json"
            j = json.load(open(fp)) if os.path.exists(fp) else {"f": {}, "n": {}}
            for e, u in d.items():
                if e not in j["f"]:
                    j["f"][e] = u
                    j["n"].pop(e, None)
                    n += 1
            os.makedirs("data/fotos", exist_ok=True)
            json.dump(j, open(fp, "w"), ensure_ascii=False, separators=(",", ":"))
        print("fotos: +", n)
    except Exception as ex:
        print("fotos: no se pudo", ex)

    # historial
    try:
        from historia import agregar
        hc = ["web " + c for c in cad]
        agregar(HOY, {e: [(todo[c][e]["v"] if e in todo[c] else 0) for c in cad] for e in eans}, hc)
        print("historial: ok")
    except Exception as ex:
        print("historial: no se pudo", ex)


if __name__ == "__main__":
    main()
