"use client";
import { usePlanningScenario, usePlanningScenarioConUrl, sharedScenarioOr } from "@/lib/planningScenario";
import { manejarPegado, numeroDeExcel, repartirPegado, celdasPegadas } from "@/lib/pegarGrilla";
import { calcular } from "@/lib/calcular";
import { moverFoco, rumboDeTecla, tecleaUnNumero, ATTR_FILA, ATTR_COL }
  from "@/lib/navegarGrilla";
import { elegir } from "@/lib/escenarioPreferido";
import { useMesesCerrados, CELDA_CERRADA, CABECERA_CERRADA, TITULO_CERRADO }
  from "@/lib/mesesCerrados";
import { useTranslations } from "next-intl";
import AvisoMoneda from "@/components/AvisoMoneda";
import AvisoLineasObligatorias from "@/components/AvisoLineasObligatorias";
import RecalcButton from "@/components/RecalcButton";
import { useEffect, useState, useCallback, useRef } from "react";
import {
  getScenarios, getOpexDepts, getOpexDeptCheckbook, updateOpexEntry,
  getTipoCambio,
  opexExcelUrl, importOpexExcel, ArchivoYaSubido, addOpexLines,
  type Scenario, type OpexAccount, type OpexEntry, type OpexDeptCheckbook,
  type CostRevenueRef,
  sembrarCuentas, recalcularOpexAlTc,
} from "@/lib/api";
import { mergeDepts, deptName, cargarDepartamentos, type CwlDept } from "@/lib/cwl-depts";
import { money2 } from "@/lib/fmt";
import { HOTEL_ID } from "@/lib/hotel";
import IrA from "@/components/IrA";

const MONTHS_FALLBACK = ["Ene","Feb","Mar","Abr","May","Jun","Jul","Ago","Sep","Oct","Nov","Dic"];
/** Llaves de mes del backend, en el mismo orden que MONTHS. `as const` para
 *  que sirvan de indice con tipo en las filas repartidas. */
const MONTH_KEYS = ["jan","feb","mar","apr","may","jun",
                    "jul","aug","sep","oct","nov","dec"] as const;


function fmtUsd(v: string | number | undefined) {
  const n = typeof v === "string" ? parseFloat(v) : (v ?? 0);
  if (!n || isNaN(n)) return <span style={{ color: "var(--text-disabled)" }}>—</span>;
  const s = "$" + Math.abs(n).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return <>{n < 0 ? `(${s})` : s}</>;
}

function fmtUsdNum(v: string): number {
  return parseFloat(v) || 0;
}

// Inline editable cell
/** El monto en dolares como texto, para el tooltip de una linea en colones. */
function fmtUsdTxt(v: string | number) {
  const n = typeof v === "string" ? parseFloat(v) : v;
  if (!n || isNaN(n)) return "$0";
  return "$" + n.toLocaleString("en-US", { maximumFractionDigits: 0 });
}

/**
 * ¿Lo tecleado es una cuenta («170*12») y no un número?
 *
 * No alcanza con el `esCuenta` de `lib/calcular.ts`: ése cuenta el paréntesis
 * como operador, y acá un paréntesis solo —`(1.054,50)`— es el negativo
 * contable de un Excel, no una multiplicación. Tiene que haber un operador de
 * verdad; el paréntesis entra cuando viene acompañado, como en `(100+70)*12`.
 *
 * El guion cuenta solo detrás de un dígito: `-500` es un monto negativo,
 * `1000-170` es una resta.
 */
function esCuentaTecleada(s: string): boolean {
  return /[*/+]/.test(s) || /\d\s*-/.test(s);
}

/**
 * Un número tecleado a mano, con el criterio de `numeroDeExcel` — pero `NaN`
 * si no es un número. `numeroDeExcel` devuelve 0 ante cualquier cosa que no
 * entienda, y para un pegado está bien; para lo que se teclea en una celda o
 * en la ventana de la línea, «abc» guardaría un cero sin avisar.
 *
 * Y desde hoy acepta una cuenta escrita a mano (owner, 2026-12-30: poder
 * escribir «170*12» en vez de sacar la cuenta aparte y pegar 2040). El parser
 * vive en `lib/calcular.ts`.
 *
 * ⚠️ **Es un desvío y no un reemplazo, y tiene que seguir siéndolo.**
 * `calcular` lee la coma como separador de miles: un `2,1` copiado de un Excel
 * en español le daría 21. Por eso entra solo cuando hay una operación —ahí no
 * hay un número que malinterpretar— y todo lo demás sigue por `numeroDeExcel`,
 * que sí resuelve la coma decimal, el punto de miles, el signo de moneda y el
 * negativo entre paréntesis.
 */
function numeroTecleado(s: string): number {
  const t = s.trim();
  if (!/\d/.test(t)) return NaN;
  if (esCuentaTecleada(t)) return calcular(t);
  if (!/^[\s$₡€£()+\-.,%0-9]*$/.test(t)) return NaN;
  return numeroDeExcel(t);
}

/**
 * El `<input>` de una celda abierta. Se monta cada vez que la celda se abre,
 * así que arranca siempre con lo que hay guardado (o con la tecla con la que
 * se empezó a escribir) — nunca con lo que quedó de la vez anterior.
 */
function EditorCelda({ inicial, seleccionar, value, onSave, onIr, onCerrar, onPegar }: {
  inicial: string;
  /** Abierta con clic/Enter/Tab: todo seleccionado. Abierta tecleando: el cursor al final. */
  seleccionar: boolean;
  value: string;
  onSave: (v: number) => void;
  onIr: (paso: 1 | -1) => void;
  /** `volverACelda`: Esc deja el foco en la celda para seguir con las flechas. */
  onCerrar: (volverACelda?: boolean) => void;
  onPegar?: (bloque: string[][]) => void;
}) {
  const [draft, setDraft] = useState(inicial);
  // Tab, Enter, Esc y el pegado ya resolvieron: el blur que viene detrás (al
  // desmontarse o al pasar el foco a la celda siguiente) no debe guardar otra vez.
  const hecho = useRef(false);

  /** Guarda solo si el número cambió: Tab por meses que no se tocan no escribe nada. */
  function guardarSiCambio() {
    // `parseFloat` no entiende lo que escribe un Excel en español: con `2,1`
    // devuelve 2 y se come el decimal. `numeroDeExcel` ya resuelve la coma, el
    // punto de miles, el signo de moneda y el negativo entre paréntesis — y es
    // el mismo criterio con el que entra un bloque pegado, así que tipear y
    // pegar no dan resultados distintos.
    const t = draft.trim();
    if (!t) return;
    const n = numeroTecleado(t);
    if (Number.isFinite(n) && Math.abs(n - (parseFloat(value) || 0)) > 0.0049) onSave(n);
  }

  return (
    <input
      autoFocus
      onFocus={e => {
        const el = e.target;
        if (seleccionar) el.select();
        else el.setSelectionRange(el.value.length, el.value.length);
      }}
      value={draft}
      onChange={e => setDraft(e.target.value)}
      onBlur={() => { if (!hecho.current) { hecho.current = true; guardarSiCambio(); onCerrar(); } }}
      onPaste={onPegar
        ? e => manejarPegado(e, b => { hecho.current = true; onCerrar(); onPegar(b); })
        : undefined}
      onKeyDown={e => {
        // Tab y Enter guardan y pasan al mes siguiente (Shift+Tab al anterior),
        // ya abierto: se cargan los doce meses sin soltar el teclado.
        // (owner 2026-12-20: «poder ajustar todos los meses y que guarde sin
        // sobresaltos de la pantalla»).
        if (e.key === "Enter" || e.key === "Tab") {
          e.preventDefault();
          hecho.current = true;
          guardarSiCambio();
          onIr(e.shiftKey ? -1 : 1);
        } else if (e.key === "Escape") {
          e.preventDefault();
          hecho.current = true;
          onCerrar(true);
        }
      }}
      className="fin-input"
      style={{ width: 80, textAlign: "right" }}
    />
  );
}

/**
 * Celda de un mes. La abre y la cierra la línea (`activa`), no ella misma: así
 * Tab o Enter guardan y pasan al mes siguiente sin soltar el teclado.
 * Parada sobre la celda sin abrirla siguen valiendo las flechas, F2, Supr y
 * empezar a escribir, como en Excel (`lib/navegarGrilla`).
 */
