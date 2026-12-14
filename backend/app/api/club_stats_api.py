"""Conteo de socios del Club Madresal — el estadístico, no la plata.

El Club vende **acceso a las instalaciones** del hotel. Detrás hay un desarrollo
inmobiliario que NO es parte de este P&L; lo que sí entra es la cuota de acceso,
que se cobra en el departamento `260` y ya vive en `REV_CLUB`. Este conteo
explica esa cuota —cuántos socios pagan, cuántos están condicionados— pero no es
dinero: viaja con los KPIs de habitaciones, no por una línea del P&L.

Dos reglas que valen para todo este archivo:

**El total del año es DICIEMBRE, no la suma.** Son socios, no ingresos. Sumar
121 + 121 + 123… daría 1.500 socios donde hay 129.

**Se apaga desde Provisionamiento, no desde el código.** El owner avisó que esto
desaparece cuando el Club se opere por fuera del hotel — es de Amarena. Así que
`visible` sale de la matriz de habilitación del departamento `260`, no de un
`if hotel == "AMA"`. El día que salga, se desmarca la casilla y se apaga solo.
"""
from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

import uuid
from app.errores import ErrorApi
from app.textos import Idioma, t
from app.api._candado import candado
from app.api._apagados import dept_apagado
from app.api._ingreso_de_driver import persistir_ingreso_de_driver
from app.api._llega_al_pl import llega_al_pl, modo_ingresos
from app.db import get_db
from app.models.club_fee_budget import BASES, ClubFeeBudget
from app.models.club_fee_tramo import ClubFeeTramo
from app.estadisticas.membresias_puente import (
    sincronizar_membresias, vista_legado)
from app.models.membresia_mes import MembresiaMes
from app.models.revenue_entry import REVENUE_LINE_ACCOUNT, REVENUE_LINE_LABELS
from app.models.scenario import Scenario

router = APIRouter(tags=["club-stats"])

DEPT_CLUB = "260"
CAMPOS = ("total", "condicionados", "pagando", "acuerdo_pago")
#: Los rótulos EN ESPAÑOL. Siguen acá porque son el respaldo si el catálogo de
#: textos no tuviera la clave; lo que sale por la API pasa por `_etiqueta()`,
#: que los resuelve en el idioma de quien pide.
ETIQUETAS = {
    "total": "Total Membresías",
    "condicionados": "Membresías Condicionados",
    "pagando": "Membresías Pagando",
    "acuerdo_pago": "Membresías En acuerdo de pago",
}


def _etiqueta(idioma: str, campo: str) -> str:
    return t(idioma, f"club.membresias.{campo}")


async def club_visible(db: AsyncSession, hotel_id: str) -> bool:
    """¿Esta propiedad usa el Club Madresal?

    Sale de la matriz de provisionamiento: si alguien desmarcó el departamento
    260, el tab se esconde. Una propiedad sin marcas lo tiene prendido, que es
    el default del sistema (se DESMARCA lo que no aplica).

    Sin dimensión a propósito: acá la pregunta no es «¿se le carga planilla?»
    sino «¿existe este negocio en esta propiedad?».
    """
    return not await dept_apagado(db, hotel_id, DEPT_CLUB)


async def membresias_por_mes(
    db: AsyncSession, scenario_id: str
) -> tuple[dict[str, list[int]], set[int]]:
    """Devuelve `({campo: [12 meses]}, meses_cargados)`.

    Viene TAMBIÉN qué meses tienen fila, porque para el total del año hay que
    distinguir «diciembre no se cargó» de «diciembre es cero». No es lo mismo, y
    confundirlos inventa socios (ver `cierre`).
    """
    # ⚠️ Lee de `membresias_mes`, NO de la tabla vieja de cuatro columnas.
    #
    # Las dos convivieron y se contradijeron: esta pantalla mostraba
    # «Pagando 100» mientras las estadísticas decían «activas 125» para el
    # mismo escenario — $60.000 de ingreso del Club de diferencia, sin que
    # nada avisara. Owner, 2026-11-13: *«cómo me deshago de esas tablas
    # viejas»*.
    #
    # `vista_legado` devuelve la misma forma de antes, así que el resto de
    # esta pantalla no cambia.
    return await vista_legado(db, scenario_id)


