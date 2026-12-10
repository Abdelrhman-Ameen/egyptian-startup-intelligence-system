"use strict";

(() => {
  const $ = (id) => document.getElementById(id);
  const SVG_NS = "http://www.w3.org/2000/svg";
  const PROFILE_KEY = "esis.profile.v1";
  const MANUAL_KEY = "esis.manual_financials.v1";
  const CASH_STATUS = {
    deficit: ["عجز", "Deficit", "danger"],
    below_floor: ["تحت الحد الأدنى", "Below minimum", "warn"],
    covered: ["مغطى", "Covered", "ok"],
  };
  const ROUTES = ["dashboard", "chat", "simulator", "import", "market", "profile"];
  const t = (ar, en) => window.ESISLocale?.t(ar, en) ?? en;
  const ARABIC = /[؀-ۿ]/;
  const RISK_LABELS_EN = {"منخفض": "Low risk", "متوسط": "Moderate risk", "مرتفع": "Elevated risk", "مرتفع جدًا": "High risk"};

  const state = {
    view: "dashboard",
    companyName: "",
    simulation: null,
    overview: null,
    operations: [],
    simResult: null,
    marketCategory: "all",
    marketQuery: "",
    profile: loadJson(PROFILE_KEY, {
      company_name: t("شركتي الناشئة", "My startup"),
      sector: "retail_food",
      stage: "early_revenue",
      team_size: 8,
      founding_year: 2024,
      fx_exposure: "medium",
      cash_floor: null,
      notes: "",
    }),
    manualFinancials: loadJson(MANUAL_KEY, {}),
  };

  function loadJson(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch {
      return fallback;
    }
  }

  function saveJson(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch {
      // Storage disabled; keep in-memory state.
    }
  }

  function markLanguage(node) {
    if (ARABIC.test(node.textContent)) node.lang = "ar";
    node.dir = "auto";
    return node;
  }

  function el(tag, text = "", className = "") {
    const node = document.createElement(tag);
    if (text !== "" && text !== null && text !== undefined) node.textContent = String(text);
    if (className) node.className = className;
    return node;
  }

  function svgEl(tag, attrs = {}) {
    const node = document.createElementNS(SVG_NS, tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
    return node;
  }

  function fmtMoney(val) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    return Number(val).toLocaleString("en-US", { maximumFractionDigits: 0 }) + " EGP";
  }

  function modelNotePair(note) {
    if (!note) return ["", ""];
    const rules = [
      {
        ar: /^أول شهر ينزل فيه الرصيد تحت حد الأمان: (.+)\.$/,
        en: /^First month cash falls below the safety floor: (.+)\.$/,
        toEn: (m) => "First month cash falls below the safety floor: " + m[1] + ".",
        toAr: (m) => "أول شهر ينزل فيه الرصيد تحت حد الأمان: " + m[1] + ".",
      },
      {
        ar: /^الرصيد النقدي يغطي كامل أفق التوقع \((\d+) شهر\) دون كسر حد الأمان\.$/,
        en: /^Cash covers the full forecast horizon \((\d+) months\) without falling below the safety floor\.$/,
        toEn: (m) => "Cash covers the full forecast horizon (" + m[1] + " months) without falling below the safety floor.",
        toAr: (m) => "الرصيد النقدي يغطي كامل أفق التوقع (" + m[1] + " شهر) دون كسر حد الأمان.",
      },
      {
        ar: /^التمويل المطلوب لتغطية العجز: ([\d,]+) ج\.م\.$/,
        en: /^Funding needed to cover the shortfall: EGP ([\d,]+)\.$/,
        toEn: (m) => "Funding needed to cover the shortfall: EGP " + m[1] + ".",
        toAr: (m) => "التمويل المطلوب لتغطية العجز: " + m[1] + " ج.م.",
      },
      {
        ar: /^تقدير مبدئي مبني على نسبة التداول \(([\d.]+)x\) لعدم وجود جدول كاش شهري\.$/,
        en: /^Preliminary estimate based on a current ratio of ([\d.]+)x; no monthly cash-flow schedule is available\.$/,
        toEn: (m) => "Preliminary estimate based on a current ratio of " + m[1] + "x; no monthly cash-flow schedule is available.",
        toAr: (m) => "تقدير مبدئي مبني على نسبة التداول (" + m[1] + "x) لعدم وجود جدول كاش شهري.",
      },
      {
        ar: /^هامش صافي الربح: ([\d.+-]+)%\.$/,
        en: /^Net profit margin: ([\d.+-]+)%\.$/,
        toEn: (m) => "Net profit margin: " + m[1] + "%.",
        toAr: (m) => "هامش صافي الربح: " + m[1] + "%.",
      },
      {
        ar: /^تغير التحصيل النقدي خلال الخطة: ([\d.+-]+)%\.$/,
        en: /^Change in cash collections over the plan: ([\d.+-]+)%\.$/,
        toEn: (m) => "Change in cash collections over the plan: " + m[1] + "%.",
        toAr: (m) => "تغير التحصيل النقدي خلال الخطة: " + m[1] + "%.",
      },
      {
        ar: /^تنبيه البروفايل: تعرض مرتفع للعملة الأجنبية يتطلب اختبار حساسية الدولار\.$/,
        en: /^Profile note: high foreign-currency exposure calls for USD sensitivity analysis\.$/,
        toEn: () => "Profile note: high foreign-currency exposure calls for USD sensitivity analysis.",
        toAr: () => "تنبيه البروفايل: تعرض مرتفع للعملة الأجنبية يتطلب اختبار حساسية الدولار.",
      },
    ];
    for (const rule of rules) {
      const arabicMatch = rule.ar.exec(note);
      if (arabicMatch) return [note, rule.toEn(arabicMatch)];
      const englishMatch = rule.en.exec(note);
      if (englishMatch) return [rule.toAr(englishMatch), note];
    }
    return [note, note];
  }

  function modelNote(note) {
    if (!note) return note;
    const [arabic, english] = modelNotePair(note);
    return arabic === english ? note : t(arabic, english);
  }
  function fmtNum(val, digits = 2) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    return Number(val).toLocaleString("en-US", { maximumFractionDigits: digits });
  }

  // --- Navigation ---
  function initialViewFromPath() {
    const seg = location.pathname.replace(/^\/+|\/+$/g, "");
    if (ROUTES.includes(seg)) return seg;
    return "dashboard";
  }

  function setView(view, { push = true } = {}) {
    if (!ROUTES.includes(view)) view = "dashboard";
    state.view = view;
    document.querySelectorAll(".app-view").forEach((sec) => {
      sec.classList.toggle("active", sec.id === `view-${view}`);
    });
    document.querySelectorAll(".nav-item").forEach((btn) => {
      const active = btn.dataset.view === view;
      btn.classList.toggle("active", active);
      if (active) btn.setAttribute("aria-current", "page");
      else btn.removeAttribute("aria-current");
    });
    const sidebar = $("app-sidebar");
    if (sidebar) sidebar.dataset.open = "false";
    document.body.dataset.navOpen = "false";
    $("nav-drawer-toggle")?.setAttribute("aria-expanded", "false");
    if (push) {
      const target = view === "dashboard" ? "/" : `/${view}`;
      if (location.pathname !== target) history.pushState({ view }, "", target);
    }
    if (view === "market") loadMarket();
    if (view === "profile") renderDiagnostics(window.ESIS_STATUS);
  }

  document.querySelectorAll("[data-view]").forEach((btn) => {
    btn.addEventListener("click", () => setView(btn.dataset.view));
  });
  document.querySelectorAll("[data-jump]").forEach((btn) => {
    btn.addEventListener("click", () => setView(btn.dataset.jump));
  });
  document.querySelector("[data-nav='dashboard']")?.addEventListener("click", (e) => {
    e.preventDefault();
    setView("dashboard");
  });
  window.addEventListener("popstate", () => setView(initialViewFromPath(), { push: false }));

  function setDrawerOpen(open) {
    const sidebar = $("app-sidebar");
    const toggle = $("nav-drawer-toggle");
    if (sidebar) sidebar.dataset.open = String(open);
    document.body.dataset.navOpen = String(open);
    toggle?.setAttribute("aria-expanded", String(open));
  }

  $("nav-drawer-toggle")?.addEventListener("click", () => {
    setDrawerOpen(document.body.dataset.navOpen !== "true");
  });

  document.addEventListener("click", (event) => {
    if (document.body.dataset.navOpen !== "true") return;
    if (event.target.closest("#app-sidebar, #nav-drawer-toggle")) return;
    setDrawerOpen(false);
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && document.body.dataset.navOpen === "true") {
      setDrawerOpen(false);
      $("nav-drawer-toggle")?.focus();
    }
  });

  // --- Shared Company / Workbook Sync ---
  function updateCompanyBanner() {
    const badge = $("active-company-label");
    if (state.simulation) {
      badge.textContent = state.companyName || "Financial workbook loaded";
      badge.dataset.active = "true";
    } else if (Object.keys(state.manualFinancials).length >= 3) {
      badge.textContent = `${state.profile.company_name || "Manual data"} (Manual input)`;
      badge.dataset.active = "true";
    } else {
      badge.textContent = "No financial file loaded";
      badge.dataset.active = "false";
    }
  }

  function clearManualFinancials() {
    state.manualFinancials = {};
    saveJson(MANUAL_KEY, {});
    document.querySelectorAll("#manual-fin-form input").forEach((inp) => { inp.value = ""; });
  }

  function applySimulation(name, book, { fromChat = false } = {}) {
    state.companyName = name;
    state.simulation = book;
    state.operations = [];
    state.simResult = null;
    if (book) clearManualFinancials();
    updateCompanyBanner();
    if (!fromChat && window.ESIS_CHAT) {
      if (book) window.ESIS_CHAT.setWorkbook(name, book);
      else window.ESIS_CHAT.clearWorkbook();
    }
    refreshDashboard();
    syncSimulatorInputs();
  }

  window.addEventListener("esis:workbook-changed", (e) => {
    applySimulation(e.detail?.name || "", e.detail?.simulation || null, { fromChat: true });
  });

  window.addEventListener("message", (e) => {
    if (e.origin !== location.origin || e.data?.type !== "esis-import-dataframe") return;
    const rows = e.data.result?.dataframe?.data;
    if (!Array.isArray(rows) || !rows.length) return;
    const latest = rows[rows.length - 1];
    const canonicalKeys = [
      "net_profit", "sales", "total_sales", "total_assets", "total_liabilities",
      "current_assets", "short_term_liabilities", "ebit", "equity", "inventory",
      "receivables", "total_costs", "cash_balance", "cost_of_sales", "gross_profit", "interest_expense",
    ];
    const parsed = {};
    for (const k of canonicalKeys) {
      const val = Number(latest[k]);
      if (latest[k] !== null && latest[k] !== undefined && latest[k] !== "" && !Number.isNaN(val)) {
        parsed[k] = val;
      }
    }
    if (Object.keys(parsed).length >= 3) {
      state.manualFinancials = parsed;
      saveJson(MANUAL_KEY, parsed);
      if (e.data.company) {
        state.profile.company_name = e.data.company;
        saveJson(PROFILE_KEY, state.profile);
      }
      hydrateProfileForms();
      refreshDashboard();
    }
  });

  // --- Sample Loading & Global File Upload ---
  async function loadSample(sampleId) {
    if (!sampleId) return;
    const badge = $("active-company-label");
    badge.textContent = "Loading sample company…";
    try {
      const res = await fetch("/api/samples/load", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sample_id: sampleId }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "تعذر تحميل العينة.");
      applySimulation(data.name, data.simulation);
      $("sample-picker").value = sampleId;
    } catch (err) {
      badge.textContent = err.message;
    }
  }

  $("sample-picker")?.addEventListener("change", (e) => loadSample(e.target.value));
  document.querySelectorAll("[data-sample]").forEach((btn) => {
    btn.addEventListener("click", () => loadSample(btn.dataset.sample));
  });

  $("global-upload-btn")?.addEventListener("click", () => $("global-upload-input").click());
  document.querySelectorAll("[data-upload]").forEach((btn) => {
    btn.addEventListener("click", () => $("global-upload-input").click());
  });
  $("global-upload-input")?.addEventListener("change", async () => {
    const file = $("global-upload-input").files[0];
    if (!file) return;
    const format = file.name.toLowerCase().match(/\.(xlsx|csv)$/)?.[1];
    if (!format) {
      $("active-company-label").textContent = "Unsupported file format (use XLSX or CSV)";
      return;
    }
    const badge = $("active-company-label");
    badge.textContent = "Reading workbook…";
    try {
      const mime = format === "csv" ? "text/csv" : "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";
      const query = new URLSearchParams({ format, filename: file.name });
      const res = await fetch("/api/simulation/workbook?" + query, {
        method: "POST",
        body: file,
        headers: { "Content-Type": mime },
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "تعذر قراءة الملف.");
      if (data.review) {
        setView("chat");
        const chatInput = $("workbook-input");
        const dt = new DataTransfer();
        dt.items.add(file);
        chatInput.files = dt.files;
        chatInput.dispatchEvent(new Event("change"));
      } else {
        applySimulation(file.name, data.simulation);
      }
    } catch (err) {
      badge.textContent = err.message;
    } finally {
      $("global-upload-input").value = "";
    }
  });

  // --- Dashboard Rendering ---
  function renderRiskGauge(container, pct, tone) {
    container.replaceChildren();
    const r = 27;
    const circ = 2 * Math.PI * r;
    const val = pct === null || pct === undefined ? 0 : Math.max(0, Math.min(100, pct));
    const offset = circ - (val / 100) * circ;
    const colorMap = { ok: "#10b981", warn: "#f59e0b", danger: "#f43f5e", neutral: "#94a3b8" };
    const stroke = colorMap[tone] || colorMap.neutral;

    const svg = svgEl("svg", { viewBox: "0 0 68 68", width: "68", height: "68" });
    svg.append(svgEl("circle", { cx: 34, cy: 34, r, fill: "none", stroke: "var(--line)", "stroke-width": 7 }));
    if (pct !== null && pct !== undefined) {
      const arc = svgEl("circle", {
        cx: 34, cy: 34, r, fill: "none", stroke, "stroke-width": 7,
        class: "gauge-arc",
        "stroke-dasharray": circ.toFixed(2), "stroke-dashoffset": circ.toFixed(2),
        "stroke-linecap": "round", transform: "rotate(-90 34 34)",
      });
      svg.append(arc);
      requestAnimationFrame(() => {
        arc.setAttribute("stroke-dashoffset", offset.toFixed(2));
      });
    }
    container.append(svg);
  }

  function renderCashflowChart(container, rows, compareRows = null) {
    container.replaceChildren();
    if (!rows || !rows.length) {
      container.append(el("p", "حمّل ملف تدفقات نقدية أو شركة تجريبية لعرض الرسم البياني.", "empty-hint"));
      return;
    }
    const tooltip = el("div", "", "chart-tooltip");
    tooltip.dataset.visible = "false";
    container.append(tooltip);

    const W = 640, H = 230, padL = 56, padR = 16, padT = 18, padB = 34;
    const allVals = rows.map((r) => r.closing);
    if (compareRows) compareRows.forEach((r) => allVals.push(r.closing));
    rows.forEach((r) => { if (r.floor !== null) allVals.push(r.floor); });
    const minV = Math.min(0, ...allVals);
    const maxV = Math.max(1, ...allVals);
    const span = maxV - minV || 1;
    const xAt = (i) => padL + (i / Math.max(1, rows.length - 1)) * (W - padL - padR);
    const yAt = (v) => padT + (1 - (v - minV) / span) * (H - padT - padB);

    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, class: "svg-chart", role: "img", "aria-label": t("منحنى الكاش الشهري", "Monthly cash chart") });

    // Grid & Y labels
    for (let step = 0; step <= 4; step++) {
      const val = minV + (span * step) / 4;
      const y = yAt(val);
      svg.append(svgEl("line", { x1: padL, y1: y, x2: W - padR, y2: y, stroke: "var(--line)", "stroke-dasharray": "3 3" }));
      const lbl = svgEl("text", { x: padL - 6, y: y + 4, "text-anchor": "end", fill: "var(--muted)", "font-size": 10 });
      lbl.textContent = (Math.abs(val) >= 1000 ? `${Math.round(val / 1000)}k` : Math.round(val));
      svg.append(lbl);
    }

    if (minV < 0 && maxV > 0) {
      svg.append(svgEl("line", { x1: padL, y1: yAt(0), x2: W - padR, y2: yAt(0), stroke: "#94a3b8", "stroke-width": 1.2 }));
    }

    const floorVal = rows.find((r) => r.floor !== null)?.floor;
    if (floorVal !== undefined && floorVal !== null) {
      const fy = yAt(floorVal);
      svg.append(svgEl("line", { x1: padL, y1: fy, x2: W - padR, y2: fy, stroke: "#f59e0b", "stroke-width": 1.5, "stroke-dasharray": "6 4" }));
    }

    const basePts = rows.map((r, i) => `${xAt(i).toFixed(1)},${yAt(r.closing).toFixed(1)}`);
    if (!compareRows) {
      const areaPts = `${xAt(0).toFixed(1)},${yAt(minV).toFixed(1)} ${basePts.join(" ")} ${xAt(rows.length - 1).toFixed(1)},${yAt(minV).toFixed(1)}`;
      svg.append(svgEl("polygon", { points: areaPts, fill: "#3a5a80", opacity: "0.14" }));
      svg.append(svgEl("polyline", { points: basePts.join(" "), fill: "none", stroke: "#2563eb", "stroke-width": 2.6, "stroke-linejoin": "round", class: "svg-draw-line" }));
    } else {
      svg.append(svgEl("polyline", { points: basePts.join(" "), fill: "none", stroke: "#94a3b8", "stroke-width": 2.1, "stroke-dasharray": "5 4" }));
      const scenPts = compareRows.map((r, i) => `${xAt(i).toFixed(1)},${yAt(r.closing).toFixed(1)}`);
      svg.append(svgEl("polyline", { points: scenPts.join(" "), fill: "none", stroke: "#10b981", "stroke-width": 2.8, "stroke-linejoin": "round", class: "svg-draw-line" }));
    }

    const activeRows = compareRows || rows;
    const stepEvery = Math.max(1, Math.ceil(rows.length / 8));
    activeRows.forEach((r, i) => {
      const cx = xAt(i), cy = yAt(r.closing);
      const below = r.floor !== null && r.closing < r.floor;
      const dot = svgEl("circle", { cx, cy, r: 3.6, class: "svg-dot", fill: below ? "#f43f5e" : (compareRows ? "#10b981" : "#2563eb") });
      const title = svgEl("title");
      title.textContent = `${r.label}: ${fmtMoney(r.closing)}`;
      dot.append(title);
      dot.addEventListener("pointerenter", () => {
        const diff = compareRows ? r.closing - rows[i].closing : null;
        tooltip.textContent = diff !== null
          ? `${r.label}: ${fmtMoney(r.closing)} (${diff >= 0 ? "+" : ""}${fmtMoney(diff)})`
          : `${r.label}: ${fmtMoney(r.closing)}`;
        tooltip.dataset.visible = "true";
      });
      dot.addEventListener("pointerleave", () => { tooltip.dataset.visible = "false"; });
      svg.append(dot);
      if (i % stepEvery === 0 || i === rows.length - 1) {
        const xl = svgEl("text", { x: cx, y: H - 10, "text-anchor": "middle", fill: "var(--muted)", "font-size": 10 });
        xl.textContent = r.label.slice(2);
        svg.append(xl);
      }
    });

    container.append(svg);
    const legend = el("div", "", "chart-legend");
    if (compareRows) {
      const s1 = el("span"); s1.append(el("span", "", "legend-dot"), "السيناريو المعدل"); s1.firstChild.style.background = "#10b981";
      const s2 = el("span"); s2.append(el("span", "", "legend-dot"), "الخطة الأصلية"); s2.firstChild.style.background = "#94a3b8";
      legend.append(s1, s2);
    } else {
      const s1 = el("span"); s1.append(el("span", "", "legend-dot"), "رصيد نهاية الشهر"); s1.firstChild.style.background = "#2563eb";
      legend.append(s1);
    }
    if (floorVal !== undefined && floorVal !== null) {
      const sf = el("span"); sf.append(el("span", "", "legend-dot"), t("حد الأمان (" + fmtMoney(floorVal) + ")", "Safety floor (" + fmtMoney(floorVal) + ")")); sf.firstChild.style.background = "#f59e0b";
      legend.append(sf);
    }
    container.append(legend);
  }

  function renderShapDrivers(container, pred) {
    container.replaceChildren();
    if (!pred?.available || !pred.top_drivers?.length) {
      const reason = pred?.reason
        ? t(pred.reason, "Risk drivers appear once enough financial ratios are available.")
        : "بمجرد توافر القوائم المالية تظهر هنا عوامل SHAP.";
      container.append(el("p", reason, "empty-hint"));
      return;
    }
    const maxAbs = Math.max(0.05, ...pred.top_drivers.map((d) => Math.abs(d.shap_value)));
    pred.top_drivers.forEach((d, idx) => {
      const row = el("div", "", "shap-row");
      row.style.animationDelay = `${idx * 45}ms`;
      const label = el("div", "", "shap-label");
      const name = d.label_en ? t(d.label_ar, d.label_en) : d.label_ar;
      const title = el("span", name);
      title.title = `${name} (${d.feature})`;
      label.append(title, el("small", t("القيمة: " + fmtNum(d.value, 3) + (d.computed ? "" : " · وسيط مرجعي"), "Value: " + fmtNum(d.value, 3) + (d.computed ? "" : " · reference median"))));

      const track = el("div", "", "shap-track");
      const fill = el("div", "", `shap-fill ${d.shap_value >= 0 ? "pos" : "neg"}`);
      fill.style.width = `${Math.max(6, (Math.abs(d.shap_value) / maxAbs) * 100)}%`;
      fill.style.animationDelay = `${idx * 55}ms`;
      track.append(fill);

      const val = el("div", `${d.shap_value >= 0 ? "+" : ""}${d.shap_value.toFixed(3)}`, `shap-val ${d.shap_value >= 0 ? "pos" : "neg"}`);
      val.dir = "ltr";
      row.append(label, track, val);
      container.append(row);
    });
  }

  async function refreshDashboard() {
    updateCompanyBanner();
    try {
      const res = await fetch("/api/dashboard/overview", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          simulation: state.simulation,
          manual_financials: Object.keys(state.manualFinancials).length ? state.manualFinancials : null,
          profile: state.profile,
        }),
      });
      if (!res.ok) return;
      const data = await res.json();
      state.overview = data;
      renderOverview(data);
    } catch {
      // Keep UI responsive on offline blip
    }
  }

  function renderOverview(data) {
    const pred = data.prediction;
    const surv = data.survival;
    const growth = data.growth;
    const cash = data.cashflow;

    const hasData = Boolean(pred?.available || surv?.available || cash?.available);
    $("dash-onboarding").hidden = hasData;
    $("view-dashboard").dataset.empty = String(!hasData);

    // 1. Risk KPI
    if (pred?.available) {
      const tone = pred.risk_level === "low" ? "ok" : (pred.risk_level === "moderate" ? "warn" : "danger");
      $("kpi-risk-pct").textContent = `${pred.probability_pct}%`;
      $("kpi-risk-badge").textContent = t(pred.risk_label_ar, pred.risk_label_en || pred.risk_label_ar);
      $("kpi-risk-badge").dataset.tone = tone;
      $("kpi-risk-sub").textContent = t("عتبة التنبيه " + Math.round(pred.threshold * 100) + "% · تغطية " + pred.computed_features + "/" + pred.total_features, "Alert threshold " + Math.round(pred.threshold * 100) + "% · coverage " + pred.computed_features + "/" + pred.total_features);
      $("shap-coverage-tag").textContent = t(pred.computed_features + "/" + pred.total_features + " نسبة", pred.computed_features + "/" + pred.total_features + " ratios");
      $("sidebar-risk-val").textContent = `${pred.probability_pct}%`;
      renderRiskGauge($("risk-gauge"), pred.probability_pct, tone);
    } else {
      $("kpi-risk-pct").textContent = "—";
      $("kpi-risk-badge").textContent = "غير محسوب";
      delete $("kpi-risk-badge").dataset.tone;
      $("kpi-risk-sub").textContent = "ارفع القوائم المالية لحساب المخاطر";
      $("shap-coverage-tag").textContent = "—";
      $("sidebar-risk-val").textContent = "—";
      renderRiskGauge($("risk-gauge"), null, "neutral");
    }

    // 2. Survival KPI
    if (surv?.available) {
      const tone = surv.status === "healthy" ? "ok" : (surv.status === "watch" ? "warn" : "danger");
      $("kpi-surv-score").textContent = `${surv.score}/100`;
      $("kpi-surv-badge").textContent = t(surv.status_ar, ({healthy: "Stable", watch: "Under watch", critical: "Liquidity pressure"}[surv.status] || surv.status_ar));
      $("kpi-surv-badge").dataset.tone = tone;
      $("kpi-surv-note").textContent = modelNote(surv.notes_ar?.[0]) || t("تغطية " + surv.runway_months + "/" + surv.horizon_months + " شهر", "Coverage " + surv.runway_months + "/" + surv.horizon_months + " months");
      $("sidebar-surv-val").textContent = `${surv.score}/100`;
    } else {
      $("kpi-surv-score").textContent = "—";
      $("kpi-surv-badge").textContent = "—";
      delete $("kpi-surv-badge").dataset.tone;
      $("kpi-surv-note").textContent = "يتطلب جدول كاش أو نسبة التداول";
      $("sidebar-surv-val").textContent = "—";
    }

    // 3. Growth KPI
    if (growth?.available) {
      const tone = growth.status === "strong" ? "ok" : (growth.status === "moderate" ? "warn" : "danger");
      $("kpi-growth-score").textContent = `${growth.score}/100`;
      $("kpi-growth-badge").textContent = t(growth.status_ar, ({strong: "Strong growth", moderate: "Balanced growth", constrained: "Limited growth"}[growth.status] || growth.status_ar));
      $("kpi-growth-badge").dataset.tone = tone;
            const growthNotes = growth.notes_ar?.slice(0, 2) || [];
      if (growthNotes.length) {
        const notePairs = growthNotes.map(modelNotePair);
        $("kpi-growth-note").textContent = t(notePairs.map((pair) => pair[0]).join(" "), notePairs.map((pair) => pair[1]).join(" "));
      } else {
        $("kpi-growth-note").textContent = t("مؤشر الأداء التشغيلي", "Operating performance indicator");
      }
      $("sidebar-growth-val").textContent = `${growth.score}/100`;
    } else {
      $("kpi-growth-score").textContent = "—";
      $("kpi-growth-badge").textContent = "—";
      delete $("kpi-growth-badge").dataset.tone;
      $("kpi-growth-note").textContent = "يتطلب بيانات مبيعات وأرباح";
      $("sidebar-growth-val").textContent = "—";
    }

    // 4. Ending Cash KPI
    if (cash?.available) {
      const [statusAr, statusEn, tone] = CASH_STATUS[cash.status] || CASH_STATUS.covered;
      $("kpi-cash-end").textContent = fmtMoney(cash.ending_cash);
      $("kpi-cash-badge").textContent = t(statusAr, statusEn);
      $("kpi-cash-badge").dataset.tone = tone;
      $("kpi-cash-note").textContent = t("تحصيل " + fmtMoney(cash.total_receipts) + " · مدفوعات " + fmtMoney(cash.total_payments), "Collections " + fmtMoney(cash.total_receipts) + " · payments " + fmtMoney(cash.total_payments));
      $("cashflow-period-tag").textContent = `${cash.year} · ${cash.basis}`;
      renderCashflowChart($("dash-cashflow-chart"), cash.rows);
    } else {
      $("kpi-cash-end").textContent = "—";
      $("kpi-cash-badge").textContent = "—";
      delete $("kpi-cash-badge").dataset.tone;
      $("kpi-cash-note").textContent = "صافي التدفقات خلال الخطة";
      $("cashflow-period-tag").textContent = "—";
      renderCashflowChart($("dash-cashflow-chart"), []);
    }

    renderShapDrivers($("dash-shap-chart"), pred);

    // Ratios grid
    const ratiosGrid = $("dash-ratios-grid");
    ratiosGrid.replaceChildren();
    $("stmt-period-tag").textContent = data.statement_summary
      ? `${data.statement_summary.period_end || t("إدخال يدوي", "Manual input")} · ${data.statement_summary.currency}`
      : "—";
    if (data.period && !data.period.matches) {
      $("stmt-period-tag").textContent += t(" · مش نفس سنة الكاش", " · not the cash plan year");
    }
    const validRatios = (data.ratios || []).filter((r) => r.value !== null);
    if (!validRatios.length) {
      ratiosGrid.append(el("p", "لا توجد قوائم مالية محملة بعد.", "empty-hint"));
    } else {
      for (const r of validRatios.slice(0, 12)) {
        const tile = el("div", "", "ratio-tile");
        const formatted = r.id === "working_capital" ? fmtMoney(r.value) : fmtNum(r.value, 2);
        const valEl = el("strong", formatted);
        valEl.dir = "ltr";
        // some ratios come back with an Arabic label_en
        const englishLabel = r.label_en && !ARABIC.test(r.label_en) ? r.label_en : null;
        tile.append(el("span", englishLabel ? t(r.label_ar, englishLabel) : r.label_ar), valEl);
        ratiosGrid.append(tile);
      }
    }

    // Economic context mini cards
    const econList = $("dash-econ-list");
    econList.replaceChildren();
    for (const item of (data.economic_context || []).slice(0, 4)) {
      const box = el("article", "", "econ-mini-item");
      const head = el("header");
      head.append(markLanguage(el("span", item.title)), el("span", item.year || ""));
      box.append(head, markLanguage(el("p", item.text)));
      econList.append(box);
    }
  }

  // --- Simulator Logic ---
  function toggleSimFields() {
    const kind = $("sim-op-kind").value;
    $("sim-month-wrap").hidden = kind === "reschedule";
    $("sim-line-wrap").hidden = kind !== "adjustment";
    $("sim-mode-wrap").hidden = !(kind === "adjustment" || kind === "exchange");
    $("sim-value-wrap").hidden = kind === "reschedule";
    $("sim-recurring-wrap").hidden = kind !== "adjustment";
    $("sim-exposure-wrap").hidden = kind !== "exchange";
    $("sim-equip-wrap").hidden = kind !== "hire";
    $("sim-invoice-wrap").hidden = kind !== "reschedule";
    $("sim-invoice-month-wrap").hidden = kind !== "reschedule";

    const modeSelect = $("sim-op-mode");
    const valLabel = $("sim-value-label");
    if (kind === "adjustment") {
      modeSelect.options[0].textContent = t("نسبة مئوية (%)", "Percentage (%)");
      modeSelect.options[1].textContent = t("مبلغ ثابت (ج.م)", "Fixed amount (EGP)");
      valLabel.textContent = modeSelect.value === "percent" ? t("النسبة % (بالسالب للتخفيض، مثلًا ‎-20)", "Percent (use a minus sign to reduce, e.g. -20)") : t("المبلغ بالجنيه (بالسالب للتخفيض)", "Amount in EGP (use a minus sign to reduce)");
    } else if (kind === "hire") {
      valLabel.textContent = t("الراتب الشهري (ج.م)", "Monthly salary (EGP)");
      if (Number($("sim-op-value").value) <= 0) $("sim-op-value").value = "15000";
    } else if (kind === "exchange") {
      modeSelect.options[0].textContent = t("تغير نسبي (%)", "Relative change (%)");
      modeSelect.options[1].textContent = t("سعر دولار جديد (ج.م)", "New USD rate (EGP)");
      valLabel.textContent = modeSelect.value === "percent" ? t("نسبة تغير الدولار (%)", "USD rate change (%)") : t("سعر الصرف الجديد (ج.م/دولار)", "New exchange rate (EGP/USD)");
      if (Number($("sim-op-value").value) < 0) $("sim-op-value").value = "15";
    } else if (kind === "interest") {
      valLabel.textContent = t("تغير الفائدة (نقاط مئوية، مثلاً 2 أو -2)", "Interest-rate change (percentage points, e.g. 2 or -2)");
    } else if (kind === "supplier_price") {
      valLabel.textContent = "تغير أسعار الموردين (%)";
    }
  }

  $("sim-op-kind")?.addEventListener("change", toggleSimFields);
  $("sim-op-mode")?.addEventListener("change", toggleSimFields);

  function syncSimulatorInputs() {
    const monthSelect = $("sim-op-month");
    const invMonthSelect = $("sim-op-invoice-month");
    const invSelect = $("sim-op-invoice");
    monthSelect.replaceChildren();
    invMonthSelect.replaceChildren();
    invSelect.replaceChildren();

    const months = (state.simulation?.months || []).filter((m) => m.basis === "forecast");
    const list = months.length ? months : (state.simulation?.months || []);
    const uniqueMonths = [...new Set(list.map((m) => m.month))].sort();
    for (const m of uniqueMonths) {
      monthSelect.append(el("option", m.slice(0, 7)));
      monthSelect.lastChild.value = m;
      invMonthSelect.append(el("option", m.slice(0, 7)));
      invMonthSelect.lastChild.value = m;
    }

    if (!uniqueMonths.length) {
      monthSelect.append(new Option(t("حمّل بيانات الكاش الأول", "Load cash-flow data first"), ""));
    }
    updateSimReady();

    for (const inv of state.simulation?.invoices || []) {
      const opt = el("option", `${inv.invoice_id} (${inv.direction} · ${inv.cash_month.slice(0, 7)} · ${inv.amount_original} ${inv.currency})`);
      opt.value = inv.invoice_id;
      invSelect.append(opt);
    }
    renderOpsList();
  }

  function updateSimReady() {
    const ready = Boolean(state.simulation?.months?.length);
    $("sim-run-btn").disabled = !ready;
    $("sim-run-btn").title = ready ? "" : t("حمّل شركة تجريبية أو ملف كاش الأول.", "Load a sample company or cash-flow file first.");
    document.querySelectorAll("[data-preset]").forEach((btn) => { btn.disabled = !ready; });
  }

  function describeOp(op) {
    if (op.kind === "adjustment") {
      const val = op.percent !== undefined ? `${op.percent}%` : fmtMoney(op.amount);
      return t("تعديل " + op.line + " بمقدار " + val + " من " + op.month.slice(0, 7) + " (" + (op.recurring ? "متكرر" : "مرة واحدة") + ")", "Adjust " + op.line + " by " + val + " from " + op.month.slice(0, 7) + " (" + (op.recurring ? "recurring" : "one-time") + ")");
    }
    if (op.kind === "hire") return t("تعيين براتب " + fmtMoney(op.monthly_salary) + " من " + op.month.slice(0, 7), "Hire at " + fmtMoney(op.monthly_salary) + " per month from " + op.month.slice(0, 7));
    if (op.kind === "exchange") return t("دولار " + (op.percent !== undefined ? op.percent + "%" : op.new_rate + " ج.م") + " (" + op.exposure + ") من " + op.month.slice(0, 7), "USD " + (op.percent !== undefined ? op.percent + "%" : op.new_rate + " EGP") + " (" + op.exposure + ") from " + op.month.slice(0, 7));
    if (op.kind === "interest") return t("فائدة " + (op.percentage_points > 0 ? "+" : "") + op.percentage_points + " نقطة مئوية من " + op.month.slice(0, 7), "Interest " + (op.percentage_points > 0 ? "+" : "") + op.percentage_points + " pp from " + op.month.slice(0, 7));
    if (op.kind === "supplier_price") return t("أسعار الموردين " + (op.percent > 0 ? "+" : "") + op.percent + "% من " + op.month.slice(0, 7), "Supplier prices " + (op.percent > 0 ? "+" : "") + op.percent + "% from " + op.month.slice(0, 7));
    return t("تأجيل/نقل فاتورة " + op.invoice_id + " إلى " + op.installments[0]?.month.slice(0, 7), "Reschedule invoice " + op.invoice_id + " to " + op.installments[0]?.month.slice(0, 7));
  }

  function renderOpsList() {
    const box = $("sim-ops-list");
    box.replaceChildren();
    if (!state.operations.length) {
      box.append(el("p", "لم تضف قرارات بعد. أضف قرارًا أو اختر سيناريو سريع:", "empty-hint"));
      return;
    }
    state.operations.forEach((op, idx) => {
      const item = el("div", "", "sim-op-item");
      item.append(el("span", describeOp(op)));
      const rm = el("button", "×", "sim-op-remove");
      rm.type = "button";
      rm.setAttribute("aria-label", t("احذف القرار", "Remove decision"));
      rm.addEventListener("click", () => {
        state.operations.splice(idx, 1);
        renderOpsList();
        runSimulation();
      });
      item.append(rm);
      box.append(item);
    });
  }

  $("sim-add-op-btn")?.addEventListener("click", () => {
    if (!state.simulation?.months?.length) {
      $("sim-end-delta").textContent = t("حمّل شركة تجريبية أو ملف كاش أولاً.", "Load a sample company or cash-flow file first.");
      return;
    }
    const kind = $("sim-op-kind").value;
    const month = $("sim-op-month").value;
    const val = Number($("sim-op-value").value);
    const mode = $("sim-op-mode").value;
    let op;
    if (kind === "adjustment") {
      op = {
        kind, month, line: $("sim-op-line").value,
        recurring: $("sim-op-recurring").checked,
        ...(mode === "percent" ? { percent: val } : { amount: val }),
      };
    } else if (kind === "hire") {
      op = { kind, month, monthly_salary: Math.max(1, val), equipment_cost: Number($("sim-op-equip").value || 0) };
    } else if (kind === "exchange") {
      op = {
        kind, month, exposure: $("sim-op-exposure").value,
        ...(mode === "percent" ? { percent: val } : { new_rate: Math.max(1, val) }),
      };
    } else if (kind === "interest") {
      op = { kind, month, percentage_points: val };
    } else if (kind === "supplier_price") {
      op = { kind, month, percent: val };
    } else {
      const invId = $("sim-op-invoice").value;
      const newMonth = $("sim-op-invoice-month").value;
      if (!invId || !newMonth) return;
      op = { kind, invoice_id: invId, installments: [{ month: newMonth }] };
    }
    state.operations.push(op);
    renderOpsList();
    runSimulation();
  });

  $("sim-clear-ops")?.addEventListener("click", () => {
    state.operations = [];
    renderOpsList();
    if (state.simulation?.months?.length) runSimulation();
  });

  $("sim-run-btn")?.addEventListener("click", runSimulation);
  $("sim-auto-fund")?.addEventListener("change", () => {
    if (state.simulation?.months?.length) runSimulation();
  });

  document.querySelectorAll("[data-preset]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (!state.simulation?.months?.length) return;
      const firstMonth = $("sim-op-month").options[0]?.value;
      if (!firstMonth) return;
      const preset = btn.dataset.preset;
      if (preset === "cut-marketing") {
        state.operations.push({ kind: "adjustment", month: firstMonth, line: "marketing", percent: -20, recurring: true });
      } else if (preset === "fx-shock") {
        state.operations.push({ kind: "exchange", month: firstMonth, percent: 15, exposure: "both" });
      } else if (preset === "hire") {
        state.operations.push({ kind: "hire", month: firstMonth, monthly_salary: 15000, equipment_cost: 0 });
      }
      renderOpsList();
      runSimulation();
    });
  });

  async function runSimulation() {
    if (!state.simulation?.months?.length) return;
    try {
      const res = await fetch("/api/simulate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          simulation: state.simulation,
          operations: state.operations,
          auto_fund: $("sim-auto-fund").checked,
          floor: state.profile.cash_floor,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || t("تعذر تشغيل المحاكاة.", "Could not run the simulation."));
      state.simResult = data;
      renderSimulationResults(data);
    } catch (err) {
      $("sim-end-delta").textContent = err.message;
    }
  }

  function renderSimulationResults(data) {
    const s = data.summary;
    $("sim-end-cash").textContent = `${fmtMoney(s.base_ending_cash)} ← ${fmtMoney(s.scenario_ending_cash)}`;
    const sign = s.ending_delta >= 0 ? "+" : "";
    $("sim-end-delta").textContent = t("الفرق الصافي في نهاية الخطة: " + sign + fmtMoney(s.ending_delta), "Net change at the end of the plan: " + sign + fmtMoney(s.ending_delta));
    $("sim-funding-need").textContent = s.scenario_funding_needed !== null ? fmtMoney(s.scenario_funding_needed) : "—";
    $("sim-first-below").textContent = s.scenario_first_below
      ? t("أول شهر تحت حد الأمان: " + s.scenario_first_below.slice(0, 7), "First month below safety floor: " + s.scenario_first_below.slice(0, 7))
      : t("لا يوجد شهر تحت حد الأمان", "No month falls below the safety floor");

    if (data.risk_comparison) {
      const rc = data.risk_comparison;
      const dSign = rc.delta_pct_points > 0 ? "+" : "";
      $("sim-risk-delta").textContent = `${rc.before.probability_pct}% ← ${rc.after.probability_pct}% (${dSign}${rc.delta_pct_points}%)`;
      $("sim-risk-note").textContent = t("المستوى بعد القرار: " + rc.after.risk_label_ar, "Risk level after decision: " + (rc.after.risk_label_en || RISK_LABELS_EN[rc.after.risk_label_ar] || rc.after.risk_label_ar));
    } else {
      $("sim-risk-delta").textContent = "—";
      $("sim-risk-note").textContent = "يتطلب قوائم مالية مع جدول الكاش";
    }

    renderCashflowChart($("sim-compare-chart"), data.base, data.scenario);

    const wrap = $("sim-table-wrap");
    wrap.replaceChildren();
    const table = el("table", "", "data-table");
    const thead = el("thead");
    thead.innerHTML = "<tr><th>" + t("الشهر", "Month") + "</th><th>" + t("تحصيل الأساس", "Baseline collections") + "</th><th>" + t("مدفوعات الأساس", "Baseline payments") + "</th><th>" + t("إغلاق الأساس", "Baseline closing cash") + "</th><th>" + t("إغلاق السيناريو", "Scenario closing cash") + "</th><th>" + t("الفرق", "Difference") + "</th></tr>";
    const tbody = el("tbody");
    data.base.forEach((b, i) => {
      const sc = data.scenario[i];
      const delta = sc.closing - b.closing;
      const tr = el("tr", "", sc.floor !== null && sc.closing < sc.floor ? "alert-row" : "");
      tr.append(
        el("td", b.label),
        el("td", fmtNum(sc.receipts, 0), "num"),
        el("td", fmtNum(sc.payments, 0), "num"),
        el("td", fmtNum(b.closing, 0), "num"),
        el("td", fmtNum(sc.closing, 0), "num"),
        el("td", `${delta >= 0 ? "+" : ""}${fmtNum(delta, 0)}`, "num"),
      );
      tbody.append(tr);
    });
    table.append(thead, tbody);
    wrap.append(table);
  }

  // --- Market Intelligence ---
  let marketDebounce = null;
  let marketRequestId = 0;
  let marketController = null;

  function setMarketStatus(message) {
    const status = $("market-results-meta");
    if (status) status.textContent = message;
  }

  function showMarketError(message) {
    const grid = $("market-cards-grid");
    const panel = el("div", "", "market-error");
    const mark = el("span", "!", "market-error-mark");
    mark.setAttribute("aria-hidden", "true");
    const copy = el("div", "", "market-error-copy");
    copy.append(el("strong", t("ذكاء السوق غير متاح مؤقتًا.", "Market intelligence is temporarily unavailable.")));
    copy.append(el("p", message || t("تحقق من خدمة API المحلية وحاول مرة أخرى.", "Check the local API service and try again.")));
    const retry = el("button", t("إعادة المحاولة", "Try again"), "market-retry");
    retry.type = "button";
    retry.addEventListener("click", loadMarket);
    panel.append(mark, copy, retry);
    grid.replaceChildren(panel);
    setMarketStatus(t("تعذر تحديث المصادر", "Unable to refresh sources"));
  }

  async function loadMarket() {
    const grid = $("market-cards-grid");
    if (!grid) return;
    const requestId = ++marketRequestId;
    marketController?.abort();
    const controller = new AbortController();
    marketController = controller;
    const timeout = setTimeout(() => controller.abort(), 15000);
    grid.setAttribute("aria-busy", "true");
    setMarketStatus(t("جارٍ تحميل المصادر…", "Loading sources…"));
    grid.replaceChildren(
      ...Array.from({ length: 6 }, () => el("div", "", "skeleton-card"))
    );
    try {
      const params = new URLSearchParams({
        q: state.marketQuery,
        category: state.marketCategory,
        limit: "18",
      });
      const res = await fetch("/api/market?" + params, { signal: controller.signal });
      const data = await res.json().catch(() => null);
      if (!res.ok) {
        const detail = typeof data?.detail === "string" ? data.detail : t("أعاد الخادم حالة " + res.status + ".", "The server returned status " + res.status + ".");
        throw new Error(detail);
      }
      if (!Array.isArray(data?.cards)) throw new Error(t("لم تتضمن استجابة API قائمة مصادر.", "The API response did not include a source list."));
      if (requestId !== marketRequestId) return;
      grid.replaceChildren();
      if (!data.cards.length) {
        grid.append(el("p", t("لم نعثر على مصادر مطابقة. جرّب بحثًا أو مجموعة أخرى.", "No matching sources. Try another search or collection."), "empty-hint"));
        setMarketStatus(t("مصادر مطابقة", "No matching sources"));
        return;
      }
      setMarketStatus(t("يعرض " + data.cards.length + " من المصادر", "Showing " + data.cards.length + (data.cards.length === 1 ? " source" : " sources")));
      data.cards.forEach((c, idx) => {
        const card = el("article", "", "market-card");
        card.style.setProperty("--stagger", String(Math.min(idx, 10)));
        const top = el("div", "", "market-card-top");
        const inEgypt = (c.regions || []).includes("EGY");
        const tagText = c.publication_type
          || (c.origin === "curated" ? (inEgypt ? t("مؤشر مصري", "Egypt indicator") : t("دليل دولي", "Global evidence")) : t("مرجع", "Reference"));
        top.append(el("span", tagText, "market-tag"), el("span", c.year || c.published || ""));
        const snippet = c.text && c.text.length > 260 ? c.text.slice(0, 260).trim() + "…" : c.text;
        const body = markLanguage(el("p", snippet));
        const heading = markLanguage(el("h3", c.title || t("مصدر غير معنون", "Untitled source")));
        card.append(top, heading, body);
        if (c.application) card.append(markLanguage(el("small", t("دراسة تطبيقية: " + c.application, "Application: " + c.application))));
        else if (c.publisher || c.locator) card.append(el("small", [c.publisher, c.locator].filter(Boolean).join(" · ")));
        if (c.source) {
          const foot = el("div", "", "market-card-foot");
          const a = el("a", "Open source ↗");
          a.href = c.source;
          a.target = "_blank";
          a.rel = "noopener noreferrer";
          foot.append(a);
          card.append(foot);
        }
        grid.append(card);
      });
    } catch (error) {
      if (requestId !== marketRequestId) return;
      const message = error?.name === "AbortError"
        ? t("استغرق الطلب وقتًا طويلًا. تحقق من تشغيل خدمة API المحلية ثم أعد المحاولة.", "The request took too long. Check that the local API service is running, then retry.")
        : error instanceof TypeError
          ? t("تعذر الوصول إلى API المحلي. شغّل خادم التطبيق ثم أعد المحاولة.", "The local API could not be reached. Start the application server and retry.")
          : error.message || t("تحقق من خدمة API المحلية وحاول مرة أخرى.", "Check the local API service and try again.");
      showMarketError(message);
    } finally {
      clearTimeout(timeout);
      if (requestId === marketRequestId) grid.setAttribute("aria-busy", "false");
    }
  }

  $("market-search")?.addEventListener("input", (e) => {
    state.marketQuery = e.target.value.trim();
    clearTimeout(marketDebounce);
    marketDebounce = setTimeout(loadMarket, 240);
  });

  document.querySelectorAll("[data-market-cat]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.marketCategory = btn.dataset.marketCat;
      document.querySelectorAll("[data-market-cat]").forEach((b) => {
        const selected = b === btn;
        b.classList.toggle("active", selected);
        b.setAttribute("aria-pressed", String(selected));
      });
      loadMarket();
    });
  });

  // --- Profile & Manual Financials ---
  function hydrateProfileForms() {
    $("prof-name").value = state.profile.company_name || "";
    $("prof-sector").value = state.profile.sector || "retail_food";
    $("prof-stage").value = state.profile.stage || "early_revenue";
    $("prof-team").value = state.profile.team_size || 8;
    $("prof-year").value = state.profile.founding_year || 2024;
    $("prof-fx").value = state.profile.fx_exposure || "medium";
    $("prof-floor").value = state.profile.cash_floor ?? "";
    $("prof-notes").value = state.profile.notes || "";

    for (const [k, v] of Object.entries(state.manualFinancials)) {
      const inp = $(`mf-${k}`);
      if (inp) inp.value = v;
    }
  }

  $("profile-form")?.addEventListener("submit", (e) => {
    e.preventDefault();
    state.profile = {
      company_name: $("prof-name").value.trim() || "شركتي الناشئة",
      sector: $("prof-sector").value,
      stage: $("prof-stage").value,
      team_size: Number($("prof-team").value || 1),
      founding_year: Number($("prof-year").value || 2024),
      fx_exposure: $("prof-fx").value,
      cash_floor: $("prof-floor").value !== "" ? Number($("prof-floor").value) : null,
      notes: $("prof-notes").value.trim(),
    };
    saveJson(PROFILE_KEY, state.profile);
    window.dispatchEvent(new CustomEvent("esis:profile-saved", { detail: state.profile }));
    refreshDashboard();
    setView("dashboard");
  });

  window.addEventListener("esis:profile-remote", (e) => {
    state.profile = { ...state.profile, ...e.detail };
    saveJson(PROFILE_KEY, state.profile);
    hydrateProfileForms();
    refreshDashboard();
  });

  $("manual-fin-form")?.addEventListener("submit", (e) => {
    e.preventDefault();
    const fields = [
      "sales", "net_profit", "gross_profit", "ebit", "total_assets", "current_assets",
      "total_liabilities", "short_term_liabilities", "equity", "cash_balance",
      "inventory", "receivables", "total_costs", "interest_expense",
    ];
    const next = {};
    for (const f of fields) {
      const val = $(`mf-${f}`)?.value;
      if (val !== undefined && val !== "") next[f] = Number(val);
    }
    state.manualFinancials = next;
    saveJson(MANUAL_KEY, next);
    refreshDashboard();
    setView("dashboard");
  });

  $("mf-clear-btn")?.addEventListener("click", () => {
    clearManualFinancials();
    refreshDashboard();
  });

  function renderDiagnostics(status) {
    const grid = $("diag-grid");
    if (!grid || !status) return;
    grid.replaceChildren();
    const items = [
      ["مزود الـ LLM", `${status.provider} (${status.model})`],
      ["حالة المولّد", status.ready ? "جاهز للرد" : "يحتاج مفتاح API / Ollama"],
      ["سجلات قاعدة المعرفة", fmtNum(status.indexed_records, 0)],
      ["المصادر المفهرسة", fmtNum(status.searchable_sources, 0)],
      ["الكتب المرجعية", fmtNum(status.searchable_books, 0)],
      ["القراءات السنوية (WDI)", fmtNum(status.annual_observations, 0)],
      ["بحث الويب", status.web_search_provider || "off"],
      ["موديل التوقع المالي", "LightGBM 1-Year + SHAP"],
    ];
    for (const [label, val] of items) {
      const tile = el("div", "", "diag-tile");
      tile.append(el("span", label), el("strong", val));
      grid.append(tile);
    }
  }

  window.addEventListener("esis:status-loaded", (e) => renderDiagnostics(e.detail));

  // match the embedded import page to the app
  function styleImportFrame(frame) {
    const doc = frame.contentDocument;
    if (!doc?.head || doc.getElementById("app-frame-style")) return;
    const link = doc.createElement("link");
    link.id = "app-frame-style";
    link.rel = "stylesheet";
    link.href = "/assets/import-frame.css";
    doc.head.append(link);
  }

  const importFrame = $("standalone-import-frame");
  importFrame?.addEventListener("load", () => styleImportFrame(importFrame));
  if (importFrame?.contentDocument?.readyState === "complete") styleImportFrame(importFrame);

  // Init
  hydrateProfileForms();
  toggleSimFields();
  updateSimReady();
  setView(initialViewFromPath(), { push: false });
  refreshDashboard();
})();
