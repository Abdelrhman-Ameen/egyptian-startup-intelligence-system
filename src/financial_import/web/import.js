"use strict";

const $ = (id) => document.getElementById(id);
const api = new URL("api/financial-statements", location.href).pathname;
const embedded = window.parent !== window && new URLSearchParams(location.search).has("finchat");
const maxBatchFiles = 8;
let fields = {};
let analysis = null;
let periodControls = [];
let mappingControls = new Map();
let finalData = null;
let ratioDefinitions = {};
let requestRun = 0;
let embeddedReviewNumber = null;
const t = (ar, en) => window.ESISLocale?.t(ar, en) ?? en;
const ratioLabels = {
  "Net profit / total assets": ["صافي الربح / إجمالي الأصول", "Net profit / total assets"],
  "Total liabilities / total assets": ["إجمالي الالتزامات / إجمالي الأصول", "Total liabilities / total assets"],
  "Working capital / total assets": ["رأس المال العامل / إجمالي الأصول", "Working capital / total assets"],
  "Current assets / current liabilities": ["الأصول المتداولة / الالتزامات المتداولة", "Current assets / current liabilities"],
  "EBIT / total assets": ["EBIT / إجمالي الأصول", "EBIT / total assets"],
  "Sales / total assets": ["المبيعات / إجمالي الأصول", "Sales / total assets"],
  "Equity / total assets": ["حقوق الملكية / إجمالي الأصول", "Equity / total assets"],
  "Net profit / sales": ["صافي الربح / المبيعات", "Net profit / sales"],
  "(Current assets - inventory - receivables) / current liabilities": ["(الأصول المتداولة - المخزون - الذمم المدينة) / الالتزامات المتداولة", "(Current assets - inventory - receivables) / current liabilities"],
  "(Current assets - inventory) / current liabilities": ["(الأصول المتداولة - المخزون) / الالتزامات المتداولة", "(Current assets - inventory) / current liabilities"],
  "Current liabilities / total assets": ["الالتزامات المتداولة / إجمالي الأصول", "Current liabilities / total assets"],
  "Total costs / total sales": ["إجمالي التكاليف / إجمالي المبيعات", "Total costs / total sales"],
  "Sales / current liabilities": ["المبيعات / الالتزامات المتداولة", "Sales / current liabilities"],
};


function node(tag, value = "") {
  const element = document.createElement(tag);
  element.textContent = value;
  return element;
}

function status(id, message, error = false) {
  $(id).textContent = message;
  $(id).classList.toggle("error", error);
}

function localizeWarning(message) {
  const sheetWarning = /^Sheet '(.+)' was identified as a financial statement, but no readable amounts and periods were found\.$/.exec(message);
  if (sheetWarning) return t("تم تحديد الورقة " + sheetWarning[1] + " كقائمة مالية، لكن لم تُعثر على مبالغ وفترات قابلة للقراءة.", message);
  return message;
}

function safeCell(value) {
  return value && typeof value === "object" ? JSON.stringify(value) : String(value ?? "");
}

async function request(path, options = {}, base = api) {
  const response = await fetch(base + path, options);
  const result = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(typeof result?.detail === "string" ? result.detail : "The request failed. Please try again.");
  }
  return result;
}

function choice(select, items) {
  select.replaceChildren(...items.map(([value, label]) => {
    const option = node("option", label);
    option.value = value;
    return option;
  }));
}

function invalidateResult() {
  finalData = null;
  $("results").hidden = true;
  $("reviewed").checked = false;
  status("confirm-status", "");
}

function typeLabel(type) {
  return {
    income_statement: t("قائمة الدخل", "Income statement"),
    balance_sheet: t("الميزانية العمومية", "Balance sheet"),
    cash_flow_statement: t("قائمة التدفقات النقدية", "Cash flow statement"),
  }[type] ?? type;
}

function layoutLabel(layout) {
  return {
    periods_as_rows: t("الفترات في صفوف", "Periods in rows"),
    periods_as_columns: t("الفترات في أعمدة", "Periods in columns"),
    long: t("تنسيق طولي", "Long format"),
  }[layout] ?? layout;
}

