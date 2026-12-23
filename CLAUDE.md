# Tableros de campos · Insights

Guía para armar y mantener tableros a medida para cada campo (establecimiento) de Insights. Cada campo tiene su propia conversación dentro del proyecto. Leé este archivo completo antes de empezar.

**Con quién trabajás:** Rai (Insights). Hablale en español rioplatense, claro y sin tecnicismos salvo que los pida. Es usuario experto del negocio ganadero, no desarrollador.

---

## 1. Qué es esto

Un tablero web por campo que:
- toma los datos de la **API externa de Insights** (no del MCP),
- se **actualiza solo todas las noches** con GitHub Actions,
- se publica en **GitHub Pages** y se **embebe en Insights** (Configuración → Tableros → Nuevo Tablero, se pega el link).

```
API Insights ──(cada noche, GitHub Actions)──► data/<campo>/raw/*.json
                                                   │  scripts/procesar_<campo>.py
                                                   ▼
                                     <campo>/datos.json ──► <campo>/index.html (GitHub Pages) ──► iframe en Insights
```

- Repo: https://github.com/RaiPena/tableros-insights (público, rama `main`, Pages desde la raíz).
- Tablero de referencia: https://raipena.github.io/tableros-insights/quebrachal/
- Capturas de referencia: `docs/referencia/quebrachal-*.png` (una por pestaña). **Miralas antes de diseñar un tablero nuevo.**

**No todos los campos llevan el mismo tablero.** El de El Quebrachal es de *recría en capitalización*. Un campo de cría, un feedlot o un tambo necesitan otras pestañas e indicadores. Reutilizá el diseño, los componentes y el proceso, no el contenido.

---

## 2. Estructura del repo

| Ruta | Qué es |
|---|---|
| `clientes/<campo>.json` | Config del campo: nombre, `establecimiento_uuid`, `tablas` a bajar, parámetros (ej. `peso_objetivo`). |
| `clientes/<campo>_*.csv` | Tablas que da el cliente y que todavía no están en Insights (ej. tropas → propietario). **Rai y Mica las editan directo en GitHub** (lápiz → Commit changes); el workflow `recalcular-<campo>.yml` recalcula el tablero en 1–2 min sin llamar a la API. |
| `clientes/<campo>_contexto.md` | Contexto del negocio del campo, glosario y notas de datos. Mantenelo al día. |
| `scripts/fetch_insights.py` | Baja tablas crudas de la API. Genérico: `python scripts/fetch_insights.py <campo>`. |
| `scripts/procesar_<campo>.py` | Cruza y calcula → `<campo>/datos.json`. Específico de cada campo. |
| `.github/workflows/datos-<campo>.yml` | Tarea nocturna del campo. |
| `<campo>/index.html` | Tablero **real** (el que ve Insights). Lee `datos.json`. |
| `<campo>-borrador/index.html` | **Borrador** para probar cambios. Lee `../<campo>/datos.json`. |
| `data/<campo>/raw/` | Crudos de la API + `descarga_log.json`. |
| `docs/referencia/` | Capturas del tablero de referencia. |

---

## 3. Cómo arrancar un campo nuevo (paso a paso)

Antes de desplegar nada, **proponé el paso a paso y esperá la aprobación de Rai**.