function NumCell({ value, activa, onAbrir, onSave, onIr, onCerrar, cerrado, onPegar, fila, col }: {
  value: string;
  activa: boolean;
  onAbrir: () => void;
  onSave: (v: number) => void;
  /** Tras guardar: +1 al mes siguiente, −1 al anterior. `false` si no había a dónde ir. */
  onIr: (paso: 1 | -1) => boolean;
  onCerrar: () => void;
  /** El mes ya tiene actuales: se muestra, no se edita. */
  cerrado?: boolean;
  /** Un bloque pegado desde Excel, con esta celda como esquina. */
  onPegar?: (bloque: string[][]) => void;
  /** Dirección de la celda para el teclado: fila (id de la línea) y mes 0..11. */
  fila?: string;
  col?: number;
}) {
  /** La tecla con la que se empezó a escribir parado en la celda; `null` si se abrió de otra forma. */
  const [tecleado, setTecleado] = useState<string | null>(null);
  useEffect(() => { if (!activa) setTecleado(null); }, [activa]);
  const celda = useRef<HTMLTableCellElement>(null);

  /** Deja el foco en la celda, lista para seguir moviéndose con las flechas. */
  function enfocarCelda() {
    const c = celda.current;
    if (!c) return;
    // El `<input>` se desmonta en este mismo render: sin el salto de turno el
    // foco se iría al `<body>` y la flecha siguiente no haría nada.
    setTimeout(() => c.focus(), 0);
  }

  function abrir(tecla: string | null = null) {
    setTecleado(tecla);
    onAbrir();
  }

  /**
   * Pegar PARADO sobre la celda, sin abrirla antes.
   *
   * Antes el `onPaste` colgaba sólo del `<input>`, así que copiar de Excel y
   * pegar no hacía nada hasta hacer clic en la celda para abrirla. Ese clic
   * era el «proceso extraño».
   *
   * Un bloque se reparte; un valor suelto —que `celdasPegadas` descarta por no
   * traer tabuladores ni saltos— se escribe en esta celda.
   */
  function pegar(e: React.ClipboardEvent) {
    const texto = e.clipboardData.getData("text");
    if (!texto.trim()) return;
    e.preventDefault();
    const bloque = celdasPegadas(texto);
    if (bloque && onPegar) onPegar(bloque);
    else onSave(numeroDeExcel(texto));
  }

  // ⚠️ Un mes cerrado NO abre el editor. El backend ya lo rechaza —409 «Jun ya
  // está cerrado»— pero enterarse al guardar hace perder lo tipeado y parece un
  // fallo de la app en vez de una regla. Ver `lib/mesesCerrados.ts`.
  if (cerrado) {
    return (
      <td className="mono" title={TITULO_CERRADO}
          style={{ textAlign: "right", padding: "2px 6px", minWidth: 78,
                   ...CELDA_CERRADA }}>
        {fmtUsd(value)}
      </td>
    );
  }

  return (
    <td
      ref={celda}
      className="mono"
      // `tabIndex` es lo que hace que la celda pueda tener el FOCO. Sin foco no
      // hay tecla que llegue acá ni pegado que se pueda interceptar: el
      // navegador sólo se los entrega a un elemento enfocado.
      tabIndex={cerrado ? -1 : 0}
      {...{ [ATTR_FILA]: fila, [ATTR_COL]: col }}
      style={{ textAlign: "right", cursor: "text", padding: "2px 6px", minWidth: 78 }}
      onClick={() => { if (!activa) abrir(); }}
      onPaste={activa ? undefined : pegar}
      onKeyDown={activa ? undefined : e => {
        const rumbo = rumboDeTecla(e.key, e.shiftKey);
        if (rumbo) {
          // El `preventDefault` sólo si HAY a dónde ir: en el borde de la tabla
          // conviene que el Tab siga su curso y salga de la grilla.
          if (moverFoco(e.currentTarget, rumbo)) e.preventDefault();
          return;
        }
        if (e.key === "Enter" || e.key === "F2") {
          e.preventDefault(); abrir(); return;
        }
        if (e.key === "Delete" || e.key === "Backspace") {
          e.preventDefault(); if (parseFloat(value) || 0) onSave(0); return;
        }
        // Empezar a escribir abre el editor con ESE carácter, como en Excel.
        if (tecleaUnNumero(e)) {
          e.preventDefault(); abrir(e.key);
        }
      }}
    >
      {activa ? (
        <EditorCelda
          inicial={tecleado ?? money2(value)}
          seleccionar={tecleado === null}
          value={value}
          onSave={onSave}
          // Sin mes siguiente dentro de la cuenta: se cierra y el foco queda en
          // la celda, para seguir con las flechas.
          onIr={paso => { if (!onIr(paso)) { onCerrar(); enfocarCelda(); } }}
          onCerrar={volver => { onCerrar(); if (volver) enfocarCelda(); }}
          onPegar={onPegar}
        />
      ) : fmtUsd(value)}
    </td>
  );
}

/**
 * Ventana para editar una línea completa: los doce meses a la vista, o un total
 * repartido parejo. Un solo guardado para toda la línea.
 * (owner 2026-12-20: «posicionarme en un detalle y que me dé la opción de poner
 * el mes o que se haga dividido entre todos los meses… parecido a como se agrega
 * una posición en payroll».)
 *
 * ⚠️ Los meses CERRADOS se muestran en gris, no se editan y **nunca se mandan**
 * (el backend los rechaza con 409 y se perdería el guardado entero). «Repartir
 * parejo» reparte el total solo entre los meses abiertos.
 */