function renderPeriods() {
  periodControls = [];
  const body = $("period-review");
  body.replaceChildren();
  for (const statement of analysis.statements) {
    for (const period of statement.periods) {
      const row = node("tr");
      const source = node("td", statement.source_filename + " · " + statement.sheet);
      source.append(node("small", layoutLabel(statement.layout)));
      if (period.metadata_source) source.append(node("small", period.metadata_source));
      row.append(source, node("td", typeLabel(statement.statement_type)));

      const start = document.createElement("input");
      start.type = "date";
      start.value = period.period_start ?? "";
      start.setAttribute("aria-label", t("بداية الفترة لـ " + statement.sheet, "Period start for " + statement.sheet));

      const end = document.createElement("input");
      end.type = "date";
      end.value = period.period_end ?? "";
      end.required = true;
      end.setAttribute("aria-label", t("نهاية الفترة لـ " + statement.sheet, "Period end for " + statement.sheet));

      const basis = document.createElement("input");
      basis.type = "text";
      basis.value = period.basis ?? "";
      basis.placeholder = t("فعلي / متوقع / افتتاحي", "actual / forecast / opening");
      basis.maxLength = 40;
      basis.required = true;
      basis.setAttribute("aria-label", t("أساس الفترة لـ " + statement.sheet, "Period basis for " + statement.sheet));

      const currency = document.createElement("input");
      currency.type = "text";
      currency.value = period.currency ?? $("default-currency").value.trim().toUpperCase();
      currency.dataset.defaulted = period.currency ? "false" : "true";
      currency.maxLength = 3;
      currency.pattern = "[A-Za-z]{3}";
      currency.dir = "ltr";
      currency.required = true;
      currency.setAttribute("aria-label", t("عملة الفترة لـ " + statement.sheet, "Period currency for " + statement.sheet));
      if (currency.dataset.defaulted === "true") {
        currency.className = "assumed-value";
        currency.title = t("قيمة افتراضية — تحقق منها بمقارنتها بالملف المصدر", "Default value — verify against the source file");
      }

      const scale = document.createElement("select");
      choice(scale, [["", "Select a unit"], ["1", "Units"], ["1000", "Thousands"], ["1000000", "Millions"]]);
      scale.value = period.scale ? String(period.scale) : $("default-scale").value;
      scale.dataset.defaulted = period.scale ? "false" : "true";
      scale.required = true;
      scale.setAttribute("aria-label", t("معامل الوحدة لـ " + statement.sheet, "Unit multiplier for " + statement.sheet));
      if (scale.dataset.defaulted === "true") {
        scale.className = "assumed-value";
        scale.title = t("قيمة افتراضية — تحقق منها بمقارنتها بالملف المصدر", "Default value — verify against the source file");
      }

      for (const control of [start, end, basis, currency, scale]) {
        const cell = node("td");
        cell.append(control);
        row.append(cell);
        control.addEventListener("input", () => {
          if (control === currency || control === scale) clearDefaultMarker(control);
          invalidateResult();
        });
        control.addEventListener("change", () => {
          if (control === currency || control === scale) clearDefaultMarker(control);
          invalidateResult();
        });
      }
      periodControls.push({id: period.id, start, end, basis, currency, scale});
      body.append(row);
    }
  }
}

function clearDefaultMarker(control) {
  control.dataset.defaulted = "false";
  control.classList.remove("assumed-value");
  control.removeAttribute("title");
}

