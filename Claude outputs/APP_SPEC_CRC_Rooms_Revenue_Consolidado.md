# CRC Rooms Revenue — App Consolidada de Portafolio
## Especificación completa para construir la app (Forecast vs Budget, todos los hoteles)

**The Costa Rica Collection · Finance & Project Control**
Versión 2.0 · 14-oct-2026 · Basada en el trabajo hecho con Claude para Corcovado Wilderness Lodge (CWL) y Amarena.

Este documento describe todo lo que hoy se hace a mano con Claude, convertido en una sola app que **consolida los cuatro hoteles** (Corcovado, Oxígeno, Amarena y Ojochal) en pestañas y vistas, para **presentar a los dueños en una sola sesión**. Cubre:

- de dónde salen los datos;
- qué cálculos se hacen;
- qué vistas y reportes produce;
- con qué formato y qué reglas de redacción.

Está escrito para entregarlo a Claude (Proyecto o Claude Code) o a un desarrollador como especificación.

---

## 0. Cómo usar este documento en un Proyecto de Claude

1. Crear un Proyecto: **"CRC · Rooms Revenue Consolidado"**.
2. Subir este archivo a **Conocimiento del proyecto** (Project knowledge).
3. Pegar en **Instrucciones del proyecto** el bloque de la sección 14. Es un resumen corto de las reglas.
4. Subir también, si se quiere, los archivos base de cada hotel (libros Excel del budget y propuestas previas).
5. Primer mensaje sugerido: *"Construye la app según APP_SPEC_CRC_Rooms_Revenue_Consolidado.md. Empieza por el MVP (sección 12, fase 1)."*

---

## 1. Objetivo

Una app web que, para el portafolio de CRC, compare el **Forecast del año en curso** contra el **Budget del año siguiente** (solo ingreso de habitaciones):

- hotel por hotel, y
- **consolidado**.

Debe permitir:

1. **Vista Portafolio**: total de los 4 hoteles, aporte de cada uno, semáforo consolidado mes a mes y por temporada.
2. **Pestaña por hotel**: el mismo análisis que hoy se hace por hotel (KPIs, mes a mes, trimestres, por tipo, propuesta previa, probabilidad o escenarios).
3. **Modo Presentación a dueños**: secuencia de pantallas limpias (portafolio → cada hotel → cierre) para proyectar en la reunión, sin controles de edición.
4. **Exportar**:
   - deck consolidado (PDF y PPTX);
   - reporte consolidado (Word y PDF);
   - Excel consolidado;
   - los entregables individuales por hotel (sección 8).
5. **Nota de correo** en tono "solo números", por hotel o consolidada.

La app se corre **a demanda**, con una **fecha de corte** común para todos los hoteles.

---

## 2. Hoteles del portafolio (tabla de configuración)

La configuración debe ser **editable** desde la app (pantalla *Configuración*), no fija en el código.

| Sigla | Hotel | FinPlan (frontend) | Backend API | Modo esperado | Carpeta de salida |
|---|---|---|---|---|---|
| CWL | Corcovado Wilderness Lodge | https://finplan-cwl.up.railway.app | https://finplancwl-backend.up.railway.app/api | **A** (por tipo + pacing Opera) | `C:\Users\User\Documents\FinPlan_CWL\Claude outputs` |
| OXY | Oxígeno (Oxygen Jungle Villas) | *por configurar* | *por configurar* | B (por detectar) | `...\FinPlan_Oxygen\Claude outputs` |
| AMR | Amarena | https://finplan-amarena.up.railway.app | https://finplanamarena-backend.up.railway.app/api | **B+** (por tipo, sin pacing) | `C:\Users\User\Documents\FinPlan_Amarena\Claude outputs` |
| OJO | Ojochal (Ojochal Garden Villas) | *por configurar* | *por configurar* | B (por detectar) | `...\FinPlan Garden\Claude outputs` |

Campos de configuración por hotel:

- sigla, nombre y color del hotel (para gráficos);
- URLs de frontend y backend;
- moneda (USD);
- mes de apertura (por ejemplo, Amarena abrió en marzo de 2026);
- meses cerrados del año en curso;
- tipos de habitación y su **categoría del usuario** (agrupación del libro base);
- factor neto del budget (por ejemplo, Amarena 0.8325);
- escenarios por defecto (Forecast y Budget);
- archivo base opcional y propuesta previa opcional;
- incluir o excluir del consolidado (casilla).

