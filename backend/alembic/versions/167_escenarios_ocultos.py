# -*- coding: utf-8 -*-
"""Esconder versiones de la lista de Escenarios.

Owner, 2026-12-28: *«quiero que la vista de las versiones sean limitadas… tipo
esconder las que no quiero ver… yo por ahora solo quiero que esté en la vista
budget final, Forecast working, y actual 2026»*.

La lista creció a más de treinta filas —ocho Budget Working de 2028 a 2035, las
doce versiones del Forecast 2027— y encontrar la del día cuesta.

⚠️ **Esconder NO es borrar, y tampoco es un candado.** La columna solo decide si
la fila se dibuja en la pantalla de Escenarios. El escenario sigue entero, sigue
en todos los selectores del resto del sistema (P&L, Comparar, Cierre de Mes) y
sigue calculando igual. Owner lo eligió así a propósito: si estuviera escondido
en todas partes, el que necesite uno no lo encontraría y no sabría por qué.

La preferencia es de la propiedad, no del navegador: lo que uno esconde, lo ven
escondido todos. Por eso vive acá y no en `localStorage`.

Nace en `false` en todas las filas: con esta migración no desaparece nada.

Revision ID: 167
Revises: 166
"""
import sqlalchemy as sa
from alembic import op

revision = "167"
down_revision = "166"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "scenarios",
        sa.Column("oculto", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade():
    op.drop_column("scenarios", "oculto")
