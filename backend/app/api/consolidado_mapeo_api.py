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
