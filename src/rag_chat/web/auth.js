"use strict";

(() => {
  const $ = (id) => document.getElementById(id);
  const t = (ar, en) => window.ESISLocale?.t(ar, en) ?? en;
  const LOCAL_KEYS = ["esis.profile.v1", "esis.manual_financials.v1"];
  let conversationId = null;
  let saving = Promise.resolve();

  async function api(path, options = {}) {
    const response = await fetch(path, {
      ...options,
      headers: options.body ? {"Content-Type": "application/json"} : undefined,
    });
    if (response.status === 401) {
      location.replace("/login");
      throw new Error("logged out");
    }
    if (!response.ok) throw new Error(`${path} failed with ${response.status}`);
    return response.json();
  }

  function showAccount(user) {
    $("account-avatar").textContent = (user.name || "?").trim().charAt(0).toUpperCase();
    $("account-name").textContent = user.name;
    $("account-name").title = user.email;
    $("account-box").hidden = false;
    $("saved-chats").hidden = false;
  }

  async function refreshChatList() {
    const {conversations} = await api("/api/account/conversations");
    const picker = $("saved-chats");
    const placeholder = document.createElement("option");
    placeholder.value = "";
    placeholder.hidden = true;
    placeholder.textContent = t("محادثات محفوظة…", "Saved chats…");
    picker.replaceChildren(placeholder, ...conversations.map((chat) => {
      const option = document.createElement("option");
      option.value = String(chat.id);
      option.textContent = chat.title;
      return option;
    }));
    picker.value = conversationId ? String(conversationId) : "";
  }

  async function saveAnswer({question, result}) {
    if (!conversationId) {
      const chat = await api("/api/account/conversations", {
        method: "POST",
        body: JSON.stringify({title: question.slice(0, 120)}),
      });
      conversationId = chat.id;
    }
    await api(`/api/account/conversations/${conversationId}/messages`, {
      method: "POST",
      body: JSON.stringify({question, answer: result}),
    });
    await refreshChatList();
  }

  async function openChat(id) {
    const {messages} = await api(`/api/account/conversations/${id}`);
    conversationId = id;
    window.ESIS_CHAT.showConversation(messages);
  }

  async function logout() {
    try {
      await fetch("/api/auth/logout", {method: "POST"});
    } finally {
      for (const key of LOCAL_KEYS) {
        try {
          localStorage.removeItem(key);
        } catch {
          // storage disabled
        }
      }
      location.replace("/login");
    }
  }

  // listen before the login check finishes, so an early answer or profile save is not lost
  function listen() {
    $("logout-btn").addEventListener("click", logout);
    $("saved-chats").addEventListener("change", (event) => {
      if (event.target.value) openChat(event.target.value).catch(console.error);
    });
    $("reset").addEventListener("click", () => {
      conversationId = null;
      $("saved-chats").value = "";
    });
    window.addEventListener("esis:chat-answered", (event) => {
      saving = saving.then(() => ready).then((user) => user && saveAnswer(event.detail)).catch(console.error);
    });
    window.addEventListener("esis:profile-saved", (event) => {
      ready.then((user) => user && api("/api/account/profile", {method: "PUT", body: JSON.stringify(event.detail)}))
        .catch(console.error);
    });
  }

  async function start() {
    const status = await api("/api/auth/me");
    if (!status.user) {
      if (status.login_required) location.replace("/login");
      return null;
    }
    showAccount(status.user);
    const {profile} = await api("/api/account/profile");
    if (profile) window.dispatchEvent(new CustomEvent("esis:profile-remote", {detail: profile}));
    await refreshChatList();
    return status.user;
  }

  const ready = start().catch((error) => {
    console.error(error);
    return null;
  });
  listen();
})();