function renderMappings() {
  mappingControls = new Map();
  const container = $("mapping-review");
  container.replaceChildren();
  for (const statement of analysis.statements) {
    const details = document.createElement("details");
    details.open = true;
    const summary = node("summary", t(statement.source_filename + " · " + statement.sheet + " — " + typeLabel(statement.statement_type) + " (" + statement.items.length + " بند)", statement.source_filename + " · " + statement.sheet + " — " + typeLabel(statement.statement_type) + " (" + statement.items.length + " items)"));
    details.append(summary);
    const scroll = node("div");
    scroll.className = "scroll mapping-scroll";
    const table = node("table");
    const thead = node("thead");
    const headings = node("tr");
    for (const label of [t("البند في الملف المصدر", "Source line item"), t("القيم والفترات", "Values and periods"), t("اقتراح النموذج", "Model suggestion"), t("البند الموحد", "Standardized item")]) headings.append(node("th", label));
    thead.append(headings);
    table.append(thead);
    const body = node("tbody");
    for (const item of statement.items) {
      const row = node("tr");
      row.append(node("td", item.label));
      const valuesCell = node("td", String(item.values.length));
      const samples = item.values.slice(0, 3).map((value) => `${value.amount ?? t("القيمة الحسابية غير متاحة", "Formula value unavailable")} (${value.source_cell})`).join(", ");
      if (samples) valuesCell.append(node("small", samples));
      row.append(valuesCell);
      const suggestions = item.suggestions ?? [];
      const suggestionCell = node("td");
      if (suggestions.length) {
        const first = suggestions[0];
        const score = `${Math.round(first.score * 100)}%`;
        const method = first.method === "exact_alias" ? t("مطابقة اسم دقيقة", "Exact name match") : first.method === "embedding" ? "multilingual-e5-small" : t("تشابه نصي", "Text similarity");
        suggestionCell.append(node("span", `${fields[first.field]?.label ?? first.field} · ${score}`), node("small", method));
      } else {
        suggestionCell.textContent = t("لا يوجد اقتراح واضح. اختر بندًا يدويًا أو تخط هذا السطر.", "No clear suggestion. Choose an item manually or skip this line.");
      }
      row.append(suggestionCell);

      const selector = document.createElement("select");
      selector.setAttribute("aria-label", t("اربط " + item.label, "Map " + item.label));
      choice(selector, [["", t("تخط البند", "Skip item")], ...Object.entries(fields).map(([key, spec]) => [key, spec.label])]);
      const exact = suggestions.filter((candidate) => candidate.method === "exact_alias");
      if (exact.length === 1) selector.value = exact[0].field;
      selector.addEventListener("change", invalidateResult);
      mappingControls.set(item.id, selector);
      const mapCell = node("td");
      mapCell.append(selector);
      row.append(mapCell);
      body.append(row);
    }
    table.append(body);
    scroll.append(table);
    details.append(scroll);
    container.append(details);
  }
}

function renderReview() {
  $("review").hidden = false;
  const periodsCount = analysis.statements.reduce((total, item) => total + item.periods.length, 0);
  const lineCount = analysis.statements.reduce((total, item) => total + item.items.length, 0);
  $("analysis-summary").textContent = t("تم تحليل " + analysis.files.length + " ملفات، واكتشاف " + analysis.statements.length + " قوائم مالية و" + periodsCount + " فترات، وتحديد " + lineCount + " بندًا للمراجعة.", "Analyzed " + analysis.files.length + " files, detected " + analysis.statements.length + " financial statements and " + periodsCount + " statement-period entries, and found " + lineCount + " line items for review.");
  $("company-name").value = analysis.company ?? "";
  const models = analysis.models;
  const e5Available = models.length > 0 && models.every((model) => model.available);
  status("model-status", e5Available
    ? t("اقتراحات الربط تستخدم multilingual-e5-small محليًا. راجع كل اقتراح قبل الاعتماد.", "Mapping suggestions use multilingual-e5-small locally. Review each suggestion before confirming.")
    : t("موديل multilingual-e5-small غير متاح في هذه البيئة. تظهر المطابقات المعروفة واقتراحات التشابه النصي، ويمكنك ربط البنود يدويًا.", "multilingual-e5-small is unavailable in this environment. Known-name matches and text-similarity suggestions are shown; you can also map items manually."));
  $("analysis-warnings").textContent = analysis.warnings.map(localizeWarning).join(" ");
  $("ignored-details").hidden = !analysis.ignored_sheets.length;
  $("ignored-summary").textContent = t("تم تجاهل أوراق غير مالية (" + analysis.ignored_sheets.length + ")", "Ignored non-financial sheets (" + analysis.ignored_sheets.length + ")");
  $("ignored-sheets").textContent = analysis.ignored_sheets.join(" · ");
  renderPeriods();
  renderMappings();
  invalidateResult();
}

