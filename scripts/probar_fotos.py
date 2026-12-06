import json, re, urllib.request
UA = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/126 Mobile Safari/537.36"
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=30) as r:
        return r.read().decode("utf-8", "replace")
out = {"datos.js": get("https://superbarato.com.ar/js/datos.js")}
try: out["config.json"] = get("https://superbarato.com.ar/config.json")[:1500]
except Exception as e: out["config.json"] = repr(e)
app = get("https://superbarato.com.ar/js/app.js")
snip = {}
for k in ["DIR()", "function DIR", "DIR=", "hist/", "vtex", "productos", "catalog", "buscar(", "promos.json", "precio", "online", "sucursal"]:
    idx = [m.start() for m in re.finditer(re.escape(k), app)][:4]
    snip[k] = [app[max(0, i - 250): i + 350] for i in idx]
out["app_snippets"] = snip
json.dump(out, open("data/fotos/_debug.json", "w"), ensure_ascii=False, indent=1)
