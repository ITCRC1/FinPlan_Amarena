# -*- coding: utf-8 -*-
"""La variación entre escenarios: «el año superior menos el año inferior».

Owner, 2026-11-24: Budget 2027 · Working contra Forecast 2026 · November daba el
Rooms Revenue en ($972,362.31); tiene que dar +$972,362.31 (B2027 − F2026) y el
% sobre |F2026|. Mismo año: nada cambia.
"""
import io
from decimal import Decimal

import pytest

from app.varianza import (anio_de_rotulo, dif_puntos, dif_var, invierte, pct_var,
                          rotulo_varianza, signo_var, varianza)

F2026 = 2_519_000.00
B2027 = F2026 + 972_362.31


# ── El helper ────────────────────────────────────────────────────────────────

def test_ejemplo_del_owner_anios_distintos():
    # `a` = la columna de la que el código restaba (Forecast 2026), `b` = Budget 2027.
    dif, pct = varianza(F2026, 2026, B2027, 2027)
    assert dif == pytest.approx(972_362.31)
    assert pct == pytest.approx(972_362.31 / F2026)
    assert round(pct * 100, 1) == 38.6
    # Y al revés da lo mismo: la regla no depende del orden de las columnas.
    dif2, pct2 = varianza(B2027, 2027, F2026, 2026)
    assert dif2 == pytest.approx(dif) and pct2 == pytest.approx(pct)
    assert dif_var(F2026, B2027, 2026, 2027) == pytest.approx(972_362.31)
    assert pct_var(F2026, B2027, 2026, 2027) == pytest.approx(pct)


def test_mismo_anio_no_cambia():
    # Actual vs Budget 2026: a − b y % sobre |b|, como siempre.
    dif, pct = varianza(90.0, 2026, 100.0, 2026)
    assert dif == pytest.approx(-10.0)
    assert pct == pytest.approx(-0.10)
    assert not invierte(2026, 2026)
    assert signo_var(2026, 2026) == 1


def test_anio_desconocido_no_cambia():
    assert varianza(90.0, None, 100.0, 2027) == pytest.approx((-10.0, -0.10))
    assert varianza(90.0, 2026, 100.0, None) == pytest.approx((-10.0, -0.10))
    assert dif_var(90.0, 100.0) == pytest.approx(-10.0)


def test_base_cero_no_aplica():
    assert varianza(0.0, 2026, 500.0, 2027) == (500.0, None)
    assert varianza(500.0, 2026, 0.0, 2026) == (500.0, None)
    assert varianza(0.004, 2026, 1.0, 2027)[1] is None       # bajo BASE_CERO
    # base negativa: el % va sobre |base|
    _d, p = varianza(-100.0, 2026, -50.0, 2027)
    assert p == pytest.approx(0.5)


def test_decimal_se_queda_decimal_y_mezcla_va_a_float():
    dif, pct = varianza(Decimal("100.00"), 2026, Decimal("150.00"), 2027)
    assert isinstance(dif, Decimal) and dif == Decimal("50.00")
    assert isinstance(pct, Decimal) and pct == Decimal("0.5")
    assert varianza(Decimal("0"), 2026, Decimal("5"), 2027)[1] is None
    dif, pct = varianza(Decimal("100"), 2026, 150.0, 2027)
    assert isinstance(dif, float) and dif == pytest.approx(50.0)


def test_puntos_y_rotulo():
    assert dif_puntos(0.30, 0.25, 2026, 2027) == pytest.approx(-0.05)
    assert dif_puntos(0.30, 0.25, 2026, 2026) == pytest.approx(0.05)
    assert rotulo_varianza("Forecast 2026", 2026, "Budget 2027", 2027) == "Budget 2027 − Forecast 2026"
    assert rotulo_varianza("Actual 2026", 2026, "Budget 2026", 2026) == "Actual 2026 − Budget 2026"
    assert anio_de_rotulo("BUDGET Working 2027") == 2027
    assert anio_de_rotulo("Forecast · Nov") is None
    assert not invierte(True, 2027)   # un bool no es un año


