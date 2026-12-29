(() => {
  "use strict";
  const byId = id => document.getElementById(id);
  let resetEmail = "";
  let resetToken = "";
  let generation = 0;

  function hidePasswords() {
    document.querySelectorAll("[data-password-target]").forEach(button => {
      const input = byId(button.dataset.passwordTarget);
      if (input) input.type = "password";
      button.setAttribute("aria-pressed", "false");
      button.setAttribute("aria-label", "Show password");
    });
  }

  document.querySelectorAll("[data-password-target]").forEach(button => {
    button.addEventListener("click", () => {
      const input = byId(button.dataset.passwordTarget);
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      button.setAttribute("aria-pressed", String(show));
      button.setAttribute("aria-label", show ? "Hide password" : "Show password");
    });
  });

  const forms = ["reset-request-form", "reset-verify-form", "reset-complete-form"];
  function stage(index) {
    forms.forEach((id, i) => { byId(id).hidden = i !== index; });
    byId("reset-error").textContent = "";
  }

  function clearReset() {
    generation += 1;
    resetEmail = "";
    resetToken = "";
    forms.forEach(id => byId(id).reset());
    byId("reset-message").textContent = "";
    hidePasswords();
    stage(0);
  }

  function backToLogin(message = "") {
    clearReset();
    closeModal("password-reset-modal");
    openModal("login-modal");
    if (message) {
      byId("login-reset-success").textContent = message;
    }
  }

  byId("forgot-password").addEventListener("click", () => {
    byId("login-reset-success").textContent = "";
    const email = byId("login-email").value.trim();
    clearReset();
    byId("reset-email").value = email;
    closeModal("login-modal");
    openModal("password-reset-modal");
    byId("reset-email").focus();
  });
  byId("reset-back").addEventListener("click", () => backToLogin());
  byId("reset-close").addEventListener("click", () => backToLogin());
  byId("reset-close").addEventListener("keydown", e => {
    if (e.key === "Enter" || e.key === " ") backToLogin();
  });
  byId("reset-resend").addEventListener("click", () => {
    generation += 1;
    resetToken = "";
    byId("reset-code").value = "";
    byId("reset-message").textContent = "You can request another code after one minute.";
    stage(0);
  });

  async function call(path, payload) {
    const response = await fetch("/auth/password-reset/" + path, {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify(payload), cache: "no-store"
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(typeof body.detail === "string" ? body.detail : "Please check the information and try again.");
    }
    return body;
  }
  function submit(id, action) {
    const form = byId(id);
    form.addEventListener("submit", async e => {
      e.preventDefault();
      if (!form.reportValidity()) return;
      const button = form.querySelector('[type="submit"]');
      const current = generation;
      button.disabled = true;
      byId("reset-error").textContent = "";
      try {
        await action(() => current === generation);
      } catch (err) {
        if (current === generation) byId("reset-error").textContent = err.message || "Request failed.";
      } finally {
        button.disabled = false;
      }
    });
  }
  submit("reset-request-form", async active => {
    const email = byId("reset-email").value.trim().toLowerCase();
    const body = await call("request", {email});
    if (!active()) return;
    resetEmail = email;
    byId("reset-message").textContent = body.message;
    stage(1);
    byId("reset-code").focus();
  });
  submit("reset-verify-form", async active => {
    const body = await call("verify", {email: resetEmail, code: byId("reset-code").value.trim()});
    if (!active()) return;
    resetToken = body.reset_token;
    byId("reset-code").value = "";
    byId("reset-message").textContent = "Code verified. Choose a new password.";
    stage(2);
    byId("reset-new-password").focus();
  });
  submit("reset-complete-form", async active => {
    const password = byId("reset-new-password").value;
    if (password.length < 12 || password.length > 72) throw new Error("Use 12–72 characters.");
    if (password !== byId("reset-confirm-password").value) throw new Error("Passwords do not match.");
    const body = await call("complete", {email: resetEmail, reset_token: resetToken, new_password: password});
    if (!active()) return;
    backToLogin(body.message);
  });
})();