1. **Entender el campo.** Pedí contexto: sistema productivo (cría, recría, invernada, feedlot, tambo, capitalización), quién es el dueño, qué decisiones toma con los datos, qué categorías/rodeos usa, si hay tablas propias (tropas, potreros, contratos) y parámetros (peso objetivo, umbrales). Guardalo en `clientes/<campo>_contexto.md`.
2. **Config.** Crear `clientes/<campo>.json` con el `establecimiento_uuid` (lo pasa Rai) y las tablas. Si hay tabla propia, guardarla como CSV en `clientes/`.
3. **Bajar datos.** Copiar `.github/workflows/datos-quebrachal.yml` → `datos-<campo>.yml` (cambiar nombre, cliente, rutas y **concurrency group**). Pushear dispara la primera bajada. Ver §5.
4. **Explorar los datos** bajados (columnas, completitud, rarezas) y contárselo a Rai antes de diseñar.
5. **Proponer el tablero:** lista de pestañas, para qué sirve cada una y qué gráficos lleva (ver §7). Aprobación de Rai.
6. **Script de cálculo:** partir de `scripts/procesar_quebrachal.py` y adaptarlo. Agregar el paso de cálculo al workflow.
7. **Tablero en el borrador** (`<campo>-borrador/`), partiendo de `quebrachal/index.html`. Iterar con Rai.
8. **Pasar a real** solo cuando Rai diga "va": copiar el borrador a `<campo>/index.html` cambiando `fetch("../<campo>/datos.json")` → `fetch("datos.json")` y el `<title>`.
9. Pasarle el link a Rai para pegarlo en Insights.

---

## 4. API externa de Insights

- Base: `https://api.insightsit.com/app-insights/api/external/v1/establishments/{uuid}/{tabla}`
- Auth: `Authorization: Bearer <token>`. El token está en el secret **`INSIGHTS_TOKEN`** del repo (nadie puede leerlo; solo reemplazarlo). **Nunca** pedir que lo peguen en el chat.
- Endpoints que existen: `animals`, `weighings`, `deaths`, `check-outs`. Probados y **no existen** (404): `checkouts`, `events`, `births`, `treatments`, `pregnancy-checks`, `inseminations`, `rodeos`, `cattle-handlings`. Para probar endpoints nuevos usar `scripts/probe_api.py` (workflow "Probar endpoints API").
- Paginación estilo Laravel (`links.next`, `meta.pagination`). Usamos `per_page=100`.
- **`weighings` es lenta**: ~14 s cada 50 filas. Una bajada de ~3.300 pesadas tarda 10–15 min. `animals` es rápida.
- **El entorno de Claude NO llega a la API** (proxy bloquea `api.insightsit.com`). Toda llamada a la API corre en GitHub Actions; después se trae el resultado con `git pull`.

### Columnas útiles
- `animals`: `animal_id`, `visual_tag`, `electronic_tag`, `origin`, `breed_description`, `current_animal_type_description` (categoría), `current_rodeo_description`, `current_status_description`, `check_in_date`, `check_in_type_description`, `check_out_date`, `check_out_type_description`.
- `weighings`: `animal_id`, `weight`, `read_at`, `cattle_handling_name/date` (sesión), `weighing_time_description`, `origin`, `GPV`, `GDPV`, `GPVital`, `GDPVital`, `days_since_first_weight`, `check_in_date`.
- Vienen vacías (por ahora): fecha de nacimiento, condición corporal, preñez, servicio, inseminación.

### Rarezas conocidas
- `check_in_date` de `animals` puede venir mal; la de `weighings` suele venir bien → usar la de pesadas y si no, la primera pesada.
- Nombres con mayúsculas distintas ("San gara" / "San Gara") → unificar en el CSV.
- En capitalización, la columna `origin` guarda el **nombre de la tropa**.
- **Los animales muertos o egresados desaparecen de `animals`.** Hay que sumarlos desde `deaths` y `check-outs` (ver `procesar_quebrachal.py`). En `check-outs`, `movement_type_description` dice el tipo (Muerte, Venta…, "Eliminado" = corrección de carga, ignorar).

---

## 5. GitHub Actions (lecciones aprendidas)

