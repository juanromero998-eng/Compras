"""Busca la foto de cada producto (por EAN) en los catálogos públicos de las webs de supermercados (VTEX).

Guarda el link a la imagen en miniatura en data/fotos/NN.json (NN = 2 últimos dígitos del EAN):
  {"f": {ean: url}, "n": {ean: "AAAA-MM-DD"}}   # f = encontradas, n = no encontradas (se reintentan a los 30 días)
Procesa por tandas (MAX_POR_CORRIDA) para no sobrecargar las webs; primero los productos con precio.
"""
import concurrent.futures as cf
import datetime, json, os, re, sys, time, urllib.parse, urllib.request

TIENDAS = [  # Vea, Jumbo y Disco comparten catálogo (Cencosud); con Jumbo alcanza, Vea como respaldo
    "https://www.carrefour.com.ar",
    "https://www.jumbo.com.ar",
    "https://www.vea.com.ar",
]
DIR = "data/fotos"
MAX_POR_CORRIDA = int(os.environ.get("FOTOS_MAX", "5000"))
REINTENTO_DIAS = 30
UA = "Mozilla/5.0 (compatible; MisComprasApp/1.0; +https://miscompras-ar.github.io)"
ESTADO = {"consultas": 0, "errores": 0, "por_tienda": {}}


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def miniatura(url):
    # .../arquivos/ids/123456/nombre.jpg  ->  .../arquivos/ids/123456-300-auto/nombre.jpg
    return re.sub(r"/ids/(\d+)(?:-\d+-\d+)?/", r"/ids/\1-300-auto/", url, count=1)


def buscar(ean):
    for t in TIENDAS:
        url = f"{t}/api/catalog_system/pub/products/search?fq=alternateIds_Ean:{urllib.parse.quote(ean)}"
        try:
            ESTADO["consultas"] += 1
            data = get_json(url)
        except Exception:
            ESTADO["errores"] += 1
            continue
        for prod in data or []:
            for it in prod.get("items", []):
                if it.get("ean") and it["ean"].lstrip("0") != ean.lstrip("0"):
                    continue
                for im in it.get("images", []):
                    u = im.get("imageUrl", "")
                    if u.startswith("https://"):
                        ESTADO["por_tienda"][t] = ESTADO["por_tienda"].get(t, 0) + 1
                        return miniatura(u)
        time.sleep(0.05)
    return ""


def cargar(n):
    try:
        with open(f"{DIR}/{n:02d}.json", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"f": {}, "n": {}}


def main():
    os.makedirs(DIR, exist_ok=True)
    hoy = datetime.date.today()
    with open("data/catalogo.json", encoding="utf-8") as f:
        cat = json.load(f)
    with open("data/precios.json", encoding="utf-8") as f:
        con_precio = set(json.load(f)["p"])
    shards = {n: cargar(n) for n in range(100)}

    def pendiente(e):
        s = shards[int(e[-2:])]
        if e in s["f"]:
            return False
        d = s["n"].get(e)
        return not d or (hoy - datetime.date.fromisoformat(d)).days >= REINTENTO_DIAS

    eans = [e for e in cat if re.fullmatch(r"\d{8,14}", e)]
    eans.sort(key=lambda e: (e not in con_precio, not e.startswith("779"), e))
    cola = [e for e in eans if pendiente(e)][:MAX_POR_CORRIDA]
    print(f"Pendientes en esta corrida: {len(cola)}")

    encontradas = 0
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        for e, url in zip(cola, ex.map(buscar, cola)):
            s = shards[int(e[-2:])]
            if url:
                s["f"][e] = url
                s["n"].pop(e, None)
                encontradas += 1
            else:
                s["n"][e] = hoy.isoformat()

    for n, s in shards.items():
        with open(f"{DIR}/{n:02d}.json", "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, separators=(",", ":"))
    total_f = sum(len(s["f"]) for s in shards.values())
    ESTADO.update({"fecha": hoy.isoformat(), "procesados": len(cola), "encontradas": encontradas, "total_con_foto": total_f})
    with open(f"{DIR}/_estado.json", "w", encoding="utf-8") as f:
        json.dump(ESTADO, f, ensure_ascii=False, indent=1)
    print(json.dumps(ESTADO, ensure_ascii=False))
    if len(cola) and ESTADO["errores"] >= ESTADO["consultas"] * 0.9:
        sys.exit("Casi todas las consultas fallaron: revisar si las webs bloquean o cambiaron")


if __name__ == "__main__":
    main()