def cierre(meses: list[int], cargados: set[int] | None = None) -> int:
    """El total del año: el saldo de DICIEMBRE, no la suma.

    **Cero es una respuesta válida.** En el dato real del owner los 35
    «Condicionados» se convierten en «Pagando» en septiembre, así que diciembre
    vale 0 — y su Excel muestra 0. Una versión anterior de esto devolvía «el
    último mes con dato» para cubrir el caso de un año a medio cargar, y con ese
    criterio la línea mostraba **35 condicionados que ya no existen**.

    La distinción correcta no es «cero o no cero», es **cargado o no cargado**:

      * diciembre tiene fila  → manda diciembre, aunque sea 0;
      * diciembre no tiene fila (año en curso) → el último mes cargado, que es
        el saldo más reciente que se conoce.
    """
    if cargados is None:                     # sin la info, se respeta diciembre
        return meses[11]
    if 12 in cargados:
        return meses[11]
    for m in sorted(cargados, reverse=True):
        return meses[m - 1]
    return 0


async def _escenario(db: AsyncSession, scenario_id: str) -> Scenario:
    s = await db.get(Scenario, scenario_id)
    if s is None:
        raise ErrorApi(404, "escenario.no_encontrado")
    return s


@router.get("/scenarios/{scenario_id}/club-membership/")
async def leer_membresias(scenario_id: str, db: AsyncSession = Depends(get_db),
                          idioma: str = Idioma):
    scenario = await _escenario(db, scenario_id)
    meses, cargados = await membresias_por_mes(db, scenario_id)
    return {
        "scenario_id": scenario_id,
        "year": scenario.year,
        "visible": await club_visible(db, scenario.hotel_id),
        "filas": [{"campo": c, "etiqueta": _etiqueta(idioma, c),
                   "meses": meses[c], "total_anio": cierre(meses[c], cargados)}
                  for c in CAMPOS],
        "meses_cargados": sorted(cargados),
        "nota_total": t(idioma, "club.total_es_el_saldo_de_diciembre"),
    }


class MesIn(BaseModel):
    month: int
    total: int = 0
    condicionados: int = 0
    pagando: int = 0
    acuerdo_pago: int = 0


class MembresiasIn(BaseModel):
    meses: list[MesIn]


@router.put("/scenarios/{scenario_id}/club-membership/")
async def guardar_membresias(
    scenario_id: str, body: MembresiasIn, db: AsyncSession = Depends(get_db),
):
    """Upsert por mes. Solo toca los meses que vienen en el cuerpo: mandar enero
    no borra febrero.

    **Y recalcula la cuota.** El conteo de socios es un factor de `socios ×
    precio`: si se corrige el conteo y el ingreso se queda con el de antes, la
    pantalla del driver muestra un número y el P&L otro, sin que nada avise. Es
    la misma falla callada de siempre, un paso más arriba.
    """
    await candado(db, scenario_id)
    scenario = await _escenario(db, scenario_id)

    # ⚠️ Escribe en `membresias_mes`, la única tabla de membresías.
    #
    # Esta pantalla manda `total` como un campo propio, pero en el modelo nuevo
    # el total **es la suma de los conceptos**. Esa diferencia es justo lo que
    # permitía que la tabla vieja dijera `total=130` con `pagando=86`: dos
    # números sobre el mismo hecho, sin nada que los obligara a cuadrar.
    #
    # Al guardar: los tres campos que tienen concepto se escriben; los otros
    # dos —pendientes de firma y exceptuadas, que sólo existen en la pantalla
    # del cierre— **se conservan**, porque esta pantalla no los conoce y
    # borrarlos sería perder lo que alguien cargó allá.
    #
    # Y si el `total` que manda la pantalla es mayor que la suma, la diferencia
    # va a CONDICIONADOS: son socios contados que todavía no pagan y no tienen
    # otra categoría. Es la única forma de que el total se respete sin inventar
    # un concepto nuevo.
    previas = {(f.month, f.concepto): f for f in (await db.execute(
        select(MembresiaMes).where(
            MembresiaMes.scenario_id == scenario_id))).scalars()}

    for m in body.meses:
        if not 1 <= m.month <= 12:
            raise ErrorApi(422, "mes.fuera_de_rango")
        pedido = {c: max(0, int(getattr(m, c) or 0)) for c in CAMPOS}

        otros = sum(
            int(Decimal(str(previas[(m.month, c)].cantidad or 0)))
            for c in ("pendiente_firma", "excepcion")
            if (m.month, c) in previas)
        clasificados = (pedido["condicionados"] + pedido["pagando"]
                        + pedido["acuerdo_pago"] + otros)
        sin_clasificar = max(0, pedido["total"] - clasificados)

        nuevo = {
            "activas": pedido["pagando"],
            "condicionados": pedido["condicionados"] + sin_clasificar,
            "plan_pago": pedido["acuerdo_pago"],
        }
        for concepto, cant in nuevo.items():
            fila = previas.get((m.month, concepto))
            if cant:
                if fila is None:
                    db.add(MembresiaMes(id=str(uuid.uuid4()),
                                        scenario_id=scenario_id, month=m.month,
                                        concepto=concepto, cantidad=cant))
                else:
                    fila.cantidad = cant
            elif fila is not None:
                # Cero BORRA la fila, igual que en la pantalla del cierre:
                # «cargado» significa «alguien contó esto».
                await db.delete(fila)
    await db.flush()
    # El estadístico 98xx se rehace en la misma transacción.
    await sincronizar_membresias(db, scenario_id)

    # Solo si hay driver de cuota cargado. Sin él, `precio` vale 0 y volver a
    # empujar borraría un ingreso que quizá alguien digitó a mano.
    hay_driver = (await db.execute(select(ClubFeeBudget.id).where(
        ClubFeeBudget.scenario_id == scenario_id).limit(1))).first() is not None
    if hay_driver:
        filas, _ = await _driver_filas(db, scenario_id)
        await persistir_ingreso_de_driver(db, scenario, _montos_por_linea(filas))

    await db.commit()
    return await leer_membresias(scenario_id, db)


