"use strict";

(() => {
  const $ = (id) => document.getElementById(id);
  const t = (ar, en) => window.ESISLocale?.t(ar, en) ?? en;
  let registering = false;

  function showMode() {
    $("name-field").hidden = !registering;
    $("password-hint").hidden = !registering;
    $("login-password").autocomplete = registering ? "new-password" : "current-password";
    $("login-title").textContent = registering ? t("إنشاء حساب", "Create account") : t("تسجيل الدخول", "Log in");
    document.querySelector(".login-sub").textContent = registering
      ? t("اعمل حساب عشان تحفظ بيانات شركتك ومحادثاتك.", "Create an account to keep your company data and chats.")
      : t("سجّل الدخول عشان تحفظ بيانات شركتك ومحادثاتك.", "Log in to keep your company data and chats.");
    $("login-submit").textContent = registering ? t("إنشاء حساب", "Create account") : t("تسجيل الدخول", "Log in");
    $("login-switch").textContent = registering
      ? t("عندك حساب؟ سجّل الدخول", "Have an account? Log in")
      : t("معندكش حساب؟ اعمل حساب جديد", "No account? Create one");
    $("login-error").hidden = true;
  }

  $("login-switch").addEventListener("click", () => {
    registering = !registering;
    showMode();
  });

  $("login-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const body = {email: $("login-email").value.trim(), password: $("login-password").value};
    if (registering) body.name = $("login-name").value.trim();
    const error = $("login-error");
    error.hidden = true;
    $("login-submit").disabled = true;
    try {
      const response = await fetch(registering ? "/api/auth/register" : "/api/auth/login", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(body),
      });
      if (response.ok) {
        location.replace("/");
        return;
      }
      const result = await response.json();
      error.textContent = typeof result.detail === "string"
        ? result.detail
        : t("راجع البيانات: الاسم مطلوب، والإيميل لازم يكون صحيح، وكلمة المرور 8 حروف على الأقل.",
            "Check your details: name is required, the email must be valid and the password at least 8 characters.");
      error.hidden = false;
    } catch {
      error.textContent = t("الاتصال بالسيرفر اتقطع. جرّب تاني.", "Lost connection to the server. Try again.");
      error.hidden = false;
    } finally {
      $("login-submit").disabled = false;
    }
  });

  fetch("/api/auth/me")
    .then((response) => response.json())
    .then((status) => {
      if (status.user || !status.login_required) location.replace("/");
    })
    .catch(() => {});
})();
