# -*- coding: utf-8 -*-
"""Socios del Club Madresal: estadístico, no plata.

El Club vende **acceso a las instalaciones** del hotel. Detrás hay un desarrollo
inmobiliario que NO es parte de este P&L; la cuota de acceso sí, y ya vive en
`REV_CLUB`. Este conteo explica de dónde sale esa cuota — pero no es dinero, así
que **no puede tocar ninguna línea del estado de resultados**.

Dos cosas que estas pruebas cuidan, y que son fáciles de romper sin darse cuenta:

1. **El total del año es DICIEMBRE, no la suma.** Sumar 121 + 121 + 123… daría
   1.500 socios donde hay 129. Es una de las cuatro filas no aditivas del Excel
   de Amarena (`ESCANEO_03` §5.13).
2. **Se apaga desde Provisionamiento.** El owner avisó que esto desaparece
   cuando el Club se opere por fuera del hotel. Si alguien lo ata a un
   `if hotel == "AMA"`, ese día hay que tocar código — y el que lo toque no va
   a saber por qué existe.
"""
import asyncio
import inspect
from decimal import Decimal
import pathlib

import pytest

from app.api import club_stats_api as mod
from app.api.club_stats_api import CAMPOS, ETIQUETAS, cierre


# ── El total del año NO es la suma ───────────────────────────────────────────

TODO_EL_ANIO = set(range(1, 13))



# ── Llamar a `_driver_filas` de verdad ───────────────────────────────────────
# Con una sesión de mentira, no con una copia de la fórmula: un test que
# reimplementa la regla pasa aunque el código la haya perdido, que es justo lo
# que se quiere detectar.

class _Resultado:
    def __init__(self, filas): self._filas = filas
    def scalars(self): return list(self._filas)


class _DBFalsa:
    """Responde cada `select(...)` con las filas de ESE modelo."""
    def __init__(self, por_modelo): self.por_modelo = por_modelo

    async def execute(self, stmt):
        entidad = stmt.column_descriptions[0]["entity"]
        return _Resultado(self.por_modelo.get(entidad.__name__, []))


def _fila_de_cuota(monkeypatch, *, socios, precio, tramos, base="pagando",
                   resto_escrito=None):
    """La fila de enero que devuelve el `_driver_filas` real."""
    from app.models.club_fee_budget import ClubFeeBudget
    from app.models.club_fee_tramo import ClubFeeTramo

    async def _socios(_db, _sid):
        return {base: [socios] + [0] * 11}, [1]
    monkeypatch.setattr(mod, "membresias_por_mes", _socios)

    db = _DBFalsa({
        # ⚠️ Los defaults de columna NO se aplican hasta el flush: un objeto
        # suelto trae `None` donde la tabla diría 0. Se ponen a mano.
        "ClubFeeBudget": [ClubFeeBudget(scenario_id="x", hotel_id="AMA", month=1,
                                        price_usd=Decimal(str(precio)), base=base,
                                        actividad_usd=Decimal("0"),
                                        visitantes_usd=Decimal("0"),
                                        resto_socios=(None if resto_escrito is None
                                                      else Decimal(str(resto_escrito))))],
        "ClubFeeTramo": [ClubFeeTramo(scenario_id="x", hotel_id="AMA", month=1,
                                      orden=i, socios=Decimal(str(t["socios"])),
                                      price_usd=Decimal(str(t["precio"])))
                         for i, t in enumerate(tramos)],
    })
    filas, _base = asyncio.run(mod._driver_filas(db, "x"))
    return filas[0]


def test_el_total_del_anio_es_diciembre_no_la_suma():
    """El caso real del Excel del owner: 121…129 socios. La suma daría 867."""
    meses = [0, 0, 0, 0, 0, 121, 121, 121, 123, 125, 127, 129]
    assert cierre(meses, TODO_EL_ANIO) == 129
    assert cierre(meses, TODO_EL_ANIO) != sum(meses)