$("file").addEventListener("change", () => {
  requestRun++;
  $("separator-control").hidden = !Array.from($("file").files).some((file) => /\.csv$/i.test(file.name));
  $("review").hidden = true;
  $("results").hidden = true;
  status("upload-status", "");
});

$("upload-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const files = Array.from($("file").files);
  if (!files.length) return;
  if (files.length > maxBatchFiles) {
    status("upload-status", t("ارفع " + maxBatchFiles + " ملفات أو أقل في الدفعة الواحدة.", "Upload no more than " + maxBatchFiles + " files in one batch."), true);
    return;
  }
  const invalid = files.find((file) => !/\.(xlsx|csv)$/i.test(file.name) || file.size > 2 * 1024 * 1024);
  if (invalid) {
    status("upload-status", t("يجب أن يكون الملف " + invalid.name + " بصيغة XLSX أو CSV وألا يتجاوز 2 ميجابايت.", "The file " + invalid.name + " must be XLSX or CSV and no larger than 2 MB."), true);
    return;
  }
  const run = ++requestRun;
  $("preview-button").disabled = true;
  $("review").hidden = true;
  $("results").hidden = true;
  status("upload-status", t("جارٍ تحليل " + files.length + " ملفات...", "Analyzing " + files.length + " files..."));
  try {
    if (!Object.keys(fields).length) fields = await request("/fields");
    const statements = [];
    const warnings = [];
    const ignoredSheets = [];
    const models = [];
    const companies = new Set();
    for (let index = 0; index < files.length; index++) {
      if (run !== requestRun) return;
      const file = files[index];
      const format = file.name.split(".").at(-1).toLowerCase();
      const query = new URLSearchParams({format, filename: file.name});
      if (format === "csv" && $("separator").value) query.set("separator", $("separator").value);
      status("upload-status", t("جارٍ تحليل الملف " + (index + 1) + " من " + files.length + ": " + file.name, "Analyzing file " + (index + 1) + " of " + files.length + ": " + file.name));
      const result = await request("/prepare?" + query, {
        method: "POST", headers: {"Content-Type": "application/octet-stream"}, body: file,
      });
      companies.add(result.company);
      models.push(result.model);
      warnings.push(...(result.warnings ?? []));
      ignoredSheets.push(...(result.ignored_sheets ?? []).map((name) => `${file.name} · ${name}`));
      for (const statement of result.statements) {
        statement.source_filename = file.name;
        statements.push(statement);
      }
    }
    if (run !== requestRun) return;
    analysis = {
      company: companies.size === 1 ? [...companies][0] : "",
      detected_companies: [...companies],
      files: files.map((file) => file.name),
      statements,
      models,
      warnings,
      ignored_sheets: ignoredSheets,
    };
    renderReview();
    if (companies.size > 1) {
      status("analysis-warnings", t("يبدو أن الملفات تحتوي على أسماء شركات مختلفة (" + [...companies].join(", ") + "). أدخل اسمًا موحدًا فقط إذا كانت الملفات تخص الشركة نفسها؛ وإلا فحلل كل شركة على حدة.", "The files appear to contain different company names (" + [...companies].join(", ") + "). Enter one company name only if all files belong to the same company; otherwise analyze each company separately."), true);
    }
    status("upload-status", t("اكتمل التحليل. راجع الفترات والربط ثم اعتمد النتيجة.", "Analysis complete. Review periods and mappings, then confirm the result."));
  } catch (error) {
    if (run === requestRun) status("upload-status", error.message, true);
  } finally {
    if (run === requestRun) $("preview-button").disabled = false;
  }
});

