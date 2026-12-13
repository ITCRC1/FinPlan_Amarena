"""Tres tabs del Cash Flow Directo para justificarle al dueño los supuestos.

Owner 2026-12-14: «estos tabs son los suficientes para poder justificar a un dueño todos
los supuestos» → faltaban (1) los SUPUESTOS a la vista con su fuente, (2) el PUENTE de la
utilidad neta del P&L a la caja, conciliado contra el método directo, y (3) CAPEX y
FINANCIAMIENTO en su propio tab. No hay cálculo nuevo: todo sale del P&L, del flujo
indirecto y del resultado del directo que la pantalla ya muestra.
"""
from __future__ import annotations


def _z(n=12):
    return [0.0] * n


def _row(label, values, kind="data", **kw):
    vals = [round(float(v or 0), 2) for v in values]
    return {"label": label, "values": vals, "full_year": round(sum(vals), 2), "kind": kind, **kw}


def _sec(label):
    return {"label": label, "values": _z(), "full_year": 0, "kind": "section"}


def tabs_dueno(result: dict, indirecto: dict, pl: dict, params: dict, opening: float,
               idioma: str = "es", year: int | None = None) -> dict:
    en = (idioma or "es").lower().startswith("en")
    T = (lambda es, e: e) if en else (lambda es, e: es)
    rows = {r.get("key"): r for r in (indirecto.get("rows") or []) if r.get("key")}
    v = lambda k: [float(x or 0) for x in ((rows.get(k) or {}).get("values") or _z())[:12]] + _z(max(0, 12 - len((rows.get(k) or {}).get("values") or [])))
    P = lambda c: [float(x or 0) for x in (pl.get(c) or _z())[:12]]
    res = result.get("resumen") or []
    by_lk = {r.get("label_key"): r for r in res if r.get("label_key")}
    rv = lambda lk: [float(x or 0) for x in ((by_lk.get(lk) or {}).get("values") or _z())]

    # ── 1. PUENTE: utilidad neta → caja ─────────────────────────────────────
    np_, tax, dep, fin, cap = P("NET_PROFIT"), P("INCOME_TAXES"), P("TOTAL_DEPRECIATIONS"), P("FINANCIAL_EXPENSES"), P("CAPITAL_EXPENSE")
    noi = v("NET_OPERATING_INCOME")
    ebitda = [np_[i] + tax[i] + dep[i] + fin[i] + cap[i] for i in range(12)]
    puente = [_sec(T("A. De la utilidad neta del P&L al EBITDA (lo que no es caja se suma de vuelta)",
                     "A. From P&L net profit to EBITDA (non-cash items added back)")),
              _row(T("Utilidad neta (Net Profit del P&L)", "Net Profit (P&L)"), np_),
              _row(T("(+) Impuesto de renta devengado (se paga cuando se liquida)", "(+) Accrued income tax (paid when settled)"), tax),
              _row(T("(+) Depreciación (no sale de caja)", "(+) Depreciation (non-cash)"), dep),
              _row(T("(+) Gastos financieros", "(+) Financial expenses"), fin),
              _row(T("(+) Reserva de capital 4% (sale de caja como capex, abajo)", "(+) 4% capital reserve (leaves as capex, below)"), cap),
              _row(T("= EBITDA antes de capital (Net Operating Income)", "= EBITDA before capital (Net Operating Income)"), ebitda, "sub"),
              _row(T("   Control: vs Net Operating Income del flujo indirecto (debe ser 0)", "   Check: vs indirect Net Operating Income (must be 0)"),
                   [round(ebitda[i] - noi[i]) for i in range(12)], "memo"),
              _sec(T("B. Cambios de balance (capital de trabajo): la plata que entra o sale antes o después del P&L",
                     "B. Balance sheet changes (working capital): cash that moves before or after the P&L"))]
    wc_keys = [k for k, r in rows.items() if k.startswith("WC_")]
    wc_tot = _z()
    for k in wc_keys:
        vals = v(k)
        wc_tot = [wc_tot[i] + vals[i] for i in range(12)]
        puente.append(_row(rows[k].get("label") or k, vals))
    puente.append(_row(T("= Subtotal cambios de balance", "= Balance sheet changes subtotal"), wc_tot, "sub"))
    puente.append(_sec(T("C. Inversión y otros movimientos", "C. Investment and other movements")))
    capex = v("SUBTOTAL_CAPEX")
    puente.append(_row(T("(−) Capex (ver tab Capex y financiamiento)", "(−) Capex (see Capex & financing tab)"), [-x for x in capex]))
    oth_tot = _z()
    for k, r in rows.items():
        if k.startswith("OTH_"):
            vals = v(k)
            oth_tot = [oth_tot[i] + vals[i] for i in range(12)]
            puente.append(_row(r.get("label") or k, vals))
    neto_ind = [noi[i] - capex[i] + wc_tot[i] + oth_tot[i] for i in range(12)]
    puente.append(_row(T("▶ VARIACIÓN DE CAJA — método indirecto", "▶ NET CHANGE IN CASH — indirect method"), neto_ind, "total_strong"))
    neto_dir = rv("flujo_neto_total")
    puente += [_sec(T("D. Conciliación con el método directo", "D. Reconciliation with the direct method")),
               _row(T("Flujo neto total — método directo (tab Resumen)", "Total net flow — direct method (Summary tab)"), neto_dir),
               _row(T("Diferencia (debe ser 0)", "Difference (must be 0)"), [round(neto_dir[i] - neto_ind[i]) for i in range(12)], "total")]

    # ── 2. CAPEX Y FINANCIAMIENTO ───────────────────────────────────────────
    capf = [_sec(T("A. Capex del presupuesto (flujo indirecto)", "A. Budget capex (indirect cash flow)"))]
    for k in ("CAPEX_PREV", "CAPEX_NEW", "CAPEX_SMALL", "CAPEX_LARGE"):
        if k in rows:
            capf.append(_row(rows[k].get("label") or k, v(k)))
    capf.append(_row(T("= Total capex", "= Total capex"), capex, "sub"))
    capf.append(_row(T("   Referencia: reserva de capital 4% en el P&L", "   Reference: 4% capital reserve in the P&L"), cap, "memo"))
    capf.append(_sec(T("B. Capital, préstamos y ajustes cargados a mano en el Resumen", "B. Capital, loans and adjustments entered by hand in the Summary")))
    man_tot = _z()
    for r in res:
        if r.get("key") and r.get("kind") == "input":
            vals = [float(x or 0) for x in r.get("values") or _z()]
            sg = -1 if r["key"] in ("CAP_CAPEX", "CAP_RESERVA", "CAP_OTRO", "FIN_SERVICIO", "FIN_INTERES", "FIN_DISTRIB", "ADJ_SALIDA") else 1
            man_tot = [man_tot[i] + sg * vals[i] for i in range(12)]
            capf.append(_row(r.get("label", "").strip(), vals, label_key=r.get("label_key")))
    capf.append(_row(T("= Efecto neto en caja de lo manual", "= Net cash effect of manual entries"), man_tot, "sub"))
    capf.append(_sec(T("C. Otros movimientos del flujo indirecto", "C. Other movements from the indirect cash flow")))
    for k, r in rows.items():
        if k.startswith("OTH_"):
            capf.append(_row(r.get("label") or k, v(k)))
    capf.append(_row(T("= Subtotal otros movimientos", "= Other movements subtotal"), oth_tot, "sub"))
    capf.append(_row(T("▶ TOTAL INVERSIÓN, FINANCIAMIENTO Y OTROS", "▶ TOTAL INVESTMENT, FINANCING AND OTHER"),
                     [-capex[i] + man_tot[i] + oth_tot[i] for i in range(12)], "total_strong"))
    capf.append(_sec(T("D. Posición de caja", "D. Cash position")))
    ini, fin_c = rv("saldo_inicial_de_caja"), rv("saldo_final_de_caja")
    r_ini = _row(T("Saldo inicial de caja", "Opening cash"), ini, "cash")
    r_ini["full_year"] = ini[0] if ini else 0
    r_fin = _row(T("Saldo final de caja", "Ending cash"), fin_c, "total_strong")
    r_fin["full_year"] = fin_c[-1] if fin_c else 0
    capf += [r_ini, r_fin]

    # ── 3. SUPUESTOS ────────────────────────────────────────────────────────
    # Solo los parámetros que existen en los criterios de este hotel. La fuente
    # dice DÓNDE vive el número; las decisiones del owner se documentan en la
    # hoja de Criterios del Cash Flow.
    p = params or {}
    S = []
    def add(grupo, label, key, tipo, fuente, valor=None):
        if valor is None:
            if p.get(key) is None:
                return
            valor = p[key]
        S.append({"grupo": grupo, "label": label, "valor": valor, "tipo": tipo, "fuente": fuente})
    GC, GP, GN, GI, GO = (T("Caja inicial", "Opening cash"), T("Cobros", "Collections"), T("Pagos", "Payments"),
                          T("Impuestos", "Taxes"), T("Inversión y otros", "Investment & other"))
    CR = T("Criterios del Cash Flow.", "Cash Flow criteria.")
    add(GC, T("Caja inicial del año", "Opening cash for the year"), None, "usd",
        T("Saldo de caja de apertura del escenario (Cash Flow Budget): cierre del año anterior.",
          "Scenario opening cash (Cash Flow Budget): prior-year close."), valor=opening)
    add(GP, T("Factor bruto del depósito", "Deposit gross-up factor"), "dep_gross_factor", "x",
        T("Depósito bruto ÷ revenue neto (el depósito incluye IVA y servicio). ", "Gross deposit ÷ net revenue (deposits include VAT and service). ") + CR)
    add(GP, T("Depósito del mismo mes (% del revenue)", "Same-month deposit (% of revenue)"), "dep_same_month", "pct",
        T("Reservas que pagan en el mismo mes de la estadía. ", "Bookings paid in the stay month. ") + CR)
    add(GP, T("Retención de depósitos", "Deposit holdback"), "retention", "pct",
        T("Parte del depósito que retiene el procesador y libera el mes siguiente. ", "Share held by the processor and released next month. ") + CR)
    add(GP, T("Ventas a crédito (% cobrado el mes siguiente)", "Credit sales (% collected next month)"), "credit_pct", "pct", CR)
    add(GP, T("% del cobro con tarjeta", "% collected by card"), "card_pct", "pct",
        T("Cobros con tarjeta ÷ cobros totales. ", "Card collections ÷ total collections. ") + CR)
    add(GP, T("Retención de IVA en tarjeta", "Card VAT withholding"), "card_iva_ret", "pct",
        T("El adquirente retiene IVA sobre lo cobrado con tarjeta; es crédito fiscal (tab Impuestos).",
          "The acquirer withholds VAT on card collections; it is a tax credit (Taxes tab)."))
    add(GP, T("Retención de renta en tarjeta", "Card income-tax withholding"), "card_renta_ret", "pct",
        T("Retención de renta del adquirente; es anticipo del impuesto de renta.", "Acquirer income-tax withholding; an advance on income tax."))
    add(GP, T("Servicio 10% A&B", "10% F&B service charge"), "service_rate", "pct",
        T("Ley: 10% sobre alimentos y bebidas, se cobra al huésped y se paga a los empleados.", "By law: 10% on F&B, charged to guests and paid to staff."))
    if p.get("timing_matrix"):
        add(GP, T("Matriz de cobro", "Collection matrix"), None, "txt",
            T("% del revenue de cada mes de estadía según cuándo se cobra. ", "% of each stay month's revenue by when it is collected. ") + CR,
            valor=T("ver tabla abajo", "see table below"))
    add(GN, T("Proveedores pagados el mismo mes", "Suppliers paid in the same month"), "ap_same_pct", "pct",
        T("El resto se paga el mes siguiente. ", "The rest is paid next month. ") + CR)
    add(GN, T("Factura de planilla pagada el mes siguiente", "Payroll invoice paid next month"), "payroll_next_pct", "pct", CR)
    add(GN, T("Honorarios de administración (% del revenue)", "Management fee (% of revenue)"), "honorarios_pct", "pct",
        T("Según contrato de administración; se paga el mes siguiente.", "Per management agreement; paid next month."))
    add(GN, T("Rezago del pago del servicio 10%", "10% service payout lag"), "service_lag", "int",
        T("Meses entre el cobro al huésped y el pago a los empleados.", "Months between collection from guests and payout to staff."))
    add(GN, T("Mes de pago del aguinaldo", "Christmas bonus (aguinaldo) pay month"), "aguinaldo_pay_month", "int",
        T("Diciembre: paga dic del año anterior a nov. Se provisiona cada mes en el P&L.", "December: covers Dec of the prior year to Nov. Accrued monthly in the P&L."))
    add(GN, T("CCSS patronal", "Employer social security (CCSS)"), "ccss_rate", "pct", T("Tasa legal vigente.", "Current statutory rate."))
    add(GN, T("CCSS obrera (se retiene al empleado)", "Employee social security (withheld)"), "ccss_obrera_rate", "pct", T("Tasa legal vigente.", "Current statutory rate."))
    add(GN, T("Seguro: pago cada N meses", "Insurance: paid every N months"), "seguro_pago_meses", "int",
        T("El gasto mensual va en el P&L; la caja sale en el mes de pago. ", "Monthly expense in the P&L; cash leaves in the pay month. ") + CR)
    if isinstance(p.get("seguros_pay_months"), list) and p.get("seguros_pay_months"):
        add(GN, T("Seguros: meses de pago", "Insurance: payment months"), None, "txt",
            T("El gasto mensual va en el P&L; la caja sale en esos meses.", "Monthly expense in the P&L; cash leaves in those months."),
            valor=", ".join(str(x) for x in p["seguros_pay_months"]))
    add(GI, T("Tasa de IVA", "VAT rate"), "iva_rate", "pct",
        T("IVA de ventas − IVA de compras − retenciones; se remite el mes siguiente y el crédito se arrastra.",
          "Sales VAT − purchase VAT − withholdings; remitted next month, credits carry forward."))
    add(GI, T("Tasa de impuesto de renta", "Income tax rate"), "renta_tasa", "pct",
        T("Se devenga en el P&L; la caja sale solo cuando se liquida.", "Accrued in the P&L; cash leaves only on settlement."))
    add(GI, T("Impuesto de renta pagado en el año (manual)", "Income tax paid in the year (manual)"), "renta_pago_manual", "usd",
        T("Monto que se carga en el tab Impuestos → Renta.", "Amount entered in Taxes → Income tax."))
    add(GO, T("Capex del año", "Capex for the year"), None, "usd",
        T("Reserva de capital del P&L + proyectos cargados en el Cash Flow Budget (tab Capex y financiamiento).",
          "P&L capital reserve + projects entered in the Cash Flow Budget (Capex & financing tab)."), valor=sum(capex))
    add(GO, T("Préstamos, distribuciones y ajustes", "Loans, distributions and adjustments"), None, "usd",
        T("Solo lo que se carga a mano en el Resumen (tab Capex y financiamiento).", "Only what is entered by hand in the Summary (Capex & financing tab)."),
        valor=sum(abs(x) for x in man_tot))
    tm = p.get("timing_matrix") or []
    matriz = {"columnas": [T("4 meses antes", "4 months before"), T("3 meses antes", "3 months before"), T("2 meses antes", "2 months before"),
                           T("1 mes antes", "1 month before"), T("Mismo mes", "Same month"), T("Mes siguiente (crédito)", "Next month (credit)")],
              "filas": [[round(float(x or 0), 4) for x in fila] for fila in tm]}
    return {"supuestos": S, "matriz_cobro": matriz, "puente": puente, "capex_fin": capf}
