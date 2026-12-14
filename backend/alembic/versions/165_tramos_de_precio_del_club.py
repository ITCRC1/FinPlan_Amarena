# -*- coding: utf-8 -*-
"""La cuota del Club admite tramos de precio.

Owner, 2026-12-14: *«ES MEMBRESIA PAGANDO PERO NO TODOS AL MISMO PRECIO»*. La
contabilidad externa pidió el mix 4 × $75 + 1 × $100 + 111 × $200 = 116 socios.

Hasta hoy la cuota era `socios(base) × un precio`. Un solo precio para todo el
padrón, así que un mix no se podía ni escribir: la única salida era promediar —
$194,83 por socio— y perder de vista que hay tres tarifas.

Esto agrega los tramos como **excepciones al precio general**, no como un padrón
paralelo:

    socios al precio general = socios(base) − Σ socios de los tramos
    cuota = resto × precio_general + Σ (socios_tramo × precio_tramo)

⚠️ **El resto se calcula.** No hay columna para él. Es lo único que garantiza
que el reparto nunca se despegue del conteo de socios — si el resto fuera un
dato, un día diría 111 contra un padrón de 116 y nadie se enteraría.

⚠️ **Nada cambia solo.** Sin tramos la fórmula se reduce a la de siempre, así
que ningún escenario existente mueve un centavo con esta migración. La tabla
nace vacía.

Revision ID: 165
Revises: 164
"""
import sqlalchemy as sa
from alembic import op

revision = "165"
down_revision = "164"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "club_fee_tramos",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("scenario_id", sa.String(36),
                  sa.ForeignKey("scenarios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("hotel_id", sa.String(10), nullable=False),
        sa.Column("month", sa.Integer, nullable=False),
        sa.Column("orden", sa.Integer, nullable=False, server_default="0"),
        sa.Column("nombre", sa.String(60), nullable=False, server_default=""),
        sa.Column("socios", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("price_usd", sa.Numeric(14, 4), nullable=False, server_default="0"),
        sa.UniqueConstraint("scenario_id", "month", "orden", name="uq_club_fee_tramo"),
    )
    op.create_index("ix_club_fee_tramos_scenario_id", "club_fee_tramos", ["scenario_id"])
    op.create_index("ix_club_fee_tramos_hotel_id", "club_fee_tramos", ["hotel_id"])


def downgrade():
    op.drop_index("ix_club_fee_tramos_hotel_id", table_name="club_fee_tramos")
    op.drop_index("ix_club_fee_tramos_scenario_id", table_name="club_fee_tramos")
    op.drop_table("club_fee_tramos")