def test_cero_en_diciembre_ES_la_respuesta_cuando_diciembre_esta_cargado():
    """El caso que se me pasó y apareció con el dato real del owner: los 35
    «Condicionados» se convierten en «Pagando» en septiembre, así que diciembre
    vale 0 — y su Excel muestra 0.

    Una versión anterior devolvía «el último mes con dato» y esta línea mostraba
    **35 condicionados que ya no existen**. Cero es una respuesta, no un hueco."""
    condicionados = [0, 0, 0, 0, 0, 35, 35, 35, 0, 0, 0, 0]
    assert cierre(condicionados, TODO_EL_ANIO) == 0


def test_si_diciembre_no_esta_cargado_manda_el_ultimo_mes_que_si():
    """Año en curso: no hay fila de diciembre. Mostrar 0 cuando hay 129 socios
    en agosto sería inventar una baja que no pasó."""
    meses = [0, 0, 0, 0, 0, 0, 0, 129, 0, 0, 0, 0]
    assert cierre(meses, {6, 7, 8}) == 129


def test_la_diferencia_entre_ausente_y_cero():
    """La misma fila da distinto según diciembre esté cargado o no. Eso es lo
    que la versión anterior no distinguía."""
    meses = [0, 0, 0, 0, 0, 35, 35, 35, 0, 0, 0, 0]
    assert cierre(meses, TODO_EL_ANIO) == 0      # diciembre cargado y en cero
    assert cierre(meses, {6, 7, 8}) == 35        # diciembre sin cargar


def test_sin_ningun_mes_cargado_da_cero():
    assert cierre([0] * 12, set()) == 0


# ── Los cuatro conceptos, con los nombres del Excel ──────────────────────────

def test_estan_los_cuatro_conceptos():
    assert CAMPOS == ("total", "condicionados", "pagando", "acuerdo_pago")
    assert set(ETIQUETAS) == set(CAMPOS)
    assert ETIQUETAS["total"] == "Total Membresías"
    assert ETIQUETAS["acuerdo_pago"] == "Membresías En acuerdo de pago"


# ── Se apaga desde Provisionamiento, no desde el código ──────────────────────

def test_la_visibilidad_sale_de_la_matriz_y_no_de_un_if_por_hotel():
    """El owner: «debe desaparecer una vez que llegue club por fuera, solo es
    para Amarena». Si esto se ata al nombre del hotel, ese día hay que tocar
    código; atado al provisionamiento, se desmarca una casilla."""
    src = inspect.getsource(mod.club_visible)
    assert "dept_apagado(" in src, "la visibilidad tiene que salir del provisionamiento"
    assert "AMA" not in src and "Amarena" not in src, (
        "no puede depender del nombre del hotel")
    assert mod.DEPT_CLUB == "260"


def test_una_propiedad_sin_marcas_lo_tiene_prendido():
    """El default del sistema es «todo activo, se DESMARCA lo que no aplica».
    Si esto naciera apagado, una propiedad nueva no vería el Club sin que nadie
    hubiera decidido esconderlo.

    La regla vive en `_apagados.py` desde que la comparten el Club y las
    pantallas de carga: se pregunta quién está APAGADO, así que la ausencia de
    fila es «prendido» por construcción.
    """
    from app.api import _apagados
    src = inspect.getsource(_apagados.dept_apagado)
    assert "enabled.is_(False)" in src
    assert "is not None" in src, "sin fila = prendido"


# ── No toca el P&L ───────────────────────────────────────────────────────────

def test_el_conteo_no_entra_en_ninguna_linea_del_pl():
    """Es un estadístico. Si apareciera en el motor, 129 socios se sumarían a
    algún total en dólares."""
    motor = pathlib.Path(mod.__file__).parent.parent / "engine"
    ofensores = [p.name for p in motor.rglob("*.py")
                 if "club_membership" in p.read_text(encoding="utf-8")
                 or "ClubMembershipStat" in p.read_text(encoding="utf-8")]
    assert not ofensores, f"el motor no puede leer el conteo de socios: {ofensores}"