$("apply-defaults").addEventListener("click", () => {
  const currency = $("default-currency").value.trim().toUpperCase();
  const scale = $("default-scale").value;
  for (const period of periodControls) {
    if (!period.currency.value.trim() || period.currency.dataset.defaulted === "true") {
      period.currency.value = currency;
      period.currency.dataset.defaulted = "true";
      period.currency.classList.add("assumed-value");
      period.currency.title = t("قيمة افتراضية — تحقق منها بمقارنتها بالملف المصدر", "Default value — verify against the source file");
    }
    if (!period.scale.value || period.scale.dataset.defaulted === "true") {
      period.scale.value = scale;
      period.scale.dataset.defaulted = "true";
      period.scale.classList.add("assumed-value");
      period.scale.title = t("قيمة افتراضية — تحقق منها بمقارنتها بالملف المصدر", "Default value — verify against the source file");
    }
  }
  $("reviewed").checked = false;
  invalidateResult();
  status("confirm-status", t("تم تحديث العملات والوحدات غير المكتشفة بالقيم الافتراضية. تحقق منها قبل الاعتماد.", "Undetected currency and unit values were updated from the defaults. Verify them before confirming."));
});

$("company-name").addEventListener("input", invalidateResult);
$("default-currency").addEventListener("input", invalidateResult);
$("default-scale").addEventListener("change", invalidateResult);

function renderDataframe(result) {
  finalData = result.dataframe;
  ratioDefinitions = result.ratio_definitions ?? {};
  const columns = finalData.columns;
  const head = node("tr");
  const ratioKeys = new Set(Object.keys(ratioDefinitions));
  for (const column of columns) {
    const label = ratioKeys.has(column) ? column + " · " + t(...(ratioLabels[ratioDefinitions[column]] ?? [ratioDefinitions[column], ratioDefinitions[column]])) : (fields[column]?.label ?? column);
    head.append(node("th", label));
  }
  $("result-head").replaceChildren(head);
  const body = node("tbody");
  for (const record of finalData.data) {
    const row = node("tr");
    for (const column of columns) {
      let value = record[column];
      if (column === "missing_inputs" && value && typeof value === "object") {
        value = Object.entries(value).map(([ratio, issue]) => {
          const missing = (issue.fields ?? []).map((field) => fields[field]?.label ?? field);
          const parts = [];
          if (missing.length) parts.push(t("بنود ناقصة: " + missing.join(", "), "Missing: " + missing.join(", ")));
          if (issue.zero_denominator) parts.push(t("مقام يساوي صفرًا: " + (fields[issue.zero_denominator]?.label ?? issue.zero_denominator), "Zero denominator: " + (fields[issue.zero_denominator]?.label ?? issue.zero_denominator)));
          if (issue.period_alignment) parts.push(t("الفترات غير متطابقة", "Periods do not align"));
          return ratio + ": " + parts.join("; ");
        }).join(" | ");
      } else if (column === "warnings" && Array.isArray(value)) {
        value = value.join(" | ");
      } else if (value && typeof value === "object") {
        value = JSON.stringify(value, null, 0);
      }
      const cell = node("td", value === null || value === undefined || value === "" ? "—" : String(value));
      if (ratioKeys.has(column)) cell.className = "number";
      row.append(cell);
    }
    body.append(row);
  }
  $("result-body").replaceWith(body);
  body.id = "result-body";
  $("results").hidden = false;
  $("result-summary").textContent = t("تم إنشاء " + finalData.data.length + " صفًا و" + columns.length + " عمودًا، تشمل البنود المالية الموحدة ونسب بولندا الـ13 وتوضيحات النسب التي تعذر حسابها.", "Created " + finalData.data.length + " rows and " + columns.length + " columns, including standardized financial items, all 13 Poland ratios, and explanations for ratios that could not be calculated.");
}

