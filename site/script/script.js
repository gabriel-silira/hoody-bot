document.body.classList.remove("no-js");

// As âncoras do HTML continuam funcionando sem JavaScript. Na página ativa,
// o navegador guarda a posição da rolagem em cada entrada do histórico.
const sections = new Map();
for (const link of document.querySelectorAll('a[href^="#"]')) {
  const id = link.hash.slice(1);
  const section = document.getElementById(id);
  if (!section || section.classList.contains("guide")) continue;
  section.tabIndex = -1;
  sections.set(id, section);
  link.href = id === "home" ? "./" : "?secao=" + id;
  link.addEventListener("click", event => {
    if (event.defaultPrevented || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (Math.abs(section.getBoundingClientRect().top) > 1) history.pushState(history.state, "");
    section.focus({preventScroll:true});
    section.scrollIntoView();
  });
}

function openLinkedSection() {
  const url = new URL(location.href);
  const id = url.searchParams.get("secao") || url.hash.slice(1);
  const section = sections.get(id);
  // O guia resolve os links antigos de comandos em comandos.js.
  if (!url.searchParams.has("secao") && !url.href.includes("#")) return;
  if (!section && document.body.classList.contains("guide-page") && !url.searchParams.has("secao")) return;
  url.searchParams.delete("secao");
  url.hash = "";
  history.replaceState(history.state, "", url);
  if (section) {
    section.focus({preventScroll:true});
    section.scrollIntoView({behavior:"instant"});
  }
}
openLinkedSection();
window.addEventListener("hashchange", openLinkedSection);

const menuButton = document.querySelector(".menu-button");
const mobileMenu = document.querySelector(".mobile-menu");

function setMenuState(isOpen, returnFocus = false) {
  if (!menuButton || !mobileMenu) return;

  menuButton.setAttribute("aria-expanded", String(isOpen));
  menuButton.setAttribute("aria-label", isOpen ? "Fechar menu" : "Abrir menu");
  mobileMenu.classList.toggle("is-open", isOpen);
  document.body.classList.toggle("menu-open", isOpen);

  if (returnFocus) menuButton.focus();
}

if (menuButton && mobileMenu) {
  menuButton.addEventListener("click", () => {
    const isOpen = menuButton.getAttribute("aria-expanded") === "true";
    setMenuState(!isOpen);
  });

  mobileMenu.addEventListener("click", (event) => {
    if (event.target.closest("a")) setMenuState(false);
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && menuButton.getAttribute("aria-expanded") === "true") {
      setMenuState(false, true);
    }
  });

  document.addEventListener("pointerdown", (event) => {
    if (!event.target.closest(".mobile-nav") && menuButton.getAttribute("aria-expanded") === "true") {
      setMenuState(false);
    }
  });

  window.addEventListener("resize", () => {
    if (window.innerWidth > 900) setMenuState(false);
  });
}

document.querySelectorAll("[data-current-year]").forEach((year) => {
  year.textContent = String(new Date().getFullYear());
});

function animateFooterSky(field) {
  const sky = field.querySelector(".footer-constellation");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const effects = [];
  let near = false;
  let visible = false;

  function mount() {
    // Coordinates in footer-stars.svg. Only the light changes, never the outline.
    const glints = [
      [281, 329, 100, 0, 1.85],
      [984, 102, 40, 2.04, 1.26],
      [1184, 245, 78, 3.79, 1.48],
      [562, 400, 60, 5.38, 1.05],
      [1271, 327, 108, 6.94, 1.91],
      [621, 74, 50, 9.05, 1.24],
      [183, 258, 72, 10.56, 1.29],
    ];
    // The flashes never overlap. Move one light between stars while transparent.
    const light = document.createElement("span");
    light.className = "footer-glint";
    const size = Math.max(...glints.map(glint => glint[2]));
    light.style.width = (100 * size / 1600) + "%";
    sky.append(light);
    const flashes = [];
    for (const [x, y, width, start, duration] of glints) {
      const transform = `translate(${100*x/size - 50}%, ${100*y/size - 50}%) scale(${width/size})`;
      flashes.push(
        { transform, opacity: 0, offset: start / 12, easing: "ease-in-out" },
        { transform, opacity: .95, offset: (start + duration * .38) / 12, easing: "ease-in-out" },
        { transform, opacity: 0, offset: (start + duration) / 12 },
      );
    }
    flashes.push({ ...flashes[0], offset: 1 });
    effects.push(light.animate(flashes, { duration: 12000, iterations: Infinity }));

    // Like the hero, each flight has a short fade at both ends and a quiet interval.
    // Two alternating passes per side share a single trail.
    const passes = [[[0, 2.65], [6.88, 2.9]], [[3.85, 2.55], [11.03, 2.76]]];
    for (const [right, track] of passes.entries()) {
      const meteor = document.createElement("span");
      meteor.className = right ? "footer-meteor from-right" : "footer-meteor";
      field.append(meteor);
      const from = "translateX(-105%) rotate(24deg)";
      const to = "translateX(-105%) rotate(24deg) translateX(min(32vw, 580px))";
      const frames = [];
      for (const [start, duration] of track) {
        frames.push(
          { offset: start / 14, opacity: 0, transform: from },
          { offset: (start + duration * .23) / 14, opacity: 1 },
          { offset: (start + duration * .65) / 14, opacity: 1 },
          { offset: (start + duration) / 14, opacity: 0, transform: to },
        );
      }
      if (right) frames.unshift({ offset: 0, opacity: 0, transform: from });
      frames.push({ offset: 1, opacity: 0, transform: to });
      effects.push(meteor.animate(frames, { duration: 14000, iterations: Infinity }));
    }
  }

  function update() {
    const enabled = !reduced.matches && !navigator.connection?.saveData;
    const ready = enabled && !document.hidden && (near || visible);
    if (ready && !effects.length) mount();
    field.toggleAttribute("data-ready", ready);
    for (const effect of effects) {
      if (!enabled) effect.cancel();
      else if (ready && visible) effect.play();
      else if (effect.playState === "running") effect.pause();
    }
  }

  // Prepare the three small layers before arrival, but only play in the viewport.
  new IntersectionObserver(([entry]) => {
    near = entry.isIntersecting;
    update();
  }, { rootMargin: "0px 0px 360px" }).observe(field);

  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    update();
  }).observe(field);
  reduced.addEventListener("change", update);
  document.addEventListener("visibilitychange", update);
}

const footerSky = document.querySelector(".footer-stars");
if (footerSky && "IntersectionObserver" in window && Element.prototype.animate) {
  animateFooterSky(footerSky);
}
