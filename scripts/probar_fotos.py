import json, urllib.request
UA = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/126 Mobile Safari/537.36"
def get(u, t=30):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/json"}), timeout=t) as r:
        return r.status, r.read(400000).decode("utf-8", "replace")
out = {}
for u in ["https://datos.produccion.gob.ar/api/3/action/package_show?id=sepa-precios", "https://datos.gob.ar/api/3/action/package_show?id=produccion-precios-claros---base-sepa"]:
    try:
        st, b = get(u)
        j = json.loads(b); res = j["result"]["resources"]
        out[u] = {"status": st, "n": len(res), "ultimos": [(x.get("name"), x.get("last_modified"), x.get("url")) for x in sorted(res, key=lambda x: x.get("last_modified") or "")[-3:]]}
        last = sorted(res, key=lambda x: x.get("last_modified") or "")[-1]["url"]
        req = urllib.request.Request(last, headers={"User-Agent": UA, "Range": "bytes=0-1000"})
        with urllib.request.urlopen(req, timeout=30) as r: out[u]["zip"] = [r.status, r.headers.get("content-length"), r.headers.get("content-range")]
    except Exception as e:
        out[u] = repr(e)[:200]
chains = {"Carrefour": "www.carrefour.com.ar", "Jumbo": "www.jumbo.com.ar", "Vea": "www.vea.com.ar", "Disco": "www.disco.com.ar",
          "ChangoMâs": "www.masonline.com.ar", "Día": "diaonline.supermercadosdia.com.ar", "Hiper Libertad": "www.hiperlibertad.com.ar",
          "Makro": "www.makro.com.ar", "Toledo": "www.toledodigital.com.ar", "Cooperativa Obrera": "www.lacoopeencasa.coop",
          "La Anónima": "www.laanonimaonline.com", "Coto": "www.cotodigital.com.ar", "Josimar": "www.josimar.com.ar", "Vital": "www.vital.com.ar",
          "Diarco": "www.diarco.com.ar", "Maxiconsumo": "maxiconsumo.com", "Átomo": "atomoconviene.com", "El Abastecedor": "www.elabastecedor.com.ar"}
for n, h in chains.items():
    r = {}
    try:
        st, b = get(f"https://{h}/api/catalog_system/pub/products/search?fq=alternateIds_Ean:7790040144095", 20)
        j = json.loads(b); r["ean"] = [st, len(j)] + ([j[0]["productName"], j[0]["items"][0]["sellers"][0]["commertialOffer"]["Price"]] if j else [])
    except Exception as e:
        r["ean"] = repr(e)[:90]
    try:
        st, b = get(f"https://{h}/api/catalog_system/pub/category/tree/1", 20)
        j = json.loads(b); r["cats"] = [st, len(j), [c["name"] for c in j][:8]]
    except Exception as e:
        r["cats"] = repr(e)[:90]
    try:
        st, b = get(f"https://{h}/api/catalog_system/pub/products/search?_from=0&_to=0", 20)
        r["search"] = [st, len(json.loads(b))]
    except Exception as e:
        r["search"] = repr(e)[:90]
    out[n] = r
json.dump(out, open("data/fotos/_debug.json", "w"), ensure_ascii=False, indent=1)