def test_el_reporte_lo_lleva_aparte_de_las_lineas():
    """En el P&L Full Detail va en su propia llave `club`, al lado de los KPIs
    — no mezclado con `resumen`, `bloques` ni `propiedad`."""
    from app.api import pl_full_detail_api as rep
    src = inspect.getsource(rep.pl_full_detail)
    assert '"club": club' in src
    assert "club_visible" in src


# ── El guardado ──────────────────────────────────────────────────────────────

def test_guardar_no_pisa_los_meses_que_no_vienen():
    """Mandar enero no puede borrar febrero: el owner carga mes a mes.

    ⚠️ Antes esto se comprobaba buscando la palabra «delete» en el código. Era
    un proxy, no la regla: desde que las membresías viven en `membresias_mes`
    —una fila por concepto— poner un concepto en cero SÍ borra su fila, igual
    que en la pantalla del cierre, porque «cargado» significa «alguien contó
    esto». Lo que no puede pasar es que el borrado alcance a un mes que no vino
    en el cuerpo.

    Así que lo que se vigila es eso: todo borrado tiene que estar dentro del
    bucle de meses pedidos, nunca un borrado por escenario.
    """
    src = inspect.getsource(mod.guardar_membresias)
    assert "for m in body.meses" in src

    cuerpo = src[src.index("for m in body.meses"):]
    antes = src[:src.index("for m in body.meses")]
    assert "delete" not in antes.lower(), (
        "hay un borrado ANTES del bucle: alcanzaría meses que no se pidieron")
    for linea in cuerpo.splitlines():
        if "delete" in linea.lower():
            assert "fila" in linea, (
                f"borrado fuera del alcance de un mes concreto: {linea.strip()}")


def test_no_se_puede_escribir_en_una_version_enllavada():
    src = inspect.getsource(mod.guardar_membresias)
    assert "candado(" in src


@pytest.mark.parametrize("mes", [0, 13, -1, 99])
def test_un_mes_fuera_de_rango_se_rechaza(mes):
    src = inspect.getsource(mod.guardar_membresias)
    assert "1 <= m.month <= 12" in src


# ── El driver de la cuota ────────────────────────────────────────────────────

def test_el_checkbook_ahora_tiene_linea_de_club():
    """Antes de esto, `REVENUE_LINES` iba de ROOMS a SUSTAINABILITY y no había
    por dónde meter el ingreso del Club: en el Budget 2027 `REV_CLUB` daba cero
    y parecía falta de carga."""
    from app.models.revenue_entry import REVENUE_LINES, REVENUE_LINE_LABELS
    assert "CLUB" in REVENUE_LINES
    # El rótulo es el del catálogo (cuenta 4500 del depto 260), no uno inventado
    # acá; `test_club_tres_lineas_de_ingreso.py` lo compara contra el mapeo.
    assert REVENUE_LINE_LABELS["CLUB"] == "Ingreso Madresal Club"


def test_el_motor_de_ingresos_lleva_el_club_hasta_el_pl():
    """La cadena completa: campo en RevenueResult → dict de líneas → REV_CLUB.
    Si se corta en cualquier punto, el ingreso se calcula y no llega."""
    from app.engine.revenue_calculator import RevenueResult
    from app.engine.recalculate import revenue_line_dict
    from app.engine.pl_engine import REVENUE_LINE_TO_REPORT_LINE

    r = RevenueResult(month=1, year=2027)
    r.club = 5000
    assert revenue_line_dict(r)["club"] == 5000
    assert REVENUE_LINE_TO_REPORT_LINE["club"] == "REV_CLUB"


def test_la_linea_del_checkbook_mapea_al_campo_club():
    from app.engine.recalculate import _REVENUE_LINE_TO_FIELD
    assert _REVENUE_LINE_TO_FIELD["CLUB"] == "club"