**Modos de datos**:

- **Modo A**: Forecast y Budget por tipo, más reservas en libros, STLY y pacing → Monte Carlo.
- **Modo B+**: por tipo, sin pacing → matriz de escenarios y regresión.
- **Modo B**: solo totales mensuales → matriz de escenarios.

La app **detecta automáticamente** el modo de cada hotel según los datos que respondan. Arma solo las secciones posibles y lista qué se omitió y por qué. Por ejemplo: "pacing no disponible: `/pacing/mes` devuelve 404".

---

## 3. Fuentes de datos

### 3.1 FinPlan (API REST, solo lectura)

- **Autenticación**: el usuario inicia sesión **él mismo** en cada FinPlan. La app usa el token de esa sesión (`localStorage.finplan_token`) o un login propio de la app contra cada backend.
  - Un token por hotel, solo en memoria.
  - **Nunca guardar contraseñas.**
- **Header**: `Authorization: Bearer <token>`.
- **Todas las rutas llevan barra final**. Sin ella, el redirect rompe CORS.
- Si un hotel responde 401, se marca "sesión vencida", se pide al usuario volver a entrar en ese hotel y no se insiste más de dos veces. Los demás hoteles siguen funcionando.

| Endpoint | Devuelve | Uso |
|---|---|---|
| `GET /scenarios/` | id, type (FORECAST/BUDGET/ACTUAL), version (Working/Final/…), year | Elegir escenarios |
| `GET /scenarios/{id}/room-stats-entry/{mes}/` | Por tipo: units, nights_available, nights_occupied, revenue, pax | Forecast importado y Actual |
| `GET /scenarios/{id}/revenue/by-room-type/` | Por mes y tipo: units, nights_available, nights_occupied, occupancy_pct, revenue, adr, pax; y el anual | Budget construido en el motor |
| `GET /scenarios/{id}/revenue/monthly/` | Por mes: rooms, rooms_available, rooms_occupied, guests, net_factor, adr, revpar, `source` | Total mensual (Modo B) y cuadre |
| `GET /scenarios/{id}/revenue/rack-rates/` | Rack por tipo y mes | Realización de rack |
| `GET /scenarios/{id}/revenue/occupancy-pct/` | Ocupación por tipo y mes | Supuestos |
| `GET /scenarios/{id}/revenue/channels/config/` | Mezcla, comisión, net_factor | Comisiones |
| `GET /pacing/tecnico?year=AAAA&kind=rooms&lang=es` | otb, stly, pace, proj, bloqueos, adr, ly, confianza por mes | Modo A |
| `GET /pacing/mes?year=AAAA&month=M` | libros.rn, rn_reservas, bloqueos, rooms, adr_rooms, tipos | Modo A |

**Reglas de lectura**:

- Si `room-stats-entry` viene en cero, el escenario usa el motor; en ese caso se usa `by-room-type`.
- Si `by-room-type` no existe, se usa `revenue/monthly` (Modo B).

### 3.2 Archivos del usuario (Excel), opcionales por hotel

Ejemplos:

- "Side to Side 2027" (CWL);
- "AMR BUDGET 2027 AMARENA", con las pestañas BUD2027, FRCT 2026, BUD 2026, PROPUESTA JUN 2026 y COMPARATIVO.

Reglas:

