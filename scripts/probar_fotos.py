"""Diagnóstico: cómo carga datos superbarato.com.ar (lee su HTML y sus scripts públicos)."""
import json, re, urllib.request, urllib.parse
UA = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/126 Mobile Safari/537.36"
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=30) as r:
        return r.read().decode("utf-8", "replace"), r.headers.get("content-type", "")
out = {}
base = "https://superbarato.com.ar/"
html, _ = get(base)
out["html_len"] = len(html)
srcs = re.findall(r'<script[^>]+src="([^"]+)"', html) + re.findall(r'<link[^>]+href="([^"]+\.(?:js|json|webmanifest))"', html)
out["scripts"] = srcs
out["inline_fetch"] = re.findall(r'fetch\([^)]{0,200}\)', html)[:30]
hall = {}
for s in srcs[:15]:
    u = urllib.parse.urljoin(base, s)
    try:
        js, ct = get(u)
    except Exception as e:
        hall[u] = repr(e)[:100]; continue
    pats = set()
    for rx in [r'fetch\(\s*[`\'"][^`\'"]{1,200}', r'[`\'"](?:/|https?://)[^`\'"\s]{2,160}\.(?:json|csv|gz|parquet|bin)[^`\'"]{0,60}[`\'"]',
               r'[`\'"]/api/[^`\'"]{0,160}[`\'"]', r'https?://[a-z0-9.-]+\.(?:supabase\.co|workers\.dev|vercel\.app|r2\.dev|cloudfront\.net|amazonaws\.com|firebaseio\.com|googleapis\.com|netlify\.app|github\.io|jsdelivr\.net|pages\.dev)[^`\'"\s]{0,120}',
               r'vtex[^`\'"\s]{0,80}', r'intelligent-search[^`\'"\s]{0,80}', r'alternateIds_Ean[^`\'"\s]{0,40}', r'sepa[^`\'"\s]{0,60}']:
        pats.update(m[:220] for m in re.findall(rx, js, re.I))
    hall[u] = {"len": len(js), "hallazgos": sorted(pats)[:80]}
out["js"] = hall
json.dump(out, open("data/fotos/_debug.json", "w"), ensure_ascii=False, indent=1)
