import urllib.request,json,urllib.parse
UA="Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/126 Mobile Safari/537.36"
def get(u,data=None,h=None):
  with urllib.request.urlopen(urllib.request.Request(u,data=data,headers={"User-Agent":UA,**(h or {})}),timeout=25) as r:return r.read().decode()
out={}
for tienda in ["https://www.carrefour.com.ar","https://www.jumbo.com.ar"]:
  for q in ["banana x kg","vacio x kg","palta","tomate x kg"]:
    try:
      j=json.loads(get(f"{tienda}/api/io/_v/api/intelligent-search/product_search/?count=3&query="+urllib.parse.quote(q)))
      res=[]
      for p in j.get("products",[])[:3]:
        it=p["items"][0];so=it["sellers"][0]["commertialOffer"]
        res.append({"n":p.get("productName"),"sku":it.get("itemId"),"mu":it.get("measurementUnit"),"um":it.get("unitMultiplier"),"price":so.get("Price"),"list":so.get("ListPrice"),"spot":so.get("spotPrice"),"avail":so.get("AvailableQuantity"),"link":p.get("link")})
      out[tienda+" | "+q]=res
    except Exception as e: out[tienda+" | "+q]=repr(e)[:150]
try:
  body=json.dumps({"query":'{products(search:"vacio",pageSize:3){items{name sku price_range{minimum_price{final_price{value}}} }}}'}).encode()
  out["res"]=json.loads(get("https://www.res.com.ar/graphql",body,{"Content-Type":"application/json"}))
except Exception as e: out["res"]=repr(e)[:200]
json.dump(out,open("data/fotos/_debug.json","w"),ensure_ascii=False,indent=1)
