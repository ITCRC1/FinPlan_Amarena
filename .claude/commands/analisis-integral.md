---
description: Análisis integral de rentabilidad, eficiencia y productividad del Budget vs el Forecast, para el FinPlan de esta carpeta
argument-hint: [Budget <año> <versión> vs Forecast <año>]   — vacío = Budget año+1 Working vs Forecast ★ Current
allowed-tools: Bash, Read, Write, Edit, Glob, Grep, SendUserFile
---

Hacé el **análisis integral** para el FinPlan de esta carpeta. Escenarios pedidos: `$ARGUMENTS`.
Si viene vacío, aplicá los de la sección 2. Si una versión pedida no existe, listá las que hay y preguntá.

La especificación completa está abajo. Leela entera antes de abrir un dato: **el paso 0 es obligatorio**.
La copia maestra de este pedido es `C:\Users\User\Documents\FinPlan_CWL\Claude outputs\Pedido_Analisis_Integral_FinPlan.md`.
Los cuatro repos tienen este comando igual. Si se cambia, se cambia allá y se vuelve a copiar a los cuatro.

# Pedido: Análisis integral de rentabilidad, eficiencia y productividad
## Cualquier hotel del grupo · Budget del año siguiente vs Forecast del año en curso

---

## 0. Primero: ¿en qué FinPlan estamos? (obligatorio, antes de cualquier número)

### 0.1 Identificar el hotel por la carpeta de trabajo