# ─────────────────────────────────────────────────────────────────────────────
# Los TRES ingresos del Club → tres líneas de ingreso, una por cuenta
# ─────────────────────────────────────────────────────────────────────────────
# La cuota tiene driver, misma forma que el Spa: un dato operativo que ya se
# lleva (allá el capture rate, acá el conteo de socios) × un precio que se
# presupuesta. Las otras dos se digitan — pero no son un «otros» anónimo: el
# catálogo las lleva con nombre y cuenta propia.
#
#   4500  Ingreso Madresal Club   ← socios(base) × precio
#   4501  Actividad fin de año    ← se digita
#   4502  Visitantes              ← se digita
#
# Las tres caen en REV_CLUB (`revenue_seed_from_lines` suma), así que partir la
# línea no mueve el total. Lo que gana es que el presupuesto quede en el mismo
# vocabulario que la contabilidad —tres cuentas, tres nombres— en vez de un
# «club» a secas que hay que desarmar a mano para compararlo.
#
# Hasta hace poco el checkbook NO TENÍA línea de Club, así que en el Budget 2027
# `REV_CLUB` daba cero — no por falta de carga, sino porque no había por dónde.
# Y hasta 2026-08-15 la línea existía pero solo la leía el modo `checkbook`:
# ver `_ingreso_de_driver.py`, que es por donde salen hoy las tres.

# Línea del checkbook → de dónde sale su monto en el driver. El orden es el de
# la cuenta, que es como el owner las lee.
LINEAS_CLUB = ("CLUB", "CLUB_ACTIVIDAD", "CLUB_VISITANTES")


