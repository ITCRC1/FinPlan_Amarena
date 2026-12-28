# -*- coding: utf-8 -*-
"""El mapeo de cuentas del GL, para el libro de cierre mensual de contabilidad.

Owner, 2026-12-22: *«necesito un excel independiente, primero que actualice las
cuentas el gl account»*.

Contabilidad arma el cierre en un libro aparte: pega el mayor de Integrity y una
hoja de reglas le dice a qué línea del P&L va cada cuenta. **Esa hoja era una
foto pegada a mano.** El día que el mapeo cambia en FinPlan, el libro sigue
mapeando con las reglas viejas y nada avisa: el total del mes cuadra igual
—porque la plata se mueve entre dos filas del mismo subtotal— y el error solo
aparece al comparar contra el P&L del sistema.

Por eso sale por la **misma puerta que el consolidado** (`lector_del_consolidado`:
sesión normal O llave de solo lectura). El libro de contabilidad no tiene sesión
de FinPlan; tiene la llave, igual que el Excel en vivo. Sin esta puerta, el
`_guard` global exige JWT y Power Query no pasa.

Solo lectura. Escribir el mapeo sigue exigiendo ADMIN en `mapping_api`.
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select

from app.auth import lector_del_consolidado
from app.db import get_session
from app.hotel_actual import HOTEL_ID, HOTEL_NAME
from app.models.mapping import AccountMapping, ReportLineConfig
from app.models.scenario import Scenario

router = APIRouter()

CONTRATO = 1
REPORTE = "P&L_DETAIL_OWNERS"


@router.get("/consolidado/mapeo-gl/")
async def consolidado_mapeo_gl(
    report_id: str = Query(REPORTE, description="Reporte del mapeo"),
    periodo: str | None = Query(
        None, pattern=r"^\d{4}-\d{2}$",
        description="`AAAA-MM`: devuelve las reglas vigentes ESE mes. "
                    "Sin periodo, las vigentes hoy.",
    ),
    incluir_bajas: bool = Query(
        False, description="Incluir las reglas en NO (por defecto solo las activas)"),
    quien: str = Depends(lector_del_consolidado),
):
    """Reglas de mapeo cuenta+depto → línea del P&L, y el orden de las líneas.

    `periodo` respeta la vigencia de cada regla, así que un cierre de un mes
    pasado se puede re-armar con el mapeo que regía ENTONCES, no con el de hoy.
    """
    async with get_session() as session:
        reglas = (await session.execute(
            select(AccountMapping)
            .where(AccountMapping.report_id == report_id)
            .order_by(AccountMapping.display_order,
                      AccountMapping.source_department,
                      AccountMapping.account_code)
        )).scalars().all()
        lineas = (await session.execute(
            select(ReportLineConfig)
            .where(ReportLineConfig.report_id == report_id)
            .order_by(ReportLineConfig.display_order)
        )).scalars().all()

    reglas = [r for r in reglas if r.vigente_en(periodo)]
    if not incluir_bajas:
        reglas = [r for r in reglas if (r.active_status or "").upper() == "YES"]

    return {
        "contrato": CONTRATO,
        "hotel_id": HOTEL_ID,
        "hotel_name": HOTEL_NAME,
        "report_id": report_id,
        "periodo": periodo,
        "reglas": [
            {
                "activa": r.active_status,
                "seccion": r.report_section,
                "linea_codigo": r.report_line_code,
                "linea_nombre": r.report_line_name,
                "orden": r.display_order,
                "origen": r.source_origin,
                "departamento": r.source_department,
                "dept_code": r.dept_code,
                "cuenta": r.account_code,
                "cuenta_nombre": r.account_name_example,
                "naturaleza": r.financial_nature,
                "operador": r.rollup_operator,
                "vigente_desde": r.vigente_desde,
                "vigente_hasta": r.vigente_hasta,
            }
            for r in reglas
        ],
        "lineas": [
            {
                "orden": l.display_order,
                "codigo": l.line_code,
                "seccion": l.section,
                "nombre": l.line_name,
                "tipo": l.line_type,
                "padre": l.parent_line_code,
                "formula": l.calculation_logic,
                "formato": l.format_hint,
                "activa": l.active,
            }
            for l in lineas if l.active
        ],
    }


@router.get("/consolidado/cierre/versiones/")
async def consolidado_cierre_versiones(
    quien: str = Depends(lector_del_consolidado),
):
    """Las versiones a las que se puede subir un cierre, **con su id**.

    El libro de contabilidad arma el enlace de la plantilla
    (`/scenarios/{id}/export-detail/`) y para eso necesita el id. Sin esto,
    habría que copiarlo a mano de la barra de direcciones — y un id pegado mal
    sube el mes a la version equivocada sin que nada falle.

    `/consolidado/escenarios/` no lo trae: es un contrato ya publicado y no se
    toca. Esta es su hermana con id.
    """
    async with get_session() as session:
        filas = (await session.execute(
            select(Scenario).where(Scenario.hotel_id == HOTEL_ID)
            .order_by(Scenario.year.desc(), Scenario.type, Scenario.created_at.desc())
        )).scalars().all()
    return {
        "contrato": CONTRATO,
        "hotel_id": HOTEL_ID,
        "hotel_name": HOTEL_NAME,
        "versiones": [{
            "id": e.id,
            "year": e.year,
            "tipo": e.type,
            "version": e.version,
            "status": e.status,
            "actuals_through": e.actuals_through or 0,
            "current_forecast": bool(getattr(e, "is_current_forecast", False)),
            "etiqueta": f"{e.type.title()} · {e.version} · {e.year}",
        } for e in filas],
    }


@router.get("/consolidado/cierre/plantilla/")
async def consolidado_cierre_plantilla(
    scenario_id: str = Query(..., description="Versión a la que se va a subir"),
    month: int = Query(0, ge=0, le=12, description="0 = los 12 meses; 1..12 = solo ese mes"),
    quien: str = Depends(lector_del_consolidado),
):
    """La plantilla de Detalle **como datos**, para el libro de cierre.

    ⚠️ **No arma las filas por su cuenta: baja la plantilla de verdad y la lee.**

    Armarlas aparte sería una segunda lectura «que hace lo mismo», y el día que
    una de las dos cambie el libro de contabilidad ofrecería cuentas que el
    importador no espera —o se saltaría cuentas donde hay que digitar— sin que
    nada falle. La plantilla tiene reglas que no son obvias (un departamento
    hijo se pliega en la madre, un departamento listado recibe solo SUS cuentas,
    el crédito de allocation va a su propio bloque, las cuentas sin movimiento
    igual aparecen para poder escribir en ellas). Duplicar eso es garantizar que
    se separen.

    Cuesta generar un xlsx y volver a leerlo. Vale la pena: así no pueden diferir.
    """
    from io import BytesIO
    import openpyxl
    from app.api.scenarios_api import export_scenario_detail
    from app.db import get_db

    async for db in get_db():
        resp = await export_scenario_detail(scenario_id, month, db)
        break

    wb = openpyxl.load_workbook(BytesIO(resp.body), read_only=True)
    ws = wb["Detalle"]
    filas = [list(r) for r in ws.iter_rows(values_only=True)]
    wb.close()

    MES_ROW, HDR_ROW, NMETA = 14, 15, 5
    MESES_EN = ["January", "February", "March", "April", "May", "June",
                "July", "August", "September", "October", "November", "December"]

    def celda(r, c):
        return filas[r - 1][c - 1] if r - 1 < len(filas) and c - 1 < len(filas[r - 1]) else None

    # Qué columna es cada (bloque, mes), leído de las dos filas de encabezado.
    columnas = []
    ancho = max((len(f) for f in filas), default=0)
    for c in range(NMETA + 1, ancho + 1):
        bloque, mes = celda(HDR_ROW, c), celda(MES_ROW, c)
        if bloque and mes:
            columnas.append({"col": c, "bloque": str(bloque), "mes": str(mes)})

    col_de_mes = {}
    for c in columnas:
        try:
            col_de_mes[MESES_EN.index(c["mes"]) + 1] = c["col"]
        except ValueError:
            continue

    def montos(r):
        salida = []
        for mes in range(1, 13):
            c = col_de_mes.get(mes)
            v = celda(r, c) if c else None
            salida.append(float(v) if isinstance(v, (int, float)) else None)
        return salida

    # El bloque de control, TAMBIÉN con sus doce meses.
    #
    # Sin los montos, el libro de cierre se queda con los de un solo mes
    # clavados y el control deja de servir: contra el mes equivocado bloquea
    # siempre, y contra un mes vacío no bloquea nunca — que es peor, porque una
    # corrección entra sin que nadie la mire. Tres de estas filas están marcadas
    # «bloquea»: son la última red antes de escribir.
    verificacion = [
        {"fila": r, "tipo": celda(r, 1), "bloquea": celda(r, 2), "seccion": celda(r, 3),
         "codigo": celda(r, 4), "concepto": celda(r, 5), "montos": montos(r)}
        for r in range(1, 13) if celda(r, 4) and str(celda(r, 4)).startswith("VER_")
    ]
    # Los MESES de cada fila, además de los rótulos.
    #
    # Sin esto el libro de cierre arma una hoja `Detalle` con los otros once
    # meses en blanco. Subirla con el alcance del año entero borraría el resto
    # del año; y aunque se suba un solo mes, quien la abre no tiene con qué
    # comparar lo que está por escribir. El sistema ya sabe lo que tiene: que lo
    # diga.
    #
    # Se devuelve en orden de mes (1..12) del bloque de destino, que es el único
    # que trae la plantilla de una versión.
    cuerpo = [
        {"fila": r, "clase": celda(r, 1), "linea_pl": celda(r, 2),
         "departamento": celda(r, 3), "cuenta": None if celda(r, 4) is None else str(celda(r, 4)),
         "nombre": celda(r, 5), "montos": montos(r)}
        for r in range(HDR_ROW + 1, len(filas) + 1) if celda(r, 4) is not None
    ]
    return {
        "contrato": CONTRATO,
        "hotel_id": HOTEL_ID,
        "hotel_name": HOTEL_NAME,
        "scenario_id": scenario_id,
        "month": month,
        "fila_meses": MES_ROW,
        "fila_encabezado": HDR_ROW,
        "columnas_meta": NMETA,
        "columnas": columnas,
        "verificacion": verificacion,
        "filas": cuerpo,
    }
