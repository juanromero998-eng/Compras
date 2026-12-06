"""Procesa el zip diario oficial de SEPA (Precios Claros), con todas las sucursales del país.

Salidas (en data/):
  precios.json          promedio nacional por cadena: {"fecha","cadenas","secciones","p":{ean:[precio por cadena]}}
  zonas/index.json      provincias con datos: [{"id":"AR-C","n":"CABA","suc":123,"cadenas":[...]}]
  zonas/AR-X.json       por provincia: precio MÁS FRECUENTE de cada cadena + promo vigente si la informa la mayoría
                        {"fecha","prov","cadenas","p":{ean:[...]},"pr":{ean:{indice_cadena:[precio_promo,"leyenda"]}}}
  catalogo.json         {ean:[nombre, precio mediano, sección]} (suma productos nuevos; conserva nombres y secciones)
  hist/NN.json          historial diario del promedio nacional (ver historia.py)
Fuente: datos.produccion.gob.ar (CC BY 4.0).
"""
import io, json, os, re, shutil, sys, time, unicodedata, urllib.request, zipfile

import duckdb

sys.path.insert(0, "scripts")
from actualizar import SECCIONES, seccion
from historia import agregar

UA = "Mozilla/5.0 (compatible; MisComprasApp/1.0; +https://miscompras-ar.github.io)"
CKAN = "https://datos.produccion.gob.ar/api/3/action/package_show?id=sepa-precios"
TMP = "/tmp/sepa"
PROV = {"AR-C": "CABA", "AR-B": "Buenos Aires", "AR-K": "Catamarca", "AR-H": "Chaco", "AR-U": "Chubut", "AR-X": "Córdoba",
        "AR-W": "Corrientes", "AR-E": "Entre Ríos", "AR-P": "Formosa", "AR-Y": "Jujuy", "AR-L": "La Pampa", "AR-F": "La Rioja",
        "AR-M": "Mendoza", "AR-N": "Misiones", "AR-Q": "Neuquén", "AR-R": "Río Negro", "AR-A": "Salta", "AR-J": "San Juan",
        "AR-D": "San Luis", "AR-Z": "Santa Cruz", "AR-S": "Santa Fe", "AR-G": "Santiago del Estero", "AR-V": "Tierra del Fuego",
        "AR-T": "Tucumán"}
# bandera de SEPA -> nombre que ve la gente (las que no figuran usan su propio nombre prolijo)
CADENA = [(r"^hipermercado carrefour|^carrefour$|^market$|^express$|^carrefour (market|express)", "Carrefour"),
          (r"^maxi$|carrefour maxi", "Carrefour Maxi"), (r"coto", "Coto"), (r"\bdia\b", "Día"), (r"^vea", "Vea"),
          (r"^jumbo", "Jumbo"), (r"^disco", "Disco"), (r"changomas|^mas$|chango mas", "ChangoMâs"),
          (r"la anonima", "La Anónima"), (r"toledo", "Toledo"), (r"cooperativa obrera", "Cooperativa Obrera"),
          (r"libertad", "Libertad"), (r"comodin", "Comodín"), (r"unicoop", "Unicoop"), (r"california", "California"),
          (r"josimar", "Josimar"), (r"mariano max", "Mariano Max"), (r"atomo", "Átomo")]
EXCLUIR = re.compile(r"axion|estacion|ypf|shell|puma|simplicity|full\b|deheza", re.I)


def sin_tilde(t):
    return unicodedata.normalize("NFD", t).encode("ascii", "ignore").decode().lower().strip()


def nombre_cadena(bandera, razon):
    b = sin_tilde(bandera)
    if EXCLUIR.search(b) or EXCLUIR.search(sin_tilde(razon)):
        return None
    for rx, n in CADENA:
        if re.search(rx, b):
            return n
    return " ".join(w.capitalize() for w in bandera.split()) or None


def bonito(desc, marca):
    """'PAN BLANCO LACTAL BOLSA X 315 GRS' -> 'Pan Blanco Lactal Bolsa x 315 g'"""
    t = " ".join(desc.split())
    t = re.sub(r"\b(GRS?|GRM|GRAMOS)\b", "g", t, flags=re.I)
    t = re.sub(r"\b(CC|CM3)\b", "cc", t, flags=re.I)
    t = re.sub(r"\b(LTS?|LITROS?)\b", "l", t, flags=re.I)
    out = []
    for w in t.split(" "):
        lw = w.lower()
        if lw in ("x", "c", "s", "de", "con", "sin", "y", "en", "p", "g", "cc", "l", "kg", "ml", "un", "uni"):
            out.append(lw)
        elif re.search(r"\d", w):
            out.append(lw)
        else:
            out.append(w.capitalize())
    s = " ".join(out)
    m = " ".join(marca.split())
    if m and sin_tilde(m) not in sin_tilde(s):
        s += " " + " ".join(w.capitalize() for w in m.split())
    return s[:1].upper() + s[1:]


