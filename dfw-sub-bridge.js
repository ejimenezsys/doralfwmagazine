(function () {
  "use strict";

  var VAULT_URL = "/library/";
  var LOGIN_URL = "/login/";

  function getLang() {
    try {
      var l = localStorage.getItem("dfw_lang") || document.documentElement.getAttribute("lang") || "en";
      return l === "es" ? "es" : "en";
    } catch (e) {
      return "en";
    }
  }

  function mountVaultPill() {
    if (document.getElementById("dfw-vault-float")) return;
    var wrap = document.createElement("div");
    wrap.id = "dfw-vault-float";
    wrap.setAttribute(
      "style",
      "position:fixed;bottom:18px;right:18px;z-index:9998;display:flex;gap:8px;flex-wrap:wrap;align-items:center;"
    );

    var passA = document.createElement("a");
    passA.id = "dfw-vault-cta-pill";
    passA.href = VAULT_URL;
    passA.setAttribute(
      "style",
      "display:inline-flex;align-items:center;gap:6px;padding:10px 18px;border-radius:999px;background:linear-gradient(135deg,#f2d479,#d4af37);color:#08080a;font-family:Helvetica,Arial,sans-serif;font-size:11px;font-weight:800;letter-spacing:0.12em;text-transform:uppercase;text-decoration:none;box-shadow:0 10px 28px rgba(0,0,0,0.45);"
    );

    var loginA = document.createElement("a");
    loginA.id = "dfw-vault-login-pill";
    loginA.href = LOGIN_URL;
    loginA.setAttribute(
      "style",
      "display:inline-flex;align-items:center;padding:10px 15px;border-radius:999px;background:rgba(10,10,14,0.92);color:#f5f2eb;font-family:Helvetica,Arial,sans-serif;font-size:11px;font-weight:700;letter-spacing:0.12em;text-transform:uppercase;text-decoration:none;border:1px solid rgba(212,175,55,0.55);box-shadow:0 10px 28px rgba(0,0,0,0.45);backdrop-filter:blur(8px);"
    );

    function syncLabels() {
      var es = getLang() === "es";
      passA.textContent = es ? "📚 Pase Digital · $55/Año →" : "📚 Digital Pass · $55/yr →";
      loginA.textContent = es ? "Acceso Suscriptores" : "Member Login";
    }

    syncLabels();
    wrap.appendChild(passA);
    wrap.appendChild(loginA);
    document.documentElement.appendChild(wrap);
    window.addEventListener("storage", syncLabels);
  }

  function wireHomeButtonsAfterHydration() {
    document.querySelectorAll("a").forEach(function (a) {
      var href = a.getAttribute("href") || "";
      if (href === "/register" || href === "/register/") {
        a.setAttribute("href", VAULT_URL);
      } else if (/^\/magazine\/\d+/.test(href)) {
        a.setAttribute("href", VAULT_URL);
      }
    });
  }

  function waitAndWire() {
    mountVaultPill();
    setTimeout(wireHomeButtonsAfterHydration, 400);
  }

  if (document.readyState === "complete") {
    waitAndWire();
  } else {
    window.addEventListener("load", waitAndWire, { once: true });
  }
})();
