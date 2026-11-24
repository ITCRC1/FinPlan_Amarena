/**
 * La variación entre dos escenarios — UNA sola regla para toda la app.
 *
 * Owner, 2026-11-24: *«La variación es el año superior menos el año
 * inferior.»* Comparando el Budget 2027 · Working contra el Forecast 2026 ·
 * November, el Rooms Revenue salía ($972,362.31) y −27.9%: estaba restando al
 * revés. Tiene que salir +$972,362.31 (Budget 2027 − Forecast 2026) y el % se
 * mide contra el año INFERIOR: +38.6%.
 *
 * La regla:
 *  · Años DISTINTOS → Var $ = año mayor − año menor; Var % = Var $ / |año menor|.
 *  · MISMO año (Actual vs Budget 2026, Forecast Oct vs Nov) → se queda como
 *    estaba cada pantalla: la columna comparada (`a`) menos la de referencia
 *    (`b`), y el % sobre |b|. No se voltea nada.
 *  · Sin año conocido en alguno de los dos → igual que el mismo año.
 *
 * Las columnas NO se mueven: solo cambia la resta (y con ella el signo y el
 * color). El bueno/malo lo sigue decidiendo cada pantalla con su lógica de
 * siempre (ingreso que sube = verde, gasto que sube = rojo), pero alimentada
 * con la variación ya orientada.
 *
 * Márgenes y porcentajes: la diferencia en PUNTOS sigue la misma regla
 * (`difPuntos`).
 */

/** Un lado de la comparación: su valor y el año del escenario de donde sale. */
export interface LadoVar {
  valor: number;
  anio?: number | null;
}

export interface Varianza {
  /** Var $ ya orientada. */
  dif: number;
  /** Var % (fracción) sobre |base|; `null` cuando la base es ~0 («no aplica»). */
  pct: number | null;
  /** El valor contra el que se mide el % (el año menor, o `b` si mismo año). */
  base: number;
  /** `true` cuando se restó b − a (porque `a` es el año menor). */
  invertida: boolean;
}

/** Bajo esto una base se considera cero y el % no aplica. */
export const BASE_CERO = 0.005;

/** ¿Hay que restar al revés? Solo cuando los dos años se conocen y `a` es el
 *  año menor. */
export function invierte(anioA?: number | null, anioB?: number | null): boolean {
  return anioA != null && anioB != null && Number.isFinite(anioA)
    && Number.isFinite(anioB) && anioA < anioB;
}

/** `+1` si la resta va a − b como siempre; `−1` si va b − a. Para los lugares
 *  que ya tienen `a − b` calculado (filas, totales) y solo hay que orientarlo. */
export function signoVar(anioA?: number | null, anioB?: number | null): 1 | -1 {
  return invierte(anioA, anioB) ? -1 : 1;
}

/**
 * La variación orientada entre `a` (la columna comparada) y `b` (la de
 * referencia), en el orden en que cada pantalla los venía restando (`a − b`).
 */
export function varianza(a: LadoVar, b: LadoVar, baseCero = BASE_CERO): Varianza {
  const inv = invierte(a.anio, b.anio);
  const mayor = inv ? b.valor : a.valor;
  const base = inv ? a.valor : b.valor;
  const dif = mayor - base;
  const pct = Math.abs(base) > baseCero ? dif / Math.abs(base) : null;
  return { dif, pct, base, invertida: inv };
}

/** Atajo: solo la Var $ orientada. */
export function difVar(a: number, b: number, anioA?: number | null, anioB?: number | null): number {
  return invierte(anioA, anioB) ? b - a : a - b;
}

/** Atajo: solo la Var % orientada (fracción, o `null` si la base es ~0). */
export function pctVar(a: number, b: number, anioA?: number | null, anioB?: number | null,
                       baseCero = BASE_CERO): number | null {
  return varianza({ valor: a, anio: anioA }, { valor: b, anio: anioB }, baseCero).pct;
}

/** Diferencia en PUNTOS de dos márgenes/porcentajes, con la misma regla. */
export function difPuntos(a: number, b: number, anioA?: number | null, anioB?: number | null): number {
  return difVar(a, b, anioA, anioB);
}

/**
 * El rótulo «cuál menos cuál» para encabezados y tooltips.
 * Años distintos → «Budget 2027 − Forecast 2026» (mayor − menor); mismo año →
 * `a − b`, como se restó siempre.
 */
export function rotuloVarianza(etqA: string, anioA: number | null | undefined,
                               etqB: string, anioB: number | null | undefined): string {
  return invierte(anioA, anioB) ? `${etqB} − ${etqA}` : `${etqA} − ${etqB}`;
}

/** El año de un rótulo tipo «BUDGET Working 2027» o «Forecast 2026 · Nov»,
 *  para los lugares que solo tienen el texto. `null` si no trae año. */
export function anioDeRotulo(rotulo: string | null | undefined): number | null {
  const m = /\b(19|20)\d{2}\b/.exec(rotulo ?? "");
  return m ? Number(m[0]) : null;
}
