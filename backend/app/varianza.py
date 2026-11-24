# -*- coding: utf-8 -*-
"""La variación entre dos escenarios — UNA sola regla para todo el backend.

Owner, 2026-11-24: *«La variación es el año superior menos el año inferior.»*
Comparando el Budget 2027 · Working contra el Forecast 2026 · November, el Rooms
Revenue salía ($972,362.31): se estaba restando al revés. Tiene que salir
+$972,362.31 (Budget 2027 − Forecast 2026), y el % se mide contra el año
INFERIOR.

La regla:

* Años DISTINTOS → Var $ = valor del año mayor − valor del año menor;
  Var % = Var $ / |valor del año menor|.
* MISMO año (Actual vs Budget 2026, Forecast Oct vs Nov) → se queda como
  estaba cada lugar: `a − b` (la columna comparada menos la de referencia) y el
  % sobre |b|. No se voltea nada.
* Sin año conocido en alguno de los dos → igual que el mismo año.

Las columnas NO se mueven: solo cambia la resta (y con ella el signo y el
color). El bueno/malo lo sigue decidiendo cada lugar con su lógica de siempre,
pero alimentada con la variación ya orientada. Márgenes y porcentajes: la
diferencia en PUNTOS sigue la misma regla (`dif_puntos`).

Espejo de `frontend/lib/varianza.ts`: si se cambia uno, se cambia el otro.

Tipos: funciona con `Decimal` o con `float`. Si los dos valores son `Decimal`
el resultado es `Decimal`; si alguno es `float`/`int`, se trabaja en `float`
(nunca se mezcla `Decimal` con `float` en una operación).
"""
from __future__ import annotations

import math
import re
from decimal import Decimal
from typing import Optional, Tuple, Union

Numero = Union[int, float, Decimal]

#: Bajo esto una base se considera cero y el % no aplica.
BASE_CERO = 0.005


def _anio_valido(x) -> bool:
    if x is None or isinstance(x, bool):
        return False
    try:
        return math.isfinite(float(x))
    except (TypeError, ValueError):
        return False


def invierte(anio_a, anio_b) -> bool:
    """¿Hay que restar al revés (`b − a`)? Solo cuando los dos años se conocen
    y `a` es el año menor."""
    return _anio_valido(anio_a) and _anio_valido(anio_b) and float(anio_a) < float(anio_b)


def signo_var(anio_a, anio_b) -> int:
    """`+1` si la resta va `a − b` como siempre; `−1` si va `b − a`."""
    return -1 if invierte(anio_a, anio_b) else 1


def _homogeneos(a: Numero, b: Numero):
    """Los dos en Decimal si ambos lo son; si no, los dos en float."""
    if isinstance(a, Decimal) and isinstance(b, Decimal):
        return a, b
    return float(a), float(b)


def dif_var(a: Numero, b: Numero, anio_a=None, anio_b=None) -> Numero:
    """Solo la Var $ orientada. `a` es el lado del que el código venía restando
    (`a − b`)."""
    a, b = _homogeneos(a, b)
    return (b - a) if invierte(anio_a, anio_b) else (a - b)


def varianza(a: Numero, anio_a, b: Numero, anio_b,
             base_cero: float = BASE_CERO) -> Tuple[Numero, Optional[Numero]]:
    """`(dif, pct)` orientados. `pct` es fracción sobre |año menor| (o |b| si
    mismo año / año desconocido) y `None` cuando esa base es ~0 («no aplica»)."""
    a, b = _homogeneos(a, b)
    inv = invierte(anio_a, anio_b)
    mayor, base = (b, a) if inv else (a, b)
    dif = mayor - base
    if isinstance(base, Decimal):
        pct = (dif / abs(base)) if abs(base) > Decimal(str(base_cero)) else None
    else:
        pct = (dif / abs(base)) if abs(base) > base_cero else None
    return dif, pct


def pct_var(a: Numero, b: Numero, anio_a=None, anio_b=None,
            base_cero: float = BASE_CERO) -> Optional[Numero]:
    """Solo la Var % orientada (fracción, o `None` si la base es ~0)."""
    return varianza(a, anio_a, b, anio_b, base_cero)[1]


def dif_puntos(a: Numero, b: Numero, anio_a=None, anio_b=None) -> Numero:
    """Diferencia en PUNTOS de dos márgenes/porcentajes, con la misma regla."""
    return dif_var(a, b, anio_a, anio_b)


def rotulo_varianza(etq_a: str, anio_a, etq_b: str, anio_b) -> str:
    """«Cuál menos cuál» para encabezados: años distintos → «Budget 2027 −
    Forecast 2026» (mayor − menor); mismo año → `a − b`, como siempre."""
    return f"{etq_b} − {etq_a}" if invierte(anio_a, anio_b) else f"{etq_a} − {etq_b}"


_ANIO = re.compile(r"\b(?:19|20)\d{2}\b")


def anio_de_rotulo(rotulo: Optional[str]) -> Optional[int]:
    """El año de un rótulo tipo «BUDGET Working 2027», o `None` si no trae."""
    m = _ANIO.search(rotulo or "")
    return int(m.group(0)) if m else None
