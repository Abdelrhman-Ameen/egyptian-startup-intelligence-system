"use strict";

const byId = (id) => document.getElementById(id);
const t = (ar, en) => window.ESISLocale?.t(ar, en) ?? en;
const question = byId("question");
const workbookAdd = byId("workbook-add");
const workbookInput = byId("workbook-input");
const workbookChip = byId("workbook-chip");
const workbookStatus = byId("workbook-status");
const workbookClear = byId("workbook-clear");
const workbookTypes = {xlsx: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", csv: "text/csv"};
const reviewButton = byId("workbook-review-open");
const reviewDialog = byId("workbook-review-dialog");
const reviewFrame = byId("workbook-review-frame");
const timeline = byId("timeline");
const sourcesPanel = byId("sources");
const sourceToggle = byId("source-toggle");
const compact = matchMedia("(max-width: 800px)");
const chatEvents = "application/x-ndjson";
const searchMessages = {
  knowledge_base: "بدور على مصادر في قاعدة المعرفة…",
  web: "بدور على مصادر للسؤال على النت…",
};
let previous = [];
let pendingClarification = "";
let current = null;
let workbookRequest = null;
let simulation = null;
let workbookReview = null;
let reviewNumber = 0;

function readyWorkbook(name, book, {silent = false} = {}) {
  simulation = book;
  workbookReview = null;
  previous = [];
  pendingClarification = "";
  reviewButton.hidden = true;
  workbookChip.hidden = false;
  workbookChip.dataset.state = "ready";
  workbookStatus.replaceChildren("جاهز للمحاكاة · ", element("bdi", name));
  reviewDialog.close();
  reviewFrame.removeAttribute("src");
  enableSend();
  if (!silent) {
    window.dispatchEvent(new CustomEvent("esis:workbook-changed", {detail: {name, simulation: book}}));
  }
}

function clearWorkbook({silent = false} = {}) {
  workbookRequest?.abort();
  workbookRequest = null;
  workbookReview = null;
  reviewButton.hidden = true;
  reviewDialog.close();
  reviewFrame.removeAttribute("src");
  if (simulation) {
    previous = [];
    pendingClarification = "";
  }
  simulation = null;
  workbookInput.value = "";
  workbookChip.hidden = true;
  workbookStatus.replaceChildren();
  if (!silent) {
    window.dispatchEvent(new CustomEvent("esis:workbook-changed", {detail: {name: "", simulation: null}}));
  }
}

function showConversation(exchanges) {
  current?.abort();
  current = null;
  byId("messages").replaceChildren();
  sourceCards([], []);
  showSources(false);
  byId("welcome").hidden = exchanges.length > 0;
  for (const exchange of exchanges) {
    addMessage(exchange.question, "ask");
    showAnswer(exchange.answer, addMessage("", "pending"));
  }
  const context = exchanges.at(-1)?.answer.context_update;
  previous = context?.previous_questions ?? exchanges.slice(-3).map((exchange) => exchange.question);
  pendingClarification = context?.pending_clarification ?? "";
  enableSend();
}

window.ESIS_CHAT = {
  setWorkbook: (name, book) => readyWorkbook(name, book, {silent: true}),
  clearWorkbook: () => clearWorkbook({silent: true}),
  getWorkbook: () => simulation,
  showConversation,
};

async function attachWorkbook() {
  const file = workbookInput.files[0];
  if (!file || current) return;
  clearWorkbook();
  workbookChip.hidden = false;
  const format = file.name.toLowerCase().match(/\.(xlsx|csv)$/)?.[1];
  if (!format) {
    workbookChip.dataset.state = "error";
    workbookStatus.textContent = "الملفات المدعومة Excel بصيغة ‎.xlsx‎ وCSV بصيغة ‎.csv‎.";
    enableSend();
    return;
  }

  const request = new AbortController();
  workbookRequest = request;
  enableSend();
  workbookChip.dataset.state = "loading";
  workbookStatus.textContent = "بقرأ الملف…";
  try {
    const query = new URLSearchParams({format, filename: file.name});
    const response = await fetch("/api/simulation/workbook?" + query, {
      method: "POST",
      body: file,
      headers: {"Content-Type": workbookTypes[format]},
      signal: request.signal,
    });
    const result = await response.json();
    if (workbookRequest !== request) return;
    if (!response.ok) throw new Error(result.detail || "الملف ما اتقراش.");
    if (result.review) {
      workbookReview = {number: ++reviewNumber, name: file.name, data: result.review, simulation: result.simulation};
      workbookChip.dataset.state = "review";
      workbookStatus.replaceChildren("مستني مراجعة البنود · ", element("bdi", file.name));
      reviewButton.hidden = false;
      openWorkbookReview();
    } else {
      readyWorkbook(file.name, result.simulation);
    }
  } catch (error) {
    if (workbookRequest !== request) return;
    workbookChip.dataset.state = "error";
    workbookStatus.textContent = error instanceof TypeError ? "الاتصال بالسيرفر اتقطع. جرّب تاني." : error.message;
  } finally {
    if (workbookRequest === request) {
      workbookRequest = null;
      enableSend();
    }
  }
}

function openWorkbookReview() {
  if (!workbookReview || reviewDialog.open) return;
  if (!reviewFrame.hasAttribute("src")) reviewFrame.src = "/financial-import/?finchat";
  reviewDialog.showModal();
}

reviewButton.addEventListener("click", openWorkbookReview);
reviewFrame.addEventListener("load", () => {
  if (workbookReview && reviewFrame.hasAttribute("src")) {
    reviewFrame.contentWindow.postMessage({type: "finchat-workbook-review", number: workbookReview.number,
                                           review: workbookReview.data}, location.origin);
  }
});
window.addEventListener("message", (event) => {
  const result = event.data;
  if (event.origin !== location.origin || event.source !== reviewFrame.contentWindow || !workbookReview ||
      result?.type !== "finchat-workbook-confirmed" || result.number !== workbookReview.number ||
      !Array.isArray(result.statements)) return;
  readyWorkbook(workbookReview.name, {...workbookReview.simulation, statements: result.statements});
  question.focus();
});

function element(tag, text = "", className = "") {
  const item = document.createElement(tag);
  item.textContent = text;
  if (className) item.className = className;
  return item;
}

function link(label, url) {
  const parsed = new URL(url);
  if (parsed.protocol !== "https:") return element("span", label);
  const item = element("a", label);
  item.href = parsed.href;
  item.target = "_blank";
  item.rel = "noopener noreferrer";
  return item;
}

function showSources(open) {
  sourcesPanel.toggleAttribute("data-open", open);
  sourceToggle.setAttribute("aria-expanded", String(open));
}

sourceToggle.addEventListener("click", () => {
  const open = !sourcesPanel.hasAttribute("data-open");
  showSources(open);
  if (open) {
    byId("source-close").focus({preventScroll: true});
    sourcesPanel.scrollIntoView({block: "nearest"});
  }
});

byId("source-close").addEventListener("click", () => {
  showSources(false);
  sourceToggle.focus();
});

function sourceCards(sources, references, active) {
  const records = sources.length ? sources : references;
  const region = byId("source-list");
  byId("empty-sources").hidden = records.length > 0;
  const count = byId("source-count");
  count.hidden = !records.length;
  count.textContent = sources.length ? String(records.length) : "مراجع مرتبطة";
  const mobileCount = byId("mobile-source-count");
  mobileCount.hidden = !records.length;
  mobileCount.textContent = String(records.length);
  region.replaceChildren(...records.map((source) => {
    const card = element("details", "", sources.length ? "source-card" : "source-card reference");
    card.open = source.number === active;
    const summary = element("summary");
    if (sources.length) {
      const number = element("span", String(source.number), "source-number");
      number.dir = "ltr";
      summary.append(number);
    }
    const title = element("span", source.title);
    title.dir = "auto";
    summary.append(title);
    card.append(summary);
    const detail = element("div", "", "source-detail");
    const metadata = [source.authors.join("، "), source.publisher, source.published, source.locator].filter(Boolean);
    const details = element("small", metadata.join(" · "));
    details.dir = "auto";
    detail.append(details);
    const excerpt = element("p", source.excerpt);
    excerpt.dir = "auto";
    detail.append(excerpt);
    if (source.url) detail.append(link("افتح المصدر", source.url));
    if (source.license) {
      detail.append(link("رخصة المصدر", source.license));
      detail.append(element("small", [source.rights_holder, source.modifications].filter(Boolean).join(" · ")));
    }
    card.append(detail);
    return card;
  }));
  if (active) {
    if (compact.matches) showSources(true);
    const opened = region.querySelector("details[open]");
    if (opened) {
      const header = opened.querySelector("summary");
      header.focus({preventScroll: true});
      opened.scrollIntoView({block: "nearest"});
    }
  }
}

function addMessage(text, style) {
  const message = element("article", text, "message " + style);
  if (text) message.dir = "auto";
  byId("messages").append(message);
  timeline.scrollTop = timeline.scrollHeight;
  return message;
}

function showAnswer(result, placeholder) {
  placeholder.removeAttribute("role");
  placeholder.className = "message answer";
  placeholder.replaceChildren();
  const routeLabels = {
    prediction: "تحليل المخاطر ML + SHAP",
    prediction_and_retrieval: "دمج ML + SHAP + بحث السوق (RAG)",
    simulation: "محاكاة التدفقات النقدية",
    simulation_and_retrieval: "دمج المحاكاة + بحث السوق (RAG)",
    features: "النسب والمؤشرات المالية",
    statement: "قراءة القوائم المالية",
    retrieval: "بحث قاعدة المعرفة (RAG)",
    historical_indicator: "مؤشر اقتصادي مؤرخ",
    web_search: "بحث ويب موثق",
  };
  if (routeLabels[result.route]) {
    placeholder.append(element("span", routeLabels[result.route], "route-badge"));
  }
  for (const block of result.blocks) {
    const numbers = new Set(block.citations);
    const text = block.text.replace(/\s*\[\s*(\d+)\s*\]/g, (marker, number) =>
      numbers.has(Number(number)) ? "" : marker
    ).trim();
    const paragraph = element("p", text, "answer-block");
    paragraph.dir = "auto";
    for (const number of numbers) {
      const button = element("button", String(number), "citation");
      button.type = "button";
      button.setAttribute("aria-label", "عرض المصدر " + number);
      button.addEventListener("click", () => sourceCards(result.sources, result.references, number));
      paragraph.append(button);
    }
    placeholder.append(paragraph);
  }
  if (result.prediction_result?.prediction?.available) {
    const p = result.prediction_result.prediction;
    const s = result.prediction_result.survival;
    const g = result.prediction_result.growth;
    const card = element("div", "", "inline-pred-card");
    card.append(element("span", t("احتمال التعثر: " + p.probability_pct + "% (" + p.risk_label_ar + ")", "Distress risk: " + p.probability_pct + "% (" + (p.risk_label_en || p.risk_label_ar) + ")")));
    if (s?.available) card.append(element("span", t("السيولة: " + s.score + "/100", "Liquidity: " + s.score + "/100")));
    if (g?.available) card.append(element("span", t("النمو: " + g.score + "/100", "Growth: " + g.score + "/100")));
    placeholder.append(card);
  }
  if (result.limitations) {
    const limit = element("p", result.limitations, "limit");
    limit.dir = "auto";
    placeholder.append(limit);
  }
  sourceCards(result.sources, result.references);
  timeline.scrollTop = timeline.scrollHeight;
}

function enableSend() {
  byId("send").disabled = current !== null || workbookRequest !== null || workbookReview !== null || !question.value.trim();
  workbookAdd.disabled = workbookClear.disabled = current !== null;
  const counter = byId("length");
  counter.hidden = question.value.length < question.maxLength - 150;
  counter.textContent = `${question.value.length} / ${question.maxLength}`;
}

async function readChatResponse(response, onSearch) {
  if (!response.headers.get("Content-Type")?.startsWith(chatEvents) || !response.body) {
    const result = await response.json();
    if (!response.ok) throw new Error(result.error?.message || result.detail || "الطلب ماكملش.");
    return result;
  }

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let pendingLine = "";
  try {
    while (true) {
      const {value, done} = await reader.read();
      if (done) throw new Error("الرد ماكملش. جرّب تاني.");
      const lines = (pendingLine + value).split("\n");
      pendingLine = lines.pop();
      for (const line of lines) {
        if (!line) continue;
        const event = JSON.parse(line);
        if (event.type === "search") onSearch(event.source);
        if (event.type === "result") {
          if (event.http_status >= 400) {
            throw new Error(event.data.error?.message || event.data.detail || "الطلب ماكملش.");
          }
          return event.data;
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}

async function send(event) {
  event.preventDefault();
  const text = question.value.trim();
  if (!text || current || workbookRequest || workbookReview) return;
  const request = new AbortController();
  current = request;
  const context = previous.slice(-3);
  question.value = "";
  enableSend();
  byId("welcome").hidden = true;
  addMessage(text, "ask");
  const placeholder = addMessage("بجهّز الرد…", "pending");
  placeholder.setAttribute("role", "status");
  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: {"Content-Type": "application/json", Accept: chatEvents},
      body: JSON.stringify({question: text, previous_questions: context, pending_clarification: pendingClarification,
                            ...(simulation ? {simulation} : {})}),
      signal: request.signal,
    });
    const result = await readChatResponse(response, (source) => {
      if (request === current && searchMessages[source]) placeholder.textContent = searchMessages[source];
    });
    if (request !== current) return;
    if (result.context_update) {
      previous = result.context_update.previous_questions;
      pendingClarification = result.context_update.pending_clarification;
    } else if (result.route !== "conversation") {
      previous = [...context, text].slice(-3);
    }
    showAnswer(result, placeholder);
    window.dispatchEvent(new CustomEvent("esis:chat-answered", {detail: {question: text, result}}));
  } catch (error) {
    if (request !== current || error.name === "AbortError") return;
    placeholder.className = "message error";
    placeholder.removeAttribute("role");
    placeholder.textContent = error instanceof TypeError ? "الاتصال بالسيرفر اتقطع. جرّب تاني." : error.message;
    if (!question.value.trim()) question.value = text;
  } finally {
    if (request === current) {
      current = null;
      enableSend();
      question.focus({preventScroll: true});
    }
  }
}

byId("ask").addEventListener("submit", send);
workbookAdd.addEventListener("click", () => workbookInput.click());
workbookInput.addEventListener("change", attachWorkbook);
workbookClear.addEventListener("click", () => {
  clearWorkbook();
  enableSend();
  workbookAdd.focus();
});
question.addEventListener("input", enableSend);
question.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    if (!byId("send").disabled) byId("ask").requestSubmit();
  }
});

