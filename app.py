"""Find Home: búsqueda bajo demanda, sin tareas periódicas."""
from flask import Flask, request, jsonify
import requests
from bs4 import BeautifulSoup
import re
from urllib.parse import urljoin

app = Flask(__name__)
BASE = "https://www.idealista.com"
PLACES = {"chilches":"chilches-xilxes-castellon","moncófar":"moncofa-castellon","la llosa":"la-llosa-castellon","canet de berenguer":"canet-den-berenguer-valencia","nules":"nules-castellon","burjasot":"burjassot-valencia"}

def number(value):
    m = re.search(r'[\d.]+', value)
    return int(m.group().replace(".", "")) if m else None

def collect(slug, maximum, limit):
    url = f"{BASE}/venta-viviendas/{slug}/con-precio-hasta_{maximum}/"
    r = requests.get(url, params={"ordenado-por":"precios-asc"}, timeout=20, headers={"User-Agent":"FindHome/0.1"})
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    rows = []
    for item in soup.select("article.item"):
        link = item.select_one("a.item-link")
        price = item.select_one(".item-price")
        if not link or not price or not link.get("href"):
            continue
        p = number(price.get_text())
        details = [d.get_text(" ", strip=True) for d in item.select(".item-detail")]
        area = next((number(d) for d in details if "m²" in d), None)
        rooms = next((number(d) for d in details if "hab" in d.lower()), None)
        img = item.select_one("img")
        photo = (img.get("data-src") or img.get("src")) if img else None
        if p is None or p > maximum:
            continue
        rows.append({"price":p,"area":area,"rooms":rooms,"price_m2":round(p/area,2) if area else None,"details":details,"photo":urljoin(BASE,photo) if photo and not photo.startswith("data:") else None,"url":urljoin(BASE,link["href"])})
    if not rows:
        raise ValueError("No se pudieron verificar anuncios en la respuesta de Idealista.")
    return sorted(rows,key=lambda x:x["price"])[:limit]

@app.get("/api/search")
def search():
    try:
        location = request.args.get("location","").strip().lower()
        maximum = int(request.args.get("max_price",60000))
        limit = int(request.args.get("limit",10))
        if not location or not 1 <= maximum <= 100000000 or not 1 <= limit <= 50:
            return jsonify(error="Parámetros no válidos"),400
        slug = PLACES.get(location,location)
        if not re.fullmatch(r"[a-z0-9-]{2,100}",slug):
            return jsonify(error="Para una localidad nueva, indica su identificador de Idealista (municipio-provincia)."),400
        return jsonify(results=collect(slug,maximum,limit))
    except (requests.RequestException, ValueError):
        return jsonify(error="Idealista no ha devuelto anuncios verificables. Comprueba el acceso y la localidad."),502

if __name__ == "__main__":
    app.run(port=8000)
