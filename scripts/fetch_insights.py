"""Baja tablas crudas de la API externa de Insights y las guarda en data/<cliente>/raw/.

Uso: INSIGHTS_TOKEN=... python scripts/fetch_insights.py quebrachal
La configuración de cada cliente está en clientes/<cliente>.json.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

BASE = "https://api.insightsit.com/app-insights/api/external/v1"
MAX_PAGES = 400
TIEMPO_MAX = 40 * 60  # segundos por tabla


def get(url, token):
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    })
    for intento in range(3):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return r.status, dict(r.headers), r.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:2000]
            if e.code in (429, 500, 502, 503, 504) and intento < 2:
                time.sleep(5 * (intento + 1))
                continue
            return e.code, dict(e.headers), body
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            if intento < 2:
                time.sleep(5 * (intento + 1))
                continue
            return 0, {}, str(e)


def with_page(url, page):
    p = urllib.parse.urlparse(url)
    q = dict(urllib.parse.parse_qsl(p.query))
    q["page"] = str(page)
    q.setdefault("per_page", "100")
    return urllib.parse.urlunparse(p._replace(query=urllib.parse.urlencode(q)))


def rows_of(payload):
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for k in ("data", "items", "results", "rows"):
            if isinstance(payload.get(k), list):
                return payload[k]
    return None


def next_url(payload, url, page):
    """Detecta paginación estilo Laravel (links.next / meta.last_page) u otras comunes."""
    if not isinstance(payload, dict):
        return None
    links = payload.get("links")
    if isinstance(links, dict) and links.get("next"):
        nxt = links["next"]
        if nxt.startswith("http"):
            return nxt
        return with_page(url, page + 1)
    meta = payload.get("meta")
    if isinstance(meta, dict):
        pag = meta.get("pagination", meta)
        last = pag.get("last_page") or pag.get("total_pages")
        cur = pag.get("current_page") or page
        if last and int(cur) < int(last):
            return with_page(url, int(cur) + 1)
    if payload.get("next_page_url"):
        return payload["next_page_url"]
    return None


def fetch_table(name, uuid, token, outdir, log):
    url = f"{BASE}/establishments/{uuid}/{name}?per_page=100"
    page, allrows, first_payload = 1, [], None
    vistos = set()
    t0 = time.time()
    while page <= MAX_PAGES and time.time() - t0 < TIEMPO_MAX:
        t1 = time.time()
        status, headers, body = get(url, token)
        print(f"{name} pag {page}: HTTP {status}, {len(body)} bytes, {time.time()-t1:.1f}s", flush=True)
        log.append({"tabla": name, "pagina": page, "status": status,
                    "bytes": len(body), "content_type": headers.get("Content-Type")})
        if status != 200:
            log[-1]["error"] = body[:1000]
            break
        payload = json.loads(body)
        if first_payload is None:
            first_payload = payload
            # muestra de la primera página tal cual vino, para ver la forma
            with open(os.path.join(outdir, f"{name}_pagina1.json"), "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=1)
        rows = rows_of(payload)
        if rows is None:
            break
        firma = json.dumps(rows[:1], sort_keys=True)
        if rows and firma in vistos:
            log.append({"tabla": name, "aviso": f"pagina {page} repetida: la API no respeta ?page"})
            break
        vistos.add(firma)
        allrows.extend(rows)
        if page == 1:
            log.append({"tabla": name, "claves_respuesta": list(payload.keys()) if isinstance(payload, dict) else "lista",
                        "meta": payload.get("meta") if isinstance(payload, dict) else None,
                        "links": payload.get("links") if isinstance(payload, dict) else None})
        nxt = next_url(payload, url, page)
        if not nxt or not rows:
            break
        url, page = nxt, page + 1
    if allrows:
        with open(os.path.join(outdir, f"{name}.json"), "w", encoding="utf-8") as f:
            json.dump(allrows, f, ensure_ascii=False)
    log.append({"tabla": name, "filas_totales": len(allrows), "paginas": page})


def main():
    cliente = sys.argv[1]
    token = os.environ.get("INSIGHTS_TOKEN", "").strip()
    if token.lower().startswith("bearer "):
        token = token[7:].strip()
    if not token:
        sys.exit("Falta INSIGHTS_TOKEN")
    with open(f"clientes/{cliente}.json", encoding="utf-8") as f:
        cfg = json.load(f)
    outdir = f"data/{cliente}/raw"
    os.makedirs(outdir, exist_ok=True)
    log = []
    for tabla in cfg["tablas"]:
        fetch_table(tabla, cfg["establecimiento_uuid"], token, outdir, log)
    resumen = {"cliente": cliente, "bajado_utc": datetime.now(timezone.utc).isoformat(), "log": log}
    with open(f"data/{cliente}/descarga_log.json", "w", encoding="utf-8") as f:
        json.dump(resumen, f, ensure_ascii=False, indent=1)
    print(json.dumps(resumen, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
