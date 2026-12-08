(function () {
  "use strict";

  var API = "/api/dfw-magazine";
  var TOKEN_KEY = "dfw_mag_token";
  var LANG_KEY = "dfw_lang";

  var COPY = {
    en: {
      navHome: "Home",
      navEditions: "Editions",
      navParticipate: "Participate",
      navContact: "Contact",
      readEd15Nav: "Read Ed. 15 Free",
      navLogin: "Member Login",
      navBilling: "Manage Subscription",
      navLogout: "Sign Out",
      langBtn: "ESPAÑOL · ES",
      showcaseFreeTag: "✨ FREE FULL EDITION · 87 PAGES",
      showcasePreviewTag: "📖 3-PAGE PREVIEW · $55/YR PASS",
      heroBadge: "OFFICIAL COLLECTOR SUBSCRIPTION · INTERACTIVE DIGITAL ARCHIVE",
      heroTitle: 'Doral Fashion Week Magazine<br /><span>Annual Digital Pass</span>',
      heroSub:
        "Unlock unlimited interactive online reading of all 13 collector editions (Editions 5 through 15) plus every new edition published during your subscription year.",
      planTag: "ANNUAL MEMBERSHIP",
      pricePeriod: "USD / YEAR",
      perk1: "✓ Full HD online flipbook reading across all 13 digital issues (Ed. 5–15)",
      perk2: "✓ Includes dual collector covers (Ed. 14 & Ed. 15) + new releases for 12 months",
      perk3: "✓ Instant desktop spread view & mobile full-screen reader with your login",
      perk4: "✓ Cancel renewal anytime via official Stripe Billing Portal",
      emailPh: "Your email (optional)",
      subscribeBtn: "Subscribe Now — $55 / Year →",
      checkoutNote: "Secured by Stripe. Immediate vault activation upon payment confirmation.",
      alreadyLink: "Already subscribed? Sign in to read →",
      catEyebrow: "COMPLETE DIGITAL COLLECTION",
      catTitle: "Published Editions Archive",
      loadingText: "Loading official editions catalog...",
      footerTerms: "Terms",
      footerPrivacy: "Privacy",
      footerParticipate: "Participate",
      footerContact: "Contact",
      footerLogin: "Subscriber Login",
      badgeSubscribers: "3-Page Preview",
      badgeDemoFree: "✨ FREE FULL EDITION",
      badgeUnlocked: "Unlocked",
      readFull: "📖 Read Full Edition →",
      readDemoFree: "✨ Read Full Edition Free →",
      preview3Btn: "📖 Preview 3 Pages →",
      subscribeShort: "🔒 Subscribe $55/yr to Unlock",
      comingSoon: "Print Archive · Coming Soon",
      countPill: function (n) { return n + " Digital Editions · Interactive Reader"; },
      pagesUnit: "pages",
      memberActive: function (em, dt) {
        return "✓ <strong>Active Annual Pass</strong> for <strong>" + em + "</strong>" + (dt ? " · Valid through " + dt : "") + ". All 13 editions are unlocked for full online reading below.";
      },
      memberInactive: function (em) {
        return "Signed in as <strong>" + em + "</strong>, without an active Annual Pass yet. Subscribe ($55/year) below to unlock all editions.";
      },
      checkoutStarting: "Opening secure Stripe checkout...",
      checkoutErr: "Unable to open Stripe checkout right now. Please try again in a moment.",
      dlStarted: "Opening digital reader..."
    },
    es: {
      navHome: "Inicio",
      navEditions: "Ediciones",
      navParticipate: "Participar",
      navContact: "Contacto",
      readEd15Nav: "Leer Ed. 15 Gratis",
      navLogin: "Iniciar Sesión",
      navBilling: "Gestionar Suscripción",
      navLogout: "Cerrar Sesión",
      langBtn: "ENGLISH · EN",
      showcaseFreeTag: "✨ EDICIÓN COMPLETA GRATIS · 87 PÁGS.",
      showcasePreviewTag: "📖 VISTA PREVIA 3 PÁGS. · PASE $55/AÑO",
      heroBadge: "SUSCRIPCIÓN OFICIAL DE COLECCIÓN · LECTOR DIGITAL INTERACTIVO",
      heroTitle: 'Doral Fashion Week Magazine<br /><span>Pase Digital Anual</span>',
      heroSub:
        "Desbloquea lectura online interactiva ilimitada de las 13 ediciones digitales (Ediciones 5 a 15) más las nuevas ediciones publicadas durante tu año de suscripción.",
      planTag: "MEMBRESÍA ANUAL",
      pricePeriod: "USD / AÑO",
      perk1: "✓ Lectura interactiva HD tipo revista de las 13 ediciones (Ed. 5 a 15)",
      perk2: "✓ Incluye portadas dobles de colección (Ed. 14 y 15) + nuevas ediciones por 12 meses",
      perk3: "✓ Doble página en escritorio y pantalla completa en celular con tu sesión",
      perk4: "✓ Cancela la renovación cuando quieras desde el portal de Stripe",
      emailPh: "Tu correo electrónico (opcional)",
      subscribeBtn: "Suscribirme — $55 / Año →",
      checkoutNote: "Pago seguro procesado por Stripe. Activación inmediata al confirmar el pago.",
      alreadyLink: "¿Ya tienes suscripción? Inicia sesión para leer →",
      catEyebrow: "COLECCIÓN DIGITAL COMPLETA",
      catTitle: "Archivo de Ediciones Publicadas",
      loadingText: "Cargando catálogo oficial de ediciones...",
      footerTerms: "Términos",
      footerPrivacy: "Privacidad",
      footerParticipate: "Participar",
      footerContact: "Contacto",
      footerLogin: "Acceso Suscriptores",
      badgeSubscribers: "Vista Previa 3 Págs.",
      badgeDemoFree: "✨ EDICIÓN COMPLETA GRATIS",
      badgeUnlocked: "Desbloqueada",
      readFull: "📖 Leer Edición Completa →",
      readDemoFree: "✨ Leer Edición Completa Gratis →",
      preview3Btn: "📖 Ver 3 Páginas Gratis →",
      subscribeShort: "🔒 Suscríbete $55/año",
      comingSoon: "Archivo Impreso · Próximamente",
      countPill: function (n) { return n + " Ediciones Digitales · Lector Protegido"; },
      pagesUnit: "páginas",
      memberActive: function (em, dt) {
        return "✓ <strong>Pase Anual Activo</strong> para <strong>" + em + "</strong>" + (dt ? " · Vigente hasta " + dt : "") + ". Todas las ediciones están desbloqueadas para lectura online abajo.";
      },
      memberInactive: function (em) {
        return "Sesión iniciada como <strong>" + em + "</strong>, aún sin Pase Anual activo. Suscríbete ($55/año) abajo para desbloquear todas las ediciones.";
      },
      checkoutStarting: "Abriendo checkout seguro de Stripe...",
      checkoutErr: "No se pudo abrir el checkout de Stripe aún. Intenta nuevamente en unos segundos.",
      dlStarted: "Abriendo lector digital..."
    }
  };

  var state = {
    lang: (function () {
      try {
        var qs = new URLSearchParams(window.location.search).get("lang");
        if (qs === "es" || qs === "en") return qs;
        var s = localStorage.getItem(LANG_KEY);
        if (s === "es" || s === "en") return s;
      } catch (e) {}
      return "en";
    })(),
    editions: [],
    uploadedCount: 0,
    subscriber: null
  };

  function t(key) {
    return (COPY[state.lang] && COPY[state.lang][key]) || COPY.en[key] || "";
  }

  function showToast(msg, isErr) {
    var el = document.getElementById("statusToast");
    if (!el) return;
    el.textContent = msg;
    el.className = "dfw-toast" + (isErr ? " error" : "");
    el.classList.remove("hidden");
  }

  function formatDate(epochSec) {
    if (!epochSec) return "";
    try {
      return new Date(epochSec * 1000).toLocaleDateString(state.lang === "es" ? "es-US" : "en-US", {
        year: "numeric",
        month: "short",
        day: "numeric"
      });
    } catch (e) {
      return "";
    }
  }

  function applyTexts() {
    document.documentElement.setAttribute("lang", state.lang);
    document.querySelectorAll("[data-i18n]").forEach(function (el) {
      var key = el.getAttribute("data-i18n");
      var val = t(key);
      if (!val) return;
      if (key === "heroTitle") el.innerHTML = val;
      else el.textContent = val;
    });
    document.querySelectorAll("[data-i18n-ph]").forEach(function (el) {
      var val = t(el.getAttribute("data-i18n-ph"));
      if (val) el.setAttribute("placeholder", val);
    });
    var langBtn = document.getElementById("langToggleBtn");
    if (langBtn) langBtn.textContent = t("langBtn");

    var countPill = document.getElementById("vaultCountPill");
    if (countPill && state.uploadedCount > 0) {
      countPill.textContent = COPY[state.lang].countPill(state.uploadedCount);
    }
    renderAuthHeader();
    renderEditions();
  }

  function renderAuthHeader() {
    var sub = state.subscriber;
    var loginBtn = document.getElementById("loginNavBtn");
    var portalBtn = document.getElementById("portalBtn");
    var logoutBtn = document.getElementById("logoutBtn");
    var banner = document.getElementById("memberBanner");
    var alreadyLink = document.getElementById("alreadyMemberLink");
    var pricingCard = document.getElementById("pricingCard");

    if (sub) {
      loginBtn && loginBtn.classList.add("hidden");
      logoutBtn && logoutBtn.classList.remove("hidden");
      alreadyLink && alreadyLink.classList.add("hidden");
      if (sub.active) {
        portalBtn && portalBtn.classList.remove("hidden");
        pricingCard && pricingCard.classList.add("hidden");
        if (banner) {
          banner.className = "dfw-member-banner";
          banner.innerHTML = COPY[state.lang].memberActive(sub.email, formatDate(sub.current_period_end));
          banner.classList.remove("hidden");
        }
      } else {
        portalBtn && portalBtn.classList.add("hidden");
        pricingCard && pricingCard.classList.remove("hidden");
        if (banner) {
          banner.className = "dfw-member-banner inactive";
          banner.innerHTML = COPY[state.lang].memberInactive(sub.email);
          banner.classList.remove("hidden");
        }
      }
    } else {
      loginBtn && loginBtn.classList.remove("hidden");
      portalBtn && portalBtn.classList.add("hidden");
      logoutBtn && logoutBtn.classList.add("hidden");
      alreadyLink && alreadyLink.classList.remove("hidden");
      pricingCard && pricingCard.classList.remove("hidden");
      banner && banner.classList.add("hidden");
    }
  }

  function renderEditions() {
    var grid = document.getElementById("editionsGrid");
    if (!grid) return;
    if (!state.editions.length) return;
    var isActive = Boolean(state.subscriber && state.subscriber.active);

    grid.innerHTML = "";
    state.editions.forEach(function (ed) {
      var card = document.createElement("article");
      card.className = "dfw-card";

      var coverWrap = document.createElement("div");
      coverWrap.className = "dfw-cover-wrap";
      var img = document.createElement("img");
      img.className = "dfw-cover-img";
      img.src = ed.cover_url;
      img.alt = state.lang === "es" ? ed.title_es : ed.title_en;
      img.loading = "lazy";
      coverWrap.appendChild(img);

      var badgeTop = document.createElement("span");
      badgeTop.className = "dfw-badge-top";
      badgeTop.textContent = "ED. " + String(ed.edition_number).padStart(2, "0");
      coverWrap.appendChild(badgeTop);

      if (ed.available) {
        var lockBadge = document.createElement("span");
        var isFree = Boolean(ed.is_demo_free);
        lockBadge.className = "dfw-lock-badge" + ((isActive || isFree) ? " unlocked" : "");
        lockBadge.textContent = isActive ? t("badgeUnlocked") : (isFree ? t("badgeDemoFree") : t("badgeSubscribers"));
        coverWrap.appendChild(lockBadge);
      }
      if (ed.available && ed.uploaded) {
        coverWrap.style.cursor = "pointer";
        coverWrap.addEventListener("click", function () {
          window.location.href = "/reader/?ed=" + encodeURIComponent(ed.slug);
        });
      }
      card.appendChild(coverWrap);

      var body = document.createElement("div");
      body.className = "dfw-card-body";

      var h3 = document.createElement("h3");
      h3.className = "dfw-card-title";
      h3.textContent = state.lang === "es" ? ed.title_es : ed.title_en;
      body.appendChild(h3);

      var subP = document.createElement("p");
      subP.className = "dfw-card-sub";
      subP.textContent = state.lang === "es" ? ed.subtitle_es : ed.subtitle_en;
      body.appendChild(subP);

      var meta = document.createElement("div");
      meta.className = "dfw-card-meta";
      if (ed.available) {
        meta.innerHTML =
          "<span>" + (ed.pages ? ed.pages + " " + t("pagesUnit") : "DIGITAL") + "</span>" +
          "<span>HD READER</span>";
      } else {
        meta.innerHTML = "<span>ARCHIVE</span><span>PRINT</span>";
      }
      body.appendChild(meta);

      var btn = document.createElement("button");
      btn.type = "button";
      if (!ed.available || !ed.uploaded) {
        btn.className = "dfw-dl-btn archive";
        btn.textContent = t("comingSoon");
        btn.disabled = true;
        body.appendChild(btn);
      } else if (isActive || ed.is_demo_free) {
        btn.className = "dfw-dl-btn unlocked";
        btn.textContent = isActive ? t("readFull") : t("readDemoFree");
        btn.addEventListener("click", function () {
          window.location.href = "/reader/?ed=" + encodeURIComponent(ed.slug);
        });
        body.appendChild(btn);
      } else {
        btn.className = "dfw-dl-btn unlocked";
        btn.textContent = t("preview3Btn");
        btn.addEventListener("click", function () {
          window.location.href = "/reader/?ed=" + encodeURIComponent(ed.slug);
        });
        body.appendChild(btn);

        var subSmall = document.createElement("button");
        subSmall.type = "button";
        subSmall.className = "dfw-dl-btn";
        subSmall.textContent = t("subscribeShort");
        subSmall.addEventListener("click", function () {
          var cardEl = document.getElementById("pricingCard");
          if (cardEl) cardEl.scrollIntoView({ behavior: "smooth", block: "center" });
        });
        body.appendChild(subSmall);
      }
      card.appendChild(body);
      grid.appendChild(card);
    });
  }

  function startProtectedDownload(slug, btnEl) {
    var token = "";
    try { token = localStorage.getItem(TOKEN_KEY) || ""; } catch (e) {}
    if (!token) {
      window.location.href = "/login/";
      return;
    }
    var orig = btnEl.textContent;
    btnEl.disabled = true;
    btnEl.textContent = t("preparing");

    fetch(API + "/download-ticket/" + encodeURIComponent(slug), {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Authorization": "Bearer " + token
      },
      body: "{}"
    })
      .then(function (r) { return r.json().then(function (d) { return { status: r.status, data: d }; }); })
      .then(function (res) {
        if (res.status === 200 && res.data && res.data.download_url) {
          showToast(t("dlStarted"), false);
          window.location.href = res.data.download_url;
        } else {
          showToast((res.data && res.data.error) || "Unable to authorize download.", true);
          if (res.status === 401) window.location.href = "/login/";
        }
      })
      .catch(function () {
        showToast("Network error while requesting download.", true);
      })
      .finally(function () {
        btnEl.disabled = false;
        btnEl.textContent = orig;
      });
  }

  function startCheckout() {
    var btn = document.getElementById("subscribeBtn");
    var emailInput = document.getElementById("checkoutEmail");
    var emailVal = emailInput ? emailInput.value.trim() : "";
    var token = "";
    try { token = localStorage.getItem(TOKEN_KEY) || ""; } catch (e) {}

    if (btn) btn.disabled = true;
    showToast(t("checkoutStarting"), false);
    var headers = { "Content-Type": "application/json" };
    if (token) headers["Authorization"] = "Bearer " + token;

    fetch(API + "/checkout", {
      method: "POST",
      headers: headers,
      body: JSON.stringify({ email: emailVal })
    })
      .then(function (r) { return r.json().then(function (d) { return { status: r.status, data: d }; }); })
      .then(function (res) {
        if (res.data && res.data.url) {
          window.location.href = res.data.url;
        } else {
          showToast((res.data && res.data.error) || t("checkoutErr"), true);
        }
      })
      .catch(function () {
        showToast(t("checkoutErr"), true);
      })
      .finally(function () {
        if (btn) btn.disabled = false;
      });
  }

  function openBillingPortal() {
    var token = "";
    try { token = localStorage.getItem(TOKEN_KEY) || ""; } catch (e) {}
    if (!token) return;
    fetch(API + "/billing-portal", {
      method: "POST",
      headers: { "Content-Type": "application/json", "Authorization": "Bearer " + token },
      body: "{}"
    })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        if (d && d.url) window.location.href = d.url;
        else showToast((d && d.error) || "Billing portal unavailable.", true);
      })
      .catch(function () {
        showToast("Network error.", true);
      });
  }

  function init() {
    document.getElementById("langToggleBtn")?.addEventListener("click", function () {
      state.lang = state.lang === "en" ? "es" : "en";
      try { localStorage.setItem(LANG_KEY, state.lang); } catch (e) {}
      applyTexts();
    });
    document.getElementById("subscribeBtn")?.addEventListener("click", startCheckout);
    document.getElementById("portalBtn")?.addEventListener("click", openBillingPortal);
    document.getElementById("logoutBtn")?.addEventListener("click", function () {
      try { localStorage.removeItem(TOKEN_KEY); } catch (e) {}
      state.subscriber = null;
      applyTexts();
    });

    applyTexts();

    var token = "";
    try { token = localStorage.getItem(TOKEN_KEY) || ""; } catch (e) {}
    var catalogReq = fetch(API + "/catalog").then(function (r) { return r.json(); });
    var meReq = token
      ? fetch(API + "/me", { headers: { "Authorization": "Bearer " + token } }).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; })
      : Promise.resolve(null);

    Promise.all([catalogReq, meReq])
      .then(function (results) {
        var cat = results[0];
        var me = results[1];
        if (cat && cat.editions) {
          state.editions = cat.editions;
          state.uploadedCount = cat.uploaded_count || 0;
        }
        if (me && me.authenticated && me.subscriber) {
          state.subscriber = me.subscriber;
        } else if (token && me === null) {
          try { localStorage.removeItem(TOKEN_KEY); } catch (e) {}
        }
        applyTexts();
      })
      .catch(function () {
        showToast("Could not connect to catalog service.", true);
      });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
