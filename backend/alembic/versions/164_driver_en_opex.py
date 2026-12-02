# -*- coding: utf-8 -*-
"""Una línea de OPEX puede ser un % de una línea de ingreso.

Owner, 2026-12-02, sobre la 7716 Fees Madresal del depto 260: «su saldo es 3%
del ingreso de madresal, cómo se puede poner ese driver».

Hasta hoy el OPEX era **todo manual**: 2.145 líneas de montos digitados, sin una
sola fórmula. El mecanismo de driver existía solo en los costos (clase 5), donde
una línea declara «soy el 80% del ingreso de Tours» y el recálculo la pisa.

Esto trae ese mismo mecanismo al OPEX, con los mismos nombres de campo, para que
sea UNA idea y no dos. Nada cambia por sí solo: toda fila existente nace en
`MANUAL`, que es como venía comportándose.

⚠️ **Por qué no se resolvió con una regla escondida.** La tentación era poner en
el motor «7716 del 260 = 3% de REV_CLUB». Eso funciona y es invisible: nadie
puede ver el porcentaje, cambiarlo, ni enterarse de que existe. Un driver
declarado en la fila se ve en el checkbook y lo edita quien corresponde.

Revision ID: 164
Revises: 163
"""
import sqlalchemy as sa
from alembic import op

revision = "164"
down_revision = "163"
branch_labels = None
depends_on = None

# Los mismos cuatro campos de `cost_entries`, con los mismos nombres.
_COLS = (
    ("calc_mode", sa.String(10), "MANUAL"),
    ("driver_type", sa.String(20), ""),
    ("revenue_line_ref", sa.String(20), ""),
)


def upgrade():
    for nombre, tipo, defecto in _COLS:
        op.add_column("opex_entries",
                      sa.Column(nombre, tipo, nullable=False,
                                server_default=defecto))
    op.add_column("opex_entries",
                  sa.Column("driver_pct_or_rate", sa.Numeric(10, 6),
                            nullable=False, server_default="0"))


def downgrade():
    for nombre in ("driver_pct_or_rate", "revenue_line_ref",
                   "driver_type", "calc_mode"):
        op.drop_column("opex_entries", nombre)
