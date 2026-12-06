# Mis compras

👉 **https://miscompras-ar.github.io**

App web para ir sumando lo que metés al carrito en el súper: escaneás el código de barras con la cámara, aparece el nombre del producto y su precio en distintas cadenas, cargás el precio y las unidades, y al final cerrás la compra con su fecha.

## Qué hay acá

| Archivo | Para qué |
| --- | --- |
| `index.html` | La app |
| `config.js` | URL y clave pública de Supabase (donde se guardan las compras de cada persona) |
| `data/catalogo.json` | Nombre (y precio mediano) por EAN, ~58.000 productos |
| `data/precios.json` | Precio promedio por cadena (Carrefour, Coto, Día, Vea, La Anónima, Changomas) |
| `data/base.json` | Nombres de otras fuentes (lista EAN de Carrefour, limpieza, etc.) |
| `scripts/actualizar.py` | Baja los datos nuevos de SEPA y regenera `catalogo.json` y `precios.json` |
| `.github/workflows/actualizar.yml` | Corre el script todos los días a las 08:17 (Argentina) |
| `supabase.sql` | Tablas y permisos de la base (cada persona ve solo lo suyo) |
| `lib/` | Lector de códigos de barras (zxing-wasm) y cliente de Supabase |

## Datos

Precios y nombres: SEPA / Precios Claros (Secretaría de Comercio, CC BY 4.0), vía
[sepita-comida_bebidas-dataset](https://github.com/ignachor/sepita-comida_bebidas-dataset).
Nombres adicionales: lista de EAN de marcas de Carrefour Argentina, [changuito-sepa](https://github.com/NahuelJV/changuito-sepa)
y [GestionLimpieza](https://github.com/DylanAndrada13/GestionLimpieza).

Son precios promedio informados por cada cadena, no el precio de una sucursal puntual. Maxiconsumo no informa a esta base.

## Actualizar precios a mano

En GitHub: pestaña **Actions** → **Actualizar precios** → **Run workflow**.
