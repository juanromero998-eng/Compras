import json, urllib.request, zipfile, io, collections, os, time
UA = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/126 Mobile Safari/537.36"
def get(u, t=60):
    return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=t)
out = {}
res = json.load(get("https://datos.produccion.gob.ar/api/3/action/package_show?id=sepa-precios"))["result"]["resources"]
last = max([x for x in res if (x.get("format") or "").upper() == "ZIP" or x["url"].endswith(".zip")], key=lambda x: x["last_modified"])
out["recurso"] = [last["name"], last["last_modified"], last["url"]]
t = time.time()
with get(last["url"], 300) as r, open("/tmp/sepa.zip", "wb") as f:
    while (c := r.read(1 << 20)): f.write(c)
out["descarga_seg"] = round(time.time() - t); out["bytes"] = os.path.getsize("/tmp/sepa.zip")
outer = zipfile.ZipFile("/tmp/sepa.zip")
names = outer.namelist(); out["n_internos"] = len(names); out["internos_muestra"] = names[:5]
banners = collections.Counter(); filas = 0; ejemplo = {}
for n in names:
    if not n.endswith(".zip"): continue
    try: z = zipfile.ZipFile(io.BytesIO(outer.read(n)))
    except Exception as e: continue
    zn = z.namelist()
    def head(name, k=3):
        with z.open([x for x in zn if x.endswith(name)][0]) as f:
            return [l.decode("utf-8", "replace").rstrip() for l in f.readlines()[:k]] 
    try:
        com = head("comercio.csv", 3)
        banners[com[1].split("|")[4] if len(com) > 1 and len(com[1].split("|")) > 4 else "?"] += 1
        if not ejemplo:
            ejemplo = {"archivos": zn, "comercio": com, "sucursales": head("sucursales.csv", 3), "productos": head("productos.csv", 3)}
        with z.open([x for x in zn if x.endswith("productos.csv")][0]) as f:
            filas += sum(1 for _ in f)
        with z.open([x for x in zn if x.endswith("productos.csv")][0]) as f:
            tail = f.read()[-400:].decode("utf-8", "replace")
        ejemplo.setdefault("cola_productos", tail)
    except Exception as e:
        banners["error " + repr(e)[:40]] += 1
out["filas_productos"] = filas
out["banderas"] = banners.most_common(80)
out["ejemplo"] = ejemplo
json.dump(out, open("data/fotos/_debug.json", "w"), ensure_ascii=False, indent=1)
