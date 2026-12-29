# -*- coding: utf-8 -*-
"""
CLONAR UN ESCENARIO NO PUEDE DUPLICAR NI LA PLANILLA NI EL TIPO DE CAMBIO.

Había DOS copiadores en `scenarios_api.py` y sólo uno hacía las cosas bien:

* `copy_scenario_data` (el endpoint «crear copiando») reapunta cada
  `PayrollConceptEntry` a la posición nueva.
* `_clone_scenario_data` —el que usan los DOS botones de Forecast,
  `snapshot-month` y `to-forecast-current`— no lo hacía, y además copiaba el
  `ExchangeRate` dos veces: una a mano y otra dentro de `COPY_DATASETS`.

**Cómo se vio.** Al crear las doce versiones del Forecast 2027 de Amarena, cada
una nació con **912 entradas de planilla** donde van 456, y **24 filas de TC**
donde van 12. El resultado neto daba $495.313,75 peor que el Budget del que
salió — exactamente el total de la planilla del año, contada dos veces.

**Por qué es caro.** No hay error ni fila colgando que alguien note: los
conceptos copiados apuntan a las posiciones del ORIGEN, así que existen y suman;
después «Recalcular» crea los suyos para las posiciones propias y quedan los dos
juegos. El P&L sigue cuadrando consigo mismo. Lo único que cambia es la plata.
"""
import uuid

import pytest

from app.api import scenarios_api as api
from app.models.payroll_position import PayrollPosition
from app.models.payroll_concept_entry import PayrollConceptEntry
from app.models.exchange_rate import ExchangeRate


class _Res:
    def __init__(self, filas): self._f = filas
    def scalars(self): return self
    def all(self): return self._f


class _DbFalsa:
    """Sesión de mentira: sirve filas por modelo y guarda lo que se le agrega."""

    def __init__(self, por_modelo):
        self._por_modelo = por_modelo
        self.agregados = []

    async def execute(self, stmt):
        entidad = stmt.column_descriptions[0]["entity"]
        return _Res(self._por_modelo.get(entidad, []))

    def add(self, obj):
        self.agregados.append(obj)


def _escenario_origen():
    """Dos posiciones, con un concepto cada una, y un TC. Mínimo y suficiente."""
    pos = [PayrollPosition(id=str(uuid.uuid4()), scenario_id="VIEJO", hotel_id="AMA",
                           dept_code="0111", position_name=f"Plaza {i}",
                           salary_amount=1000, salary_currency="CRC") for i in range(2)]
    conceptos = [PayrollConceptEntry(id=str(uuid.uuid4()), scenario_id="VIEJO",
                                     position_id=p.id, dept_code="0111",
                                     month=1, year=2027, c6000_sw=100) for p in pos]
    tc = [ExchangeRate(id=str(uuid.uuid4()), scenario_id="VIEJO", hotel_id="AMA",
                       month=1, year=2027, tc_crc_usd=530)]
    return {PayrollPosition: pos, PayrollConceptEntry: conceptos, ExchangeRate: tc}


def _clonar():
    db = _DbFalsa(_escenario_origen())
    nuevo = api.Scenario(id="NUEVO", hotel_id="AMA", year=2027,
                         type="FORECAST", version="Febrero", status="draft")
    import asyncio
    asyncio.run(api._clone_scenario_data(db, "VIEJO", nuevo))
    return db.agregados


def _de(agregados, Modelo):
    return [o for o in agregados if type(o) is Modelo]


def test_el_tipo_de_cambio_se_copia_una_sola_vez():
    """⚠️ Dos TC para el mismo mes, y cuál gana lo decide un `.first()` sin orden."""
    tc = _de(_clonar(), ExchangeRate)
    assert len(tc) == 1, f"el TC se copió {len(tc)} veces; va UNA"


def test_la_planilla_no_se_duplica():
    """Un concepto por posición, ni uno más."""
    ag = _clonar()
    assert len(_de(ag, PayrollPosition)) == 2
    assert len(_de(ag, PayrollConceptEntry)) == 2


def test_cada_concepto_apunta_a_una_posicion_DEL_CLON():
    """⚠️ El defecto que costó $495.313,75: los conceptos quedaban colgando de
    las posiciones del origen, y «Recalcular» creaba OTRO juego encima."""
    ag = _clonar()
    ids_nuevos = {p.id for p in _de(ag, PayrollPosition)}
    for c in _de(ag, PayrollConceptEntry):
        assert c.position_id in ids_nuevos, (
            "concepto apuntando a una posición de otro escenario: "
            "al recalcular, la planilla se cuenta dos veces")


def test_todo_lo_copiado_queda_en_el_escenario_nuevo():
    for o in _clonar():
        assert o.scenario_id == "NUEVO"


def test_los_dos_copiadores_siguen_la_misma_regla():
    """Si alguien agrega un copiador nuevo sin el remapeo, que se note acá."""
    import inspect
    fuente = inspect.getsource(api._clone_scenario_data)
    assert "pos_map" in fuente, (
        "`_clone_scenario_data` perdió el remapeo de position_id")
    assert fuente.count("ExchangeRate(") == 0, (
        "`_clone_scenario_data` volvió a copiar el TC a mano, además de COPY_DATASETS")
