# -*- coding: utf-8 -*-
"""El honorario del hotel no se cobra sobre el ingreso del Club Madresal.

Owner, 2026-12-02: «el fee en hotel se paga solo por hotel».

El Club lleva sus propias cuotas y su propio fee (`Manual-madresal fee` en el
auxiliar de below-GOP). Si su ingreso entrara en la base del % del hotel, la
misma plata pagaría honorarios dos veces.

Lo que NO cambia: `TOTAL_REVENUES` sigue trayendo al Club. Lo único que se
achica es la base del porcentaje.
"""
from decimal import Decimal

from app.engine import pl_engine as pe


def test_base_resta_el_club():
    base = pe.base_de_honorarios(Decimal("1000"), {"REV_ROOMS": Decimal("800"),
                                                   "REV_CLUB": Decimal("200")})
    assert base == Decimal("800")


def test_base_acepta_claves_por_grupo():
    """`calculate_full_pl` arma el dict por grupo (`CLUB`), no por line_code."""
    base = pe.base_de_honorarios(Decimal("1000"), {"ROOMS": Decimal("800"),
                                                   "CLUB": Decimal("200")})
    assert base == Decimal("800")


def test_sin_club_la_base_es_el_total():
    """Una propiedad sin Club: la resta es de cero y nada se mueve."""
    base = pe.base_de_honorarios(Decimal("1000"), {"REV_ROOMS": Decimal("600"),
                                                   "REV_FB": Decimal("400")})
    assert base == Decimal("1000")


def test_los_gastos_no_entran_en_la_base():
    """Un code que no es de ingreso nunca puede achicar ni inflar la base."""
    base = pe.base_de_honorarios(Decimal("1000"), {"REV_ROOMS": Decimal("1000"),
                                                   "RENT": Decimal("500"),
                                                   "MGMT_FEE_3": Decimal("30")})
    assert base == Decimal("1000")


def test_el_club_sigue_en_el_total_de_ingresos():
    """La regla es sobre la BASE del %, no sobre el P&L: el total no se toca."""
    total = Decimal("1000")
    assert pe.base_de_honorarios(total, {"REV_CLUB": Decimal("200")}) < total
    # y el total que se le pasó sigue siendo el total: la función no lo muta
    assert total == Decimal("1000")