document.querySelectorAll(".suggestion").forEach((button) => {
  button.addEventListener("click", () => {
    question.value = button.querySelector(".suggestion-text").textContent.trim();
    enableSend();
    question.focus();
  });
});

byId("reset").addEventListener("click", () => {
  current?.abort();
  current = null;
  clearWorkbook();
  previous = [];
  pendingClarification = "";
  question.value = "";
  byId("messages").replaceChildren();
  byId("welcome").hidden = false;
  sourceCards([], []);
  showSources(false);
  enableSend();
  question.focus();
});

byId("workbook-review-close")?.addEventListener("click", () => reviewDialog.close());

enableSend();
fetch("/api/status")
  .then((response) => {
    if (!response.ok) throw new Error();
    return response.json();
  })
  .then((status) => {
    window.ESIS_STATUS = status;
    window.dispatchEvent(new CustomEvent("esis:status-loaded", {detail: status}));
    const availability = byId("availability");
    const text = byId("availability-text");
    availability.title = status.model;
    if (status.provider === "ollama") {
      text.textContent = status.ready ? "شغّال محليًا" : "الموديل المحلي مش متاح";
    } else {
      text.textContent = status.ready ? "Gemini · جاهز" : "مفتاح Gemini محتاج إعداد";
    }
    availability.dataset.state = status.ready ? "ready" : "issue";
  })
  .catch(() => {
    byId("availability-text").textContent = "تعذر الاتصال بالسيرفر";
    byId("availability").dataset.state = "issue";
  });
