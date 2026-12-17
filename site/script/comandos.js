import {setupMusicGuides} from "./music-guide.js";
import {setupFunGuides} from "./fun-guide.js";
import {setupUtilityGuides} from "./utility-guide.js?v=5";

const directory = document.querySelector(".directory");
const list = directory.querySelector("nav");
const search = directory.querySelector("input");
const browse = directory.querySelector(".browse");
const mobile = matchMedia("(max-width: 800px)");
const guides = [...document.querySelectorAll(".guide")];
const groups = new Map();
const links = new Map();
const defaults = {moderacao:"timeout", musica:"music", entretenimento:"d20", utilidades:"help", informacoes:"help"};
const synonyms = {
  timeout:"silenciar alguém castigo mutar desmutar retirar castigo tirar timeout",
  ban:"banir bloquear", unban:"desbanir desbloquear", kick:"expulsar remover membro",
  coinflip:"jogar moeda lançar moeda", hoody:"oi olá saudação boas-vindas",
  d6:"dado de 6 lados dados tabuleiro", d20:"dado de 20 lados dados rpg", d100:"dado de 100 lados dados rpg porcentagem",
  music:"tocar música ouvir músicas adicionar áudio youtube spotify pausar repetir",
  leave:"parar música desconectar", join:"entrar chamada conectar", help:"como usar ajuda",
  time:"horas hora atual relógio", date:"calendário dia", ping:"conexão atraso ms", piadas:"contar piada",
  dev:"criador desenvolvedor github instagram", servers:"servidores convite", site:"endereço página", info:"curiosidades"
};
const normalize = value => value.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g,"").trim();
const icon = name => `<svg aria-hidden="true"><use href="#i-${name}"/></svg>`;
let active;

// Derive the directory and the search index from the readable HTML guides.
for (const guide of guides) {
  const {group, label} = guide.dataset;
  if (!groups.has(group)) {
    const section = document.createElement("details");
    section.className = "group " + group;
    section.innerHTML = `<summary>${icon(group)}${label}<small></small>${icon("down")}</summary><div class="group-links"></div>`;
    list.append(section);
    groups.set(group, section);
  }
  const link = document.createElement("a");
  link.href = "?comando=" + guide.id;
  link.textContent = "/" + guide.id;
  const terms = normalize([label, guide.id, synonyms[guide.id] || "", guide.querySelector(".summary").textContent,
    ...Array.from(guide.querySelectorAll(".sample code"), node => node.textContent)].join(" "));
  links.set(guide.id, {link, terms});
  groups.get(group).querySelector(".group-links").append(link);

  const title = guide.querySelector("h2");
  const share = document.createElement("button");
  share.type = "button";
  share.className = "icon-button";
  share.setAttribute("aria-label", "Copiar link de /" + guide.id);
  share.title = "Copiar link";
  share.innerHTML = icon("link");
  share.onclick = () => copy(link.href, "Link copiado", title);
  title.after(share);
  for (const sample of guide.querySelectorAll(".sample")) {
    const copyButton = document.createElement("button");
    copyButton.type = "button";
    copyButton.className = "icon-button";
    copyButton.title = "Copiar exemplo";
    const code = sample.querySelector("code");
    copyButton.setAttribute("aria-label", "Copiar exemplo " + code.textContent);
    copyButton.innerHTML = icon("copy");
    copyButton.onclick = () => copy(code.textContent, "Exemplo copiado", code);
    sample.append(copyButton);
  }
}

let feedbackTimer;
async function copy(value, success, target) {
  const status = document.querySelector(".feedback");
  try {
    await navigator.clipboard.writeText(value);
    status.textContent = success;
  } catch {
    if (target.matches("code")) {
      window.getSelection().selectAllChildren(target);
      status.textContent = "Selecione Copiar para guardar o exemplo.";
    } else {
      status.textContent = value;
    }
  }
  clearTimeout(feedbackTimer);
  feedbackTimer = setTimeout(() => status.textContent = "", 3200);
}

function toggleList(open) {
  list.hidden = mobile.matches && !open;
  browse.setAttribute("aria-expanded", String(open));
}

