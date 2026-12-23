# El Quebrachal — contexto del cliente

- **Propietario del campo:** Pedro Pinasco. Santiago del Estero.
- **Sistema principal:** recría en **capitalización** de hacienda de otros socios (propietarios).
- **Cría propia:** ~370 vacas (origen "Bandera"), en experimentación. Sin trabajo de manga todavía: solo suman al stock. Análisis reproductivo queda para cuando haya datos.
- Uso en Insights: producción (no facturación).

## Capitalización
- Cada **tropa** = conjunto de animales con el mismo origen (lugar de compra) y el mismo propietario. Un propietario puede tener muchas tropas.
- En Insights, la columna **origen** guarda el **nombre de la tropa** (E-1, IG-2, IP-8…).
- La tabla `quebrachal_tropas.csv` relaciona tropa → propietario, origen real, estado de llegada y vendedor. Manda este archivo: si la plataforma difiere, se corrige la plataforma.
- Pesadas: ingreso (individual), salida de invierno, a veces verano, y final. Con ellas se calculan **kilos producidos por animal**; los kilos se reparten según el porcentaje pactado con cada propietario.

## Análisis pedidos
1. Recría: stock, kilos producidos y ganancia diaria por animal, tropa y propietario; seguimiento para notificar a los socios.
2. Vacas: stock (reproductivo más adelante).
3. Descriptivo: origen, raza, peso de ingreso y productividad; stock actual y egresos acumulados. Más adelante, algo predictivo.

## Notas de datos (03/12/2026)
- API: `GET /app-insights/api/external/v1/establishments/{uuid}/weighings`, paginada, lenta (~14 s cada 50 filas).
- La fecha de ingreso (`check_in_date`) estaba mal cargada (casi todo 01/12/2026); se corrige en la plataforma. El tablero asume que está bien.
- Tropas IG-6 e IP-3 están en el Excel pero no en la API todavía.
- Todavía no hay egresos cargados.

## Glosario de Insights (para usar las mismas definiciones)
- **GPV**: kg ganados entre la pesada anterior y la actual. **GDPV** = GPV / días entre pesadas (kg/día).
- **GPVital**: kg ganados desde el primer peso registrado (peso actual − primer peso). **GDPVital** = GPVital / días en el sistema.
- **Total kg (vida)**: suma de GPVital. **% Eficiencia**: % de animales con más de 600 g/día.
- Mediana, cuartiles, IQR, desvío estándar: estadística habitual sobre los pesos.

## Modelo del tablero
- Unidad = **tropa** ("bolsita"): ingreso → en campo → egresados / muertos → cerrada. Campaña = año de ingreso.
- Kg producidos **en curso** (en campo, GPVital a la fecha) y **realizados** (egresados).
- Reparto: % de lo producido por tropa (columna de `quebrachal_tropas.csv`, valores supuestos al 03/12/2026).
- Stock sale de la API `animals`; kilos de `weighings`; muertes de `deaths`; egresos de `check-outs`.

## Estado al 05/12/2026
- Tablero real: https://raipena.github.io/tableros-insights/quebrachal/ (pestañas: Resumen, Crecimiento, Proyección, Productividad, Socios, Bajas). Borrador igual al real.
- Peso objetivo: 360 kg (`clientes/quebrachal.json`). % de reparto por tropa: **supuestos** (50 % / 40 %, EQ-1 100 %).
- Tropas corregidas en la plataforma el 04/12: IP-3 ya tiene sus 76 animales; IG-6 tiene 105.

## Pendientes
- IG-2: Insights 65 animales vs. tabla 170 (los 105 de IG-6 salieron de IG-2). Definir cuál está mal.
- IP-1: Insights 97 vs. tabla 156.
- Fila "Sin origen" (76) de la tabla de tropas: ya no corresponde (son IP-3). Rai tiene que confirmar si se borra.
- Vacas (Bandera) con fecha de ingreso 01/12/2026.
- Cargar los % de reparto reales y el precio por kg (para "valor de lo producido").
- Ideas a futuro: animar las curvas de crecimiento en el tiempo; vista 3D del campo (necesita plano de potreros).

## Actualización 23/12/2026
- Nuevo propietario **OPAB**, tropa **OPAB-S1** (109 an.): Nueva Pompeya, Fede Comisionista, estado Regular, 50 % de lo producido.
- IG-2 (64) e IP-1 (97): se desestiman las diferencias; la tabla de tropas se igualó a Insights.
- Fila "Sin origen" eliminada de la tabla de tropas.
- Pendiente: vaca V991 (982000454633894) sin origen y sin pesadas, hasta que pasen el dato.
- Desde el 23/12 la tabla de tropas la editan Rai y Mica directo en GitHub: https://github.com/RaiPena/tableros-insights/edit/main/clientes/quebrachal_tropas.csv . Al guardar, el workflow "Recalcular El Quebrachal (tabla de tropas)" actualiza el tablero en 1–2 min.
- Desde el 23/12 el tablero tiene la pestaña **Cargar tropas**: se edita la tabla de tropas desde el tablero (agregar, borrar, deshacer, guardar). Al guardar pide una clave (token de GitHub de Rai, con permiso Contents de este repo); se recuerda por navegador. Las tropas que aparecen en Insights y no están en la tabla se agregan solas en celeste.
- 23/12: las muertes y egresos no aparecían porque esos animales salen de la API `animals`. El cálculo ahora los suma desde `deaths` y `check-outs` (fecha = la del egreso; causa = la de la muerte). Los movimientos "Eliminado" se ignoran (corrección de carga). Primeras bajas: 3 muertes (2 vacas Bandera, 1 novillo IG-2). IG-2 = 65 ingresados.
