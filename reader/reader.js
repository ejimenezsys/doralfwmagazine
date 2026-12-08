(function () {
  "use strict";

  var API = "/api/dfw-magazine";
  var TOKEN_KEY = "dfw_mag_token";
  var LANG_KEY = "dfw_lang";
  var SOUND_KEY = "dfw_reader_sound";

  var I18N = {
    en: {
      backVault: "← Vault",
      demoPill: "✨ FULL REVIEW EDITION",
      subBtn: "Subscribe $55/yr",
      memberPill: "✓ Active Member",
      langBtn: "ES",
      pagesBtn: "Pages",
      thumbsHeading: "Edition Pages",
      spreadBtn: "Spread",
      singleBtn: "Single",
      previewTag: "3-Page Free Preview",
      pwBadge: "SUBSCRIBER EXCLUSIVE · $55 DIGITAL OR $99 VIP / YEAR",
      pwTitle: "Continue Reading This Edition",
      pwSub: "You reached the end of the 3-page free preview. Unlock instant online access to all 13 editions (Ed. 5–15) plus upcoming issues—or upgrade to Annual VIP for events, 1 print issue & 50% OFF editorial packages.",
      pwVipBtn: "Join Annual VIP — $99 / Year →",
      pwSubBtn: "Digital Pass Only — $55 / Year →",
      pwLoginBtn: "Already Subscribed? Sign In →",
      pwBackBtn: "← Back to Free Preview"
    },
    es: {
      backVault: "← Biblioteca",
      demoPill: "✨ EDICIÓN COMPLETA DE MUESTRA",
      subBtn: "Suscribirme $55/año",
      memberPill: "✓ Miembro Activo",
      langBtn: "EN",
      pagesBtn: "Páginas",
      thumbsHeading: "Páginas de la Edición",
      spreadBtn: "Doble Pág.",
      singleBtn: "1 Página",
      previewTag: "Vista Previa 3 Págs.",
      pwBadge: "EXCLUSIVO SUSCRIPTORES · $55 DIGITAL O $99 VIP / AÑO",
      pwTitle: "Continúa Leyendo Esta Edición",
      pwSub: "Llegaste al límite de la vista previa gratuita (3 páginas). Desbloquea acceso online a las 13 ediciones completas (Ed. 5 a 15)—o elige la Membresía VIP con eventos, 1 ejemplar impreso y 50% OFF editorial.",
      pwVipBtn: "Activar Membresía VIP — $99 / Año →",
      pwSubBtn: "Solo Pase Digital — $55 / Año →",
      pwLoginBtn: "¿Ya eres suscriptor? Iniciar Sesión →",
      pwBackBtn: "← Volver a la Vista Previa"
    }
  };

  var st = {
    slug: new URLSearchParams(window.location.search).get("ed") || "ed15-luiseth",
    lang: (function () {
      try {
        var qs = new URLSearchParams(window.location.search).get("lang");
        if (qs === "es" || qs === "en") return qs;
        var s = localStorage.getItem(LANG_KEY);
        if (s === "es" || s === "en") return s;
      } catch (e) {}
      return "en";
    })(),
    soundOn: (function () {
      try { return localStorage.getItem(SOUND_KEY) !== "0"; } catch (e) { return true; }
    })(),
    page: 1,
    pageCount: 1,
    unlockedPages: 3,
    isSubscribed: false,
    isDemoFree: false,
    edition: null,
    readToken: "",
    zoom: 100,
    preferSpread: window.innerWidth >= 860,
    uiTimer: null,
    audioCtx: null,
    preloadCache: {}
  };

  function t(k) { return (I18N[st.lang] && I18N[st.lang][k]) || I18N.en[k] || ""; }
  function isSpreadActive() { return st.preferSpread && window.innerWidth >= 860; }

  function showUI() {
    document.body.classList.add("ui-visible");
    clearTimeout(st.uiTimer);
    st.uiTimer = setTimeout(function () {
      if (document.getElementById("thumbsDrawer").classList.contains("hidden") &&
          document.getElementById("paywallOverlay").classList.contains("hidden") &&
          st.zoom <= 105) {
        document.body.classList.remove("ui-visible");
      }
    }, 3200);
  }

  function playFlipSound() {
    if (!st.soundOn) return;
    try {
      var AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      if (!st.audioCtx) st.audioCtx = new AC();
      if (st.audioCtx.state === "suspended") st.audioCtx.resume();
      var ctx = st.audioCtx;
      var len = Math.floor(ctx.sampleRate * 0.085);
      var buf = ctx.createBuffer(1, len, ctx.sampleRate);
      var data = buf.getChannelData(0);
      for (var i = 0; i < len; i++) {
        var env = Math.sin((i / len) * Math.PI);
        data[i] = (Math.random() * 2 - 1) * env * 0.09;
      }
      var src = ctx.createBufferSource();
      src.buffer = buf;
      var filt = ctx.createBiquadFilter();
      filt.type = "bandpass";
      filt.frequency.value = 1400;
      src.connect(filt);
      filt.connect(ctx.destination);
      src.start();
    } catch (e) {}
  }

  function pageUrl(p, quality) {
    return API + "/reader/" + encodeURIComponent(st.slug) + "/page/" + p + "?q=" + quality + "&rt=" + encodeURIComponent(st.readToken);
  }

  function prefetchPages(fromPage) {
    var q = st.zoom > 115 ? "hd" : "view";
    for (var offset = 1; offset <= 4; offset++) {
      var p = fromPage + offset;
      if (p > st.unlockedPages || p > st.pageCount) break;
      var key = p + ":" + q;
      if (!st.preloadCache[key]) {
        st.preloadCache[key] = true;
        var img = new Image();
        img.src = pageUrl(p, q);
      }
    }
  }

  function setSheetImage(imgEl, loaderEl, p, quality) {
    loaderEl.classList.remove("hidden");
    imgEl.onload = function () { loaderEl.classList.add("hidden"); };
    imgEl.onerror = function () { loaderEl.classList.add("hidden"); };
    imgEl.src = pageUrl(p, quality);
  }

  function visibleSpreadPages() {
    if (!isSpreadActive() || st.page === 1) return [st.page];
    var left = st.page % 2 === 0 ? st.page : st.page - 1;
    var right = left + 1;
    return right <= st.pageCount ? [left, right] : [left];
  }

  function triggerFlipAnim(dir) {
    var book = document.getElementById("bookContainer");
    book.classList.remove("flip-next", "flip-prev");
    void book.offsetWidth;
    if (dir === "next") book.classList.add("flip-next");
    else if (dir === "prev") book.classList.add("flip-prev");
  }

  function showPaywall(show) {
    var el = document.getElementById("paywallOverlay");
    el.classList.toggle("hidden", !show);
    if (show) document.body.classList.add("ui-visible");
  }

  function renderCurrentSpread(dir) {
    if (!st.readToken) return;
    var pages = visibleSpreadPages();
    var maxVis = pages[pages.length - 1];
    if (maxVis > st.unlockedPages) {
      showPaywall(true);
      return;
    }
    showPaywall(false);
    if (dir) {
      triggerFlipAnim(dir);
      playFlipSound();
    }

    var quality = st.zoom > 115 ? "hd" : "view";
    var singleEl = document.getElementById("singleSheet");
    var spreadEl = document.getElementById("spreadContainer");

    if (pages.length === 1) {
      spreadEl.classList.add("hidden");
      singleEl.classList.remove("hidden");
      setSheetImage(document.getElementById("singleImg"), document.getElementById("singleLoader"), pages[0], quality);
      document.getElementById("pageCounter").textContent = pages[0] + " / " + st.pageCount;
    } else {
      singleEl.classList.add("hidden");
      spreadEl.classList.remove("hidden");
      setSheetImage(document.getElementById("leftImg"), document.getElementById("leftLoader"), pages[0], quality);
      setSheetImage(document.getElementById("rightImg"), document.getElementById("rightLoader"), pages[1], quality);
      document.getElementById("pageCounter").textContent = pages[0] + "–" + pages[1] + " / " + st.pageCount;
    }

    var pct = Math.min(100, Math.round((pages[pages.length - 1] / Math.max(st.pageCount, 1)) * 100));
    document.getElementById("scrubFill").style.width = pct + "%";
    document.getElementById("prevBtn").disabled = pages[0] <= 1;
    document.getElementById("nextBtn").disabled = pages[pages.length - 1] >= st.pageCount;

    prefetchPages(pages[pages.length - 1]);
  }

  function goToPage(targetPage, dir) {
    var p = Math.max(1, Math.min(st.pageCount, targetPage));
    if (isSpreadActive() && p > 1 && p % 2 === 1) p = p - 1;
    if (p > st.unlockedPages) {
      showPaywall(true);
      return;
    }
    st.page = p;
    renderCurrentSpread(dir);
  }

  function nextPage() {
    var pages = visibleSpreadPages();
    var nextP = pages[pages.length - 1] + 1;
    if (nextP > st.pageCount) return;
    if (nextP > st.unlockedPages) {
      showPaywall(true);
      return;
    }
    st.page = nextP;
    renderCurrentSpread("next");
  }

  function prevPage() {
    if (!document.getElementById("paywallOverlay").classList.contains("hidden")) {
      showPaywall(false);
      return;
    }
    var pages = visibleSpreadPages();
    var first = pages[0];
    if (first <= 1) return;
    if (isSpreadActive()) {
      st.page = first === 2 ? 1 : Math.max(1, first - 2);
    } else {
      st.page = Math.max(1, first - 1);
    }
    renderCurrentSpread("prev");
  }

  function applyZoom(val) {
    st.zoom = Math.max(100, Math.min(240, val));
    document.getElementById("zoomSlider").value = String(st.zoom);
    document.getElementById("zoomFrame").style.transform = "scale(" + (st.zoom / 100).toFixed(2) + ")";
    if (st.zoom > 115) renderCurrentSpread();
  }

  function applyTexts() {
    document.documentElement.setAttribute("lang", st.lang);
    document.getElementById("backVaultBtn").textContent = t("backVault");
    document.getElementById("demoBadge").textContent = t("demoPill");
    document.getElementById("topSubBtn").textContent = t("subBtn");
    document.getElementById("memberPill").textContent = t("memberPill");
    document.getElementById("langBtn").textContent = t("langBtn");
    document.getElementById("thumbsBtn").textContent = t("pagesBtn");
    document.getElementById("thumbsHeading").textContent = t("thumbsHeading");
    document.getElementById("modeBtn").textContent = isSpreadActive() ? t("singleBtn") : t("spreadBtn");
    document.getElementById("previewTag").textContent = t("previewTag");
    document.getElementById("pwBadge").textContent = t("pwBadge");
    document.getElementById("pwTitle").textContent = t("pwTitle");
    document.getElementById("pwSub").textContent = t("pwSub");
    document.getElementById("pwSubBtn").textContent = t("pwSubBtn");
    var pwVipEl = document.getElementById("pwVipBtn");
    if (pwVipEl) pwVipEl.textContent = t("pwVipBtn");
    document.getElementById("pwLoginBtn").textContent = t("pwLoginBtn");
    document.getElementById("pwLoginBtn").href = "/login/?next=" + encodeURIComponent("/reader/?ed=" + st.slug);
    document.getElementById("pwBackBtn").textContent = t("pwBackBtn");
    document.getElementById("soundBtn").textContent = st.soundOn ? "🔊" : "🔇";

    if (st.edition) {
      document.getElementById("editionTitle").textContent = st.lang === "es" ? st.edition.title_es : st.edition.title_en;
      document.title = document.getElementById("editionTitle").textContent + " | Doral Fashion Week Magazine";
    }
  }

  function buildThumbs() {
    var grid = document.getElementById("thumbsGrid");
    grid.innerHTML = "";
    for (var i = 1; i <= st.pageCount; i++) {
      (function (pNum) {
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "rdr-thumb-item" + (pNum === st.page ? " active" : "");
        var box = document.createElement("div");
        box.className = "rdr-thumb-box";
        if (pNum <= st.unlockedPages) {
          var img = document.createElement("img");
          img.loading = "lazy";
          img.src = pageUrl(pNum, "thumb");
          img.alt = "Page " + pNum;
          box.appendChild(img);
        } else {
          box.textContent = "🔒";
        }
        var lbl = document.createElement("div");
        lbl.className = "rdr-thumb-num";
        lbl.textContent = String(pNum);
        btn.appendChild(box);
        btn.appendChild(lbl);
        btn.addEventListener("click", function () {
          document.getElementById("thumbsDrawer").classList.add("hidden");
          if (pNum > st.unlockedPages) showPaywall(true);
          else goToPage(pNum, pNum > st.page ? "next" : "prev");
        });
        grid.appendChild(btn);
      })(i);
    }
  }

  function startCheckout(plan) {
    var chosenPlan = plan === "vip" ? "vip" : "digital";
    var token = "";
    try { token = localStorage.getItem(TOKEN_KEY) || ""; } catch (e) {}
    var headers = { "Content-Type": "application/json" };
    if (token) headers["Authorization"] = "Bearer " + token;
    fetch(API + "/checkout", { method: "POST", headers: headers, body: JSON.stringify({ plan: chosenPlan }) })
      .then(function (r) { return r.json(); })
      .then(function (d) { if (d && d.url) window.location.href = d.url; })
      .catch(function () {});
  }

  function fetchMeta(initial) {
    var token = "";
    try { token = localStorage.getItem(TOKEN_KEY) || ""; } catch (e) {}
    var headers = token ? { "Authorization": "Bearer " + token } : {};
    return fetch(API + "/reader/" + encodeURIComponent(st.slug) + "/meta", { headers: headers })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        if (!d || !d.ok) {
          document.getElementById("editionTitle").textContent = (d && d.error) || "Edition unavailable";
          return;
        }
        st.pageCount = d.page_count;
        st.unlockedPages = d.unlocked_pages;
        st.isSubscribed = Boolean(d.is_subscribed);
        st.isDemoFree = Boolean(d.is_demo_free);
        st.edition = d.edition;
        st.readToken = d.read_token;

        document.getElementById("demoBadge").classList.toggle("hidden", !(st.isDemoFree && !st.isSubscribed));
        document.getElementById("topSubBtn").classList.toggle("hidden", st.isSubscribed);
        document.getElementById("memberPill").classList.toggle("hidden", !st.isSubscribed);
        document.getElementById("previewTag").classList.toggle("hidden", st.isSubscribed || st.isDemoFree);

        applyTexts();
        if (initial) renderCurrentSpread();
      });
  }

  function init() {
    applyTexts();
    showUI();

    document.addEventListener("mousemove", showUI);
    document.addEventListener("touchstart", showUI, { passive: true });
    document.getElementById("stage").addEventListener("contextmenu", function (e) { e.preventDefault(); });

    document.getElementById("prevBtn").addEventListener("click", prevPage);
    document.getElementById("nextBtn").addEventListener("click", nextPage);
    document.getElementById("topSubBtn").addEventListener("click", function () { startCheckout("digital"); });
    document.getElementById("pwSubBtn").addEventListener("click", function () { startCheckout("digital"); });
    document.getElementById("pwVipBtn")?.addEventListener("click", function () { startCheckout("vip"); });
    document.getElementById("pwBackBtn").addEventListener("click", function () { showPaywall(false); });

    document.getElementById("langBtn").addEventListener("click", function () {
      st.lang = st.lang === "en" ? "es" : "en";
      try { localStorage.setItem(LANG_KEY, st.lang); } catch (e) {}
      applyTexts();
    });

    document.getElementById("soundBtn").addEventListener("click", function () {
      st.soundOn = !st.soundOn;
      try { localStorage.setItem(SOUND_KEY, st.soundOn ? "1" : "0"); } catch (e) {}
      applyTexts();
    });

    document.getElementById("modeBtn").addEventListener("click", function () {
      st.preferSpread = !st.preferSpread;
      applyTexts();
      goToPage(st.page);
    });

    document.getElementById("zoomInBtn").addEventListener("click", function () { applyZoom(st.zoom + 20); });
    document.getElementById("zoomOutBtn").addEventListener("click", function () { applyZoom(st.zoom - 20); });
    document.getElementById("zoomSlider").addEventListener("input", function (e) { applyZoom(parseInt(e.target.value, 10) || 100); });

    document.getElementById("fsBtn").addEventListener("click", function () {
      if (!document.fullscreenElement) document.documentElement.requestFullscreen && document.documentElement.requestFullscreen();
      else document.exitFullscreen && document.exitFullscreen();
    });

    document.getElementById("thumbsBtn").addEventListener("click", function () {
      var dr = document.getElementById("thumbsDrawer");
      var opening = dr.classList.contains("hidden");
      if (opening) buildThumbs();
      dr.classList.toggle("hidden");
    });
    document.getElementById("closeThumbsBtn").addEventListener("click", function () {
      document.getElementById("thumbsDrawer").classList.add("hidden");
    });

    document.getElementById("scrubBar").addEventListener("click", function (e) {
      var rect = this.getBoundingClientRect();
      var ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / Math.max(rect.width, 1)));
      var target = Math.max(1, Math.round(ratio * st.pageCount));
      goToPage(target, target > st.page ? "next" : "prev");
    });

    document.addEventListener("keydown", function (e) {
      if (e.key === "ArrowRight") nextPage();
      else if (e.key === "ArrowLeft") prevPage();
      else if (e.key === "Escape") {
        document.getElementById("thumbsDrawer").classList.add("hidden");
        showPaywall(false);
      }
    });

    // Touch swipe on mobile
    var touchX = 0;
    document.getElementById("stage").addEventListener("touchstart", function (e) {
      if (e.touches && e.touches.length === 1) touchX = e.touches[0].clientX;
    }, { passive: true });
    document.getElementById("stage").addEventListener("touchend", function (e) {
      if (st.zoom > 105 || !touchX || !e.changedTouches || !e.changedTouches.length) return;
      var dx = e.changedTouches[0].clientX - touchX;
      touchX = 0;
      if (dx < -48) nextPage();
      else if (dx > 48) prevPage();
    }, { passive: true });

    window.addEventListener("resize", function () { renderCurrentSpread(); });

    fetchMeta(true);
    setInterval(function () { fetchMeta(false); }, 50000);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
