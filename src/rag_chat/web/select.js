"use strict";

(() => {
  const proto = HTMLSelectElement.prototype;
  const valueDesc = Object.getOwnPropertyDescriptor(proto, "value");
  const indexDesc = Object.getOwnPropertyDescriptor(proto, "selectedIndex");
  const chevron = '<svg class="select-chevron" viewBox="0 0 24 24" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>';
  let current = null;

  function enhance(select) {
    if (select.closest(".select") || select.multiple || select.size > 1) return;

    const wrap = document.createElement("div");
    wrap.className = "select";
    const button = document.createElement("button");
    button.type = "button";
    button.className = "select-button";
    button.setAttribute("aria-haspopup", "listbox");
    button.setAttribute("aria-expanded", "false");
    button.innerHTML = `<span class="select-value"></span>${chevron}`;
    const value = button.firstElementChild;
    const list = document.createElement("div");
    list.className = "select-list";
    list.setAttribute("role", "listbox");
    list.hidden = true;

    select.before(wrap);
    wrap.append(button, select, list);
    select.classList.add("select-native");
    select.tabIndex = -1;
    if (select.id) list.id = `${select.id}-list`;
    button.setAttribute("aria-controls", list.id || "");

    const state = { select, wrap, button, list, active: -1 };

    function refresh() {
      const option = select.options[select.selectedIndex];
      value.textContent = option ? option.textContent : "";
      value.dataset.placeholder = String(!option || option.value === "");
      button.disabled = select.disabled;
      wrap.hidden = select.hidden;
      const label = select.getAttribute("aria-label");
      if (label) button.setAttribute("aria-label", label);
      if (!list.hidden) build(state);
    }
    state.refresh = refresh;

    for (const [key, desc] of [["value", valueDesc], ["selectedIndex", indexDesc]]) {
      Object.defineProperty(select, key, {
        configurable: true,
        get() { return desc.get.call(this); },
        set(next) { desc.set.call(this, next); refresh(); },
      });
    }

    select.addEventListener("change", refresh);
    new MutationObserver(refresh).observe(select, {
      childList: true,
      subtree: true,
      characterData: true,
      attributes: true,
      attributeFilter: ["hidden", "disabled", "aria-label", "selected", "label"],
    });

    button.addEventListener("click", () => (list.hidden ? openList(state) : closeList()));
    button.addEventListener("keydown", (event) => onKey(state, event));
    list.addEventListener("mousedown", (event) => event.preventDefault());
    list.addEventListener("click", (event) => {
      const item = event.target.closest(".select-option");
      if (item && item.getAttribute("aria-disabled") !== "true") choose(state, Number(item.dataset.index));
    });
    list.addEventListener("mousemove", (event) => {
      const item = event.target.closest(".select-option");
      if (item) setActive(state, Number(item.dataset.index));
    });
    refresh();
  }

  function build(state) {
    const { select, list } = state;
    list.replaceChildren();
    let group = null;
    Array.from(select.options).forEach((option, index) => {
      if (skip(option)) return;
      const parent = option.parentElement;
      if (parent.tagName === "OPTGROUP" && parent !== group) {
        group = parent;
        const head = document.createElement("div");
        head.className = "select-group";
        head.textContent = parent.label;
        list.append(head);
      }
      const item = document.createElement("div");
      item.className = "select-option";
      item.setAttribute("role", "option");
      item.id = `${list.id || "select"}-${index}`;
      item.dataset.index = String(index);
      item.textContent = option.textContent;
      item.setAttribute("aria-selected", String(index === select.selectedIndex));
      list.append(item);
    });
    setActive(state, state.active);
  }

  function skip(option) {
    return option.hidden || option.disabled;
  }

  function place(state) {
    const { button, list } = state;
    const rect = button.getBoundingClientRect();
    const view = document.documentElement.clientWidth;
    const width = Math.min(Math.max(rect.width, 180), view - 16);
    const rtl = getComputedStyle(button).direction === "rtl";
    list.dir = rtl ? "rtl" : "ltr";
    list.style.width = `${width}px`;
    list.style.minWidth = "0";
    const below = innerHeight - rect.bottom;
    const height = Math.min(list.scrollHeight, 320);
    const up = below < height + 12 && rect.top > below;
    list.style.top = up ? "" : `${rect.bottom + 6}px`;
    list.style.bottom = up ? `${innerHeight - rect.top + 6}px` : "";
    list.style.maxHeight = `${Math.max(120, Math.min(320, (up ? rect.top : below) - 18))}px`;
    let left = rtl ? rect.right - width : rect.left;
    left = Math.max(8, Math.min(left, view - width - 8));
    list.style.left = `${left}px`;
  }

  function openList(state) {
    if (current && current !== state) closeList();
    current = state;
    const selected = state.select.options[state.select.selectedIndex];
    state.active = selected && !skip(selected) ? state.select.selectedIndex : -1;
    if (state.list.parentElement !== document.body) document.body.append(state.list);
    state.list.hidden = false;
    build(state);
    place(state);
    state.button.setAttribute("aria-expanded", "true");
    const active = state.list.querySelector('[data-active="true"]');
    if (active) reveal(state.list, active);
  }

  function closeList() {
    if (!current) return;
    current.list.hidden = true;
    current.button.setAttribute("aria-expanded", "false");
    current.button.removeAttribute("aria-activedescendant");
    current = null;
  }

  function reveal(list, item) {
    const top = item.offsetTop;
    const bottom = top + item.offsetHeight;
    if (top < list.scrollTop) list.scrollTop = top;
    else if (bottom > list.scrollTop + list.clientHeight) list.scrollTop = bottom - list.clientHeight;
  }

  function setActive(state, index) {
    state.active = index;
    let found = null;
    state.list.querySelectorAll(".select-option").forEach((item) => {
      const on = Number(item.dataset.index) === index;
      item.dataset.active = String(on);
      if (on) found = item;
    });
    if (found) {
      state.button.setAttribute("aria-activedescendant", found.id);
      reveal(state.list, found);
    }
  }

  function choose(state, index) {
    const { select } = state;
    const changed = index !== select.selectedIndex;
    indexDesc.set.call(select, index);
    state.refresh();
    closeList();
    state.button.focus();
    if (changed) {
      select.dispatchEvent(new Event("input", { bubbles: true }));
      select.dispatchEvent(new Event("change", { bubbles: true }));
    }
  }

  function step(state, from, delta) {
    const options = Array.from(state.select.options);
    let index = from;
    for (let i = 0; i < options.length; i += 1) {
      index += delta;
      if (index < 0 || index >= options.length) return from;
      if (!skip(options[index])) return index;
    }
    return from;
  }

  function onKey(state, event) {
    const open = !state.list.hidden;
    const count = state.select.options.length;
    if (["ArrowDown", "ArrowUp"].includes(event.key)) {
      event.preventDefault();
      if (!open) return openList(state);
      setActive(state, step(state, state.active, event.key === "ArrowDown" ? 1 : -1));
    } else if (event.key === "Home" || event.key === "End") {
      if (!open) return;
      event.preventDefault();
      setActive(state, event.key === "Home" ? step(state, -1, 1) : step(state, count, -1));
    } else if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      if (!open) return openList(state);
      if (state.active >= 0) choose(state, state.active);
    } else if (event.key === "Escape" && open) {
      event.preventDefault();
      closeList();
    } else if (event.key === "Tab" && open) {
      closeList();
    } else if (open && event.key.length === 1) {
      const key = event.key.toLowerCase();
      const options = Array.from(state.select.options);
      const start = state.active + 1;
      for (let i = 0; i < options.length; i += 1) {
        const index = (start + i) % options.length;
        if (!skip(options[index]) && options[index].textContent.trim().toLowerCase().startsWith(key)) {
          setActive(state, index);
          break;
        }
      }
    }
  }

  document.addEventListener("mousedown", (event) => {
    if (current && !current.wrap.contains(event.target) && !current.list.contains(event.target)) closeList();
  });
  addEventListener("resize", closeList);
  document.addEventListener("scroll", (event) => {
    if (current && !current.list.contains(event.target)) closeList();
  }, true);

  function enhanceAll(root = document) {
    root.querySelectorAll("select").forEach(enhance);
  }

  window.ESISSelect = { enhance, enhanceAll };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", () => enhanceAll());
  else enhanceAll();
})();