| Carpeta | Hotel | `HOTEL_ID` | Servicio backend en Railway | Borradores en |
|---|---|---|---|---|
| `C:\Users\User\Documents\FinPlan_CWL` | Corcovado Wilderness Lodge | `CWL` | `FinPlan_CWL_Backend` | `Claude-Borradores\FinPlan_CWL\` |
| `C:\Users\User\Documents\FinPlan_Amarena` | Amarena | `AMA` | `FinPlan_Amarena-Backend` | `Claude-Borradores\FinPlan_Amarena\` |
| `C:\Users\User\Documents\FinPlan_Oxygen` | Oxygen | `OXI` | `FinPlan_Oxygen Backend` (con espacio) | `Claude-Borradores\FinPlan_Oxygen\` |
| `C:\Users\User\Documents\FinPlan Garden` | Ojochal Gardens | `OJO` | `FinPlan_Gardens_Backend` | `Claude-Borradores\FinPlan_Garden\` |

- Confirmarlo en el código: el valor por defecto de `HOTEL_ID` está en `backend/app/hotel_actual.py`.
- Leer el **`CLAUDE.md` de ESE repo** y la **memoria de ESE proyecto**, en `C:\Users\User\.claude\projects\C--Users-User-Documents-FinPlan-<X>\memory\`. Las reglas de un hotel no se aplican a otro.
- Si la carpeta no es ninguna de las cuatro, **parar y preguntar**.

### 0.2 Conectarse a la base de ESE hotel, y comprobarlo

⚠️ **La trampa más cara de este pedido.** `backend/scripts/_prodenv.py` lee un caché de variables que **es uno solo para todos los repos**, y hoy apunta a la base de CWL. Usarlo desde Amarena leería Corcovado y produciría un informe completo, cuadrado y falso.

1. Desde la raíz del repo del hotel, sacar las variables de **su** backend: `railway variables --service "<servicio de la tabla>" --json`. Guardarlas en el scratchpad como `pgvars_<HOTEL_ID>.json` y apuntar `FINPLAN_PGVARS` a ese archivo. Si `railway` no está enlazado o lo bloquean los permisos, pedirle al owner que lo corra.
2. **Comprobar antes de leer nada:** que `select distinct hotel_id from scenarios` devuelva **solo** el `HOTEL_ID` del repo, y que la tabla `hotels` tenga ese id con el nombre esperado. Si no coincide, **parar y decirlo**.
3. Solo lectura. No escribir, recalcular ni subir nada.

### 0.3 Descubrir la estructura del hotel (no suponerla)

| Qué | De dónde | Para qué |
|---|---|---|
| Categorías de habitación, unidades, orden | `room_type_configs` activas y vigentes para el año (`vigente_desde_anio`) | Sección de Rooms |
| **Sets**: Standard / Villas / Residencias | `room_type_configs.dept_code`: `0115` = Villas, `0116` = Residencias, todo lo demás = Standard | Separar los indicadores |
| Departamentos y si son operados u overhead | `department_catalog` (`default_pl_group`, `parent_dept_code`) | Secciones de P&L y overhead |
| Departamentos de allocation | `ALLOCATION_EXCLUDE` en `backend/app/importers/gl_detail_importer.py` **de ese repo** | Qué netea a cero |
| Meses cerrados | `meses_cerrados_resueltos` (escenario, si no hotel) | Noches disponibles |
| Fuente del ingreso del P&L | `scenarios.revenue_source` (`checkbook` o `drivers`) | Qué número es el del P&L |
| Management fees / royalties | Inputs no operativos del escenario (`pl_manual_inputs` o el no-op por línea) | Sección 6 |
| Líneas de ingreso con valor | `revenue_entries` / `pl_lines` con `line_code` `REV_*` distinto de cero | Qué departamentos operados existen |

- **Si el hotel no tiene Villas** (ningún tipo con `0115`): los indicadores van en **Standard + Hotel**, y el informe lo dice en una línea. Si tiene **Residencias** (`0116`), son un tercer set con el mismo trato.
- Cargar el catálogo de departamentos en el motor **antes** de calcular por departamento, igual que el servidor al arrancar: `pl_engine.set_dept_catalog(...)`. Sin eso, los sub-deptos consolidan distinto y la prueba miente.
### 0.35 PRIMERO los datos frescos, DESPUÉS el reporte (obligatorio)

Owner, 2026-11-28: *«debes asegurarte que los datos se actualicen primero y después, basado en el número, se haga el reporte; veo que este informe está con información vieja»*. El primer reporte salió con un Budget 2027 de $6.167.041. En FinPlan ya era $6.246.323 porque se había recalculado una hora después: el Master File no se había vuelto a refrescar.

1. **Actualizar antes de calcular nada.** Copiar el Master File a la carpeta de trabajo y refrescar **todas** sus tablas contra FinPlan. Hacerlo sin la llave del owner: backend local contra la base de producción, solo lectura, llave de prueba. Anotar la hora.
2. **Comprobar que lo refrescado = FinPlan ahora.** Total revenue, GOP y net profit de cada versión contra producción (`pl_lines` del Budget). Para el Forecast, comparar contra la pantalla o el consolidado, porque el forecast rodante no guarda `pl_lines`. Si algo no coincide, no se escribe el reporte.
3. Recién entonces calcular, graficar y escribir.
4. **El entregable es el Word (.docx).** El PDF es solo para mirarlo. La portada y el anexo dicen la **hora exacta** de los datos y el resultado de la comparación del paso 2.
5. Si alguien recalcula FinPlan mientras se escribe, el reporte queda viejo: antes de entregar, repetir el paso 2.

### 0.4 Si el hotel tiene Master File en vivo, el análisis se apoya en él

El Master File es el libro que el dueño ya abre y refresca: tiene las tablas de FinPlan (tMotor, tGL, tPosiciones, tHabitaciones, tEstadisticas…) y las pestañas armadas. **Si existe, el informe se construye sobre ese libro y no por fuera.** Así cada cifra del documento es una celda que el dueño puede encontrar.

1. Buscar el más nuevo en la carpeta de borradores del hotel y en `Downloads` (`*Master_File*.xlsx`). Tomar el de fecha de modificación más reciente: el owner le agrega pestañas propias. En CWL, al 28-nov, es `2026-11-28_CWL_GL_y_Master_File_v16.xlsx`.
2. Leerlo **con Excel**, que calcula las fórmulas; openpyxl no las calcula. No refrescarlo: usar lo que el owner ya refrescó y anotar la fecha de lectura (`INFO|leido` de RV Data, o la columna `Leido` de las tablas). Si está viejo, pedirle que haga **Datos → Actualizar todo**.
3. Revisar **AM97 Controls** (todos en 0) y **AM98 Versions** (qué versión es cada columna). Si algo no cuadra, decirlo antes de escribir.
4. Mapa de secciones a pestañas, para CWL:

| Sección del informe | Pestañas del Master File |
|---|---|
| A · Crecimiento y FTE por mes | **AM24 Owner Growth** (página del dueño), AM10 Decisions §1 |
| 1 · Indicadores líderes | AM09 Key Indicators, AM01 Rooms KPIs |
| 2 · Rooms, Standard vs Villas | AM08 Standard vs Villas, AM11 Rate by month, AM12 Volume by month, AM14 Occupancy & Payroll |
| Reconstrucción de cada línea de ingreso | Resumen, 0 Paso a paso, R1–R8, RV3 Inputs |
| 3 · Departamentos operados | AM22 Profit by Dept, AM15 OPEX / AM16 Payroll / AM17 Cost by Dept |
| 4 · GOP y puente | AM02 FY Summary, AM07 Flow-through, AM23 Flow Through |
| 5 · Overhead | AM22, AM15–AM17 (departamentos de overhead) |
| 6 · Management fees y resultado | AM02, AM18 Property Expen by Dept, AM03 Monthly P&L |
| 7 · Productividad y FTE | AM19 FTE Analysis, AM24 §A.4, AM14 |

5. **Si una cifra del informe no sale igual que en la pestaña, manda la pestaña.** Si la pestaña está mal, se dice y se propone la corrección; no se escribe un número distinto en silencio.
6. **No modificar el libro del owner.** Las mejoras van en una copia nueva (`_vN+1`) en la carpeta de borradores, y se avisa qué cambió.

Sin Master File, se lee producción como dice 0.2 y 0.3.

---

## 1. Objetivo

Hacer un análisis integral del Budget del hotel contra su Forecast, con tres preguntas:

1. **Rentabilidad:** ¿cuánto deja el hotel y en qué línea se gana o se pierde?
2. **Eficiencia:** ¿cuánto cuesta producir cada dólar de ingreso y cada noche ocupada, por departamento?
3. **Productividad:** ¿cuánto ingreso y cuántos huéspedes atiende cada FTE y cada dólar de planilla?

El recorrido sigue el P&L USALI de arriba hacia abajo: indicadores líderes → Rooms → departamentos operados (costo, planilla, opex) → GOP → overhead por departamento (costo, planilla, opex) → management fees → EBITDA → net profit.

No alcanza con mostrar números. **Cada variación importante tiene que explicar su causa**: volumen, tarifa, estructura nueva o un supuesto del budget. Tiene que terminar en una pregunta concreta para el gerente responsable.

### Para quién es: el DUEÑO

El lector es el **dueño del hotel**, no el contador. Tiene que poder responder en dos minutos, sin conocer USALI:

> **¿Mi hotel crece más en lo que vende que en lo que gasta?**

- Arriba de todo va la **sección de Crecimiento** (punto 4, sección A): ingresos, noches y ocupación contra costo total, gasto total y planilla total, más el FTE mes por mes. Todo lo demás es el respaldo de esa página.
- Lenguaje simple. Cada término técnico se explica la primera vez que aparece, en una línea: «GOP = lo que deja la operación antes de los cargos del dueño».
- Cada cuadro abre con **una frase** que dice qué significa, por ejemplo: «El ingreso crece 12% y el gasto total 18%: el hotel gasta más por cada dólar que vende».
- **Idioma:** el del reporte a dueños de ese hotel. En CWL es **inglés**. Si no se sabe, preguntar antes de escribir.

---

## 2. Escenarios y columnas

Por defecto, si el pedido no dice otra cosa:

| Rol | Escenario | Cómo se identifica |
|---|---|---|
| **Principal** | BUDGET del año siguiente, versión **Working** | `type=BUDGET, year=<año+1>, version=Working`. Si no existe Working, listar las versiones y preguntar |
| **Comparación** | FORECAST del año en curso, **★ Current** | `is_current_forecast = true`. No adivinar el nombre de la versión |
| *(opcional)* Contraste | ACTUAL del año anterior | **Solo si el pedido lo nombra.** Owner, 2026-11-28: «solo mete Forecast 2026 y Budget 2027». Nunca el espejo «Pre-Cierre» |

**Columnas de cada cuadro:**

`Forecast | Budget | Var $ | Var % | % del ingreso (Forecast y Budget)` — sin otras versiones salvo que el pedido las nombre.

Cuando aplique, agregar **POR** (por noche ocupada) y **PAR** (por habitación disponible).

- **Var = Budget − Forecast.** Cada varianza se marca **favorable** o **desfavorable** según el tipo de línea. En ingreso y utilidad, más es favorable. En gasto, más es desfavorable.
- **Solo las dos versiones pedidas.** El actual del año anterior entra únicamente si el pedido lo nombra.
- Indicar el **corte del Forecast**: qué meses son reales y cuáles proyectados (`actuals_through`).

---

## 3. Reglas que no se discuten

- **Allocations:** los departamentos de `ALLOCATION_EXCLUDE` de ese repo netean a cero y no entran a los totales operativos. En CWL, por ejemplo: Cafetería 0220 entera, y la planilla e insumos de Lavandería interna 0161. La cuenta 4xxx «Distribución» no es ingreso. Si el análisis muestra saldo en uno de ellos, es un error del análisis.
- **Sets de habitación:** Villas y Residencias consolidan en Rooms en el P&L, pero los indicadores y el análisis de Rooms **las muestran aparte**.
- **Management fees:** se calculan como % × **Total Revenue** del mes. Verificar el % y la base de **cada** escenario. No suponerlos ni copiarlos de otro hotel.
- **Noches disponibles:** de `scenario_stats` (respetan los meses cerrados y las unidades con vigencia). Nunca unidades × 365.
- **Ingreso:** si `revenue_source = checkbook`, el número del P&L es el Revenue Checkbook. Si es `drivers`, lo calcula el motor (tarifas × ocupación + paquete por pax-noche + montos fijos).
- Montos en USD con 2 decimales. Porcentajes con 1 decimal. Sin abreviar a «K» o «M» en los cuadros.

---

## 4. Estructura del informe

### ★ El eje del análisis (owner, 2026-11-28: «muy importante»)

> *«Analizar el incremento de ingresos, separando las habitaciones estándar y las nuevas villas, y la relación del crecimiento de opex, payroll, costo. Y cuáles departamentos son los que están creciendo más, versus el crecimiento de los room nights.»*

Todo el informe se ordena alrededor de tres preguntas, y cada una tiene su cuadro y su gráfico:
1. **¿De dónde sale el crecimiento del ingreso?** Rooms Standard (separado en efecto volumen y efecto tarifa), Villas nuevas (habitación + paquete que traen sus huéspedes) y cada línea no-room. En $ y en % del crecimiento total.
2. **¿Crece el gasto más o menos que el ingreso?** Costo, planilla y opex, cada uno contra el ingreso y contra las **noches ocupadas**.
3. **¿Qué departamentos crecen más?** Ranking de departamentos por crecimiento de su gasto (costo + planilla + opex), con su **elasticidad**: crecimiento del gasto ÷ crecimiento de las noches ocupadas. Mayor que 1 = crece más que el volumen. Separar operados de overhead.

### A. Crecimiento: lo que entra contra lo que sale (la primera página del dueño)

> **En CWL esta página ya existe en vivo: pestaña `AM24 Owner Growth` del Master File.** Se arma con `backend/scripts/master_file/agregar_crecimiento.py`. El informe la usa tal cual y suma la lectura escrita. En otro hotel, armarla igual (A.1 a A.4) o correr el mismo script sobre su Master File si sus tablas tienen los mismos nombres.
>
> En AM24, «gasto total» = costo + planilla + opex **sin** los centros de allocation, más el residuo que esos centros no repartieron (en el Actual 2025 fueron $98,16). Así coincide con el P&L: ingreso − GOP. El FTE del Forecast y del Actual se escribe a mano en sus filas amarillas, porque FinPlan solo guarda FTE en los Budget. Si están vacías, el informe lo dice y **no lo inventa**.

**A.1 Cuadro de crecimiento.** Una fila por concepto, con tres columnas de valores (Actual año anterior, Forecast, Budget) y el **crecimiento %** de cada salto (actual → forecast, forecast → budget):

| Concepto | Actual año ant. | Forecast | Budget | Crec. % F vs A | Crec. % B vs F |
|---|---|---|---|---|---|
| **Ingreso total** | | | | | |
| Ingreso de habitaciones | | | | | |
| **Noches ocupadas** | | | | | |
| Noches disponibles | | | | | |
| **Ocupación %** (crecimiento en puntos) | | | | | |
| ADR | | | | | |
| Huéspedes (pax-noche) | | | | | |
| **Costo total** (costo de ventas, clase 5) | | | | | |
| **Planilla total** (clase 6, todos los departamentos) | | | | | |
| **Gasto operativo total** (opex, clase 7) | | | | | |
| **Gasto total** = costo + planilla + opex | | | | | |
| GOP | | | | | |
| Management fees | | | | | |
| Net Profit | | | | | |
| **FTE promedio del año** | | | | | |

Debajo del cuadro, en grande, **las tres comparaciones que el dueño tiene que ver**:
- **Ingreso vs gasto total:** «el ingreso crece X% y el gasto total Y%». La brecha, en puntos.
- **Noches vs planilla:** «las noches crecen X% y la planilla Y%; el FTE pasa de A a B».
- **Ingreso vs costo de ventas:** ¿el costo sigue al ingreso o crece más rápido?

Agregar la versión **por noche ocupada** de las mismas cifras: ingreso, costo, planilla, gasto total y GOP por noche ocupada. Así se ve si el crecimiento es por volumen o porque cada noche cuesta más.

**A.2 Gráfico** de barras o índice (Actual año anterior = 100): ingreso, noches, gasto total y planilla, en el mismo gráfico. Ahí se ve a simple vista qué crece más rápido.

**A.3 FTE por mes.** Un cuadro con los 12 meses y el promedio del año. Filas: FTE total del hotel en Actual, Forecast y Budget; noches ocupadas del mes; **FTE por cada 100 noches ocupadas**; planilla del mes; planilla por FTE.
- Abrir el FTE del Budget **por departamento** (operados y overhead) en un segundo cuadro mensual.
- Marcar los meses donde la ocupación baja y el FTE no baja en la misma proporción.
- De dónde sale el FTE: en el Budget, de las posiciones de planilla (FTE por mes). En el Forecast y el Actual, del FTE que tengan cargado. Si un escenario no tiene FTE, decirlo y no inventarlo.

**A.4 Una conclusión en tres líneas para el dueño**: si el hotel gana o pierde eficiencia, dónde está la brecha más grande, y la decisión que propone.

### 0. Resumen ejecutivo (una página, después de la de Crecimiento)
- Cinco a siete hallazgos, cada uno con su $ y su %, contra el Forecast y contra el actual.
- Cuadro de P&L con estas líneas: Total Revenue, GOP, GOP %, Management Fees, EBITDA, Net Profit, Net Margin %, FTE promedio.
- Cuadro de indicadores de habitaciones **por set** (Standard · Villas · Hotel, o los sets que tenga el hotel). Lleva Occupancy, ADR, RevPAR, TRevPAR, noches ocupadas, pax-noche y GOPPAR (este último con reparto).
- Un semáforo por área (Rooms, cada departamento operado, Overhead, below-GOP): 🟢 mejora, 🟡 a vigilar, 🔴 riesgo.
- **Las tres decisiones** que gerencia debería tomar antes de aprobar el budget.

### 1. Indicadores líderes, SEPARADOS por set

**Todos los indicadores se presentan por set: Standard, Villas (y Residencias si existen) y Hotel total.** El total va al final. Cada bloque lleva Budget, Forecast, Var y actual, anual y mes por mes.

- Un set que **no existía** en el Forecast o en el actual (por ejemplo, Villas nuevas) lleva esas columnas vacías, y se dice. En ese caso, la comparación justa del set Standard es **Standard del Budget vs hotel del Forecast/actual**.
- **Cómo se reparte entre sets lo que no es de una sola categoría:**

| Concepto | Regla de reparto |
|---|---|
| Room Revenue, noches, pax | Directo, por categoría |
| Líneas del paquete por pax-noche (Food, Beverage, Tours, Transporte, Sustainability…) | Por **pax-noche** de cada set |
| Líneas que son % del Room Revenue (Retail, Innoceana…) | Por **Room Revenue** de cada set |
| Montos fijos digitados (Spa, Laundry externo, F&B Misc…) | No se reparten; quedan en el hotel |
| Gasto de Rooms (planilla, opex) | Lo cargado directo al depto del set (`0115`, `0116`) va a ese set. El resto queda en Standard. Si el depto del set no tiene gasto, decirlo: muestra ingreso sin costo |
| Gasto de departamentos operados | Por **pax-noche**. Es un reparto, y se dice |
| Overhead | Por **noches ocupadas**, solo para GOPPAR y CPOR. Es un reparto, y se rotula así |

Cada indicador repartido (TRevPAR, GOPPAR, CPOR) lleva la nota «incluye reparto» con la regla usada.

| Indicador | Fórmula (por set y total) |
|---|---|
| Noches disponibles / ocupadas | `scenario_stats` y detalle por categoría |
| Ocupación % | ocupadas ÷ disponibles |
| ADR neto | Room Revenue ÷ noches ocupadas |
| RevPAR | Room Revenue ÷ noches disponibles |
| **TRevPAR** | Total Revenue ÷ noches disponibles |
| Huéspedes, pax por habitación | pax-noche ÷ noches ocupadas |
| Ingreso por huésped-noche | Total Revenue ÷ pax-noche |
| **GOPPAR** | GOP ÷ noches disponibles |
| **CPOR** (costo por noche ocupada) | gasto operativo total ÷ noches ocupadas |
| Planilla % del ingreso | Payroll total ÷ Total Revenue |
| FTE promedio · ingreso por FTE · huéspedes por FTE | FTE de planilla |
| **Flow-through** | ΔGOP ÷ ΔTotal Revenue (Budget vs Forecast) |
| Ocupación de punto de equilibrio | la ocupación con GOP = 0, dado el ADR y los costos fijos |

Cerrar la sección con:
- **Efecto tarifa vs efecto volumen** en Standard: cuánto del cambio de ingreso de Rooms viene de más noches y cuánto de más ADR.
- **El aporte incremental de cada set nuevo**: noches, pax, ingreso total (Rooms + paquete + líneas %) e ingreso por noche ocupada, frente al de Standard.
- **Cuánto del crecimiento del hotel viene de cada set**, en $ y en %.

### 2. Rooms
- Por categoría de habitación: noches, ocupación, ADR, ingreso y mix %, agrupadas por set.
- Estacionalidad: la del propio hotel (temporada alta contra baja, según sus meses), y cómo cambia del Forecast al Budget.
- Supuestos del budget que más mueven el número: tarifa rack, factor neto de canales, ocupación, pax por habitación. Para cada uno, la sensibilidad: cuánto mueve el ingreso un punto de ocupación, un 1% de tarifa o 0,1 de pax.
- Gasto de Rooms **separado** en costo, planilla (6xxx) y opex (7xxx), con el CPOR de Rooms por set.

### 3. P&L USALI: departamentos operados
Para **cada** departamento operado con ingreso en ese hotel (según la sección 0.3):

| Línea | Budget | Forecast | Var $ | Var % | Actual | % del ingreso del depto |
|---|---|---|---|---|---|---|
| Ingreso | | | | | | |
| Costo de ventas (5xxx) | | | | | | |
| Planilla (6xxx) | | | | | | |
| Opex (7xxx) | | | | | | |
| **Gasto operativo total** | | | | | | |
| **Utilidad departamental** | | | | | | |
| Margen departamental % | | | | | | |

Además, para cada departamento:
- Las **3 a 5 cuentas** que más se mueven, con el detalle (seg3) cuando exista, y si son estructura nueva (en cero el año anterior), volumen o tarifa.
- En F&B: **food cost %** y **beverage cost %** sobre su ingreso, y el ratio Beverage/Food del budget contra el real.
- En los departamentos que venden servicios a huéspedes (tours, transporte, spa…): costo por huésped, y si el costo acompaña al ingreso.

### 4. GOP
- Total Operating Profit (suma de departamentos) − Overhead = **GOP**.
- GOP $, GOP % del ingreso, GOPPAR y flow-through contra el Forecast y el actual.
- **Puente de GOP del Forecast al Budget**: ingreso de cada departamento, costo de ventas, planilla, opex operativo, overhead y repartos. Que cierre al centavo.

### 5. Overhead (departamentos no operados)
Misma apertura que la sección 3. Para cada departamento de overhead del catálogo de ese hotel (Administración, Ventas y Marketing, Mantenimiento, Sistemas, Utilities…), y los de allocation **solo para mostrar que netean a cero**:

| Línea | Budget | Forecast | Var $ | Var % | Actual | % del Total Revenue | PAR |
|---|---|---|---|---|---|---|---|
| Costo (5xxx, si aplica) | | | | | | | |
| Planilla (6xxx) | | | | | | | |
| Opex (7xxx) | | | | | | | |
| **Total del departamento** | | | | | | | |

- Overhead total como % del ingreso. Revisar si crece más rápido que el ingreso.
- Utilities: la energía (y el generador, si el hotel lo tiene) contra la ocupación, mes a mes. ¿Es fijo o sigue al volumen?
- Comisiones de venta y de tarjetas: ¿dónde caen y cuánto pesan?

### 6. Debajo del GOP: management fees y resultado neto
Con el detalle de cada línea que el hotel tenga cargada:

1. **Management Fees** y **Royalties**, si aplican:
   - % configurado en cada escenario.
   - **Base de cálculo**: verificar que sea Total Revenue, y recalcularlos a mano: fee = % × ingreso, mes por mes.
   - Variación descompuesta en **efecto ingreso** (cambió la base) y **efecto tasa** (cambió el %).
   - Peso de los fees sobre el GOP: fees ÷ GOP.
   - Si el contrato tiene un incentive fee sobre GOP que el modelo no calcula, decirlo.
2. Renta, seguro de propiedad y otros no operativos → **Total Non-Op**.
3. **EBITDA antes de capital**, reserva de capital y capex grande, **EBITDA después de capital**.
4. Gastos financieros (intereses, leasing, diferencial cambiario) y depreciación.
5. **EBT**, impuesto sobre la renta (con la tasa del escenario; cero si el EBT es negativo) y **Net Profit**.
6. Net Margin %, y la cascada **Ingreso → GOP → EBITDA → Net Profit** en $ y en % del ingreso, para el Budget, el Forecast y el actual.

### 7. Productividad y eficiencia
- **FTE por departamento**, mes a mes, contra la ocupación: ¿el FTE baja en temporada baja en la misma proporción que las noches?
- Productividad **por set**: noches ocupadas y huéspedes por FTE de Rooms. ¿Los sets nuevos traen posiciones propias o los atiende el personal de Standard?
- Planilla por FTE, planilla por noche ocupada y planilla por huésped, por departamento.
- **Costo fijo vs variable** por departamento: qué parte del gasto sigue a la ocupación y qué parte no.
- Ingreso por FTE y GOP por FTE, comparando el Budget con el Forecast y el actual.
- Si ese hotel tiene un ejercicio de proporcionalidad o de headcount en su carpeta de borradores, citar sus conclusiones **sin cargarlas a FinPlan**.

### 8. Variaciones que hay que explicar
- Umbral: **|Var| ≥ $10.000 y ≥ 10%** en cualquier línea o depto. Ajustarlo en proporción si el hotel es mucho más chico, y decir qué umbral se usó. Además, toda cuenta que estaba en **cero** en el Forecast o en el actual y aparece en el Budget.
- Clasificar cada una:
  - **volumen**: sigue a la ocupación;
  - **tarifa/precio**;
  - **estructura nueva**: posición, contrato o cuenta nueva;
  - **supuesto del budget**: por ejemplo «% no consume» o pax por habitación;
  - **reclasificación** entre cuentas o departamentos.

### 9. Riesgos, oportunidades y preguntas para gerencia
- Riesgos: lo que puede hacer que el budget no se cumpla, con su $ estimado.
- Oportunidades: ahorros o ingresos posibles, con su $.
- **Preguntas concretas por gerente**: por ejemplo «¿Por qué el opex de Mantenimiento sube 18% con 6% menos noches?».

### 10. Anexo de controles (todos tienen que dar ✓)
- La base leída es la del hotel del repo: `hotel_id` único = `HOTEL_ID` (paso 0.2).
- Total Revenue del P&L = Revenue Checkbook (si la fuente es checkbook).
- Suma de los departamentos = totales del P&L, en ingreso, gasto operativo y overhead.
- En la sección A: costo + planilla + opex = gasto operativo + overhead del P&L, sin los departamentos de allocation. Además, ingreso − gasto total = GOP.
- El FTE promedio del año = promedio de los 12 meses del cuadro A.3 (los meses cerrados cuentan como 0 y se dice).
- GOP = Operating Profit − Overhead.
- Management fee = % × Total Revenue, mes por mes.
- Net Profit = EBT − impuesto. El impuesto es cero cuando el EBT es negativo.
- Los departamentos de allocation netean a cero. La cuenta «Distribución» no aparece como ingreso.
- Noches ocupadas ≤ noches disponibles, todos los meses, en cada set.
- La suma de los sets = Hotel, en noches, pax e ingreso de Rooms y en cada indicador repartido.
- Las cifras del Budget y del Forecast coinciden con la pantalla P&L del FinPlan de ese hotel (anotar la hora de lectura).

---

## 5. Cómo se escribe el análisis

- Escrito **para el dueño**: claro y directo, en el idioma de su reporte (punto 1). Primero la cifra, después la causa, después la decisión o la pregunta. El detalle técnico queda en las secciones de respaldo y en el Excel.
- Cada afirmación lleva su número. Nada de «el gasto sube un poco».
- No acusar a un departamento sin mirar el contraste con el actual y la ocupación: un gasto que sube con más noches puede ser eficiencia.
- Separar **lo que dice el budget** (supuesto) de **lo que pasó** (el actual y los meses reales del Forecast).
- Si un dato no está o no cuadra, decirlo en el informe; no rellenar.

---

## 6. Entrega

1. **Documento** (Word, tamaño carta u oficio): portada con el hotel y los escenarios, **la página de Crecimiento (sección A) primero**, resumen ejecutivo, secciones 1–9 con cuadros y gráficos (cascada del GOP, flow-through, FTE vs ocupación, mix por set), y anexo de controles.
2. **Excel de soporte** con un cuadro por pestaña y las fórmulas visibles, para que cada cifra del documento se pueda rastrear.
3. Nombres de archivo, con el código del hotel:
   - `AAAA-MM-DD_<HOTEL_ID>_Analisis_Integral_B<aa>_vs_F<aa>_vN.docx`
   - `AAAA-MM-DD_<HOTEL_ID>_Analisis_Integral_B<aa>_vs_F<aa>_soporte_vN.xlsx`
   - Los dos van como **borrador** en la carpeta de borradores de ESE hotel (tabla 0.1) hasta que el owner los apruebe.
4. Al entregar: el hotel, la hora de lectura de los datos, la versión exacta de cada escenario, y la lista de controles con su resultado.

---

## 7. Lo que NO hacer

- No leer una base sin haber comprobado que es la del hotel del repo (paso 0.2).
- No modificar nada en FinPlan: ni recalcular, ni guardar, ni subir archivos. Solo lectura.
- No usar el espejo «Pre-Cierre» como ACTUAL.
- No sumar los departamentos de allocation a los totales operativos.
- No mezclar sets en los indicadores ni en el análisis de Rooms; en el P&L consolidado sí van juntos.
- No presentar un indicador repartido entre sets sin decir la regla de reparto.
- No copiar supuestos, porcentajes ni reglas de un hotel a otro.
- No dar por buena una cifra que no cuadra contra la pantalla P&L de ese FinPlan.