async def _driver_filas(db: AsyncSession, scenario_id: str) -> tuple[list[dict], str]:
    """Las doce filas del driver, con las tres fuentes separadas y su total.

    **La cuota admite tramos de precio.** Un tramo es un grupo de socios que paga
    distinto del precio general; el resto del padrón paga el general:

        resto = socios(base) − Σ socios de los tramos
        cuota = resto × precio_general + Σ (socios_tramo × precio_tramo)

    ⚠️ `resto` se CALCULA y no se guarda. Si fuera un dato más, un día diría 111
    mientras el padrón dice 116 y el ingreso saldría mal sin que nada avisara.

    ⚠️ Sin tramos esto es, exactamente, `socios(base) × precio`. Es la forma en
    que venía funcionando, así que una propiedad que no los use no cambia.

    ⚠️ Si los tramos se pasan del padrón, `resto` se topa en cero —un conteo
    negativo no significa nada— pero la diferencia sale en `sobran` para que la
    pantalla la muestre. No se corrige sola.
    """
    socios, _cargados = await membresias_por_mes(db, scenario_id)
    cuotas = {c.month: c for c in (await db.execute(select(ClubFeeBudget).where(
        ClubFeeBudget.scenario_id == scenario_id))).scalars()}
    tramos_db: dict[int, list[ClubFeeTramo]] = {}
    for tr in (await db.execute(select(ClubFeeTramo).where(
            ClubFeeTramo.scenario_id == scenario_id).order_by(
            ClubFeeTramo.orden))).scalars():
        tramos_db.setdefault(tr.month, []).append(tr)
    base = next((c.base for c in cuotas.values() if c.base), "pagando")
    filas = []
    for m in range(1, 13):
        c = cuotas.get(m)
        precio = float(c.price_usd) if c else 0.0
        actividad = float(c.actividad_usd) if c else 0.0
        visitantes = float(c.visitantes_usd) if c else 0.0
        n = socios.get(base, [0] * 12)[m - 1]

        tramos = [{"orden": tr.orden, "nombre": tr.nombre or "",
                   "socios": float(tr.socios), "precio": round(float(tr.price_usd), 2),
                   "monto": round(float(tr.socios) * float(tr.price_usd), 2)}
                  for tr in tramos_db.get(m, [])]
        en_tramos = sum(t["socios"] for t in tramos)
        # Owner, 2026-12-14: «debe dejar editarlo». Escrito manda; vacío calcula.
        escrito = c.resto_socios if c is not None else None
        resto = float(escrito) if escrito is not None else (n - en_tramos)
        sobran = round(-resto, 2) if resto < 0 else 0.0
        resto = max(0.0, resto)
        # ⚠️ Con el resto escrito a mano, el reparto PUEDE no cuadrar contra el
        # padrón. No se corrige: la diferencia sale en `descuadre` y la pantalla
        # la muestra. Corregirla sola sería decidir en lugar del usuario, y
        # esconderla sería el modo de falla que no avisa.
        descuadre = round(en_tramos + resto - n, 2)
        cuota = resto * precio + sum(t["monto"] for t in tramos)

        filas.append({
            "month": m, "socios": n, "precio": round(precio, 2),
            "tramos": tramos,
            "tramos_socios": round(en_tramos, 2),
            "resto_socios": round(resto, 2),
            "resto_monto": round(resto * precio, 2),
            # ⚠️ «sobran» = hay más socios con excepción que socios pagando. Es
            # un error de carga y viaja hasta la pantalla a propósito.
            "sobran": sobran,
            "resto_escrito": escrito is not None,
            "descuadre": descuadre,
            "cuotas": round(cuota, 2),
            "actividad": round(actividad, 2),
            "visitantes": round(visitantes, 2),
            "ingreso": round(cuota + actividad + visitantes, 2),
        })
    return filas, base


def _montos_por_linea(filas: list[dict]) -> dict[str, list[float]]:
    """Lo que va a cada línea del checkbook, en el orden de los meses."""
    return {
        "CLUB": [f["cuotas"] for f in filas],
        "CLUB_ACTIVIDAD": [f["actividad"] for f in filas],
        "CLUB_VISITANTES": [f["visitantes"] for f in filas],
    }


@router.get("/scenarios/{scenario_id}/club-fee/")
async def leer_cuota(scenario_id: str, db: AsyncSession = Depends(get_db),
                     idioma: str = Idioma):
    scenario = await _escenario(db, scenario_id)
    filas, base = await _driver_filas(db, scenario_id)
    return {
        "scenario_id": scenario_id, "year": scenario.year,
        "visible": await club_visible(db, scenario.hotel_id),
        # Ver `_llega_al_pl.py`: el escenario tiene que estar leyendo el
        # checkbook, si no se guarda y el P&L ni se entera.
        "modo_ingresos": modo_ingresos(scenario),
        "llega_al_pl": llega_al_pl(scenario),
        "base": base, "bases": list(BASES),
        "etiquetas_base": {b: _etiqueta(idioma, b) for b in BASES},
        "filas": filas,
        "total": round(sum(f["ingreso"] for f in filas), 2),
        # Meses donde los tramos se pasan del padrón. Va en la respuesta para
        # que la pantalla no tenga que recalcularlo ni pueda olvidarse de él.
        "meses_con_sobrantes": [f["month"] for f in filas if f["sobran"]],
        # Meses donde `Σ tramos + resto` no da el padrón. Solo puede pasar con
        # el resto escrito a mano; va en la respuesta para que no se pierda.
        "meses_descuadrados": [f["month"] for f in filas if f["descuadre"]],
        "totales": {k: round(sum(v), 2) for k, v in _montos_por_linea(filas).items()},
        # Las tres líneas con su cuenta y su nombre, como las lleva el catálogo.
        # Van en la respuesta para que la pantalla no se invente los rótulos.
        "lineas": [
            {"linea": ln,
             "cuenta": REVENUE_LINE_ACCOUNT[ln][1],
             "dept": REVENUE_LINE_ACCOUNT[ln][0],
             "nombre": t(idioma, f"linea_ingreso.{ln}")}
            for ln in LINEAS_CLUB
        ],
        "nota": t(idioma, "club.tres_fuentes_una_linea"),
    }