def bajar():
    local = os.environ.get("SEPA_ZIP")   # para pruebas: usar un zip local
    if not local:
        _descargar()
    return _extraer(local or "/tmp/sepa.zip", borrar=not local)


def _descargar():
    with urllib.request.urlopen(urllib.request.Request(CKAN, headers={"User-Agent": UA}), timeout=60) as r:
        res = json.load(r)["result"]["resources"]
    z = max([x for x in res if x["url"].endswith(".zip")], key=lambda x: x["last_modified"])
    print("Recurso:", z["name"], z["last_modified"])
    with urllib.request.urlopen(urllib.request.Request(z["url"], headers={"User-Agent": UA}), timeout=600) as r, open("/tmp/sepa.zip", "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)


def _extraer(path, borrar=True):
    shutil.rmtree(TMP, ignore_errors=True)
    os.makedirs(TMP)
    fecha = None
    with zipfile.ZipFile(path) as outer:
        for i, n in enumerate(x for x in outer.namelist() if x.endswith(".zip")):
            m = re.search(r"(\d{4}-\d{2}-\d{2})", n)
            fecha = fecha or (m and m.group(1))
            try:
                inner = zipfile.ZipFile(io.BytesIO(outer.read(n)))
            except zipfile.BadZipFile:
                print("zip roto:", n)
                continue
            d = f"{TMP}/{i:02d}"
            os.makedirs(d)
            for name in inner.namelist():
                base = name.rsplit("/", 1)[-1]
                if base in ("comercio.csv", "sucursales.csv", "productos.csv"):
                    with inner.open(name) as src, open(f"{d}/{base}", "wb") as dst:
                        shutil.copyfileobj(src, dst, 1 << 20)
    if borrar:
        os.remove(path)
    return fecha


def csv(nombre, cols):
    return (f"read_csv('{TMP}/*/{nombre}', delim='|', header=true, all_varchar=true, ignore_errors=true, "
            f"null_padding=true, quote='', names={cols!r})")


def main():
    t0 = time.time()
    fecha = bajar()
    print("Fecha de los datos:", fecha, f"({time.time() - t0:.0f}s)")
    db = duckdb.connect()
    db.execute("SET memory_limit='12GB'; SET preserve_insertion_order=false;")
    db.execute(f"""CREATE TABLE com AS SELECT DISTINCT trim(c1) ic, trim(c2) ib, trim(c4) razon, trim(c5) bandera
                   FROM {csv('comercio.csv', ['c1','c2','c3','c4','c5','c6','c7','c8'])} WHERE c5 IS NOT NULL""")
    mapa = []
    for ic, ib, razon, bandera in db.execute("SELECT ic, ib, razon, bandera FROM com").fetchall():
        n = nombre_cadena(bandera or "", razon or "")
        if n:
            mapa.append((ic, ib, n))
    db.execute("CREATE TABLE mapa(ic VARCHAR, ib VARCHAR, cadena VARCHAR)")
    db.executemany("INSERT INTO mapa VALUES (?,?,?)", mapa)
    sc = [f"s{i}" for i in range(1, 22)]
    db.execute(f"""CREATE TABLE suc AS SELECT trim(s1) ic, trim(s2) ib, trim(s3) isu, trim(s14) prov
                   FROM {csv('sucursales.csv', sc)} WHERE s14 LIKE 'AR-%'""")
    pc = [f"p{i}" for i in range(1, 18)]
    db.execute(f"""CREATE TABLE pr AS
        SELECT m.cadena, s.prov, trim(p.p4) ean, p.p6 descr, p.p9 marca,
               TRY_CAST(p.p10 AS DOUBLE) precio, TRY_CAST(p.p14 AS DOUBLE) promo, trim(p.p15) leyenda
        FROM {csv('productos.csv', pc)} p
        JOIN mapa m ON m.ic = trim(p.p1) AND m.ib = trim(p.p2)
        JOIN suc s ON s.ic = trim(p.p1) AND s.ib = trim(p.p2) AND s.isu = trim(p.p3)
        WHERE trim(p.p5) = '1' AND regexp_matches(trim(p.p4), '^[0-9]{{8,14}}$')
          AND TRY_CAST(p.p10 AS DOUBLE) > 0 AND TRY_CAST(p.p10 AS DOUBLE) < 50000000""")
    filas = db.execute("SELECT count(*) FROM pr").fetchone()[0]
    print(f"Filas con EAN y precio: {filas:,} ({time.time() - t0:.0f}s)")
    if filas < int(os.environ.get("SEPA_MIN", "1000000")):
        sys.exit("Muy pocas filas: no actualizo")

    # cadenas ordenadas por cantidad de sucursales
    cad = [r[0] for r in db.execute("""SELECT m.cadena FROM suc s JOIN mapa m USING (ic, ib)
                                       GROUP BY 1 ORDER BY count(*) DESC""").fetchall()]
    ci = {c: i for i, c in enumerate(cad)}
    os.makedirs("data/zonas", exist_ok=True)

    # --- nacional: promedio por cadena
    nac = {}
    for cadena, ean, v in db.execute("SELECT cadena, ean, round(avg(precio)) FROM pr GROUP BY 1, 2").fetchall():
        nac.setdefault(ean, [0] * len(cad))[ci[cadena]] = int(v)
    fecha_ddmm = "/".join(reversed(fecha.split("-"))) if fecha else ""
    json.dump({"cadenas": cad, "secciones": SECCIONES, "fecha": fecha_ddmm, "p": nac},
              open("data/precios.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"Nacional: {len(nac):,} productos, {len(cad)} cadenas")

    # --- por provincia: precio más frecuente y promo si la informa al menos el 30% de las sucursales
    idx = []
    rows = db.execute("""SELECT prov, cadena, ean, mode(precio) moda, count(*) n,
                                count(*) FILTER (WHERE promo > 0) np, mode(promo) FILTER (WHERE promo > 0),
                                mode(leyenda) FILTER (WHERE promo > 0)
                         FROM pr GROUP BY 1, 2, 3 ORDER BY 1""").fetchall()
    porprov = {}
    for prov, cadena, ean, moda, n, np_, pm, ley in rows:
        z = porprov.setdefault(prov, {"cad": {}, "p": {}, "pr": {}})
        j = z["cad"].setdefault(cadena, len(z["cad"]))
        z["p"].setdefault(ean, {})[j] = int(round(moda))
        if np_ and np_ / n >= 0.3 and pm and pm > 0 and pm < moda:
            z["pr"].setdefault(ean, {})[j] = [int(round(pm)), (ley or "Promo")[:60]]
    nsuc = dict(db.execute("SELECT s.prov, count(*) FROM suc s JOIN mapa m USING (ic, ib) GROUP BY 1").fetchall())
    for prov, z in porprov.items():
        cadz = list(z["cad"])
        p = {e: [v.get(i, 0) for i in range(len(cadz))] for e, v in z["p"].items()}
        pr = {e: {str(k): v for k, v in d.items()} for e, d in z["pr"].items()}
        json.dump({"fecha": fecha_ddmm, "prov": prov, "n": PROV.get(prov, prov), "cadenas": cadz, "p": p, "pr": pr},
                  open(f"data/zonas/{prov}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        idx.append({"id": prov, "n": PROV.get(prov, prov), "suc": nsuc.get(prov, 0), "cadenas": cadz, "productos": len(p)})
    idx.sort(key=lambda x: -x["suc"])
    json.dump(idx, open("data/zonas/index.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"Provincias: {len(idx)} ({time.time() - t0:.0f}s)")

    # --- catálogo: suma productos nuevos (con nombre prolijo y sección por palabras clave) y actualiza el precio mediano
    try:
        cat = json.load(open("data/catalogo.json", encoding="utf-8"))
    except FileNotFoundError:
        cat = {}
    nuevos = 0
    for ean, descr, marca, med in db.execute("""SELECT ean, mode(descr), mode(marca), round(median(precio))
                                                 FROM pr GROUP BY 1""").fetchall():
        if ean in cat:
            cat[ean][1] = int(med)
        else:
            n = bonito(descr or "", marca or "")
            cat[ean] = [n, int(med), seccion(n)]
            nuevos += 1
    json.dump(cat, open("data/catalogo.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"Catálogo: {len(cat):,} productos ({nuevos:,} nuevos)")

    # --- historial (promedio nacional por cadena)
    if fecha:
        agregar(fecha, nac, cad)
    print(f"Listo en {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