# ── Resumen anual (año contra año, solo en Amarena) ─────────────────────────

def _lado(anio, valor):
    return {"escenario": {"anio": anio},
            "lineas": {"X": {"meses": [valor / 12] * 12, "anio": valor}}}


def test_resumen_anual_comparado_del_anio_menor_se_orienta():
    from app.api.resumen_anual_api import _fila
    # Uso normal: base 2026, comparado 2027 → comparado − base (sin cambio).
    f = _fila("X", "X", _lado(2026, F2026), _lado(2027, B2027), +1)
    assert f["var"] == round(B2027 - F2026, 2)
    assert f["var_pct"] == round(100 * (B2027 - F2026) / F2026, 1)
    # Elegidos al revés: base 2027, comparado 2026 → igual, 2027 − 2026.
    g = _fila("X", "X", _lado(2027, B2027), _lado(2026, F2026), +1)
    assert g["var"] == f["var"] and g["var_pct"] == f["var_pct"]
    assert g["favorable"] is True
    # Mismo año: comparado − base, como siempre.
    h = _fila("X", "X", _lado(2027, 100.0), _lado(2027, 80.0), +1)
    assert h["var"] == -20.0 and h["var_pct"] == -20.0


# ── El Excel del P&L Detail ──────────────────────────────────────────────────

def _datos(vs):
    serie_a = [F2026 / 12] * 12
    serie_b = [B2027 / 12] * 12
    kpis = {k: [1.0] * 12 for k in ("rooms_available", "rooms_occupied", "guests", "rooms_revenue")}
    return {
        "versiones": [{**v, "kpis": kpis} for v in vs],
        "escenario": vs[0]["escenario"], "year": vs[0].get("year"),
        "titulo_ambito": "Hotel", "nota_ambito": "x",
        "filas": [{"tipo": "tot", "rotulo": "TOTAL REVENUES", "series": [serie_a, serie_b]}],
        "clave": ["TOTAL REVENUES"], "clases_rotulos": [],
        "clases": [{}, {}],
        "control": {"ingresos": 0.0, "gastos": 0.0, "utilidad": 0.0, "diferencia": 0.0},
    }


def _fila_full_year(vs):
    openpyxl = pytest.importorskip("openpyxl")
    from app.export.pl_detail_excel import export_pl_detail
    wb = openpyxl.load_workbook(io.BytesIO(export_pl_detail(_datos(vs), 12)))
    ws = wb["Cierre"]
    for fila in ws.iter_rows():
        if fila[0].value == "TOTAL REVENUES":
            # bloques de 4 columnas (2 versiones + Var $ + Var %); Full Year es el 3.º
            celdas = [c.value for c in fila]
            return celdas[1 + 8: 1 + 12], ws
    raise AssertionError("no está la fila")


def test_excel_pl_detail_anios_distintos():
    vals, ws = _fila_full_year([{"escenario": "FORECAST November 2026", "year": 2026},
                                {"escenario": "BUDGET Working 2027", "year": 2027}])
    assert vals[2] == pytest.approx(972_362.31, abs=0.01)
    assert vals[3] == pytest.approx(972_362.31 / F2026)
    encabezados = [c.value for fila in ws.iter_rows(max_row=6) for c in fila if c.value]
    assert any("BUDGET Working 2027 − FORECAST November 2026" in str(h) for h in encabezados)


def test_excel_pl_detail_mismo_anio_sin_cambio():
    vals, ws = _fila_full_year([{"escenario": "FORECAST November 2026", "year": 2026},
                                {"escenario": "BUDGET Working 2026", "year": 2026}])
    assert vals[2] == pytest.approx(-972_362.31, abs=0.01)
    assert vals[3] == pytest.approx(-972_362.31 / B2027)
    assert "Var $" in [c.value for fila in ws.iter_rows(max_row=6) for c in fila]
