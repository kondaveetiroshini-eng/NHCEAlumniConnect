// Motion primitives: scroll reveal, sliding menu pill, magnetic buttons, card spotlight, cursor glow.
(() => {
  // Going back in history slides the opposite way (must be registered before first render).
  window.addEventListener("pagereveal", (e) => {
    const act = window.navigation && navigation.activation;
    if (!e.viewTransition || !act || !act.from) return;
    if (act.navigationType === "traverse" && act.entry.index < act.from.index) e.viewTransition.types.add("back");
  });

  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const finePointer = window.matchMedia("(pointer: fine)").matches;

  function setupNavPill() {
    const nav = document.querySelector(".work-nav");
    if (!nav) return;
    const links = [...nav.querySelectorAll("a")];
    if (!links.length) return;
    const pill = document.createElement("span");
    pill.className = "nav-pill";
    pill.setAttribute("aria-hidden", "true");
    nav.prepend(pill);
    nav.classList.add("has-pill");
    const active = () => nav.querySelector('a[aria-current="page"]');
    const moveTo = (link) => {
      if (!link) { pill.style.opacity = "0"; return; }
      pill.style.opacity = "1";
      pill.style.width = `${link.offsetWidth}px`;
      pill.style.height = `${link.offsetHeight}px`;
      pill.style.transform = `translate(${link.offsetLeft}px, ${link.offsetTop}px)`;
    };
    links.forEach((link) => {
      link.addEventListener("pointerenter", () => moveTo(link));
      link.addEventListener("focus", () => moveTo(link));
    });
    nav.addEventListener("pointerleave", () => moveTo(active()));
    nav.addEventListener("focusout", () => moveTo(active()));
    window.addEventListener("resize", () => moveTo(active()));
    moveTo(active());
    requestAnimationFrame(() => nav.classList.add("pill-ready"));
  }

  function setupReveal() {
    const selector = [
      ".page-heading", ".work-section", ".record", ".detail-section",
      ".community-list article", ".audience-grid article", ".empty-state", ".score-item",
    ].join(",");
    const items = [...document.querySelectorAll(selector)];
    if (!items.length || !("IntersectionObserver" in window)) return;
    document.documentElement.classList.add("js-motion");
    items.forEach((el) => {
      const siblings = [...el.parentElement.children].filter((c) => c.matches(selector));
      el.style.setProperty("--i", Math.min(siblings.indexOf(el), 8));
      el.setAttribute("data-reveal", "");
    });
    const io = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        const el = entry.target;
        el.classList.add("is-in");
        io.unobserve(el);
        // Drop reveal styles afterwards so hover transitions run without the stagger delay.
        const done = (e) => {
          if (e.target !== el) return;
          el.removeEventListener("transitionend", done);
          el.removeAttribute("data-reveal");
          el.classList.remove("is-in");
        };
        el.addEventListener("transitionend", done);
      });
    }, { threshold: 0.08, rootMargin: "0px 0px -40px 0px" });
    items.forEach((el) => io.observe(el));
    // Safety net: never leave on-screen content hidden if the observer is slow or throttled.
    setTimeout(() => {
      items.forEach((el) => {
        if (el.hasAttribute("data-reveal") && el.getBoundingClientRect().top < innerHeight) el.classList.add("is-in");
      });
    }, 1200);
  }

  function setupMagnetic() {
    document.querySelectorAll(".primary-action, .work-button:not(.secondary)").forEach((el) => {
      el.addEventListener("pointermove", (e) => {
        const r = el.getBoundingClientRect();
        const dx = (e.clientX - r.left - r.width / 2) / r.width;
        const dy = (e.clientY - r.top - r.height / 2) / r.height;
        el.style.transform = `translate(${dx * 8}px, ${dy * 6 - 2}px)`;
      });
      el.addEventListener("pointerleave", () => { el.style.transform = ""; });
    });
  }

  function setupSpotlight() {
    document.querySelectorAll(".record, .welcome-panel, .detail-section, .auth-fields").forEach((el) => {
      el.classList.add("spotlight");
      el.addEventListener("pointermove", (e) => {
        const r = el.getBoundingClientRect();
        el.style.setProperty("--sx", `${e.clientX - r.left}px`);
        el.style.setProperty("--sy", `${e.clientY - r.top}px`);
      });
    });
  }

  function setupCursorGlow() {
    const glow = document.createElement("div");
    glow.className = "cursor-glow";
    glow.setAttribute("aria-hidden", "true");
    document.body.append(glow);
    let x = innerWidth / 2, y = innerHeight / 2, tx = x, ty = y, running = false;
    const tick = () => {
      x += (tx - x) * 0.12;
      y += (ty - y) * 0.12;
      glow.style.transform = `translate(${x}px, ${y}px)`;
      running = Math.abs(tx - x) + Math.abs(ty - y) > 0.5;
      if (running) requestAnimationFrame(tick);
    };
    window.addEventListener("pointermove", (e) => {
      tx = e.clientX; ty = e.clientY;
      glow.classList.add("is-on");
      if (!running) { running = true; requestAnimationFrame(tick); }
    }, { passive: true });
    document.addEventListener("pointerleave", () => glow.classList.remove("is-on"));
  }

  function start() {
    setupNavPill();
    if (reduce) return;
    setupReveal();
    if (!finePointer) return;
    setupMagnetic();
    setupSpotlight();
    setupCursorGlow();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