class TramoIn(BaseModel):
    """Un grupo de socios que paga distinto del precio general.

    No lleva «resto»: ese renglón es aritmética (`socios(base) − Σ tramos`) y
    mandarlo abriría la puerta a que el reparto y el padrón se separen.
    """
    orden: int = 0
    nombre: str = ""
    socios: float = 0
    precio: float = 0


class CuotaMesIn(BaseModel):
    month: int
    precio: float = 0
    actividad: float = 0
    visitantes: float = 0
    #: Vacío = todos pagan el precio general, que es como venía siendo.
    tramos: list[TramoIn] = []
    #: `None` = calculado (`socios(base) − Σ tramos`). Un número lo fija a mano.
    resto_socios: float | None = None


class CuotaIn(BaseModel):
    base: str = "pagando"
    meses: list[CuotaMesIn]


@router.put("/scenarios/{scenario_id}/club-fee/")
async def guardar_cuota(
    scenario_id: str, body: CuotaIn, db: AsyncSession = Depends(get_db),
):
    """Guarda el driver y **deposita las tres fuentes en las líneas de ingreso**.

    El P&L no lee de acá: si el cálculo se quedara solo en esta tabla, la
    pantalla mostraría un ingreso que el estado de resultados no ve. Va por
    `persistir_ingreso_de_driver`, que lo deja en las dos fuentes —el checkbook
    y los montos del modo drivers— para que llegue esté como esté el escenario.
    Es el mismo camino que hace el Spa.
    """
    scenario = await candado(db, scenario_id)
    if body.base not in BASES:
        raise ErrorApi(422, "club.base_invalida", bases=", ".join(BASES))

    existentes = {c.month: c for c in (await db.execute(select(ClubFeeBudget).where(
        ClubFeeBudget.scenario_id == scenario_id))).scalars()}
    for m in body.meses:
        if not 1 <= m.month <= 12:
            raise ErrorApi(422, "mes.fuera_de_rango")
        fila = existentes.get(m.month)
        if fila is None:
            fila = ClubFeeBudget(scenario_id=scenario_id, hotel_id=scenario.hotel_id,
                                 month=m.month)
            db.add(fila)
        fila.price_usd = Decimal(str(max(0.0, m.precio)))
        fila.actividad_usd = Decimal(str(m.actividad))
        fila.visitantes_usd = Decimal(str(m.visitantes))
        fila.base = body.base
        fila.resto_socios = (None if m.resto_socios is None
                             else Decimal(str(max(0.0, m.resto_socios))))

        # Los tramos del mes se REEMPLAZAN enteros, igual que el resto de esta
        # pantalla: mandar la lista corta borra lo que falte. Es lo que hace que
        # «guardar» signifique siempre lo mismo — y es la única forma de que
        # borrar un tramo en la pantalla lo borre de verdad.
        await db.execute(delete(ClubFeeTramo).where(
            ClubFeeTramo.scenario_id == scenario_id, ClubFeeTramo.month == m.month))
        for i, tr in enumerate(m.tramos):
            if tr.socios <= 0 and tr.precio <= 0 and not (tr.nombre or "").strip():
                continue                      # renglón que quedó en blanco
            if tr.socios < 0:
                raise ErrorApi(422, "club.tramo_socios_negativos",
                               orden=tr.orden, socios=tr.socios)
            db.add(ClubFeeTramo(
                scenario_id=scenario_id, hotel_id=scenario.hotel_id,
                month=m.month, orden=tr.orden if tr.orden else i,
                nombre=(tr.nombre or "").strip()[:60],
                socios=Decimal(str(tr.socios)),
                price_usd=Decimal(str(max(0.0, tr.precio)))))
    # la base es del escenario: si cambió, todos los meses la siguen
    for fila in existentes.values():
        fila.base = body.base
    await db.flush()

    # Cada fuente a SU línea. Mandarlas todas a `CLUB` daría el mismo total en el
    # P&L, pero el reporte cuenta por cuenta mostraría un bulto en la 4500 donde
    # la contabilidad tiene tres renglones.
    filas, _ = await _driver_filas(db, scenario_id)
    await persistir_ingreso_de_driver(db, scenario, _montos_por_linea(filas))

    await db.commit()
    return await leer_cuota(scenario_id, db)
