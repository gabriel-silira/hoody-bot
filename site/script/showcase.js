import {createMusicPlayer, demoTracks} from "./music-player.js";
import {createRollPanel, stamp} from "./demo-chat.js";
import {createClock, setupHelp} from "./utility-demos.js?v=3";

// Simulations stay local. No Discord requests.
const showcase = document.querySelector("#conheca");
const tablist = showcase.querySelector(".feature-tabs");
const tabs = [...tablist.querySelectorAll('[role="tab"]')];
const panels = tabs.map(tab => document.getElementById(tab.getAttribute("aria-controls")));
const [moderation, music, games, tools] = panels;
const action = (panel, name) => panel.querySelector('[data-action="' + name + '"]');

const confirmButton = action(moderation, "confirm");
const cancelButton = action(moderation, "cancel");
const resetButton = action(moderation, "reset");
const modBox = moderation.querySelector(".demo-response");
const modControls = modBox.querySelector(".demo-controls");
let expiry;
function setModeration(state) {
  clearTimeout(expiry);
  const initial = state === "ready";
  const titles = {ready:"Aplicar timeout?", cancel:"Pedido cancelado", confirm:"Timeout aplicado", expired:"Pedido expirado"};
  modBox.querySelector("h4").textContent = titles[state];
  modBox.dataset.color = initial ? "amber" : "blue";
  modBox.querySelector(".demo-note").hidden = !initial;
  modBox.querySelector("p").hidden = !initial && state !== "confirm";
  modBox.querySelector("[data-cancelled]").hidden = initial || state === "confirm";
  const moveFocus = modControls.contains(document.activeElement) || document.activeElement === resetButton;
  modControls.hidden = !initial;
  resetButton.closest(".command-options").hidden = initial;
  if (moveFocus) (initial ? confirmButton : resetButton).focus({ preventScroll:true });
  if (initial) {
    stamp(moderation);
    expiry = setTimeout(() => setModeration("expired"), 60000);
  }
}
confirmButton.addEventListener("click", () => setModeration("confirm"));
cancelButton.addEventListener("click", () => setModeration("cancel"));
resetButton.addEventListener("click", () => setModeration("ready"));

const {audio, playTrack} = createMusicPlayer(music, {initial:demoTracks});

const options = games.querySelector(".command-options");
const dice = createRollPanel(games);
let game = "d20";
action(games,"roll").addEventListener("click", () => dice.roll(game));
options.addEventListener("click", event => {
  const button = event.target.closest("[data-game]");
  if (!button) return;
  if (game !== button.dataset.game) {
    dice.reset();
    game = button.dataset.game;
    for (const option of options.children) option.setAttribute("aria-pressed", String(option === button));
  }
  dice.roll(game);
});
options.hidden = false;

const clock = createClock(tools);
let showDate = false;
tools.querySelector(".command-options").hidden = false;
action(tools, "clock").addEventListener("click", event => {
  showDate = !showDate;
  tools.querySelector(".demo-request code").textContent = showDate ? "/date" : "/time";
  event.currentTarget.querySelector("span:last-child").textContent = showDate ? "Ver horário" : "Ver data";
  stamp(tools);
  clock.start(showDate);
});
const observer = new IntersectionObserver(entries => {
  for (const entry of entries) {
    if (entry.target.closest(".feature-panel").hidden) continue;
    const inView = entry.isIntersecting;
    if (!inView && !music.hidden) audio.pause();
    if (inView && !moderation.hidden && !expiry) setModeration("ready");
    if (inView && !games.hidden && !dice.started) dice.roll(game);
  }
});
// The mobile grid gives longer labels more room. Follow the actual tab bounds.
let selected = tabs[0];
function positionIndicator() {
  const row = tablist.getBoundingClientRect();
  if (!row.width) return;
  const tab = selected.getBoundingClientRect();
  tablist.style.setProperty("--tab-left", (tab.left - row.left) / row.width * 100 + "%");
  tablist.style.setProperty("--tab-width", tab.width / row.width);
}

function selectTab(current) {
  if (current.getAttribute("aria-selected") === "true" && !tablist.hidden) {
    if (!music.hidden && audio.paused) playTrack();
    return;
  }
  if (current !== selected) {
    const next = tabs.indexOf(current);
    panels[next].style.setProperty("--enter-x", next > tabs.indexOf(selected) ? "14px" : "-14px");
    selected = current;
    positionIndicator();
  }
  clearTimeout(expiry);
  expiry = null;
  observer.disconnect();
  clock.stop();
  if (dice.busy) dice.reset();
  tabs.forEach((tab, index) => {
    const active = tab === current;
    tab.setAttribute("aria-selected", String(active));
    tab.tabIndex = active ? 0 : -1;
    panels[index].hidden = !active;
    if (active) {
      stamp(panels[index]);
      if (panels[index] !== tools) observer.observe(panels[index] === music ? music : panels[index].querySelector(".demo-chat"));
    }
  });
  if (music.hidden) audio.pause();
  else playTrack();
  if (!tools.hidden) clock.start(showDate);
}
tabs.forEach((tab, index) => {
  panels[index].setAttribute("role","tabpanel");
  panels[index].setAttribute("aria-labelledby",tab.id);
  tab.addEventListener("click", () => selectTab(tab));
  tab.addEventListener("keydown", event => {
    const target = {
      ArrowLeft: (index + tabs.length - 1) % tabs.length,
      ArrowRight: (index + 1) % tabs.length,
      Home: 0,
      End: tabs.length - 1,
    }[event.key];
    if (target === undefined) return;
    event.preventDefault();
    selectTab(tabs[target]);
    tabs[target].focus();
  });
});
const help = document.querySelector("#ajuda");
setupHelp(help);
stamp(help);

selectTab(tabs[0]);
tablist.hidden = false;
positionIndicator();
new ResizeObserver(positionIndicator).observe(tabs[0]);
showcase.classList.add("is-interactive");
