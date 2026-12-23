"""Cruza animales + pesadas + muertes + egresos con la tabla de tropas y genera
quebrachal/datos.json, que es lo único que lee el tablero.

Reglas (glosario de Insights):
- Kg producidos (vida) = GPVital de la última pesada del animal = último peso − primer peso.
- GDP (vida) = GDPVital de la última pesada.
- % eficiencia = animales con GDPVital > 0,600 kg/día sobre los que tienen 2+ pesadas.
- Stock = animales sin fecha de egreso (API animals).
"""
import csv
import json
import os
import statistics as st
from collections import defaultdict
from datetime import date, datetime
from zoneinfo import ZoneInfo
TZ = ZoneInfo("America/Argentina/Buenos_Aires")

CLI = "quebrachal"
RAW = f"data/{CLI}/raw"
OUT = f"{CLI}/datos.json"
EFICIENCIA = 0.6
CAMPOS = ["caravana", "dias_campo", "tropa", "propietario", "categoria", "rodeo", "raza", "estado", "campana", "fecha_ingreso", "peso_ingreso", "ultimo_peso",
          "fecha_ultimo_peso", "n_pesadas", "kg_vida", "gdp_vida", "dias", "fecha_egreso", "muerte_fecha", "muerte_causa"]


def load(name):
    p = os.path.join(RAW, f"{name}.json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None


def num(x):
    try:
        return None if x is None or x == "" else float(x)
    except (TypeError, ValueError):
        return None


def d10(x):
    return str(x)[:10] if x else None


def r1(x, n=1):
    return None if x is None else round(x, n)


def mean(xs):
    xs = [x for x in xs if x is not None]
    return st.mean(xs) if xs else None


def quart(xs):
    xs = sorted(x for x in xs if x is not None)
    if len(xs) < 4:
        return None
    q = st.quantiles(xs, n=4)
    return {"min": xs[0], "q1": q[0], "med": q[1], "q3": q[2], "max": xs[-1], "n": len(xs)}


def main():
    cfg_cli = json.load(open(f"clientes/{CLI}.json", encoding="utf-8"))
    # tabla de tropas editable a mano: limpiar espacios, "50%" -> "50", "50,5" -> "50.5", filas vacías
    tropas = {}
    for r in csv.DictReader(open(f"clientes/{CLI}_tropas.csv", encoding="utf-8-sig")):
        r = {(k or "").strip(): (v or "").strip() for k, v in r.items()}
        if not r.get("tropa"):
            continue
        for k in ("pct_producido_propietario", "animales_excel"):
            r[k] = r.get(k, "").replace("%", "").replace(",", ".").strip()
        tropas[r["tropa"]] = r
    weig = load("weighings") or []
    anim = load("animals")
    deaths = load("deaths") or []
    outs = load("check-outs") or []
    hoy = date.today().isoformat()

    # --- pesadas por animal
    pes = defaultdict(list)
    for w in weig:
        if num(w.get("weight")) is not None:
            pes[w["animal_id"]].append(w)
    for v in pes.values():
        v.sort(key=lambda w: w["read_at"])

    # --- padrón de animales (API animals; si no está, se arma desde pesadas)
    fuente_stock = "animals"
    if anim is None:
        fuente_stock = "weighings"
        anim = []
        for aid, ws in pes.items():
            l = ws[-1]
            anim.append({"animal_id": aid, **{k: l.get(k) for k in (
                "origin", "breed_description", "check_in_date", "check_in_type_description",
                "check_out_date", "check_out_type_description", "current_animal_type_description",
                "current_rodeo_description")}, "visual_tag": l.get("historic_visual_tag")})

    muertos = {}
    for d in deaths:
        aid = d.get("animal_id")
        if aid:
            muertos[aid] = d

    animales = []
    # Los animales que mueren o egresan salen de la API "animals": se suman desde egresos y muertes.
    # "Eliminado" es una baja administrativa (carga errónea), no una salida real: se ignora.
    en_lista = {a.get("animal_id") or a.get("id") for a in anim}
    egresos = {}
    for o in outs:
        if o.get("animal_id") and (o.get("movement_type_description") or "").lower() != "eliminado":
            egresos[o["animal_id"]] = o
    for aid in set(egresos) | set(muertos):
        if aid in en_lista:
            continue
        o, m, ws = egresos.get(aid, {}), muertos.get(aid, {}), pes.get(aid, [])
        l, f = (ws[-1] if ws else {}), (ws[0] if ws else {})
        anim.append({
            "animal_id": aid,
            "visual_tag": o.get("historic_visual_tag") or m.get("animal_visual_tag") or l.get("historic_visual_tag"),
            "origin": l.get("origin"),
            "breed_description": l.get("breed_description"),
            "check_in_date": f.get("check_in_date"),
            "check_out_date": d10(o.get("read_at") or m.get("read_at")),
            "check_out_type_description": o.get("movement_type_description") or ("Muerte" if m else None),
            "current_animal_type_description": o.get("historic_animal_type_description") or m.get("animal_type_description") or l.get("current_animal_type_description"),
            "current_rodeo_description": o.get("historic_rodeo_description") or m.get("rodeo_description") or l.get("current_rodeo_description"),
        })
    for a in anim:
        aid = a.get("animal_id") or a.get("id")
        tropa = a.get("origin") or "Sin origen"
        t = tropas.get(tropa, {})
        ws = pes.get(aid, [])
        first, last = (ws[0], ws[-1]) if ws else (None, None)
        ingreso_peso = num(first["weight"]) if first else None
        ingreso_pesada = d10(first["read_at"]) if first else None
        # fecha de ingreso: la de la ficha si es coherente; si no, la primera pesada
        ci = d10((first or {}).get("check_in_date")) or d10(a.get("check_in_date"))
        fecha_ing = ci if ci and (not ingreso_pesada or ci <= ingreso_pesada) else (ingreso_pesada or ci)
        egreso = d10(a.get("check_out_date"))
        tipo_egr = a.get("check_out_type_description")
        muerte = muertos.get(aid)
        es_muerto = bool(muerte) or (tipo_egr or "").lower().startswith("muert")
        estado = "Muerto" if es_muerto else ("Egresado" if egreso else "En campo")
        n = len(ws)
        gpvital = num(last.get("GPVital")) if last and n >= 2 else None
        gdpvital = num(last.get("GDPVital")) if last and n >= 2 else None
        animales.append({
            "id": aid,
            "caravana": a.get("visual_tag") or (last or {}).get("historic_visual_tag"),
            "tropa": tropa,
            "propietario": t.get("propietario") or "Sin datos en tabla de tropas",
            "origen": t.get("origen") or "",
            "vendedor": t.get("vendedor") or "",
            "raza": a.get("breed_description") or "Sin dato",
            "categoria": a.get("current_animal_type_description") or "",
            "rodeo": a.get("current_rodeo_description") or "",
            "estado": estado,
            "fecha_ingreso": fecha_ing,
            "campana": (fecha_ing or "")[:4],
            "dias_campo": (date.fromisoformat(egreso or hoy) - date.fromisoformat(fecha_ing)).days if fecha_ing else None,
            "fecha_egreso": egreso,
            "tipo_egreso": tipo_egr,
            "peso_ingreso": ingreso_peso,
            "ultimo_peso": num(last["weight"]) if last else None,
            "fecha_ultimo_peso": d10(last["read_at"]) if last else None,
            "n_pesadas": n,
            "kg_vida": gpvital,
            "gdp_vida": gdpvital,
            "gpv_ult": num(last.get("GPV")) if last and n >= 2 else None,
            "gdpv_ult": num(last.get("GDPV")) if last and n >= 2 else None,
            "dias": int(num(last.get("days_since_first_weight")) or 0) if last and n >= 2 else None,
            "muerte_fecha": (egreso or d10((muerte or {}).get("read_at"))) if es_muerto else None,
            "muerte_causa": (muerte or {}).get("death_type_description") or (muerte or {}).get("cause") or (tipo_egr if es_muerto else None),
        })

    recria = [a for a in animales if a["tropa"] != "Bandera"]
    vacas = [a for a in animales if a["tropa"] == "Bandera"]

    def resumen(grupo, pct=None):
        en_campo = [a for a in grupo if a["estado"] == "En campo"]
        egr = [a for a in grupo if a["estado"] == "Egresado"]
        mu = [a for a in grupo if a["estado"] == "Muerto"]
        con_gan = [a for a in grupo if a["kg_vida"] is not None]
        kg_curso = sum(a["kg_vida"] for a in en_campo if a["kg_vida"] is not None)
        kg_real = sum(a["kg_vida"] for a in egr if a["kg_vida"] is not None)
        gdps = [a["gdp_vida"] for a in con_gan if a["gdp_vida"] is not None]
        res = {
            "ingresados": len(grupo), "en_campo": len(en_campo), "egresados": len(egr), "muertos": len(mu),
            "mortandad_pct": r1(100 * len(mu) / len(grupo)) if grupo else None,
            "con_2_pesadas": len(con_gan),
            "peso_ingreso_prom": r1(mean([a["peso_ingreso"] for a in grupo])),
            "ultimo_peso_prom": r1(mean([a["ultimo_peso"] for a in en_campo])),
            "kg_en_curso": round(kg_curso), "kg_realizados": round(kg_real),
            "kg_total": round(kg_curso + kg_real),
            "gdp_prom": r1(mean(gdps), 3),
            "eficiencia_pct": r1(100 * sum(g > EFICIENCIA for g in gdps) / len(gdps)) if gdps else None,
        }
        if pct is not None:
            res["pct_propietario"] = pct
            res["kg_propietario"] = round(res["kg_total"] * pct / 100)
            res["kg_quebrachal"] = res["kg_total"] - res["kg_propietario"]
        return res

    # --- por tropa (incluye tropas del Excel sin animales en Insights)
    por_tropa = defaultdict(list)
    for a in recria:
        por_tropa[a["tropa"]].append(a)
    filas_tropa = []
    for nombre in sorted(set(por_tropa) | {k for k in tropas if k != "Bandera"}):
        t = tropas.get(nombre, {})
        g = por_tropa.get(nombre, [])
        pct = num(t.get("pct_producido_propietario"))
        fechas = sorted(a["fecha_ingreso"] for a in g if a["fecha_ingreso"])
        filas_tropa.append({
            "tropa": nombre, "propietario": t.get("propietario") or "Sin datos en tabla de tropas",
            "origen": t.get("origen") or "", "vendedor": t.get("vendedor") or "", "estado_llegada": t.get("estado") or "",
            "cabezas_excel": int(num(t.get("animales_excel")) or 0) if t else None,
            "fecha_ingreso": fechas[0] if fechas else None,
            "campana": fechas[0][:4] if fechas else "",
            "cerrada": bool(g) and all(a["estado"] != "En campo" for a in g),
            "gdp_dist": quart([a["gdp_vida"] for a in g]),
            **resumen(g, pct),
        })

    # --- por propietario (suma de sus tropas)
    props = defaultdict(list)
    for f in filas_tropa:
        props[f["propietario"]].append(f)
    filas_prop = []
    for p, fs in props.items():
        g = [a for a in recria if a["propietario"] == p]
        r = resumen(g)
        kg_p = sum(f.get("kg_propietario") or 0 for f in fs)
        r.update({"propietario": p, "tropas": [f["tropa"] for f in fs], "n_tropas": len(fs),
                  "kg_propietario": round(kg_p), "kg_quebrachal": r["kg_total"] - round(kg_p),
                  "pcts": sorted({f.get("pct_propietario") for f in fs if f.get("pct_propietario") is not None})})
        filas_prop.append(r)
    filas_prop.sort(key=lambda r: -r["kg_total"])

    # --- evolución: peso promedio por sesión de pesada
    ses = defaultdict(list)
    for w in weig:
        if w.get("origin") == "Bandera":
            continue
        ses[(d10(w.get("cattle_handling_date") or w["read_at"]), w.get("cattle_handling_name") or "")].append(num(w["weight"]))
    sesiones = [{"fecha": k[0], "nombre": k[1], "cabezas": len(v), "peso_prom": r1(mean(v))}
                for k, v in sorted(ses.items())]

    # --- curvas de crecimiento: peso promedio de cada tropa en cada sesión de pesada
    ing_por_animal = {a["id"]: a["fecha_ingreso"] for a in animales}
    cur = defaultdict(list)
    for w in weig:
        t = w.get("origin") or "Sin origen"
        f = d10(w.get("cattle_handling_date") or w["read_at"])
        fi = ing_por_animal.get(w["animal_id"])
        dias = (date.fromisoformat(f) - date.fromisoformat(fi)).days if fi and f else None
        cur[(t, f)].append((num(w["weight"]), dias))
    # pesadas de una misma tropa a menos de 7 días de distancia = una misma pesada
    curvas, grupo = [], None
    for (t, f), v in sorted(cur.items(), key=lambda k: (k[0][0], k[0][1])):
        if grupo and grupo["tropa"] == t and (date.fromisoformat(f) - date.fromisoformat(grupo["ultima"])).days <= 7:
            grupo["v"] += v; grupo["ultima"] = f
        else:
            grupo = {"tropa": t, "fecha": f, "ultima": f, "v": list(v)}; curvas.append(grupo)
    curvas = [{"tropa": g["tropa"], "fecha": g["fecha"], "hasta": g["ultima"], "n": len(g["v"]),
               "peso_prom": r1(mean([x[0] for x in g["v"]])),
               "dias_prom": r1(mean([x[1] for x in g["v"] if x[1] is not None and x[1] >= 0]), 0)} for g in curvas]

    # --- ingresos por mes y muertes
    ing_mes = defaultdict(int)
    for a in recria:
        if a["fecha_ingreso"]:
            ing_mes[a["fecha_ingreso"][:7]] += 1
    mu = [a for a in animales if a["estado"] == "Muerto"]
    muertes = {
        "total": len(mu),
        "por_mes": sorted({m: sum(1 for a in mu if (a["muerte_fecha"] or "")[:7] == m)
                           for m in {(a["muerte_fecha"] or "")[:7] for a in mu}}.items()),
        "por_causa": sorted(((c, sum(1 for a in mu if (a["muerte_causa"] or "Sin causa") == c))
                             for c in {a["muerte_causa"] or "Sin causa" for a in mu}), key=lambda x: -x[1]),
        "detalle": [{k: a[k] for k in ("muerte_fecha", "caravana", "tropa", "propietario", "muerte_causa", "ultimo_peso")}
                    for a in sorted(mu, key=lambda a: a["muerte_fecha"] or "", reverse=True)],
    }

    # --- control de datos
    control = {
        "tropas_sin_animales": [f["tropa"] for f in filas_tropa if f["ingresados"] == 0],
        "tropas_no_en_excel": sorted({a["tropa"] for a in animales if a["tropa"] not in tropas}),
        "diferencias_cabezas": [{"tropa": f["tropa"], "excel": f["cabezas_excel"], "insights": f["ingresados"]}
                                for f in filas_tropa if f["cabezas_excel"] is not None and f["cabezas_excel"] != f["ingresados"]],
        "sin_origen": sum(1 for a in animales if a["tropa"] == "Sin origen"),
        "una_sola_pesada": sum(1 for a in recria if a["n_pesadas"] == 1),
        "sin_pesadas": sum(1 for a in recria if a["n_pesadas"] == 0),
    }

    datos = {
        "cliente": "El Quebrachal",
        "generado": datetime.now(TZ).isoformat(timespec="minutes"),
        "datos_hasta": max((a["fecha_ultimo_peso"] or "" for a in animales), default=None),
        "fuente_stock": fuente_stock,
        "eficiencia_umbral": EFICIENCIA,
        "total": {"recria": resumen(recria), "vacas": len([a for a in vacas if a["estado"] == "En campo"]),
                  "propietarios": len([p for p in props if not p.startswith("Sin")]),
                  "tropas": len([f for f in filas_tropa if f["ingresados"] > 0])},
        "propietarios": filas_prop,
        "tropas": filas_tropa,
        "sesiones": sesiones,
        "curvas": curvas,
        "peso_objetivo": cfg_cli.get("peso_objetivo"),
        "fecha_ref": hoy,
        "ingresos_mes": sorted(ing_mes.items()),
        "muertes": muertes,
        "vacas": {"cabezas": len(vacas), "en_campo": sum(a["estado"] == "En campo" for a in vacas),
                  "pesos": [a["ultimo_peso"] for a in vacas if a["ultimo_peso"]],
                  "peso_prom": r1(mean([a["ultimo_peso"] for a in vacas])),
                  "fecha_pesada": max((a["fecha_ultimo_peso"] or "" for a in vacas), default=None)},
        "animales": [[a[k] for k in CAMPOS] for a in animales],
        "animales_campos": CAMPOS,
        "control": control,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(datos, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"OK {OUT}: {len(animales)} animales ({fuente_stock}), {len(filas_tropa)} tropas, {len(filas_prop)} propietarios")


if __name__ == "__main__":
    main()
