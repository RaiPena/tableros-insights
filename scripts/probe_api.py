"""Prueba qué endpoints existen en la API externa (solo GET de la página 1, sin guardar datos)."""
import json, os, sys, urllib.request, urllib.error
BASE = "https://api.insightsit.com/app-insights/api/external/v1"
uuid = sys.argv[1]
tok = os.environ["INSIGHTS_TOKEN"].strip()
if tok.lower().startswith("bearer "): tok = tok[7:]
out = []
for name in ["animals", "deaths", "check-outs", "checkouts", "events", "births", "treatments", "pregnancy-checks", "inseminations", "rodeos", "cattle-handlings"]:
    url = f"{BASE}/establishments/{uuid}/{name}?per_page=1"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {tok}", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            body = json.loads(r.read().decode())
            data = body.get("data") if isinstance(body, dict) else body
            ej = data[0] if isinstance(data, list) and data else data
            out.append({"endpoint": name, "status": r.status,
                        "total": ((body.get("meta") or {}).get("pagination") or {}).get("total") if isinstance(body, dict) else None,
                        "columnas": list(ej.keys()) if isinstance(ej, dict) else None})
    except urllib.error.HTTPError as e:
        out.append({"endpoint": name, "status": e.code})
    except Exception as e:
        out.append({"endpoint": name, "error": str(e)[:200]})
    print(out[-1], flush=True)
os.makedirs("data/quebrachal", exist_ok=True)
json.dump(out, open("data/quebrachal/probe_endpoints.json", "w"), ensure_ascii=False, indent=1)
