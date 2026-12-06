"""Diagnóstico: prueba distintas formas de buscar un EAN en webs de súper y guarda un resumen."""
import json, sys, urllib.request, urllib.parse
EAN = sys.argv[1] if len(sys.argv) > 1 else "7792798011087"
UA = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Mobile Safari/537.36"
URLS = []
for t in ["https://www.carrefour.com.ar", "https://www.vea.com.ar", "https://www.jumbo.com.ar", "https://diaonline.supermercadosdia.com.ar", "https://www.disco.com.ar"]:
    URLS += [f"{t}/api/catalog_system/pub/products/search?fq=alternateIds_Ean:{EAN}",
             f"{t}/api/catalog_system/pub/products/search?ft={EAN}",
             f"{t}/api/io/_v/api/intelligent-search/product_search/?query={EAN}&count=1"]
URLS += [f"https://www.coto.com.ar/buscar?q={EAN}",
         f"https://www.cotodigital.com.ar/sitios/cdigi/browse?Ntt={EAN}&format=json",
         f"https://www.cotodigital3.com.ar/sitios/cdigi/browse?Ntt={EAN}&format=json",
         f"https://api.cotodigital.com.ar/sitios/cdigi/categoria?Ntt={EAN}&format=json"]
out = []
for u in URLS:
    r = {"url": u}
    try:
        req = urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/json,text/html;q=0.9"})
        with urllib.request.urlopen(req, timeout=25) as resp:
            b = resp.read()
            r.update(status=resp.status, final=resp.geturl(), bytes=len(b), tipo=resp.headers.get("content-type", ""))
            t = b.decode("utf-8", "replace")
            r["tiene_ean"] = EAN in t
            i = t.find(EAN)
            r["muestra"] = t[max(0, i - 300): i + 300] if i >= 0 else t[:400]
            import re
            r["imagenes"] = list(dict.fromkeys(re.findall(r'https://[^"\'\s]+?\.(?:jpg|jpeg|png|webp)', t)))[:5]
    except Exception as e:
        r["error"] = repr(e)[:200]
    out.append(r)
    print(r.get("status"), r.get("bytes"), r.get("tiene_ean"), u)
json.dump(out, open("data/fotos/_debug.json", "w"), ensure_ascii=False, indent=1)
