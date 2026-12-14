# -*- coding: utf-8 -*-
"""Los tramos de precio de la cuota del Club — las EXCEPCIONES, no el padrón.

Owner, 2026-12-14: *«ES MEMBRESIA PAGANDO PERO NO TODOS AL MISMO PRECIO»*, sobre
el mix que pidió la contabilidad externa: 4 socios a $75, 1 a $100 y 111 a $200.

## Qué es un tramo

Un grupo de socios que paga **distinto** del precio general. Nada más. El padrón
sigue siendo uno solo —`membresias_mes`, la base elegida— y los tramos lo
reparten:

    socios al precio general = socios(base) − Σ socios de los tramos
    cuota del mes = resto × precio_general + Σ (socios_tramo × precio_tramo)

⚠️ **El resto se CALCULA, nunca se digita.** Es lo que hace imposible que el
reparto y el conteo de socios se separen. Si el resto fuera un campo más, un día
diría 111 mientras el padrón dice 116 y la diferencia no avisaría: el ingreso
simplemente saldría mal y seguiría cuadrando consigo mismo.

Por eso tampoco hay un tramo «los demás»: ese renglón existe en la pantalla,
pero es aritmética, no un dato guardado.

## Cero tramos = exactamente lo de antes

Sin tramos la fórmula se reduce a `socios(base) × precio`, que es como venía
funcionando. Ninguna propiedad que no los use cambia de comportamiento, y por
eso esto no necesitó tocar un solo escenario existente.

## Si los tramos se pasan del padrón

`Σ socios_tramo > socios(base)` es un error de carga: hay más socios con
excepción que socios pagando. El resto se topa en cero —un conteo negativo no
significa nada— pero la diferencia **viaja en la respuesta de la API**
(`sobran`) y la pantalla la pinta. No se corrige sola y no se esconde.
"""
import uuid
from decimal import Decimal

from sqlalchemy import ForeignKey, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class ClubFeeTramo(Base):
    """Un tramo de precio, por escenario × mes.

    Vive por mes, igual que el precio general: el padrón crece durante el año y
    el mix de precios con él. Un tramo que no cambia se copia solo al guardar —
    la pantalla rellena los meses vacíos hacia la derecha, como ya hace el precio.
    """
    __tablename__ = "club_fee_tramos"
    __table_args__ = (
        UniqueConstraint("scenario_id", "month", "orden", name="uq_club_fee_tramo"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    scenario_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("scenarios.id", ondelete="CASCADE"), index=True
    )
    hotel_id: Mapped[str] = mapped_column(String(10), index=True)
    month: Mapped[int] = mapped_column(Integer, nullable=False)      # 1-12
    #: Posición del tramo en la pantalla. Es la identidad del tramo a lo largo
    #: de los doce meses: el `orden` 0 de enero y el de febrero son el mismo.
    orden: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    #: Rótulo libre de la propiedad («Fundadores», «Honorarios»). Puede estar
    #: vacío: un tramo sin nombre sigue siendo un precio distinto.
    nombre: Mapped[str] = mapped_column(String(60), default="")
    #: Cuántos socios de la base pagan este precio. Conteo, no plata.
    socios: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    price_usd: Mapped[Decimal] = mapped_column(Numeric(14, 4), default=Decimal("0"))

    def __repr__(self) -> str:
        return f"<ClubFeeTramo m{self.month} #{self.orden} {self.socios}×${self.price_usd}>"