function EditarLineaModal({ acct, line, meses, cerrado, busy, onClose, onSave }: {
  acct: OpexAccount;
  line: OpexEntry;
  meses: string[];
  /** ¿Este mes (1..12) ya tiene actuales? */
  cerrado: (mes: number) => boolean;
  busy: boolean;
  onClose: () => void;
  onSave: (body: Record<string, number | string>) => void;
}) {
  const t = useTranslations("opexCheckbook");
  const tc = useTranslations("common");
  const crc = (line.currency ?? "USD") === "CRC";
  const actual = MONTH_KEYS.map(mk => parseFloat((crc ? line.crc_months?.[mk] : line.months[mk]) ?? "0") || 0);
  const abiertos = MONTH_KEYS.map((_, i) => !cerrado(i + 1));
  const nAbiertos = abiertos.filter(Boolean).length;
  const [vals, setVals] = useState<string[]>(actual.map(v => money2(String(v))));
  // El nombre del detalle también se edita acá (owner 2026-12-20: «debe dejarme
  // editar el nombre del detalle»). Mismo arreglo que CWL 4f5f7c4.
  const [desc, setDesc] = useState(line.detail_desc ?? "");
  const cambioDesc = desc.trim() !== (line.detail_desc ?? "").trim();
  const [total, setTotal] = useState("");
  // El mismo criterio que una celda tipeada o un bloque pegado (coma decimal,
  // punto de miles, signo de moneda, negativo entre paréntesis).
  const num = (s: string) => (String(s).trim() === "" ? 0 : numeroTecleado(s));
  const nums = vals.map(num);
  const malos = nums.map((v, i) => abiertos[i] && !Number.isFinite(v));
  const suma = nums.reduce((a, b) => a + (Number.isFinite(b) ? b : 0), 0);
  const simbolo = crc ? "₡" : "$";
  const totalOk = total.trim() !== "" && Number.isFinite(num(total));

  /** El total entre los meses ABIERTOS, a dos decimales; el último abierto se
   *  queda con los centavos que sobran. Los cerrados no se tocan. */
  function repartir() {
    if (!totalOk || !nAbiertos) return;
    const cent = Math.round(num(total) * 100);
    const base = Math.trunc(cent / nAbiertos);
    const ultimo = abiertos.lastIndexOf(true);
    setVals(prev => prev.map((v, i) => !abiertos[i] ? v
      : ((i === ultimo ? cent - base * (nAbiertos - 1) : base) / 100).toFixed(2)));
  }

  function guardar() {
    // Solo los meses abiertos que cambiaron: lo que no se tocó no se escribe.
    const body: Record<string, number | string> = {};
    MONTH_KEYS.forEach((mk, i) => {
      if (abiertos[i] && Math.abs(nums[i] - actual[i]) > 0.0049)
        body[crc ? `crc_${mk}` : mk] = Math.round(nums[i] * 100) / 100;
    });
    if (cambioDesc) body.detail_desc = desc.trim();
    if (!Object.keys(body).length) { onClose(); return; }
    onSave(body);
  }

  const inp: React.CSSProperties = {
    background: "var(--bg-input)", color: "var(--text-primary)",
    border: "1px solid var(--border-medium)", borderRadius: 4,
    padding: "6px 8px", fontSize: 13, width: "100%",
  };
  const lbl: React.CSSProperties = { fontSize: 11, color: "var(--text-secondary)", marginBottom: 4, display: "block" };
  const puede = !malos.some(Boolean) && !busy && (nAbiertos > 0 || cambioDesc);

  return (
    // Sin cerrar al hacer clic afuera: igual que la ventana de planilla, se cierra
    // con Cancelar o Guardar (al seleccionar un monto y soltar el mouse afuera se
    // perdía todo).
    <div style={{
      position: "fixed", inset: 0, background: "rgba(0,0,0,0.5)", zIndex: 50,
      display: "flex", alignItems: "center", justifyContent: "center",
    }}>
      <div style={{
        background: "var(--bg-surface)", border: "1px solid var(--border-medium)",
        borderRadius: 8, padding: 20, width: 680, maxWidth: "94vw", maxHeight: "92vh", overflowY: "auto",
      }}>
        <h3 style={{ margin: "0 0 4px", fontSize: 16, color: "var(--text-primary)" }}>
          {acct.account_code} — {acct.account_name}
        </h3>
        <p style={{ margin: "0 0 16px", fontSize: 12, color: "var(--text-secondary)" }}>
          {t("editLineOf", { det: line.detail_code ?? "", desc: line.detail_desc || "—", moneda: crc ? "CRC" : "USD" })}
        </p>

        <label style={lbl}>{t("editLineDesc")}</label>
        <input value={desc} onChange={e => setDesc(e.target.value)} maxLength={200}
          placeholder={t("editLineDescPh")} style={{ ...inp, marginBottom: 16 }} />

        <label style={lbl}>{t("editLineSpread")}</label>
        <div style={{ display: "flex", gap: 8, marginBottom: 16 }}>
          <input value={total} onChange={e => setTotal(e.target.value)} className="mono" inputMode="decimal"
            disabled={!nAbiertos}
            placeholder={`${simbolo}0.00`} style={{ ...inp, width: 180, textAlign: "right" }}
            onKeyDown={e => { if (e.key === "Enter") repartir(); }} />
          {esCuentaTecleada(total) && Number.isFinite(num(total)) && (
            <span className="mono" style={{ alignSelf: "center", fontSize: 12.5, color: "var(--text-secondary)" }}>
              = {simbolo}{num(total).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </span>
          )}
          <button onClick={repartir} disabled={!totalOk || !nAbiertos} style={{
            padding: "6px 14px", fontSize: 12.5, borderRadius: 5,
            cursor: totalOk && nAbiertos ? "pointer" : "not-allowed",
            background: "var(--bg-elevated)", color: "var(--text-primary)",
            border: "1px solid var(--border-medium)" }}>{t("editLineSpreadBtn")}</button>
        </div>

        <label style={lbl}>{t("editLineMonths")}</label>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(6, 1fr)", gap: 8 }}>
          {MONTH_KEYS.map((mk, i) => (
            <div key={mk} title={abiertos[i] ? undefined : TITULO_CERRADO}>
              <div style={{ fontSize: 10.5, color: "var(--text-secondary)", marginBottom: 2 }}>
                {abiertos[i] ? meses[i] : `🔒 ${meses[i]}`}
              </div>
              <input value={vals[i]} className="mono" inputMode="decimal"
                disabled={!abiertos[i]}
                onFocus={e => e.target.select()}
                onChange={e => setVals(prev => prev.map((v, k) => k === i ? e.target.value : v))}
                style={{ ...inp, textAlign: "right", fontSize: 12.5,
                  ...(abiertos[i] ? {} : CELDA_CERRADA),
                  borderColor: malos[i] ? "var(--negative)" : "var(--border-medium)" }} />
              {abiertos[i] && esCuentaTecleada(vals[i]) && Number.isFinite(nums[i]) && (
                <div className="mono" style={{ fontSize: 10, color: "var(--text-secondary)", textAlign: "right", marginTop: 2 }}>
                  = {nums[i].toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                </div>
              )}
            </div>
          ))}
        </div>
        <div style={{ marginTop: 12, fontSize: 12.5, color: "var(--text-secondary)", textAlign: "right" }}>
          {t("editLineTotal")}{" "}
          <b className="mono" style={{ color: "var(--text-primary)" }}>
            {simbolo}{suma.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
          </b>
          {"  ·  "}{t("editLineBefore")}{" "}
          <span className="mono">
            {simbolo}{actual.reduce((a, b) => a + b, 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
          </span>
        </div>

        <div style={{ display: "flex", justifyContent: "flex-end", gap: 8, marginTop: 20 }}>
          <button onClick={onClose} disabled={busy} style={{
            padding: "7px 14px", fontSize: 13, borderRadius: 5, cursor: "pointer",
            background: "var(--bg-surface)", color: "var(--text-secondary)",
            border: "1px solid var(--border-medium)" }}>{tc("cancel")}</button>
          <button onClick={guardar} disabled={!puede}
            style={{
              padding: "7px 16px", fontSize: 13, borderRadius: 5, fontWeight: 600,
              cursor: puede ? "pointer" : "not-allowed",
              background: puede ? "var(--brand)" : "var(--bg-surface)",
              color: puede ? "#fff" : "var(--text-disabled)", border: "none" }}>
            {busy ? "…" : tc("save")}
          </button>
        </div>
      </div>
    </div>
  );
}

// Collapsible account group
function AccountGroup({
  acct,
  expanded,
  onToggle,
  onSaveEntry,
  onPegarBloque,
  onToggleMoneda,
  onSetDriver,
  refIngreso,
  onAddLines,
  onEditarLinea,
  saving,
  addingLines,
  cerrado,
}: {
  acct: OpexAccount;
  expanded: boolean;
  onToggle: () => void;
  onSaveEntry: (entry: OpexEntry, monthKey: string, value: number) => void;
  /** Un bloque de Excel pegado: `{línea: {mes: valor}}`, una sola pasada.
   *  ⚠️ Agrupado por LÍNEA a propósito: el guardado de a una celda es un PATCH
   *  y una recarga del departamento cada vez, así que pegar doce meses serían
   *  doce viajes y doce recargas. */
  onPegarBloque: (porLinea: { entry: OpexEntry; meses: Record<string, number> }[]) => void;
  onToggleMoneda: (entry: OpexEntry) => void;
  /** Prende o apaga el driver de una línea, o le cambia el % / la línea base. */
  onSetDriver: (entry: OpexEntry, cambios: Record<string, unknown>) => void;
  /** Ingreso por mes, para mostrar la base del driver. Sin esto el % es un
   *  número que hay que creer (owner, 2026-12-02). */
  refIngreso?: Record<number, CostRevenueRef>;
  onAddLines: (acct: OpexAccount) => void;
  /** Abre la ventana para editar la línea entera (doce meses o repartir). */
  onEditarLinea: (acct: OpexAccount, line: OpexEntry) => void;
  saving: string | null;
  addingLines: string | null;   // account_code currently being extended
  /** ¿Este mes (1..12) ya tiene actuales? Lo decide el backend. */
  cerrado: (mes: number) => boolean;
}) {
  /**
   * Reparte un bloque de Excel desde la celda donde se pegó.
   *
   * Hacia la derecha y hacia abajo, **sin salirse de esta cuenta**: las líneas
   * de otra cuenta están separadas por su fila de subtotal, y seguir de largo
   * escribiría en una cuenta que el usuario no estaba mirando.
   *
   * ⚠️ Los meses CERRADOS se saltean. El backend los rechaza con un 409, y
   * enterarse al guardar hace perder lo pegado; acá simplemente no entran.
   */
  function pegarDesde(li: number, mi: number, bloque: string[][]) {
    const porLinea = new Map<string, { entry: OpexEntry; meses: Record<string, number> }>();
    repartirPegado(bloque, li, mi, acct.lines.length, MONTH_KEYS.length,
      (f, c, valor) => {
        if (cerrado(c + 1)) return;
        const linea = acct.lines[f];
        const crc = (linea.currency ?? "USD") === "CRC";
        const slot = porLinea.get(linea.id)
          ?? { entry: linea, meses: {} as Record<string, number> };
        slot.meses[`${crc ? "crc_" : ""}${MONTH_KEYS[c]}`] = numeroDeExcel(valor);
        porLinea.set(linea.id, slot);
      });
    if (porLinea.size) onPegarBloque([...porLinea.values()]);
  }

  const t = useTranslations("opexCheckbook");
  const isAdding = addingLines === acct.account_code;

  // La celda abierta: línea y mes. Tab/Enter guardan y pasan al mes siguiente;
  // después de diciembre sigue en enero de la línea de abajo, sin salirse de la
  // cuenta. ⚠️ Los meses CERRADOS se saltean: no tienen editor (el backend los
  // rechaza con 409) y caer en uno cortaría la carga a la mitad.
  const [activa, setActiva] = useState<{ li: number; mi: number } | null>(null);
  function ir(li: number, mi: number, paso: 1 | -1): boolean {
    let l = li, m = mi;
    for (let n = 0; n < 12 * acct.lines.length; n++) {
      m += paso;
      if (m > 11) { l += 1; m = 0; }
      if (m < 0) { l -= 1; m = 11; }
      if (l < 0 || l >= acct.lines.length) break;
      if (!cerrado(m + 1)) { setActiva({ li: l, mi: m }); return true; }
    }
    setActiva(null);
    return false;
  }

  return (
    <>
      {/* Account header row */}
      <tr
        style={{
          background: "var(--bg-elevated)",
          borderTop: "1px solid var(--border-medium)",
        }}
      >
        <td colSpan={2} style={{
          color: "var(--text-primary)", fontWeight: 600, fontSize: 12,
          paddingLeft: 8, cursor: "pointer",
        }}
          onClick={onToggle}
        >
          <span style={{ marginRight: 6, color: "var(--text-secondary)", fontSize: 10 }}>
            {expanded ? "▾" : "▸"}
          </span>
          {acct.account_code} — {acct.account_name}
          <span style={{ marginLeft: 8, fontSize: 10, color: "var(--text-secondary)" }}>
            ({acct.lines.length} líneas)
          </span>
          <button
            onClick={e => { e.stopPropagation(); onAddLines(acct); }}
            disabled={isAdding}
            style={{
              marginLeft: 12, padding: "1px 8px", fontSize: 10, borderRadius: 3,
              background: isAdding ? "var(--bg-elevated)" : "var(--bg-input)",
              color: isAdding ? "var(--text-disabled)" : "var(--text-secondary)",
              border: "1px solid var(--border-subtle)", cursor: isAdding ? "default" : "pointer",
              verticalAlign: "middle",
            }}
          >
            {isAdding ? "…" : t("add10Lines")}
          </button>
        </td>
        {MONTH_KEYS.map(mk => (
          <td key={mk} className="mono" style={{
            textAlign: "right", fontSize: 12, fontWeight: 600,
            color: "var(--brand)", padding: "4px 6px",
          }}>
            {fmtUsd(acct.monthly_totals[mk])}
          </td>
        ))}
        <td className="mono" style={{
          textAlign: "right", fontWeight: 700, color: "var(--brand)", padding: "4px 8px",
        }}>
          {fmtUsd(acct.annual_total)}
        </td>
      </tr>

      {/* Detail lines */}
      {expanded && acct.lines.map((line, li) => ([
        <tr key={line.id} style={{ opacity: saving === line.id ? 0.6 : 1 }}>
          <td style={{
            color: "var(--text-secondary)", fontSize: 10,
            paddingLeft: 24, minWidth: 50,
          }}>
            {line.detail_code}
          </td>
          <td style={{ color: "var(--text-secondary)", fontSize: 11, maxWidth: 220 }}>
            {line.detail_desc || "—"}
            <button
              onClick={() => onEditarLinea(acct, line)}
              title={t("editLineHint")}
              style={{
                marginLeft: 6, padding: "1px 5px", borderRadius: 3, cursor: "pointer",
                fontSize: 10, background: "transparent", color: "var(--text-secondary)",
                border: "1px solid var(--border-medium)",
              }}>
              ✎
            </button>
            <button
              onClick={() => onToggleMoneda(line)}
              title={(line.currency ?? "USD") === "CRC"
                ? t("lineCrcHint")
                : t("lineUsdHint")}
              style={{
                marginLeft: 6, padding: "1px 5px", borderRadius: 3, cursor: "pointer",
                fontSize: 9.5, fontWeight: 700, letterSpacing: 0.3,
                background: (line.currency ?? "USD") === "CRC"
                  ? "var(--bg-elevated)" : "transparent",
                color: (line.currency ?? "USD") === "CRC"
                  ? "var(--accent-gold, #856404)" : "var(--text-disabled)",
                border: "1px solid var(--border-medium)",
              }}>
              {(line.currency ?? "USD") === "CRC" ? "₡ CRC" : "$ USD"}
            </button>
            {/* Driver: la línea deja de digitarse y pasa a ser un % de una
                línea de ingreso. Owner, 2026-12-02, sobre la 7716 Fees
                Madresal: «su saldo es 3% del ingreso de madresal». */}
            <button
              onClick={() => onSetDriver(line, (line.calc_mode ?? "MANUAL") === "DRIVER"
                ? { calc_mode: "MANUAL" }
                : { calc_mode: "DRIVER", driver_type: "REVENUE_LINE",
                    revenue_line_ref: line.revenue_line_ref || "CLUB",
                    driver_pct_or_rate: line.driver_pct_or_rate || "0.03" })}
              title={(line.calc_mode ?? "MANUAL") === "DRIVER"
                ? "Esta línea se calcula sola. Click para volver a digitarla."
                : "Convertirla en un % de una línea de ingreso"}
              style={{
                marginLeft: 4, padding: "1px 5px", borderRadius: 3, cursor: "pointer",
                fontSize: 9.5, fontWeight: 700, letterSpacing: 0.3,
                background: (line.calc_mode ?? "MANUAL") === "DRIVER"
                  ? "var(--brand)" : "transparent",
                color: (line.calc_mode ?? "MANUAL") === "DRIVER"
                  ? "#fff" : "var(--text-disabled)",
                border: "1px solid var(--border-medium)",
              }}>fx</button>
            {(line.calc_mode ?? "MANUAL") === "DRIVER" && (
              <span style={{ marginLeft: 6, display: "inline-flex", gap: 4, alignItems: "center" }}>
                <input
                  type="number" step="0.01"
                  defaultValue={(parseFloat(line.driver_pct_or_rate ?? "0") * 100).toFixed(2)}
                  onBlur={e => onSetDriver(line, {
                    driver_pct_or_rate: String(Number(e.target.value) / 100) })}
                  style={{ width: 52, fontSize: 10, textAlign: "right",
                           background: "var(--bg-input)", color: "var(--text-primary)",
                           border: "1px solid var(--border-medium)", borderRadius: 3 }} />
                <span style={{ fontSize: 10, color: "var(--text-secondary)" }}>% de</span>
                <select
                  value={line.revenue_line_ref || "CLUB"}
                  onChange={e => onSetDriver(line, { revenue_line_ref: e.target.value })}
                  style={{ fontSize: 10, background: "var(--bg-input)",
                           color: "var(--text-primary)",
                           border: "1px solid var(--border-medium)", borderRadius: 3 }}>
                  {["CLUB", "ROOMS", "FOOD", "BEVERAGE", "ACTIVITIES", "TRANSPORT",
                    "SPA", "RETAIL", "INNOCEANA", "SUSTAINABILITY"].map(o =>
                    <option key={o} value={o}>{o}</option>)}
                </select>
              </span>
            )}
          </td>
          {MONTH_KEYS.map((mk, mi) => (
            (line.currency ?? "USD") === "CRC" ? (
              <NumCell
                key={mk}
                value={line.crc_months?.[mk] ?? "0"}
                cerrado={cerrado(mi + 1)}
                fila={line.id} col={mi}
                activa={activa?.li === li && activa?.mi === mi}
                onAbrir={() => setActiva({ li, mi })}
                onCerrar={() => setActiva(a => (a?.li === li && a?.mi === mi) ? null : a)}
                onIr={paso => ir(li, mi, paso)}
                onSave={v => onSaveEntry(line, `crc_${mk}`, v)}
                onPegar={b => pegarDesde(li, mi, b)}
              />
            ) : (
              <NumCell
                key={mk}
                value={line.months[mk] ?? "0"}
                cerrado={cerrado(mi + 1)}
                fila={line.id} col={mi}
                activa={activa?.li === li && activa?.mi === mi}
                onAbrir={() => setActiva({ li, mi })}
                onCerrar={() => setActiva(a => (a?.li === li && a?.mi === mi) ? null : a)}
                onIr={paso => ir(li, mi, paso)}
                onSave={v => onSaveEntry(line, mk, v)}
                onPegar={b => pegarDesde(li, mi, b)}
              />
            )
          ))}
          <td className="mono" style={{
            textAlign: "right", fontSize: 11,
            color: parseFloat(line.annual_total) > 0 ? "var(--text-primary)" : "var(--text-disabled)",
          }}>
            {(line.currency ?? "USD") === "CRC" ? (
              <span title={`Equivale a ${fmtUsdTxt(line.annual_total)} con el tipo de cambio de cada mes`}>
                ₡{Number(line.crc_annual ?? 0).toLocaleString("en-US", { maximumFractionDigits: 0 })}
              </span>
            ) : fmtUsd(line.annual_total)}
          </td>
        </tr>,
        // La BASE del driver, mes a mes. Owner, 2026-12-02: «ocupo que el
        // ingreso aparezca para cada mes y así poder validar que la fórmula
        // funciona». Read-only: es el ingreso, no se edita desde acá.
        (line.calc_mode ?? "MANUAL") === "DRIVER" && refIngreso ? (
          <tr key={line.id + "-base"} style={{ background: "var(--bg-base)" }}>
            <td />
            <td style={{ color: "var(--text-secondary)", fontSize: 10, fontStyle: "italic" }}>
              base · ingreso {line.revenue_line_ref || "CLUB"}
            </td>
            {MONTH_KEYS.map((mk, mi) => {
              const r = refIngreso[mi + 1] as unknown as Record<string, string> | undefined;
              const base = parseFloat(r?.[(line.revenue_line_ref || "CLUB").toLowerCase()] ?? "0");
              return (
                <td key={mk} className="mono" style={{
                  textAlign: "right", fontSize: 10, color: "var(--text-disabled)",
                }} title={`× ${(parseFloat(line.driver_pct_or_rate ?? "0") * 100).toFixed(2)}% = ${fmtUsdTxt(String(base * parseFloat(line.driver_pct_or_rate ?? "0")))}`}>
                  {base ? fmtUsd(String(base)) : "—"}
                </td>
              );
            })}
            <td />
          </tr>
        ) : null,
      ])).flat()}
    </>
  );
}

export default function OpexCheckbookPage() {
  const tc = useTranslations("common");
  const t = useTranslations("opexCheckbook");
  const tm = useTranslations("months");
  const MONTHS = (tm.raw("short") as string[]) ?? MONTHS_FALLBACK;
  const [scenarioId, setScenarioId] = usePlanningScenarioConUrl();
  // Owner, 2026-09-03: «que se ponga gris en señal de que ya no se puede
  // cambiar». Los meses los decide el backend, que usa la MISMA funcion que el
  // candado del ORM — copiar la regla aca seria la segunda verdad de siempre.
  const { cerrado, cerrados } = useMesesCerrados(scenarioId);
  const [scenarios, setScenarios]         = useState<Scenario[]>([]);
  const [depts, setDepts]                 = useState<CwlDept[]>([]);
  const [selectedDept, setSelected]       = useState<string | null>(null);
  // TC del escenario: al pasar una linea a colones se siembran los colones con el
  // dolar actual x este TC, para no perder lo que ya estaba cargado.
  const [tcPromedio, setTcPromedio]       = useState(0);
  const [checkbook, setCheckbook]         = useState<OpexDeptCheckbook | null>(null);
  const [expanded, setExpanded]           = useState<Set<string>>(new Set());
  const [loading, setLoading]             = useState(true);
  const [deptLoading, setDeptLoading]     = useState(false);
  const [saving, setSaving]               = useState<string | null>(null);
  const [xlsxUploading, setXlsxUploading] = useState(false);
  const [xlsxMsg, setXlsxMsg]             = useState<string | null>(null);
  /** El archivo que el registro frenó por repetido, esperando el «subir igual». */
  const [repetido, setRepetido]           = useState<File | null>(null);
  const [addingLines, setAddingLines]     = useState<string | null>(null);
  const [error, setError]                 = useState<string | null>(null);
  const fileInputRef                       = useRef<HTMLInputElement>(null);

  useEffect(() => {
    async function init() {
      try {
        const all = await getScenarios(HOTEL_ID);
        setScenarios(all);
        // La regla del owner, una sola: `elegir(all, "budget")` = Budget Working
        // 2027. Acá había un año QUEMADO A MANO y, si no aparecía, `all[0]` —
        // que con `/scenarios/` ordenado por año descendente es **Working
        // 2035**. Ver `lib/escenarioPreferido`.
        const sc = elegir(all, "budget") ?? all[0];
        if (!sc) { setError(`No hay escenarios para ${HOTEL_ID}.`); return; }
        setScenarioId(sharedScenarioOr(sc.id));
      } catch (e: unknown) {
        setError(e instanceof Error ? e.message : "Error");
      } finally {
        setLoading(false);
      }
    }
    init();
  }, []);

  // Recargar departamentos cuando cambia el escenario (sync con Master Data)
  useEffect(() => {
    if (!scenarioId) return;
    getTipoCambio(scenarioId).then(r => {
      const v = r.months.map(m => Number(m.tc_crc_usd ?? 0)).filter(x => x > 0);
      setTcPromedio(v.length ? v.reduce((a, b) => a + b, 0) / v.length : 0);
    }).catch(() => setTcPromedio(0));
    getOpexDepts(scenarioId).then(async dbDepts => {
      await cargarDepartamentos();   // nombres del catálogo, no de una lista a mano
      const d = mergeDepts(dbDepts.map(x => x.dept_code), "OPEX");
      setDepts(d);
      setSelected(prev => (prev && d.some(x => x.dept_code === prev)) ? prev : (d[0]?.dept_code ?? null));
    }).catch(() => { /* sin depts para este escenario */ });
  }, [scenarioId]);

  /**
   * `silencioso`: la recarga que sigue a un cambio hecho desde la tabla (p. ej.
   * «+10 líneas»). **No** esconde la tabla ni vuelve a decidir qué cuentas van
   * abiertas. Si pusiera «Cargando…» en lugar de la tabla, la página se encoge,
   * el navegador vuelve arriba y las cuentas cerradas a mano se reabren (owner
   * 2026-12-20 en CWL: «pongo enero y brinca… y va al principio de la pantalla»).
   */
  const loadDept = useCallback(async (deptCode: string, silencioso = false) => {
    if (!scenarioId) return;
    if (!silencioso) setDeptLoading(true);
    try {
      const cb = await getOpexDeptCheckbook(scenarioId, deptCode);
      setCheckbook(cb);
      if (silencioso) return;
      // Abre TODAS las cuentas, no solo las que ya tienen monto.
      //
      // Antes abria unicamente las de total anual > 0, y el criterio se
      // contradecia solo: mostraba lo que ya estaba lleno y escondia justo
      // donde hay que escribir. En Sales eso dejaba 22 de 32 cuentas cerradas,
      // y el checkbook es una pantalla de CAPTURA — las 11 sub-lineas (800 a
      // 810) existen para que el usuario teclee en ellas.
      //
      // «Colapsar todo» sigue ahi para la vista de repaso.
      setExpanded(new Set(cb.accounts.map(a => a.account_code)));
    } finally {
      if (!silencioso) setDeptLoading(false);
    }
  }, [scenarioId]);

  const [sembrando, setSembrando] = useState(false);
  /** Abre en CERO las cuentas que el catálogo le da a este departamento.
   *  Sin esto no había forma de empezar a presupuestar uno desde la pantalla:
   *  el Club Madresal tenía planilla e ingreso y ninguna línea donde escribir. */
  async function sembrar() {
    if (!scenarioId || !selectedDept) return;
    setSembrando(true);
    try {
      const r = await sembrarCuentas(scenarioId, selectedDept, ["7"]);
      await loadDept(selectedDept);
      alert(r.creadas
        ? t("seedOpened", { n: r.creadas, dept: selectedDept })
        : t("seedNothing"));
    } catch (e) {
      alert(e instanceof Error ? e.message : tc("error"));
    } finally { setSembrando(false); }
  }

  const [recalcTc, setRecalcTc] = useState(false);
  /** Refresca el dólar de las líneas en COLONES con el TC del escenario.
   *
   *  El dólar de una línea en colones se calcula al importarla o al editarla, con
   *  el TC de ese momento. Cuando el tipo de cambio del budget cambia después
   *  —lo normal mientras se construye— esas líneas quedan con el dólar viejo y
   *  el P&L deja de coincidir con los colones que se ven en pantalla, sin que
   *  nada avise. Antes la única salida era volver a tocar cada línea a mano. */
  async function recalcularTc() {
    if (!scenarioId) return;
    setRecalcTc(true);
    try {
      const r = await recalcularOpexAlTc(scenarioId);
      if (selectedDept) await loadDept(selectedDept);
      alert(r.lineas_en_colones
        ? t("tcDone", { n: r.lineas_en_colones, tc: r.tc_por_mes["1"] ?? "?" })
        : t("tcNone"));
    } catch (e) {
      alert(e instanceof Error ? e.message : tc("error"));
    } finally { setRecalcTc(false); }
  }

  useEffect(() => {
    if (selectedDept) loadDept(selectedDept);
  }, [selectedDept, loadDept]);

  /**
   * Mete en la pantalla las líneas que el backend acaba de devolver, y rehace
   * los subtotales — **sin recargar el departamento**.
   *
   * Owner, 2026-11-11: *«para editar hacer un proceso extraño… debería dejar
   * editar todo y después que guarde»*.
   *
   * Antes cada celda guardada llamaba a `loadDept()`: dos viajes al servidor y
   * un redibujo de las 352 filas por número tecleado. La tabla parpadeaba, el
   * foco se perdía, y escribir doce meses seguidos era inviable. Ahora el PUT
   * sigue saliendo —nada queda sin guardar— pero la pantalla se actualiza con
   * **la respuesta de ese mismo PUT**.
   *
   * ⚠️ Se usa la línea que DEVUELVE el backend, no la que uno supone. En una
   * línea en colones el dólar es derivado con el TC de cada mes: calcularlo
   * acá sería escribir por segunda vez una regla que ya vive en
   * `_derivar_si_es_crc`, y la copia se desincroniza en el primer cambio.
   *
   * Las sumas sí se rehacen acá, y a propósito son las mismas tres de
   * `_group_by_account`: subtotal de cuenta por mes, anual de la cuenta, y lo
   * mismo para el departamento. Son sumas sobre `months`, que ya viene
   * resuelto; no hay regla de negocio duplicada.
   */
  function aplicarLineas(nuevas: OpexEntry[]) {
    if (!nuevas.length) return;
    const porId = new Map(nuevas.map(l => [l.id, l]));
    setCheckbook(prev => {
      if (!prev) return prev;
      const suma = (vals: (string | undefined)[]) =>
        vals.reduce((a, v) => a + (parseFloat(v ?? "0") || 0), 0);

      const accounts = prev.accounts.map(acct => {
        if (!acct.lines.some(l => porId.has(l.id))) return acct;
        const lines = acct.lines.map(l => porId.get(l.id) ?? l);
        const monthly_totals = Object.fromEntries(
          MONTH_KEYS.map(mk => [mk, String(suma(lines.map(l => l.months[mk])))]),
        );
        return {
          ...acct, lines, monthly_totals,
          annual_total: String(suma(Object.values(monthly_totals))),
        };
      });

      const dept_monthly_totals = Object.fromEntries(
        MONTH_KEYS.map(mk => [mk, String(suma(accounts.map(a => a.monthly_totals[mk])))]),
      );
      return {
        ...prev, accounts, dept_monthly_totals,
        dept_annual_total: String(suma(Object.values(dept_monthly_totals))),
      };
    });
  }

  async function handleSaveEntry(entry: OpexEntry, monthKey: string, value: number) {
    if (!scenarioId) return;
    setSaving(entry.id);
    try {
      aplicarLineas([await updateOpexEntry(scenarioId, entry.id, { [monthKey]: value })]);
    } finally {
      setSaving(null);
    }
  }

  /**
   * Un bloque de Excel pegado en el checkbook.
   *
   * Owner, 2026-10-04: *«asegurate que todo el tab de planning de todas las
   * finplan acepten copy paste»*.
   *
   * ⚠️ **Un PATCH por LÍNEA y UNA sola recarga.** Guardar celda por celda son
   * doce viajes y doce recargas del departamento por cada fila pegada: con
   * cuatro filas, cuarenta y ocho idas y vueltas y la pantalla parpadeando. El
   * endpoint ya acepta varios meses en el mismo cuerpo.
   */
  async function handlePegarBloque(
    porLinea: { entry: OpexEntry; meses: Record<string, number> }[],
  ) {
    if (!scenarioId || !porLinea.length) return;
    setSaving(porLinea[0].entry.id);
    try {
      const guardadas: OpexEntry[] = [];
      for (const { entry, meses } of porLinea) {
        guardadas.push(await updateOpexEntry(scenarioId, entry.id, meses));
      }
      aplicarLineas(guardadas);
    } finally {
      setSaving(null);
    }
  }

  /** Cambia la moneda de una linea. Al pasarla a colones se siembran los colones
   *  con el dolar actual x el TC, para no perder lo que ya estaba cargado. */
  async function handleToggleMoneda(entry: OpexEntry) {
    if (!scenarioId) return;
    const aCRC = (entry.currency ?? "USD") !== "CRC";
    setSaving(entry.id);
    try {
      const body: Record<string, unknown> = { currency: aCRC ? "CRC" : "USD" };
      if (aCRC) {
        const tc = tcPromedio || 0;
        if (tc > 0) {
          MONTH_KEYS.forEach(mk => {
            body[`crc_${mk}`] = Math.round(parseFloat(entry.months[mk] ?? "0") * tc);
          });
        }
      }
      aplicarLineas([await updateOpexEntry(scenarioId, entry.id, body)]);
    } finally {
      setSaving(null);
    }
  }


  /** Prende, apaga o ajusta el driver de una línea.
   *
   *  Owner, 2026-12-02, sobre la 7716 Fees Madresal: «su saldo es 3% del
   *  ingreso de madresal». Al prenderlo el monto deja de digitarse: lo
   *  reescribe el recálculo desde el ingreso. Por eso hay que recalcular para
   *  verlo — acá solo se declara la regla. */
  async function handleSetDriver(entry: OpexEntry, cambios: Record<string, unknown>) {
    if (!scenarioId) return;
    setSaving(entry.id);
    try {
      aplicarLineas([await updateOpexEntry(scenarioId, entry.id, cambios)]);
    } finally {
      setSaving(null);
    }
  }

  async function handleAddLines(acct: OpexAccount) {
    if (!scenarioId || !selectedDept) return;
    setAddingLines(acct.account_code);
    try {
      await addOpexLines(scenarioId, selectedDept, acct.account_code, acct.account_name, 10);
      await loadDept(selectedDept, true);
    } finally {
      setAddingLines(null);
    }
  }

  // La ventana de una línea entera (✎). Un solo PUT con los meses que cambiaron,
  // y la pantalla se actualiza con la línea que devuelve — sin recargar.
  const [editando, setEditando] = useState<{ acct: OpexAccount; line: OpexEntry } | null>(null);
  const [guardandoLinea, setGuardandoLinea] = useState(false);
  async function guardarLinea(body: Record<string, number | string>) {
    if (!scenarioId || !editando) return;
    setGuardandoLinea(true);
    try {
      aplicarLineas([await updateOpexEntry(scenarioId, editando.line.id, body)]);
      setEditando(null);
    } catch (e) {
      alert(e instanceof Error ? e.message : tc("error"));
    } finally {
      setGuardandoLinea(false);
    }
  }

  /** Sube el Excel. `permitir` repite la subida de un archivo cuyo CONTENIDO ya
   *  entró antes — el registro lo frena por defecto, y está bien que lo haga,
   *  pero rearmar un escenario que quedó vacío con el mismo archivo es
   *  legítimo y hasta ahora no había forma de hacerlo desde la pantalla. */
  async function subirXlsx(file: File, permitir = false) {
    if (!scenarioId) return;
    setXlsxUploading(true);
    setXlsxMsg(null);
    setRepetido(null);
    try {
      const result = await importOpexExcel(scenarioId, file, permitir);
      setXlsxMsg(`✓ Excel importado: ${result.imported} líneas en ${result.depts} depts`);
      const raw = await getOpexDepts(scenarioId);
      const d = mergeDepts(raw.map(x => x.dept_code), "OPEX");
      setDepts(d);
      if (selectedDept) await loadDept(selectedDept);
    } catch (ex: unknown) {
      if (ex instanceof ArchivoYaSubido) {
        setRepetido(file);
        setXlsxMsg(t("yaSubido", { archivo: file.name }));
      } else {
        setXlsxMsg(`${tc("error")}: ${ex instanceof Error ? ex.message : String(ex)}`);
      }
    } finally {
      setXlsxUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  async function handleXlsxUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) await subirXlsx(file);
  }

  function toggleAccount(acctCode: string) {
    setExpanded(prev => {
      const next = new Set(prev);
      if (next.has(acctCode)) next.delete(acctCode);
      else next.add(acctCode);
      return next;
    });
  }

  function expandAll() {
    if (!checkbook) return;
    setExpanded(new Set(checkbook.accounts.map(a => a.account_code)));
  }
  function collapseAll() { setExpanded(new Set()); }

  // Grand totals per month
  const monthTotals = MONTH_KEYS.map(mk =>
    fmtUsdNum(checkbook?.dept_monthly_totals[mk] ?? "0")
  );

  return (
    <div className="pag pag-ancha">
      <IrA esc={scenarioId} />
      <AvisoMoneda scenarioId={scenarioId} />
      <AvisoLineasObligatorias scenarioId={scenarioId} />
      {/* Header */}
      <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 16, flexWrap: "wrap" }}>
        <div>
          <h2 style={{ margin: 0, fontSize: 18, fontWeight: 600, color: "var(--text-primary)" }}>
            OPEX — Checkbook
          </h2>
          <p style={{ margin: 0, fontSize: 12, color: "var(--text-secondary)" }}>
            {t("subtitle")}
          </p>
        </div>

        {/* Scenario selector (sincronizado con Master Data del año) */}
        <select
          value={scenarioId ?? ""}
          onChange={e => setScenarioId(e.target.value)}
          title={tc("scenarioSynced")}
          style={{
            marginLeft: 24, background: "var(--bg-input)", color: "var(--text-primary)",
            border: "1px solid var(--border-medium)", borderRadius: 4,
            padding: "5px 10px", fontSize: 13, cursor: "pointer",
          }}
        >
          {scenarios.map(s => (
            <option key={s.id} value={s.id}>{s.type} {s.version} {s.year}{s.is_locked ? " 🔒" : ""}</option>
          ))}
        </select>

        {/* Dept selector */}
        <select
          value={selectedDept ?? ""}
          onChange={e => setSelected(e.target.value)}
          disabled={depts.length === 0}
          style={{
            marginLeft: 24,
            background: "var(--bg-input)", color: "var(--text-primary)",
            border: "1px solid var(--border-medium)", borderRadius: 4,
            padding: "5px 10px", fontSize: 13, cursor: "pointer",
          }}
        >
          {depts.length === 0
            ? <option value="">{tc("noData")}</option>
            : depts.map(d => (
                <option key={d.dept_code} value={d.dept_code}>
                  {d.dept_code} — {d.dept_name}
                </option>
              ))
          }
        </select>

        {/* Expand/collapse controls */}
        {checkbook && checkbook.accounts.length > 0 && (
          <div style={{ display: "flex", gap: 4 }}>
            <button onClick={expandAll} style={{
              padding: "4px 10px", fontSize: 11,
              background: "var(--bg-elevated)", color: "var(--text-secondary)",
              border: "1px solid var(--border-subtle)", borderRadius: 4, cursor: "pointer",
            }}>{tc("expandAll")}</button>
            <button onClick={collapseAll} style={{
              padding: "4px 10px", fontSize: 11,
              background: "var(--bg-elevated)", color: "var(--text-secondary)",
              border: "1px solid var(--border-subtle)", borderRadius: 4, cursor: "pointer",
            }}>{tc("collapseAll")}</button>
          </div>
        )}

        {/* Action buttons */}
        <div style={{ marginLeft: "auto", display: "flex", gap: 8, alignItems: "center" }}>
          <RecalcButton scenarioId={scenarioId} />
          {/* Download Excel */}
          {scenarioId && (
            <a
              href={opexExcelUrl(scenarioId)}
              download
              style={{
                padding: "5px 14px", fontSize: 12, borderRadius: 4, textDecoration: "none",
                background: "var(--bg-elevated)", color: "var(--text-secondary)",
                border: "1px solid var(--border-medium)", cursor: "pointer",
                display: "inline-block", lineHeight: "20px",
              }}
            >
              ⬇ Excel
            </a>
          )}

          {/* Abre las cuentas que el catálogo le da a este departamento, en
              cero. Sin esto no había forma de empezar a presupuestar un
              departamento desde la pantalla: el Club Madresal tenía planilla e
              ingreso y ninguna línea de gasto donde escribir. */}
          <button
            onClick={sembrar}
            disabled={sembrando || !scenarioId || !selectedDept}
            title={t("seedHint")}
            style={{
              padding: "5px 14px", fontSize: 12, borderRadius: 4,
              background: "var(--bg-elevated)",
              color: sembrando ? "var(--text-disabled)" : "var(--text-secondary)",
              border: "1px solid var(--border-subtle)",
              cursor: sembrando || !selectedDept ? "default" : "pointer",
            }}
          >
            {sembrando ? t("seedRunning") : t("seedBtn")}
          </button>

          <button
            onClick={recalcularTc}
            disabled={recalcTc || !scenarioId}
            title={t("tcHint")}
            style={{
              padding: "5px 14px", fontSize: 12, borderRadius: 4,
              background: "var(--bg-elevated)",
              color: recalcTc ? "var(--text-disabled)" : "var(--text-secondary)",
              border: "1px solid var(--border-subtle)",
              cursor: recalcTc || !scenarioId ? "default" : "pointer",
            }}
          >
            {recalcTc ? t("tcRunning") : t("tcBtn")}
          </button>

          {/* Upload Excel */}
          <input
            ref={fileInputRef}
            type="file"
            accept=".xlsx"
            style={{ display: "none" }}
            onChange={handleXlsxUpload}
          />
          <button
            onClick={() => fileInputRef.current?.click()}
            disabled={xlsxUploading || !scenarioId}
            style={{
              padding: "5px 14px", fontSize: 12, borderRadius: 4,
              background: xlsxUploading ? "var(--bg-elevated)" : "#1E3A5F",
              color: xlsxUploading ? "var(--text-secondary)" : "#90CAF9",
              border: "1px solid #2962FF", cursor: xlsxUploading ? "default" : "pointer",
            }}
          >
            {xlsxUploading ? t("uploading") : t("uploadExcel")}
          </button>

          {/* ⚠️ Acá estaba «Importar servidor», y se fue el 2026-11-03.
              Leía los checkbooks del disco del servidor: diecisiete archivos
              con el nombre escrito a mano —«OPEXC 2026 (CROW) BUDGET.xlsx»,
              «...(CAF)...»— que son los de CORCOVADO. Era el cargador del día
              uno, de cuando FinPlan corría en esa máquina y no existía «Subir
              Excel»; quedó marcado como legacy en el código y nadie lo sacó
              de la pantalla.

              En producción esa carpeta no existe, así que el botón solo podía
              hacer dos cosas: nada, o daño. Hizo daño — vació el Budget
              Working 2027 de Amarena, 166 líneas y $930.000,09, con un cartel
              verde que decía «Importado: 0 líneas».

              El endpoint sigue vivo y ya no borra sin tener con qué
              reemplazar (ver `opex_api.import_all_opex`), pero no hay ninguna
              razón para ofrecerlo: «Subir Excel» hace el mismo trabajo, por
              escenario y desde la máquina del usuario. */}
        </div>
      </div>

      {/* Status messages */}
      {xlsxMsg && (
        <div style={{
          marginBottom: 12, padding: "8px 14px", borderRadius: 4, fontSize: 12,
          background: xlsxMsg.startsWith("✓") ? "rgba(38,166,154,0.08)" : "rgba(239,83,80,0.08)",
          color: xlsxMsg.startsWith("✓") ? "var(--positive)" : "var(--negative)",
          border: `1px solid ${xlsxMsg.startsWith("✓") ? "var(--positive)" : "var(--negative)"}`,
          display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap",
        }}>
          <span>{xlsxMsg}</span>
          {repetido && (
            <button
              onClick={() => subirXlsx(repetido, true)}
              disabled={xlsxUploading}
              style={{
                padding: "4px 12px", fontSize: 12, fontWeight: 700, borderRadius: 4,
                background: "#1E3A5F", color: "#90CAF9", border: "1px solid #2962FF",
                cursor: xlsxUploading ? "default" : "pointer",
              }}
            >
              {t("subirIgual")}
            </button>
          )}
        </div>
      )}

      {loading && <p style={{ color: "var(--text-secondary)" }}>{tc("loading")}</p>}
      {error && (
        <div style={{ color: "var(--negative)", background: "var(--bg-surface)", padding: "12px 16px", borderRadius: 4 }}>
          ⚠ {error}
        </div>
      )}
      {!loading && !error && deptLoading && (
        <p style={{ color: "var(--text-secondary)", fontSize: 12 }}>{tc("loadingDept")}</p>
      )}

      {/* Empty state */}
      {!loading && !error && !deptLoading && depts.length === 0 && (
        <div style={{
          color: "var(--text-secondary)", background: "var(--bg-surface)",
          padding: "24px", borderRadius: 4, textAlign: "center", fontSize: 13,
        }}>
          {t("emptyState")}
          <br />
          <span style={{ fontSize: 11, opacity: 0.7 }}>
            {t("emptyStateHint")}
          </span>
        </div>
      )}

      {editando && (
        <EditarLineaModal
          acct={editando.acct}
          line={editando.line}
          meses={MONTHS}
          cerrado={cerrado}
          busy={guardandoLinea}
          onClose={() => setEditando(null)}
          onSave={guardarLinea}
        />
      )}

      {/* Checkbook table */}
      {!loading && !error && !deptLoading && checkbook && checkbook.accounts.length > 0 && (
        <div className="fin-sticky" style={{ overflowX: "auto" }}>
          {cerrados.length > 0 && (
            <div style={{
              padding: "8px 12px", marginBottom: 10, borderRadius: 7,
              border: "1px solid var(--border)",
              borderLeft: "4px solid var(--brand)",
              fontSize: 12, lineHeight: 1.6, color: "var(--text-secondary)",
            }}>
              🔒 <b>Meses cerrados: {cerrados.map(m => MONTHS[m - 1]).join(", ")}.</b>{" "}
              Ya tienen actuales cargados, así que se muestran en gris y no se
              editan. El forecast se trabaja de{" "}
              <b>{MONTHS[Math.max(...cerrados)] ?? ""}</b> en adelante.
            </div>
          )}
          <table className="fin-table" style={{ minWidth: 1440, fontSize: 12 }}>
            <thead>
              <tr>
                <th style={{ textAlign: "left", width: 50 }}>#</th>
                <th style={{ textAlign: "left", width: 200 }}>{t("colDetail")}</th>
                {MONTHS.map((m, mi) => (
                  <th key={m} title={cerrado(mi + 1) ? TITULO_CERRADO : undefined}
                      style={{ textAlign: "right", minWidth: 78,
                               ...(cerrado(mi + 1) ? CABECERA_CERRADA : {}) }}>
                    {m}
                  </th>
                ))}
                <th style={{ textAlign: "right", color: "var(--brand)", minWidth: 90 }}>{tc("annual")}</th>
              </tr>
            </thead>
            <tbody>
              {checkbook.accounts.map(acct => (
                <AccountGroup
                  key={acct.account_code}
                  acct={acct}
                  expanded={expanded.has(acct.account_code)}
                  onToggle={() => toggleAccount(acct.account_code)}
                  onSaveEntry={handleSaveEntry}
                  onPegarBloque={handlePegarBloque}
                  onToggleMoneda={handleToggleMoneda}
                  onSetDriver={handleSetDriver}
                  refIngreso={checkbook?.revenue_reference}
                  onAddLines={handleAddLines}
                  onEditarLinea={(a, l) => setEditando({ acct: a, line: l })}
                  saving={saving}
                  addingLines={addingLines}
                  cerrado={cerrado}
                />
              ))}

              {/* Lo que le cayo por reparto (cafeteria 0220, lavanderia 0161):
                  no se edita aqui, pero el P&L lo suma. Sin esto el 0110
                  enseñaba $25,295.87 en la 7310 y el P&L tenia $40,881.68. */}
              {(checkbook.allocated?.length ?? 0) > 0 && (
                <>
                  <tr>
                    <td colSpan={15} style={{
                      paddingTop: 14, fontSize: 11, fontWeight: 700,
                      color: "var(--text-secondary)", letterSpacing: "0.04em",
                    }}>
                      {t("allocatedHeader")}
                    </td>
                  </tr>
                  {checkbook.allocated!.map(r => (
                    <tr key={`${r.account_code}-${r.target_dept}-${r.source_dept}`}
                        style={{ background: "rgba(41,98,255,0.05)" }}>
                      <td colSpan={2} style={{ color: "var(--text-secondary)" }}>
                        <b style={{ color: "var(--brand)" }}>{r.account_code}</b>{" "}
                        {r.account_name || "—"}
                        <span style={{ color: "var(--text-disabled)", fontSize: 10 }}>
                          {r.target_dept && r.target_dept !== selectedDept
                            ? ` · ${t("allocTo", { dept: `${r.target_dept} ${deptName(r.target_dept)}` })}`
                            : ""}
                          {" "}· {t("allocFrom", { dept: r.source_dept })}
                          {r.basis_type ? ` · ${t("allocBy", { base: r.basis_type.toLowerCase() })}` : ""}
                        </span>
                      </td>
                      {MONTH_KEYS.map(mk => (
                        <td key={mk} className="mono" style={{ textAlign: "right", color: "var(--text-secondary)" }}>
                          {fmtUsd(r[mk])}
                        </td>
                      ))}
                      <td className="mono" style={{ textAlign: "right", fontWeight: 600, color: "var(--brand)" }}>
                        {fmtUsd(r.total)}
                      </td>
                    </tr>
                  ))}
                </>
              )}

              {/* Dept total row */}
              <tr className="total" style={{ borderTop: "2px solid var(--border-medium)" }}>
                <td colSpan={2} style={{ fontWeight: 700, color: "var(--text-primary)" }}>
                  TOTAL OPEX — {selectedDept} {deptName(selectedDept ?? "")}
                  {(checkbook.allocated?.length ?? 0) > 0 && (
                    <span style={{ color: "var(--text-disabled)", fontSize: 10, fontWeight: 400 }}>
                      {" "}· {t("onlyCheckbook")}
                    </span>
                  )}
                </td>
                {monthTotals.map((v, i) => (
                  <td key={i} className="mono" style={{
                    textAlign: "right", fontWeight: 700,
                    color: v > 0 ? "var(--positive)" : "var(--text-disabled)",
                  }}>
                    {v > 0 ? <>${v.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</> : "—"}
                  </td>
                ))}
                <td className="mono" style={{
                  textAlign: "right", fontWeight: 700, color: "var(--positive)",
                }}>
                  {fmtUsd(checkbook.dept_annual_total)}
                </td>
              </tr>

              {/* El numero contra el que hay que comparar el P&L. */}
              {(checkbook.allocated?.length ?? 0) > 0 && (
                <tr className="total" style={{ background: "rgba(41,98,255,0.10)" }}>
                  <td colSpan={2} style={{ fontWeight: 700, color: "var(--brand)" }}>
                    {t("totalIntoPl")}
                  </td>
                  {monthTotals.map((v, i) => {
                    const rep = checkbook.allocated!.reduce(
                      (s, r) => s + parseFloat(r[MONTH_KEYS[i]] || "0"), 0);
                    return (
                      <td key={i} className="mono"
                          style={{ textAlign: "right", fontWeight: 700, color: "var(--brand)" }}>
                        ${(v + rep).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                      </td>
                    );
                  })}
                  <td className="mono" style={{ textAlign: "right", fontWeight: 800, color: "var(--brand)" }}>
                    {fmtUsd(String(
                      parseFloat(checkbook.dept_annual_total || "0")
                      + parseFloat(checkbook.allocated_annual_total || "0")
                    ))}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
