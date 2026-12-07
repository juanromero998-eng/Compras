"""Fotos de frescos sueltos (sin EAN): cortes en RES (res.com.ar, Magento) y frutas/verduras en Carrefour.
Guarda data/fotos/frescos.json = {"f": {id: url}, "match": {id: "fuente · producto encontrado"}}. Solo busca los que faltan.
"""
import html, json, re, urllib.parse, urllib.request

UA = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Mobile Safari/537.36"
OUT = "data/fotos/frescos.json"


def get(url, data=None, headers=None):
    h = {"User-Agent": UA, **(headers or {})}
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read().decode("utf-8", "replace")


def res(q):
    # 1) GraphQL de Magento
    try:
        body = json.dumps({"query": '{products(search:%s,pageSize:3){items{name small_image{url}}}}' % json.dumps(q)}).encode()
        j = json.loads(get("https://www.res.com.ar/graphql", body, {"Content-Type": "application/json"}))
        for it in (j.get("data") or {}).get("products", {}).get("items", []):
            u = (it.get("small_image") or {}).get("url", "")
            if u.startswith("https://") and "placeholder" not in u:
                return u, "RES · " + it.get("name", "")
    except Exception as e:
        print("graphql", q, repr(e)[:80])
    # 2) página de búsqueda
    try:
        t = get("https://www.res.com.ar/catalogsearch/result/?q=" + urllib.parse.quote(q))
        m = re.search(r'<img[^>]+class="[^"]*product-image-photo[^"]*"[^>]+src="(https://[^"]+)"[^>]*alt="([^"]*)"', t) or \
            re.search(r'src="(https://www\.res\.com\.ar/media/catalog/product/[^"]+)"[^>]*alt="([^"]*)"', t)
        if m:
            return m.group(1), "RES · " + html.unescape(m.group(2))
    except Exception as e:
        print("res html", q, repr(e)[:80])
    return "", ""


def carrefour(q):
    for qq in (q, q.replace(" x kg", "")):
        try:
            j = json.loads(get("https://www.carrefour.com.ar/api/io/_v/api/intelligent-search/product_search/?count=3&query=" + urllib.parse.quote(qq)))
            for p in j.get("products", []):
                for it in p.get("items", []):
                    for im in it.get("images", []):
                        u = im.get("imageUrl", "")
                        if u.startswith("https://"):
                            return re.sub(r"/ids/(\d+)(?:-\d+-\d+)?/", r"/ids/\1-300-auto/", u, count=1), "Carrefour · " + p.get("productName", "")
        except Exception as e:
            print("carrefour", qq, repr(e)[:80])
    return "", ""


def main():
    items = json.load(open("data/frescos.json", encoding="utf-8"))
    try:
        cur = json.load(open(OUT, encoding="utf-8"))
    except FileNotFoundError:
        cur = {"f": {}, "match": {}}
    for it in items:
        if it["id"] in cur["f"] or it.get("nofoto"):
            continue
        u, m = (res(it["q"]) if it["src"] == "res" else ("", ""))
        if not u:
            u, m = carrefour(it["q"] if it["src"] != "res" else it["q"] + " x kg")
        if u:
            cur["f"][it["id"]] = u
            cur["match"][it["id"]] = m
        print(it["n"], "->", m or "SIN FOTO")
    json.dump(cur, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"{len(cur['f'])}/{len(items)} con foto")


if __name__ == "__main__":
    main()
