# -*- coding: utf-8 -*-
"""
ESCONDER UN ESCENARIO ES DE LA PANTALLA, NO DEL ESCENARIO.

Owner, 2026-12-28: *«quiero que la vista de las versiones sean limitadas… tipo
esconder las que no quiero ver»* — la lista había crecido a más de treinta
filas entre los ocho Budget Working de 2028-2035 y las doce versiones del
Forecast 2027.

Eligió dos cosas a propósito, y son las que esta prueba cuida:

1. **Se esconde SOLO en la lista de Escenarios.** Los selectores del resto del
   sistema —P&L, Comparar, Cierre de Mes— siguen ofreciendo todos. Si un
   escenario escondido desapareciera de todas partes, el que lo necesite no lo
   encontraría y no sabría por qué. Por eso `oculto` NO filtra en el `GET`.

2. **No borra ni bloquea.** La bandera no toca el cálculo ni el candado.
"""
import inspect

from app.api import scenarios_api as api
from app.models.scenario import Scenario


def test_el_escenario_sabe_si_esta_escondido():
    assert hasattr(Scenario, "oculto")


def test_el_resumen_lo_dice_para_que_la_pantalla_pueda_filtrar():
    s = Scenario(id="x", hotel_id="AMA", year=2027, type="BUDGET",
                 version="Final", status="draft")
    assert api._scenario_summary(s)["oculto"] is False


def test_esconder_no_cambia_nada_mas_del_escenario():
    """⚠️ Si algún día `oculto` empezara a tocar el candado o el modo de P&L,
    esconder una fila movería plata."""
    s = Scenario(id="x", hotel_id="AMA", year=2027, type="BUDGET",
                 version="Final", status="draft", source_mode="checkbook",
                 actuals_through=3)
    antes = (s.status, s.source_mode, s.actuals_through, s.revenue_source)
    s.oculto = True
    assert (s.status, s.source_mode, s.actuals_through, s.revenue_source) == antes


def test_el_listado_sigue_devolviendo_los_escondidos():
    """⚠️ El día que alguien «ayude» filtrando acá, los escondidos se caen de
    TODOS los selectores del sistema de una sola vez, y sin aviso."""
    fuente = inspect.getsource(api.list_scenarios)
    assert "oculto" not in fuente, (
        "el GET de escenarios empezó a filtrar por `oculto`: esconder dejaría "
        "de ser de la pantalla y pasaría a sacarlo de todo el sistema")


def test_hay_endpoint_para_esconder_y_mostrar():
    assert callable(api.set_scenario_oculto)
    params = inspect.signature(api.set_scenario_oculto).parameters
    assert "oculto" in params, "tiene que poder VOLVER a mostrarse, no solo esconderse"