function filter() {
  const query = normalize(search.value).replace(/^\//, "");
  const words = query.split(/\s+/);
  let count = 0;
  for (const {link, terms} of links.values()) {
    link.hidden = !words.every(word => terms.includes(word));
    if (!link.hidden) count++;
  }
  for (const [key, group] of groups) {
    const matches = group.querySelectorAll("a:not([hidden])").length;
    group.querySelector("small").textContent = matches;
    group.hidden = matches === 0;
    group.open = query ? matches > 0 : active.dataset.group === key;
  }
  list.querySelector(".matches").textContent = !query ? "" : !count ? "Nenhum resultado. Tente outra palavra."
    : count === 1 ? "1 comando encontrado" : count + " comandos encontrados";
}

function show(id, focus = false) {
  const next = guides.find(item => item.id === id) || guides.find(item => item.id === "timeout");
  const changed = active !== next;
  if (changed && active) {
    next.dataset.direction = guides.indexOf(next) > guides.indexOf(active) ? "forward" : "backward";
  }
  active = next;
  if (changed) {
    configureSimulation(active);
    changeMusicGuide(active);
    changeFunGuide(active);
    changeUtilityGuide(active);
  }
  for (const guide of guides) {
    guide.hidden = guide !== active;
    const {link} = links.get(guide.id);
    if (guide === active) link.setAttribute("aria-current","page");
    else link.removeAttribute("aria-current");
  }
  search.value = "";
  filter();
  toggleList(false);
  document.title = "/" + active.id + " — Guia de comandos do HoodyBot";
  if (focus) {
    active.querySelector("h2").focus({preventScroll:true});
    const layout = document.querySelector(".guide-layout");
    if (layout.getBoundingClientRect().top < 0) layout.scrollIntoView({block:"start"});
  }
}

// O parâmetro do link compartilhado (ou o fragmento antigo) só é usado
// na chegada. Voltar, Avançar e recarregar usam a seleção do histórico.
function route(focus) {
  const url = new URL(location.href);
  const key = url.searchParams.get("comando") || url.hash.slice(1);
  const target = Object.hasOwn(defaults, key) ? defaults[key] : key;
  const id = links.has(target) ? target : history.state?.command || active?.id || "timeout";
  if (url.href.includes("#") || url.searchParams.has("comando") || history.state?.command !== id) {
    url.searchParams.delete("comando");
    url.hash = "";
    history.replaceState({...history.state, command:id}, "", url);
  }
  if (active?.id !== id) show(id, focus);
}
function navigate(id, focus = true) {
  if (active.id !== id) history.pushState({command:id}, "");
  show(id, focus);
}
for (const link of document.querySelectorAll(".related a")) {
  link.href = links.get(link.hash.slice(1)).link.href;
}
document.querySelector(".guide-layout").addEventListener("click", event => {
  const link = event.target.closest(".group-links a, .related a");
  if (!link || event.defaultPrevented || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  const id = new URLSearchParams(link.search).get("comando");
  if (!links.has(id)) return;
  event.preventDefault();
  navigate(id);
});
window.addEventListener("popstate", () => {
  if (!location.hash) route(true);
});
window.addEventListener("hashchange", () => route(true));
mobile.addEventListener("change", () => toggleList(false));
browse.onclick = () => toggleList(list.hidden);
search.addEventListener("input", () => { filter(); toggleList(true); });
search.addEventListener("focus", () => toggleList(true));
document.addEventListener("keydown", event => {
  if (event.key === "/" && !event.ctrlKey && !event.metaKey && !event.altKey &&
      !event.target.matches("input,select,textarea")) {
    event.preventDefault();
    search.focus();
    search.select();
  }
  if (event.key === "Enter" && event.target === search && search.value.trim()) {
    const first = list.querySelector("a:not([hidden])");
    const exact = links.get(normalize(search.value).replace(/^\//,""));
    (exact?.link || first)?.click();
  }
  if (event.key === "Escape" && directory.contains(event.target)) {
    event.preventDefault();
    search.value = "";
    filter();
    toggleList(false);
    if (mobile.matches) browse.focus();
  }
});
document.addEventListener("click", event => {
  if (!directory.contains(event.target)) toggleList(false);
});

// One local example at a time. No Discord request is made.
const memberOptions = [
  {name:"Léo", id:"123456789012345678"},
  {name:"Luna", id:"234567890123456789"}
];
const higherRole = {
  name:"Nina", note:"cargo superior",
  refusal:"Seu cargo precisa estar acima do cargo do membro."
};
const moderation = {
  ban: {
    action:"Banir", result:"Banimento aplicado", color:"red", reason:"Ameaças",
    targets:[...memberOptions, higherRole]
  },
  unban: {
    action:"Desbanir", result:"Banimento removido", color:"green", reason:"Recurso aceito",
    reasonLabel:"Motivo do desbanimento",
    targets:[
      {name:"Caio", id:"345678901234567890", note:"banido"},
      {name:"Bia", id:"456789012345678901", note:"banida"},
      {...memberOptions[0], note:"sem banimento", failure:"Não encontrei um banimento ativo para esse usuário."}
    ]
  },
  kick: {
    action:"Expulsar", result:"Membro expulso", color:"red", reason:"Ofensas",
    reasonLabel:"Motivo da expulsão", targets:[...memberOptions, higherRole]
  },
  timeout: {
    action:"Aplicar timeout", result:"Timeout aplicado", color:"blue", reason:"Spam no chat",
    targets:[...memberOptions, {name:"Nina", note:"admin", refusal:"Administradores não podem receber um timeout."}]
  }
};
const removeTimeout = {action:"Remover timeout", result:"Timeout removido", color:"green"};
const simulator = document.querySelector(".simulator");
const form = simulator.querySelector("form");
const {member, minutes, reason} = form.elements;
const outcome = simulator.querySelector("#outcome");
const chat = outcome.querySelector(".demo-chat");
const response = chat.querySelector(".demo-response");
const heading = response.querySelector("h4");
const decision = response.querySelector("#decision");
const confirmButton = decision.querySelector('[data-action="confirm"]');
const retry = outcome.querySelector(".retry");
const summary = response.querySelector("#summary");
const notice = response.querySelector("#notice");
let expiry;

function configureSimulation(guide) {
  clearTimeout(expiry);
  const settings = moderation[guide.id];
  if (!settings) return;
  // Move the shared simulator with its handlers, keeping a single set of IDs.
  guide.querySelector(".faq").before(simulator);
  const isUser = guide.id === "unban";
  const label = isUser ? "Usuário" : "Membro";
  member.name = isUser ? "user" : "member";
  form.querySelector("#target-field").textContent = member.name;
  form.querySelector("#target-label").textContent = label;
  member.replaceChildren(...settings.targets.map(({name, note}) => {
    const option = new Option("@" + name + (note ? " (" + note + ")" : ""), name);
    option.dataset.initial = name[0];
    return option;
  }));
  minutes.disabled = guide.id !== "timeout";
  minutes.closest("label").hidden = minutes.disabled;
  form.querySelector("#duration-tip").hidden = minutes.disabled;
  minutes.value = "10";
  reason.value = settings.reason;
  chat.querySelector(".demo-request code").textContent = "/" + guide.id;
  summary.querySelector("#target-name").textContent = label;
  summary.querySelector("#reason-title").textContent = settings.reasonLabel || "Motivo";
  summary.querySelector("#deletion").hidden = guide.id !== "ban";
  resetSimulation();
  simulator.hidden = false;
}

function preview() {
  const duration = minutes.disabled ? "" : " minutes:" + minutes.value;
  const value = reason.value.trim();
  form.querySelector("#preview").textContent = "/" + active.id + " " + member.name +
    ":@" + member.value + duration + (value ? " reason:" + value : "");
}
function resetSimulation() {
  clearTimeout(expiry);
  form.hidden = false;
  outcome.hidden = true;
  preview();
}
function finish(title, info = "", color = "blue") {
  clearTimeout(expiry);
  const moveFocus = decision.contains(document.activeElement);
  decision.hidden = true;
  retry.hidden = false;
  response.dataset.color = color;
  heading.textContent = title;
  notice.textContent = info;
  notice.hidden = !info;
  summary.hidden = Boolean(info);
  if (moveFocus) retry.focus({preventScroll:true});
}
function openSimulator() {
  (form.hidden ? chat : member).focus({preventScroll:true});
  simulator.scrollIntoView({block:"start"});
}
for (const start of document.querySelectorAll('[data-group="moderacao"] .try')) {
  start.hidden = false;
  start.onclick = openSimulator;
}
retry.onclick = () => { resetSimulation(); openSimulator(); };
form.addEventListener("input", preview);
form.addEventListener("submit", event => {
  event.preventDefault();
  const settings = moderation[active.id];
  const target = settings.targets[member.selectedIndex];
  const removing = active.id === "timeout" && minutes.valueAsNumber === 0;
  const request = removing ? removeTimeout : settings;
  form.hidden = true;
  outcome.hidden = false;
  const now = new Date();
  const stamp = chat.querySelector("time");
  stamp.dateTime = now.toISOString();
  stamp.textContent = "Hoje às " + now.toLocaleTimeString("pt-BR", {timeStyle:"short"});
  if (target.refusal) {
    finish("Pedido recusado", target.refusal);
  } else {
    decision.hidden = false;
    retry.hidden = notice.hidden = true;
    summary.hidden = false;
    response.dataset.color = "amber";
    confirmButton.textContent = request.action;
    confirmButton.classList.toggle("undo", request.color === "green");
    heading.textContent = request.action + "?";
    summary.querySelector(".mention").textContent = "@" + target.name;
    summary.querySelector("#user-id").textContent = target.id;
    summary.querySelector("#period").hidden = minutes.disabled || removing;
    summary.querySelector("#period span").textContent = minutes.valueAsNumber;
    summary.querySelector("#reason").textContent = reason.value.trim() || "Não especificado";
    confirmButton.onclick = () => {
      if (target.failure) finish("Falha na moderação", target.failure, "amber");
      else finish(request.result, "", request.color);
    };
    expiry = setTimeout(() => finish("Pedido expirado", "Nenhuma ação foi aplicada."), 60000);
  }
  chat.focus({preventScroll:true});
  simulator.scrollIntoView({block:"nearest"});
});
decision.querySelector('[data-action="cancel"]').onclick = () => finish("Pedido cancelado", "Nenhuma ação foi aplicada.");

const changeMusicGuide = setupMusicGuides(id => navigate(id, false));
const changeFunGuide = setupFunGuides();
const changeUtilityGuide = setupUtilityGuides();
route(false);
directory.hidden = false;