- **Disparadores:** dos crons (principal + respaldo, porque GitHub a veces saltea uno), `workflow_dispatch` y push a scripts/config del campo. Usar minutos raros (ej. `17 6`, `43 9` UTC = 03:17 y 06:43 ART), nunca en punto.
- **Correr a mano:** `gh api -X POST repos/RaiPena/tableros-insights/actions/workflows/datos-<campo>.yml/dispatches -f ref=main`. Cancelar: `gh api -X POST .../actions/runs/<id>/cancel`. Estado: `gh api repos/RaiPena/tableros-insights/actions/runs`. Los logs solo se pueden leer cuando la corrida termina.
- **Commits que no deben disparar la bajada** (diseño, CSV, docs): terminar el mensaje con `[skip ci]`. Si Rai pide no correr la bajada (está corrigiendo datos en la plataforma), usar siempre `[skip ci]`.
- **Guardado sin conflictos:** el paso final hace `git fetch` + `git reset origin/main` + `git add` solo de sus archivos + commit + push, con reintentos. Copiarlo tal cual.
- **Clon local:** si `origin/main` no se actualiza, configurar `git config remote.origin.fetch "+refs/heads/*:refs/remotes/origin/*"`. Antes de editar, siempre `git fetch && git reset --hard origin/main` (el bot commitea datos cada noche).
- Para probar el tablero local: `python3 -m http.server 8765` en la raíz del repo y Playwright (necesita `fetch`, no abre con `file://`).

---

## 6. Diseño (estética Insights)

Ver `quebrachal/index.html` y las capturas. Reglas acordadas con Rai:

**Estructura**
- Sin título grande ni banda azul de encabezado. Arriba una tarjeta blanca con:
  - **pestañas estilo Chrome** sobre una franja azul `#1E88FF`: activa blanca con letra azul, unida al panel; inactivas en blanco sobre azul;
  - a la derecha, etiqueta "Actualizado dd/mm/aaaa · hh:mm hs" (hora argentina; al pasar el mouse, fecha de la última pesada);
  - debajo, filtros en "pastillas" (Propietario, Tropa, Categoría, Campaña… según el campo). Los filtros recalculan todas las pestañas.
- Sin menú lateral (Insights ya tiene uno).
- Fuente Roboto, fondo `#ECEDEF`, tarjetas blancas con radio 14 px.
- KPIs arriba en tarjetas; gráficos en tarjetas con título en negrita, subtítulo gris y botón ⓘ con el "cómo leerlo".
- Al pie: **Control de datos** (desplegable naranja, no pestaña) y **Glosario** (desplegable).
- Responsive: probar a 1600 px y 1000 px. Nada de tarjetas con mucho blanco.

**Texto**
- **Nada de texto que envejezca.** Textos fijos solo para definiciones ("qué muestra", "cómo se lee"). Todo lo que depende de datos lo genera el código o no va. Rai desconfía de frases resumen automáticas: no usarlas.
- Definiciones del glosario de Insights (§8).

**Color (el color tiene que significar algo)**
- Paleta: `#3B6E8F #45C4C9 #F2A23A #E8806B #D6607F #9CC3D5 #7E57C2 #E3C48C #8DC6B1 #C9928A`.
- **Color fijo por propietario** en todo el tablero, asignado por el código según el orden de ingreso de su primera tropa (estable en el tiempo).
- **Rojo** solo para alertas/límites/pérdidas; **verde** solo para "llegó al objetivo"/bien; **azul** para todo lo demás. Si el color no significa nada, un solo color.
- Semáforos cuando hay umbrales (ej. uniformidad: verde < 10 %, amarillo 10–15 %, rojo > 15 %).

**Gráficos**
- Nombres largos → **barras horizontales** (nunca texto torcido).
- Ejes con números redondos.
- Más de ~12 categorías → top N + "Otros". Promedios por grupo solo con **n ≥ 20**, mostrando n entre paréntesis y la línea del promedio general.
- Muchas series (curvas) → color por propietario + resaltar al pasar el mouse.
- Las tablas completas gustan (la gente está acostumbrada): dejarlas anchas, con orden por columna y encabezado fijo.
- Valores visibles en las barras; tooltips en todo.

---

## 7. Catálogo de pestañas y gráficos

Elegir según el campo. Lo de El Quebrachal (recría en capitalización) está marcado con ✔.

