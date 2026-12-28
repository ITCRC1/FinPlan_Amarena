# -*- coding: utf-8 -*-
"""El nombre `Detalle` manda sobre la heurística que cuenta filas.

Owner, 2026-12-26: *«yo subo el mismo archivo y el upload sabe que tiene que
agarrar el que dice detalle»*.

El libro de cierre de contabilidad trae la hoja `Detalle` —el mes que se sube—
y además `Cuentas GL`, que es el mapeo entero: **1.117 filas con cuenta y
departamento**. `_pick_gl_sheet` elegía la hoja que más cuentas mapeaba, así que
la del catálogo podía ganarle a la del mes por pura cantidad.

Lo que pasaba entonces no era un error: se importaba el CATÁLOGO como si fuera
el mes. Sin excepción, sin aviso, y con el mes lleno de cuentas en cero.
"""
from io import BytesIO

import openpyxl
import pytest

from app.importers.gl_detail_importer import _pick_gl_sheet, hoja_por_nombre

MES_ROW, HDR_ROW, FIRST = 14, 15, 5


def _hoja_de_detalle(ws, cuentas, titulo_bloque="Actual Final 2026"):
    ws.cell(MES_ROW, FIRST + 1, "November")
    ws.cell(HDR_ROW, 1, "Clase"); ws.cell(HDR_ROW, 2, "Línea del P&L")
    ws.cell(HDR_ROW, 3, "Departamento"); ws.cell(HDR_ROW, 4, "Cuenta")
    ws.cell(HDR_ROW, 5, "Nombre de cuenta")
    ws.cell(HDR_ROW, FIRST + 1, titulo_bloque)
    for i, (cta, dep) in enumerate(cuentas):
        r = HDR_ROW + 1 + i
        ws.cell(r, 1, "Revenue"); ws.cell(r, 2, "REV_ROOMS")
        ws.cell(r, 3, dep); ws.cell(r, 4, cta); ws.cell(r, 5, f"Cuenta {cta}")
        ws.cell(r, FIRST + 1, 100.0)


def _libro(con_detalle=True, filas_detalle=3, filas_catalogo=200):
    wb = openpyxl.Workbook()
    guia = wb.active; guia.title = "Cómo se usa"
    guia["A1"] = "instrucciones"
    if con_detalle:
        det = wb.create_sheet("Detalle")
        _hoja_de_detalle(det, [(4000 + i, "0110") for i in range(filas_detalle)])
    cat = wb.create_sheet("Cuentas GL")
    _hoja_de_detalle(cat, [(7000 + i, "0120") for i in range(filas_catalogo)])
    return wb


def test_gana_detalle_aunque_el_catalogo_tenga_mas_filas():
    """200 filas en `Cuentas GL` contra 3 en `Detalle`: gana `Detalle`."""
    wb = _libro(filas_detalle=3, filas_catalogo=200)
    assert _pick_gl_sheet(wb).title == "Detalle"


def test_sin_hoja_detalle_sigue_la_heuristica():
    """Un archivo de siempre, sin hoja `Detalle`, no cambia de comportamiento."""
    wb = _libro(con_detalle=False, filas_catalogo=50)
    assert _pick_gl_sheet(wb).title == "Cuentas GL"


def test_una_hoja_detalle_vacia_no_tapa_a_la_buena():
    """Si `Detalle` no trae detalle, no puede secuestrar la elección."""
    wb = openpyxl.Workbook()
    vacia = wb.active; vacia.title = "Detalle"
    vacia["A1"] = "todavía no la llené"
    otra = wb.create_sheet("Data")
    _hoja_de_detalle(otra, [(4000 + i, "0110") for i in range(10)])
    assert _pick_gl_sheet(wb).title == "Data"


@pytest.mark.parametrize("nombre", ["Detalle", "detalle", "DETALLE", "  Detalle  "])
def test_el_nombre_se_compara_sin_tildes_ni_mayusculas(nombre):
    wb = openpyxl.Workbook()
    wb.active.title = nombre
    assert hoja_por_nombre(wb) is not None


def test_sin_hoja_con_ese_nombre_devuelve_nada():
    wb = openpyxl.Workbook()
    wb.active.title = "Resumen"
    assert hoja_por_nombre(wb) is None
