# -*- coding: utf-8 -*-
"""Los socios al precio general se pueden escribir a mano.

Owner, 2026-12-14: *«debe dejar editarlo»*.

Nacieron calculados —`socios(base) − Σ tramos`— justamente para que el reparto
no pudiera despegarse del padrón. Le dije que escribirlo a mano abre esa puerta;
lo pidió igual, así que se abre, pero con la luz prendida:

* `NULL` (lo normal) → se calcula, como hasta ahora;
* un valor → manda ese valor, y si `Σ tramos + resto ≠ padrón` la pantalla
  muestra la diferencia en rojo.

⚠️ La columna nace en NULL en todas las filas, así que nada cambia de
comportamiento con esta migración.

Revision ID: 166
Revises: 165
"""
import sqlalchemy as sa
from alembic import op

revision = "166"
down_revision = "165"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("club_fee_budgets",
                  sa.Column("resto_socios", sa.Numeric(12, 2), nullable=True))


def downgrade():
    op.drop_column("club_fee_budgets", "resto_socios")