| Pestaña | Para qué | Gráficos posibles |
|---|---|---|
| Resumen ✔ | Foto del campo en 10 segundos | KPIs (stock, tropas, kg producidos, GDP, días en el campo, alerta de ganancia negativa); stock por categoría (dona con %, peso prom. y n de propietarios); stock por propietario; stock por rodeo; ingresos por mes |
| Crecimiento ✔ | Cómo engorda cada grupo | Curvas de crecimiento (peso prom. por tropa vs. días en el campo, línea de peso objetivo); de cuánto entraron a cuánto pesan (dumbbell); ganancia diaria por tropa (cajas, rojo si la mediana < mediana del campo); animales con ganancia negativa (tabla con caravana) |
| Proyección ✔ | Planificar salidas | Animales que llegan al peso objetivo por mes (apilado por propietario, ganancia promedio de la tropa, selector de GDP 0,5–0,9); distribución del peso actual con línea objetivo; tabla de salida estimada por tropa con días en el campo hoy y al salir |
| Productividad ✔ | Qué funciona, para la próxima compra | Peso de ingreso vs. ganancia (puntos, por raza, correlación); ganancia por raza (cajas); por vendedor y por origen (n ≥ 20, línea de promedio); uniformidad de la compra (CV del peso de ingreso, semáforo); distribución del peso de ingreso |
| Socios ✔ | Cuenta de la capitalización | Reparto de kg propietario / campo (% por tropa del CSV); detalle por propietario; ficha de tropas completa |
| Bajas ✔ | Muertes y egresos | Muertes por mes y causa, mortandad por tropa, detalle |
| Reproductivo | Campos de cría | Preñez por rodeo, servicio (IA/repaso), condición corporal, parición (cuando la API lo traiga) |
| Sanidad | Tratamientos | Cuando haya endpoint |

Descartados con Rai: "días en el campo vs. kilos" (no aporta), uniformidad del peso *actual* por tropa (el aparte cambia el rodeo, no la tropa), pestaña de alertas (va como KPI + tabla), pestaña de vacas sin datos reproductivos.

---

## 8. Definiciones (glosario de Insights)

- **GPV / GDPV:** kg ganados entre la pesada anterior y la actual / por día.
- **GPVital:** último peso − primer peso registrado. **= kg producidos por animal.**
- **GDPVital:** GPVital ÷ días entre primera y última pesada. **= GDP de vida.**
- **% Eficiencia:** animales con más de 600 g/día.
- **Días en el campo:** desde la fecha de ingreso hasta hoy (o el egreso).
- **Kg en curso / realizados:** de animales en el campo / ya egresados.
- Tomar GPVital/GDPVital de la última pesada de cada animal (coincide con Insights). No estimar pesos faltantes. Animales con una sola pesada no tienen producción.

---

## 9. Forma de trabajar con Rai

- Proponer el paso a paso y esperar aprobación antes de desplegar.
- Probar todo en el **borrador**; pasar a real solo con su "va".
- **No mandar capturas en cada cambio** (solo si las pide o para una maqueta). Decir qué cambió y pasar el link.
- Cuidar los tokens: cambios puntuales con scripts de reemplazo, no reescribir archivos enteros; no releer lo que no hace falta.
- Antes de publicar datos de un cliente en este repo público, confirmar con Rai que el cliente está de acuerdo.
- Al final de cada sesión, actualizar `clientes/<campo>_contexto.md` con lo decidido y lo pendiente.

---

## 10. Privacidad y seguridad

- El repo y Pages son **públicos**: los crudos y `datos.json` se pueden descargar con el link. Solo para clientes que lo aceptan. A futuro: repo privado en el Enterprise o servir el tablero detrás del login de Insights (ver doc de opciones).
- El token es de lectura; cualquiera con escritura en el repo podría usarlo en un workflow. Dar escritura solo a quien la necesite y rotar el token si alguien deja el equipo.

---

## 11. Campos

| Campo | Sistema | Carpeta | Estado |
|---|---|---|---|
| El Quebrachal (Pedro Pinasco, Sgo. del Estero) | Recría en capitalización + 370 vacas de cría propias | `quebrachal/` | En producción. Contexto y pendientes en `clientes/quebrachal_contexto.md` |
