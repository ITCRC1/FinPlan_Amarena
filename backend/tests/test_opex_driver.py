# -*- coding: utf-8 -*-
"""Una línea de OPEX puede ser un % de una línea de ingreso.

Owner, 2026-12-02, sobre la 7716 Fees Madresal del depto 260: «su saldo es 3%
del ingreso de madresal, cómo se puede poner ese driver».

El caso real: el fee del hotel dejó de cobrarse sobre el ingreso del Club (ver
test_fee_sin_club.py) y el Club pasó a pagar el suyo. 244.900 × 3% = 7.347 — la
misma plata, del otro lado.
"""
from decimal import Decimal

import pytest

from app.engine.cost_calculator import calculate_cost_amount, _get_revenue_line
from app.engine.revenue_calculator import RevenueResult
from app.models.opex_entry import OpexEntry


def _rev(**kw) -> RevenueResult:
    return RevenueResult(month=kw.pop("month", 1), year=kw.pop("year", 2027), **kw)


def _linea(**kw) -> OpexEntry:
    e = OpexEntry(scenario_id="s", hotel_id="AMA", dept_code="260",
                  account_code="7716", detail_code="800")
    e.calc_mode = kw.get("calc_mode", "DRIVER")
    e.driver_type = kw.get("driver_type", "REVENUE_LINE")
    e.revenue_line_ref = kw.get("revenue_line_ref", "CLUB")
    e.driver_pct_or_rate = kw.get("pct", Decimal("0.03"))
    e.currency = kw.get("currency", "USD")
    for mes in ("jan", "feb", "mar", "apr", "may", "jun",
                "jul", "aug", "sep", "oct", "nov", "dec"):
        setattr(e, mes, Decimal("0"))
    return e


def test_el_club_suma_sus_tres_renglones():
    """REV_CLUB en el P&L es cuota + actividad + visitantes; acá igual."""
    rev = _rev(club=Decimal("20000"), club_actividad=Decimal("4000"),
               club_visitantes=Decimal("75"))
    assert _get_revenue_line(rev, "CLUB") == Decimal("24075")


def test_tres_por_ciento_del_ingreso_del_club():
    """El caso de diciembre: 24.075 × 3% = 722,25."""
    e = _linea()
    rev = _rev(club=Decimal("20000"), club_actividad=Decimal("4000"),
               club_visitantes=Decimal("75"))
    assert calculate_cost_amount(e, 12, rev) == Decimal("722.25")


def test_sin_ingreso_el_driver_da_cero():
    """Mes sin ingreso del Club: no hay fee. No hay que acordarse de nada."""
    e = _linea()
    assert calculate_cost_amount(e, 1, _rev()) == Decimal("0.00")


def test_una_linea_manual_no_la_toca_el_driver():
    """La regla que hace que el checkbook siga siendo del usuario."""
    e = _linea(calc_mode="MANUAL")
    e.jan = Decimal("999")
    rev = _rev(club=Decimal("20000"))
    assert calculate_cost_amount(e, 1, rev) == Decimal("999")


def test_es_driver_distingue_los_dos_modos():
    assert _linea().es_driver is True
    assert _linea(calc_mode="MANUAL").es_driver is False


def test_el_default_es_manual():
    """Toda fila que ya existía se comporta como siempre."""
    e = OpexEntry(scenario_id="s", hotel_id="AMA", dept_code="260",
                  account_code="7716", detail_code="800")
    assert (e.calc_mode or "MANUAL").upper() == "MANUAL"


def test_get_rate_devuelve_el_porcentaje():
    """`calculate_cost_amount` está escrito para CostEntry: OpexEntry le responde igual."""
    assert _linea(pct=Decimal("0.03")).get_rate(7) == Decimal("0.03")


@pytest.mark.parametrize("mes,ingreso,esperado", [
    (1, Decimal("20075"), Decimal("602.25")),
    (12, Decimal("24075"), Decimal("722.25")),
])
def test_los_meses_reales_de_amarena(mes, ingreso, esperado):
    e = _linea()
    assert calculate_cost_amount(e, mes, _rev(club=ingreso)) == esperado