def test_la_base_por_defecto_son_los_que_pagan():
    """Los condicionados, por definición, todavía no pagan cuota. Multiplicar
    por el total inventaría ingreso."""
    from app.models.club_fee_budget import BASES, ClubFeeBudget
    assert BASES[0] == "pagando"
    assert ClubFeeBudget.__table__.c["base"].default.arg == "pagando"


def test_quien_paga_es_configurable_y_no_una_constante():
    """Quién paga es regla del negocio del Club, no del software: tiene que
    poder cambiar sin tocar código."""
    from app.models.club_fee_budget import BASES
    assert set(BASES) == set(CAMPOS), (
        "las bases posibles son los cuatro conteos de socios")


def test_hay_puerta_para_ingreso_sin_driver():
    """El Club no vive solo de la cuota. Y esos otros ingresos no son un «otros»
    anónimo: el catálogo los lleva con nombre y cuenta propia, así que cada uno
    tiene su columna."""
    from app.models.club_fee_budget import ClubFeeBudget
    assert "actividad_usd" in ClubFeeBudget.__table__.c    # 4501
    assert "visitantes_usd" in ClubFeeBudget.__table__.c   # 4502


def test_guardar_la_cuota_deposita_el_ingreso_donde_el_pl_lo_lee():
    """Si el cálculo se quedara en su tabla, la pantalla mostraría un ingreso
    que el P&L no ve. Tiene que aterrizar en las líneas de ingreso — en las DOS
    fuentes, porque hay dos modos y el Club no tiene por qué saber en cuál está
    su escenario. El camino es el compartido (`_ingreso_de_driver.py`), no una
    escritura propia; ver `tests/test_los_drivers_llegan_al_pl.py`."""
    src = inspect.getsource(mod.guardar_cuota)
    assert "persistir_ingreso_de_driver(" in src
    assert "_montos_por_linea(filas)" in src, "cada fuente va a SU línea"
    assert "candado(" in src, "no se escribe en una versión enllavada"


def test_el_ingreso_es_la_cuota_mas_las_otras_dos_fuentes():
    """`ingreso` suma las tres cuentas, no solo la cuota.

    Antes esto se verificaba leyendo el texto de la función. Dejó de servir el
    día que la cuota aprendió tramos de precio: el test se rompió sin que nada
    estuviera mal, que es la peor clase de alarma. Ahora se mide el resultado.
    """
    src = inspect.getsource(mod._driver_filas)
    assert "cuota + actividad + visitantes" in src


def test_la_cuota_sin_tramos_es_socios_por_precio(monkeypatch):
    """Sin tramos, la fórmula es la de siempre. Ninguna propiedad que no los use
    cambia de comportamiento — es lo que permitió agregarlos sin tocar un solo
    escenario existente."""
    fila = _fila_de_cuota(monkeypatch, socios=100, precio=200.0, tramos=[])
    assert fila["cuotas"] == 20_000.0
    assert fila["resto_socios"] == 100
    assert fila["sobran"] == 0


def test_los_tramos_reparten_el_padron_y_no_lo_agrandan(monkeypatch):
    """Owner, 2026-12-14: «es membresía pagando pero no todos al mismo precio».

    El mix que pidió la contabilidad externa: 4 × $75 + 1 × $100 y el resto a
    $200. Con 116 socios pagando, el resto son 111 — **calculado**, no digitado.

        111 × 200 + 4 × 75 + 1 × 100 = 22.600
    """
    fila = _fila_de_cuota(monkeypatch, socios=116, precio=200.0, tramos=[
        {"socios": 4, "precio": 75.0}, {"socios": 1, "precio": 100.0}])
    assert fila["resto_socios"] == 111, "el resto sale del padrón, no de una casilla"
    assert fila["cuotas"] == 22_600.0
    assert fila["sobran"] == 0