$("confirm-button").addEventListener("click", async () => {
  finalData = null;
  $("results").hidden = true;
  if (!analysis) return;
  if (!$("reviewed").checked) {
    status("confirm-status", t("راجع البيانات وحدد مربع التأكيد قبل إنشاء مجموعة البيانات.", "Review the data and check the confirmation box before generating the dataset."), true);
    return;
  }
  const periodPayload = {};
  for (const item of periodControls) {
    if (!item.end.value || !item.basis.value.trim() || !/^[A-Za-z]{3}$/.test(item.currency.value.trim()) || !item.scale.value) {
      status("confirm-status", t("أكمل تاريخ نهاية الفترة والأساس والعملة ومعامل الوحدة لكل سجل.", "Complete the period end date, basis, currency, and unit multiplier for every entry."), true);
      return;
    }
    periodPayload[item.id] = {
      period_start: item.start.value || null,
      period_end: item.end.value,
      basis: item.basis.value.trim(),
      currency: item.currency.value.trim().toUpperCase(),
      scale: Number(item.scale.value),
    };
  }
  const body = {
    analysis,
    periods: periodPayload,
    mappings: Object.fromEntries([...mappingControls].map(([id, select]) => [id, select.value])),
    reviewed: true,
  };
  body.analysis.company = $("company-name").value.trim();
  if (!body.analysis.company) {
    status("confirm-status", t("أدخل اسم الشركة قبل توحيد البيانات.", "Enter a company name before standardizing the data."), true);
    return;
  }
  const button = $("confirm-button");
  button.disabled = true;
  const reviewSnapshot = JSON.stringify(body);
  const reviewNumber = embeddedReviewNumber;
  try {
    const result = await request(embedded ? "/confirm" : "/confirm-workbook", {
      method: "POST", headers: {"Content-Type": "application/json"}, body: reviewSnapshot,
    }, embedded ? "/api/simulation/workbook" : api);
    const stillReviewed = $("reviewed").checked && reviewSnapshot === JSON.stringify({
      analysis,
      periods: Object.fromEntries(periodControls.map((item) => [item.id, {
        period_start: item.start.value || null,
        period_end: item.end.value,
        basis: item.basis.value.trim(),
        currency: item.currency.value.trim().toUpperCase(),
        scale: Number(item.scale.value),
      }])),
      mappings: Object.fromEntries([...mappingControls].map(([id, select]) => [id, select.value])),
      reviewed: true,
    });
    if (!stillReviewed) return;
    if (embedded) {
      window.parent.postMessage({type: "finchat-workbook-confirmed", number: reviewNumber, statements: result.statements}, location.origin);
      return;
    }
    renderDataframe(result);
    status("confirm-status", t("اكتمل التوحيد وحُسبت النسب المتاحة.", "Standardization is complete. Available ratios have been calculated."));
    if (window.parent !== window) {
      window.parent.postMessage({type: "esis-import-dataframe", company: body.analysis.company, result}, location.origin);
    }
  } catch (error) {
    status("confirm-status", error.message, true);
  } finally {
    button.disabled = false;
  }
});

function csvCell(value) {
  let text = value && typeof value === "object" ? JSON.stringify(value) : String(value ?? "");
  if (/^[\t\r ]*[=+@]/.test(text) || (/^[\t\r ]*-/.test(text) && Number.isNaN(Number(text)))) text = "'" + text;
  return `"${text.replaceAll('"', '""')}"`;
}

$("download-button").addEventListener("click", () => {
  if (!finalData) return;
  const lines = [finalData.columns.map(csvCell).join(",")];
  for (const row of finalData.data) lines.push(finalData.columns.map((column) => csvCell(row[column])).join(","));
  const blob = new Blob(["\ufeff" + lines.join("\r\n")], {type: "text/csv;charset=utf-8"});
  const url = URL.createObjectURL(blob);
  const link = node("a");
  link.href = url;
  link.download = "standardized_financial_statements.csv";
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

const fieldRequest = request("/fields").then((result) => { fields = result; });
fieldRequest.catch((error) => status(embedded ? "confirm-status" : "upload-status", error.message, true));
if (embedded) {
  document.querySelector(".masthead").hidden = true;
  $("upload-panel").hidden = true;
  $("confirm-button").textContent = "Use reviewed data in FinChat";
  window.addEventListener("message", async (event) => {
    if (event.origin !== location.origin || event.source !== window.parent || event.data?.type !== "finchat-workbook-review") return;
    const upload = event.data.review;
    await fieldRequest.catch(() => {});
    embeddedReviewNumber = event.data.number;
    for (const statement of upload.statements) statement.source_filename = upload.filename;
    analysis = {...upload, files: [upload.filename], models: [upload.model]};
    renderReview();
  });
}
