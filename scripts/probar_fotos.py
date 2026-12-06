import urllib.request,json
UA="Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/126 Mobile Safari/537.36"
out=[]
for u in ["https://www.res.com.ar","https://res.com.ar","https://www.carniceriares.com.ar","https://carniceriares.com","https://www.res.com.ar/products.json","https://tienda.res.com.ar",
          "https://www.carrefour.com.ar/api/io/_v/api/intelligent-search/product_search/?query=vacio&count=3",
          "https://www.jumbo.com.ar/api/io/_v/api/intelligent-search/product_search/?query=vacio&count=3"]:
  r={"url":u}
  try:
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=20) as x:
      b=x.read().decode("utf-8","replace");r.update(status=x.status,final=x.geturl(),bytes=len(b),title=b[b.find("<title>"):b.find("</title>")][:120] if "<title>" in b else "",muestra=b[:300])
  except Exception as e:r["error"]=repr(e)[:160]
  out.append(r)
json.dump(out,open("data/fotos/_debug.json","w"),ensure_ascii=False,indent=1)