- Las hojas del usuario se conservan **sin cambios**.
- Los vínculos externos (`[n]Hoja!`) se pasan a valores y se anota en la hoja.
- No se corrigen errores heredados (por ejemplo, #DIV/0!); solo se documentan.
- Si una cifra del archivo difiere de FinPlan, se agrega una conciliación mes a mes.
- El Forecast puede venir del archivo cuando FinPlan no lo tiene. Ejemplo: el Forecast 2026 de Amarena sale de la pestaña FRCT 2026.

---

## 4. Modelo de datos

### 4.1 Tabla larga (núcleo), ahora con columna `hotel`

| Campo | Tipo | Ejemplo |
|---|---|---|
| **hotel** | texto | `CWL`, `OXY`, `AMR`, `OJO` |
| esc | texto | `F26`, `B27`, `B26`, `PJUN` |
| escenario | texto | Forecast Sep 2026 |
| anio / mes | entero | 2027 / 3 |
| trim | texto | `Q1`…`Q4` |
| base | texto | `real`, `reproyectado`, `copia budget`, `sin operación` |
| codigo / tipo | texto | BL01 / Corcovado Deluxe Villa |
| categoria_usuario | texto | Agujas Villa (PO03 + RO04) |
| unidades | entero | 6 |
| noches_disp | número | 186 |
| rn | número | Noches **pagadas** |
| ingreso | número | USD neto |
| pax | número | |
| rack | número | Rack del año del budget |

**Calculados**:

- ADR = ingreso ÷ rn
- Ocupación = rn ÷ noches_disp
- RevPAR = ingreso ÷ noches_disp
- Valor a rack = rn × rack

**Consolidado**: suma de ingreso, rn, noches_disp y pax entre los hoteles incluidos. Los ratios del consolidado se calculan **sobre las sumas**, nunca como promedio de los ratios de cada hotel:

- ADR consolidado = Σingreso ÷ Σrn
- Ocupación consolidada = Σrn ÷ Σnoches_disp

### 4.2 Tabla de pacing (solo Modo A), una fila por hotel y mes

Campos: noches_disp, en_libros, individuales, bloqueos, stly, pace, rn_opera_LY, pickup_LY, tasa_llenado, pacing_proy, pacing_rev, adr_libros, adr_stly, confianza y las ventanas de 180/120/90/60/30 días.

### 4.3 Versiones de referencia por hotel

Incluye:

- budget del año anterior;
- propuestas previas (por ejemplo, la propuesta de junio 2026 de Amarena para may-26 a abr-27);
- reales de FinPlan;
- checkbook / P&L.

### 4.4 Matriz de disponibilidad de datos (se calcula al cargar)

| Dato | CWL | OXY | AMR | OJO |
|---|---|---|---|---|
| Forecast por tipo | ✓ | ? | ✓ (archivo) | ? |
| Budget por tipo | ✓ | ? | ✓ | ? |
| Pacing / OTB | ✓ | ? | ✗ (404) | ? |
| Rack | ✓ | ? | ✓ | ? |
| Propuesta previa | — | ? | ✓ (jun-26) | ? |
| Meses del forecast sin reproyectar | — | ? | jun, sep–dic | ? |

Se muestra en la pantalla de Diagnóstico y en un anexo del deck.

---

## 5. Cálculos por hotel (reglas obligatorias)

### 5.1 Noches pagadas

- FinPlan (Forecast y Budget) reporta **noches pagadas**.
- Opera (OTB, STLY, pacing) reporta **todas las noches**, incluidas cortesías, house use, FAM y tarifa 0.
- **Factor pagado** por mes = RN FinPlan ÷ RN Opera del año anterior.
  - Los meses cerrados usan su propio factor.
  - Los meses abiertos usan el promedio de los cerrados.
- Pacing pagado = pacing Opera × factor. Se reportan ambas lecturas.
- Noches sin ingreso = RN Opera − RN FinPlan. Su valor = noches × ADR del mes.

### 5.2 Puente de crecimiento

- Volumen = (RN B − RN F) × ADR F
- Tarifa = (ADR B − ADR F) × RN B
- Control: volumen + tarifa = Δ ingreso

### 5.3 Trimestres

- Q1 = ene–mar · Q2 = abr–jun · Q3 = jul–sep · Q4 = oct–dic. Si hay meses cerrados, se excluyen.
- Indicadores (Modo A):
  - % en libros
  - faltan
  - esfuerzo = faltan ÷ pickup_LY
  - RN por semana

### 5.4 Semáforo mes a mes

`veces = Ingreso Budget ÷ Ingreso Forecast` del mismo mes. Los límites son editables.

| Lectura | Regla |
|---|---|
| Fácil | veces ≤ 1.15 |
| Alcanzable | veces ≤ 1.50 |
| Retador | veces > 1.50 |
| Sin historia | Forecast = 0 (mes sin operación) |

### 5.5 Realización de rack

% realizado = ingreso ÷ (rn × rack del año del budget). Se compara contra el factor neto que supone el budget.

### 5.6 Regresión tarifa–ocupación (si hay datos por tipo)

- Modelo: ln(ADR) sobre ocupación, con efecto fijo por tipo (estimador within).
- β = Σxy ÷ Σx²
- EE = √(Σres² ÷ gl ÷ Σx²), con gl = n − tipos − 1
- t = β ÷ EE; p bilateral
- Efecto de +10 pp de ocupación = e^(0.1β) − 1

### 5.7 Probabilidad, Modo A (Monte Carlo)

- 20,000 escenarios, semilla 7, en noches pagadas.
- RN = (en_libros − bloqueos × W + (pacing − en_libros) × F) × factor, con tope en la capacidad.
- F = 1 + N(0, 10%) común + N(0, 15/25/35%) según confianza.
- W ~ U(0, 30%).
- ADR = ADR B × (1 + N(0, 3%) común + N(0, 3%) mensual).
- Salidas:
  - media, P10, P50, P90;
  - P(≥100/95/90%);
  - el mismo resumen por trimestre;
  - histograma y curva acumulada;
  - sensibilidades.

### 5.8 Probabilidad, Modo B / B+ (sin pacing)

- Matriz: volumen (100/90/80/70%) × tarifa (budget / −10% / −20% / realizada como el año anterior).
- Lectura cualitativa por trimestre (alta / media / baja), justificada por la exigencia frente al forecast.

### 5.9 Propuestas de otro periodo

- **Año contra año**: total de la propuesta vs Budget ene–dic. Se aclara que los periodos son distintos.
- **Mismos 12 meses**: posición de hoy = Forecast en los meses del año en curso + Budget en los del siguiente, vs la propuesta, mes a mes y por tramo.
- Si no hay contexto sobre los supuestos de la propuesta, **solo se describen los números**.
- La app permite agregar una **nota del usuario** que se imprime tal cual. Ejemplo (Amarena): *"La propuesta de junio 2026 para 12 meses ya contemplaba un presupuesto anual de $976K, un poco más bajo que el que ahora tenemos para enero a diciembre 2027, pero con datos más realistas ahora que el hotel ya está operando."*

### 5.10 Validaciones automáticas por hotel

- Totales de control vs FinPlan (tolerancia de $1).
- Checkbook vs estadísticas.
- Archivo del usuario vs FinPlan.
- Meses del Forecast que son copia del budget anterior → se marcan como **"sin reproyectar"**.
- Inventario: noches disponibles = unidades × días.
- Semana Santa: fechas de ambos años.

---

## 6. Cálculos del consolidado (portafolio)

### 6.1 KPIs consolidados

- Para Forecast, Budget y la diferencia: ingreso, RN, noches disponibles, ADR, ocupación y RevPAR, calculados sobre las sumas.
- **Crecimiento total** en $ y %, y **veces** el forecast.
- **Puente consolidado** en dos lecturas:
  1. Por hotel: aporte de cada hotel al Δ ingreso.
  2. Por efecto: volumen y tarifa, sumando los puentes de cada hotel.
- **Mezcla**: % del ingreso del portafolio por hotel, en Forecast y en Budget, y el cambio en puntos.

### 6.2 Aperturas y meses sin historia

- Un hotel que no operó en un mes del forecast (Forecast = 0) aporta budget **sin historia**.
- El consolidado muestra por separado:
  1. **Crecimiento comparable**: solo meses con forecast en todos los hoteles incluidos.
  2. **Ingreso nuevo**: meses o hoteles sin historia.

  Ejemplo: Amarena ene–feb 2027 = $193,385 sin historia.

### 6.3 Semáforo consolidado

1. **Por mes del portafolio**: veces = Σ Budget ÷ Σ Forecast del mes.
2. **Mapa de calor hotel × mes**: la lectura de cada celda, con el monto del budget.
3. **Monto en riesgo**: suma del budget en meses "Retador" + "Sin historia", por hotel y total. También el % del budget del portafolio que está en esas lecturas.

### 6.4 Trimestres consolidados

Forecast, Budget, Δ y veces por Q, por hotel y total. La lectura de cada Q (alta / media / baja) toma la más conservadora de los hoteles con peso mayor al 20% en ese Q, y lo indica.

### 6.5 Probabilidad del portafolio

- Si **todos** los hoteles incluidos están en Modo A: Monte Carlo conjunto, con el factor común F correlacionado entre hoteles (ρ editable, por defecto 0.5).
- Si hay mezcla de modos, **no se inventa** una probabilidad conjunta. Se muestra:
  - la probabilidad de cada hotel en Modo A;
  - la matriz de escenarios del portafolio: volumen × tarifa aplicada a todos los hoteles;
  - una lectura cualitativa.
- Se indica siempre qué método se usó.

### 6.6 Ranking y lecturas para dueños

- Hoteles ordenados por crecimiento %, por $ y por exigencia (veces).
- Los 3 meses más fáciles y los 3 más retadores del portafolio, con hotel y monto.
- El tipo de habitación con más peso en el crecimiento de cada hotel.

---

## 7. Vistas y pestañas de la app

### 7.1 Barra superior (fija)

- Selector de **fecha de corte**.
- Selector de **año del budget** (por defecto, el siguiente).
- Casillas de los hoteles incluidos.
- Estado de conexión por hotel: 🟢 conectado / 🟡 vencido / ⚪ sin configurar.
- Botón **Presentar**.
- Botón **Exportar**.

### 7.2 Pestañas

| # | Pestaña | Contenido |
|---|---|---|
| 1 | **Portafolio** | Tarjetas KPI consolidadas (Forecast, Budget, Δ, veces, ADR, ocupación). Barras apiladas de ingreso por hotel (F vs B). Puente por hotel y por efecto. Línea mes a mes del portafolio. Mapa de calor hotel × mes con semáforo. Monto en riesgo. Conclusiones en lenguaje simple. |
| 2 | **Comparativo** | Tabla de los 4 hoteles lado a lado: ingreso, RN, ADR, ocupación, RevPAR, crecimiento, veces, % volumen vs tarifa, realización de rack, modo de datos. Ranking. |
| 3 | **Mes a mes** | Tabla hotel × mes (F, B, Δ, veces, lectura), con filtro por hotel y fila de total del portafolio. Gráfico. |
| 4 | **Temporadas** | Q1–Q4 por hotel y total, con la lectura de cada Q. |
| 5–8 | **CWL · OXY · AMR · OJO** | Una pestaña por hotel con sub-vistas: Resumen · Mes a mes · Trimestres · Por tipo · Tarifas y rack · Propuesta previa (si hay) · Pacing (Modo A) · Probabilidad / Escenarios · Validaciones. |
| 9 | **Simulador** | Palancas por hotel (volumen %, ADR %, wash y pickup en Modo A) y globales. Recalcula el hotel y el portafolio en vivo. |
| 10 | **Diagnóstico** | Matriz de disponibilidad (4.4), validaciones con semáforo, meses sin reproyectar, conciliaciones, fuentes y hora de extracción. |
| 11 | **Configuración** | Tabla de hoteles (sección 2), límites del semáforo, ρ del portafolio, notas del usuario por hotel, idioma y tono. |
| 12 | **Historial** | Corridas guardadas por fecha de corte. Comparar dos cortes ("qué cambió desde la última presentación"). |

### 7.3 Modo Presentación a dueños

Pantalla completa, 16:9, sin controles. Se navega con flechas.

**Secuencia por defecto** (editable: activar o desactivar y reordenar láminas):

1. Portada: "Rooms Revenue · Forecast 2026 vs Budget 2027 · Portafolio CRC", con la fecha de corte.
2. Portafolio en una lámina: 4 KPI + barras por hotel.
3. De dónde sale el crecimiento: puente por hotel y por efecto.
4. Mapa de calor hotel × mes (fácil / alcanzable / retador / sin historia).
5. Temporadas del portafolio.
6. Por cada hotel, en orden CWL → OXY → AMR → OJO, dos láminas:
   - (a) KPI y mes a mes con semáforo;
   - (b) por tipo, más probabilidad o escenarios, más propuesta previa y nota del usuario si existen.
7. Riesgos y oportunidades del portafolio, en números.
8. Cierre: conclusiones en 4–6 líneas.
9. Anexo: metodología, fuentes y matriz de datos.

**Reglas de las láminas**:

- Máximo 1 gráfico + 1 tabla corta por lámina.
- Cifras redondeadas a miles (`$3.27M`, `$991K`).
- El detalle completo va en el Excel.

---

## 8. Salidas (exportar)

### 8.1 Consolidadas (nuevas)

| Salida | Formato | Contenido |
|---|---|---|
| **Deck a dueños** | PPTX + PDF (16:9) | Las láminas del Modo Presentación |
| **Reporte consolidado** | Word + PDF (legal) | Parte I: Resumen ejecutivo del portafolio. Parte II: un capítulo por hotel (Resumen ejecutivo corto, 6.2 de la v1). Anexo: metodología y validaciones. |
| **Excel consolidado** | XLSX | Ver 8.3 |
| **Nota de correo consolidada** | Texto | Tono "solo números": portafolio, después 2–3 líneas por hotel |

### 8.2 Por hotel (las mismas de la v1)

1. **Reporte integrado** (Word + PDF):
   - Parte I, Resumen Ejecutivo: introducción, respuesta corta, hallazgos no evidentes, riesgos y oportunidades, puntos a validar, conclusión y nota metodológica.
   - Parte II, Análisis detallado (legal horizontal): datos, full year y puente, mes a mes, trimestres y pacing, por tipo, tipo × mes, tarifas y comisiones, escenarios o probabilidad, validaciones.
2. **Resumen ejecutivo corto** (Word + PDF, 3–4 páginas): de dónde partimos, qué propone el budget, de dónde sale el crecimiento, mes a mes con semáforo, temporadas, por tipo, propuesta previa y conclusión.
3. **Excel completo**: Índice · Conclusiones · KPIs · Mensual · Trimestral · Por Tipo · Tipo x Mes · ADR y Tarifas · Canales · Pacing · Noches Pagadas · Riesgos · Simulador · Probabilidad · Regresión · Conciliación · libro del usuario · D_* · Fuentes.
4. **Excel corto**: pestañas clave autosuficientes.
5. **Excel resumido**: 2 pestañas, Resumen y Mes a mes con semáforo.
6. **Nota de correo**.

**Nombres de archivo**:

- `<SIGLA>_Rooms_Revenue_<Año>_<Tipo>`
- consolidado: `CRC_Portafolio_Rooms_Revenue_<Año>_<Tipo>`

### 8.3 Excel consolidado

- **Pestañas**:
  - Índice
  - Portafolio (KPI, puente, mezcla)
  - Comparativo hoteles
  - Mes a mes (hotel × mes)
  - Mapa semáforo
  - Temporadas
  - una pestaña resumen por hotel
  - Escenarios portafolio
  - Diagnóstico de datos
  - D_Datos (la tabla larga con la columna `hotel`)
  - D_Pacing
  - D_Referencias
  - Fuentes y Notas
- Todo cuadro es una **fórmula** (SUMIFS sobre `D_Datos` con nombres definidos: `FP_Hotel`, `FP_Esc`, `FP_Mes`, `FP_Cod`, `FP_RN`, `FP_Rev`, `FP_Disp`).
- Solo la simulación va como valores.
- Una celda editable "Hoteles incluidos" (sí/no por hotel) alimenta todas las sumas.
- **Colores**:
  - Celdas: azul = dato · verde = vínculo · negro = fórmula · amarillo = editable · rojo = negativo.
  - Pestañas: resumen verde `#1F4E3D` · análisis azul · riesgo rojo · herramientas morado · datos gris · libro del usuario dorado.
- Recalcular con LibreOffice y verificar **0 errores**, y que las cifras clave coincidan con el deck y el reporte.

### 8.4 Formato de los documentos

- Arial; texto de 10 pt, interlineado 1.5, justificado; tablas de 7–8.5 pt; papel legal.
- Encabezados de tabla azul marino `#1F3A5F` con texto blanco.
- Filas de Total / Q en negrita sobre `#DCE4EE`.
- Títulos azul marino con línea dorada `#C9A646`; recuadros con borde dorado.
- Encabezado con el hotel o "Portafolio CRC"; pie "Página X de Y".
- **Deck**: fondo blanco, títulos azul marino, acento dorado. Colores del semáforo:
  - Fácil: verde `#2E7D32`
  - Alcanzable: ámbar `#F9A825`
  - Retador: rojo `#C62828`
  - Sin historia: gris `#9E9E9E`
- Cada hotel tiene un color fijo en los gráficos (definido en Configuración).

---

## 9. Reglas de redacción

- Español; inglés solo si se elige "Junta" o "Owners (EN)".
- Comparación principal: **Forecast del año en curso vs Budget del siguiente**.
- **No hacer comparaciones fuertes** contra el Budget del año anterior; solo como referencia.
- **No mencionar versiones descartadas** del budget (por ejemplo, Draft1) ni cifras comunicadas fuera del Budget Working.
- Toda cifra del texto sale de un cálculo verificable de la app.
- Si falta contexto sobre un dato (por ejemplo, los supuestos de una propuesta previa), **no interpretarlo**: solo describir los números o usar la nota del usuario.
- **Tono "solo números"** (correos a otras áreas):
  - Sin recomendaciones ni "debe hacer".
  - Sin hablar de FinPlan ni de conciliaciones técnicas.
  - Sin presentarse como experto.
  - Las causas se redactan como diferencias observadas.
- **Tono dueños**: claro y directo. Primero la cifra total, después de dónde sale y después qué meses son fáciles o retadores. Frases cortas.
- Los meses del forecast copiados del budget se rotulan "no reproyectado" en toda salida.

---

## 10. Arquitectura sugerida

| Capa | Tecnología |
|---|---|
| Frontend | Next.js + React + Tailwind; gráficos con Recharts o ECharts. Para un MVP rápido: Streamlit con `st.tabs`. |
| Backend | Python (FastAPI) |
| Cálculo | pandas, numpy (Monte Carlo) |
| Excel | openpyxl + recálculo con LibreOffice headless |
| Word / PDF | python-docx o `docx` (npm); PDF con LibreOffice |
| Deck | python-pptx (o exportar las láminas HTML a PDF) |
| Datos | API FinPlan por hotel + archivos subidos |
| Almacenamiento | `/<año>/<fecha_corte>/` con carpetas `CWL/`, `OXY/`, `AMR/`, `OJO/` y `PORTAFOLIO/`, más `run.json` (escenarios usados, hora y hashes) |

**Módulos**:

- `config`: hoteles y límites.
- `finplan_client`: un cliente por hotel, reintentos y detección de 401 y 404.
- `loaders`: Excel del usuario y propuestas.
- `model`: tabla larga, pacing y referencias.
- `detect`: modo y matriz de disponibilidad.
- `calc_hotel`: puente, trimestres, semáforo, rack, regresión, Monte Carlo y escenarios.
- `calc_portfolio`: sumas, puente por hotel, comparable vs nuevo, mapa de calor, monto en riesgo, escenarios del portafolio y Monte Carlo conjunto.
- `validate`
- `writers`: docx/pdf, xlsx (completo, corto, resumido, consolidado), pptx y correo.
- `present`: Modo Presentación.
- `ui`

**Rendimiento**:

- La carga de los 4 hoteles se hace en paralelo.
- Si un hotel falla, el resto sigue y el consolidado lo marca como "excluido: <motivo>".

---

## 11. Casos de prueba (valores de referencia)

### CWL — Forecast Sep 2026 vs Budget Working 2027 (corte Opera 13-oct-2026)

| Métrica | Valor esperado |
|---|---|
| Forecast 2026 | $2,422,481 · 4,060 RN · ADR $596.67 · 40.5% |
| Budget 2027 | $3,265,189 · 5,128.55 RN · ADR $636.67 · 51.2% |
| Crecimiento | +$842,708 (+34.8%): volumen +$637,572 / tarifa +$205,136 |
| En libros | 2,557 RN (1,403 individuales, 1,154 bloqueos) · STLY 1,109 · pace 127% |
| Pacing Opera / pagado | 5,826 / 4,966 RN |
| Noches sin ingreso ene–sep 2026 | 548 de 3,924 (14%) · $296,217 |
| Monte Carlo | media $3,117,324 · P10 $2,790,410 · P50 $3,113,817 · P90 $3,444,443 · P(≥100%) 27.8% · P(≥95%) 51.8% · P(≥90%) 75.8% |
| Q2 | brecha esperada −$157,538 · P(≥100%) 3% |
| Regresión | β 0.374 · EE 0.116 · t 3.22 · n 59 · +10 pp ⇒ +3.8% ADR |

### Amarena — Forecast 2026 (archivo) vs Budget Working 2027 (FinPlan, 13-oct-2026)

| Métrica | Valor esperado |
|---|---|
| Forecast 2026 | $416,956 · 1,199 RN · ADR $347.87 · 20.6% (10 meses; abrió en marzo) |
| Budget 2027 | $990,722 · 2,437 RN · ADR $406.48 · 41.7% · rack $1,190,057 × 0.8325 |
| Crecimiento | 2.4x · volumen $430,906 (75%) · tarifa $142,860 (25%) |
| Semáforo | Fácil: nov–dic ($207,520) · Alcanzable: ago–sep ($129,730) · Retador: mar–jul y oct ($460,087) · Sin historia: ene–feb ($193,385) |
| Propuesta junio (may-26 a abr-27) | $976,080 · 2,583 RN · ADR $378 · B27 +$14,642 (+1.5%) año contra año |
| Mismos 12 meses | Posición de hoy $771,782 (−$204,298, −21%): may–dic −$128,065 · ene–abr −$76,234 |
| Realización de rack 2026 | 57.1% vs 83.25% supuesto |

### Consolidado de prueba (CWL + AMR, mientras OXY y OJO se configuran)

| Métrica | Valor esperado |
|---|---|
| Forecast 2026 | $2,839,437 · 5,259 RN · ADR $539.92 |
| Budget 2027 | $4,255,911 · 7,565.55 RN · ADR $562.54 |
| Crecimiento | +$1,416,474 (+49.9%) · 1.50x |
| Aporte al Δ | CWL $842,708 (59.5%) · AMR $573,766 (40.5%) |
| Mezcla del budget | CWL 76.7% · AMR 23.3% (en el forecast: 85.3% / 14.7%) |
| Ingreso sin historia | AMR ene–feb $193,385 |

Al agregar OXY y OJO, los totales cambian; estos valores sirven para validar la lógica de suma con dos hoteles.

---

## 12. Plan de construcción

**Fase 1 — MVP (1 hotel + consolidado con datos de archivo)**

- Carga de la tabla larga desde Excel o CSV por hotel (sin API todavía).
- Pestañas: Portafolio, Comparativo, Mes a mes, una pestaña por hotel (Resumen y Mes a mes).
- Semáforo y mapa de calor.
- Modo Presentación básico.
- Validar con los casos de prueba de CWL, AMR y el consolidado.

**Fase 2 — FinPlan en vivo**

- Clientes API por hotel, token del usuario y detección de modo.
- Matriz de disponibilidad.
- Validaciones automáticas, incluidos los meses sin reproyectar.

**Fase 3 — Análisis profundo**

- Pacing y Monte Carlo (Modo A).
- Escenarios (Modo B).
- Regresión.
- Propuestas previas.
- Simulador.

**Fase 4 — Exportaciones**

- Deck PPTX/PDF.
- Reporte consolidado.
- Excel consolidado y Excel por hotel.
- Notas de correo.
- Historial y comparación entre cortes.

---

## 13. Seguridad y operación

- **Solo lectura** en FinPlan; nunca se escribe en escenarios.
- El usuario inicia sesión él mismo. La app no guarda contraseñas ni guarda tokens en disco.
- Los archivos del usuario no se modifican. Las salidas van a "Claude outputs" de cada hotel; las consolidadas, a una carpeta `Portafolio`.
- Cada salida lleva la fecha de corte, los escenarios usados y la fuente en la portada y en "Fuentes y Notas".
- El Modo Presentación no muestra datos de configuración, URLs ni nombres de escenarios técnicos.

---

## 14. Instrucciones del proyecto (pegar en "Project instructions")

```
Eres el analista de Rooms Revenue de The Costa Rica Collection (CWL, Oxígeno, Amarena, Ojochal).
Sigue APP_SPEC_CRC_Rooms_Revenue_Consolidado.md como fuente de verdad.
- Compara siempre Forecast del año en curso vs Budget (Working) del año siguiente; solo ingreso de habitaciones.
- Consolidado: suma de montos; ADR y ocupación sobre las sumas, nunca promedio de ratios.
- Semáforo por mes (Budget ÷ Forecast): Fácil ≤1.15, Alcanzable ≤1.50, Retador >1.50, Sin historia si Forecast = 0.
- Noches pagadas (FinPlan) ≠ noches Opera; usa el factor pagado.
- No menciones Draft1 ni cifras fuera del Budget Working. No compares fuerte contra Budget del año anterior.
- Si falta contexto sobre un dato, describe solo los números.
- Tono "solo números" para correos: sin recomendaciones, sin hablar de FinPlan, sin tono de experto.
- FinPlan solo lectura; el usuario inicia sesión él mismo; nunca pidas ni escribas contraseñas.
- Formato: Arial, 1.5, justificado, azul marino #1F3A5F y dorado #C9A646, papel legal; Excel con fórmulas sobre pestañas D_* y 0 errores.
- Valida contra los casos de prueba de la sección 11 antes de entregar.
```