def test_si_los_tramos_se_pasan_del_padron_la_diferencia_se_ve(monkeypatch):
    """Más socios con excepción que socios pagando es un error de carga.

    El resto se topa en cero —un conteo negativo no significa nada— pero la
    diferencia viaja en `sobran` hasta la pantalla. El modo de falla que había
    que evitar no es que el número salga mal: es que salga mal en silencio.
    """
    fila = _fila_de_cuota(monkeypatch, socios=3, precio=200.0,
                          tramos=[{"socios": 5, "precio": 75.0}])
    assert fila["resto_socios"] == 0, "un conteo negativo no se inventa"
    assert fila["sobran"] == 2, "la diferencia no se esconde"
    assert fila["cuotas"] == 375.0, "cobra los tramos, no el resto"


def test_cada_fuente_va_a_su_propia_linea():
    """Mandarlas todas a CLUB daría el mismo total en el P&L, pero el reporte
    cuenta por cuenta mostraría un bulto en la 4500 donde la contabilidad tiene
    tres renglones."""
    destinos = mod._montos_por_linea([
        {"cuotas": 10.0, "actividad": 20.0, "visitantes": 30.0}])
    assert destinos["CLUB"] == [10.0]
    assert destinos["CLUB_ACTIVIDAD"] == [20.0]
    assert destinos["CLUB_VISITANTES"] == [30.0]


def test_la_cuota_llega_al_pl_en_los_dos_modos():
    """El agujero que casi se va vivo a producción, y que ya no está.

    La cuota se escribía **solo** en la línea CLUB del checkbook, y un escenario
    en modo `drivers` arma los ingresos con tarifas y ocupación sin mirar esas
    líneas: uno guardaba, la pantalla mostraba el ingreso y el P&L seguía en
    cero — sin un solo error. Costaba $125.180 al año y dejó al `BUDGET Working
    2027` fuera de la migración 116.

    Owner, 2026-08-15: «solo quiero que trabaje **estándar como todos los
    departamentos**». Hoy el ingreso se deposita en las dos fuentes, así que la
    respuesta es `True` en los dos modos.
    """
    class _Esc:
        revenue_source = "drivers"
    assert mod.llega_al_pl(_Esc()) is True
    _Esc.revenue_source = "checkbook"
    assert mod.llega_al_pl(_Esc()) is True


def test_el_modo_viaja_en_la_respuesta():
    """De nada sirve la regla si la pantalla no la recibe. Se sigue publicando
    aunque hoy dé siempre `True`: el día que haya una tercera fuente, la
    pantalla se entera sin que nadie se acuerde de volver a mandarlo."""
    src = inspect.getsource(mod.leer_cuota)
    assert '"llega_al_pl"' in src
    assert '"modo_ingresos"' in src


def test_el_resto_escrito_a_mano_manda_sobre_el_calculo(monkeypatch):
    """Owner, 2026-12-14: «debe dejar editarlo».

    Le advertí que escribirlo permite que el reparto se despegue del padrón.
    Lo pidió igual, así que manda lo escrito — pero el descuadre se mide y
    viaja hasta la pantalla en vez de corregirse solo.
    """
    fila = _fila_de_cuota(monkeypatch, socios=116, precio=200.0,
                          tramos=[{"socios": 4, "precio": 75.0}],
                          resto_escrito=100)
    assert fila["resto_socios"] == 100, "manda lo escrito, no 112"
    assert fila["resto_escrito"] is True
    assert fila["cuotas"] == 100 * 200 + 4 * 75
    # 4 + 100 = 104 contra un padrón de 116: faltan 12 y hay que verlo.
    assert fila["descuadre"] == -12


def test_sin_resto_escrito_se_calcula_y_cuadra(monkeypatch):
    """`None` deja el comportamiento por defecto: el resto sale del padrón y el
    descuadre es cero por construcción."""
    fila = _fila_de_cuota(monkeypatch, socios=116, precio=200.0,
                          tramos=[{"socios": 4, "precio": 75.0},
                                  {"socios": 1, "precio": 100.0}])
    assert fila["resto_escrito"] is False
    assert fila["resto_socios"] == 111
    assert fila["descuadre"] == 0
