import {stamp} from "./demo-chat.js";
import {createClock, setupHelp} from "./utility-demos.js?v=3";

const instructions = {
  help:"Envie o comando e abra os detalhes de uma categoria. A resposta privada aparece logo abaixo da central.",
  site:"Confira o banner e teste os dois atalhos do cartão.",
  dev:"Veja o cartão do desenvolvedor. Os perfis abrem em uma nova aba.",
  servers:"A contagem é fictícia. O botão abre o convite real do Hoody no Discord.",
  info:"Peça uma curiosidade e use o botão do cartão para sortear outra.",
  ping:"As leituras são simuladas. Use Atualizar para experimentar as quatro classificações.",
  date:"Veja a data de hoje em Brasília, em números e por extenso.",
  time:"Acompanhe o horário de Brasília em tempo real durante cinco minutos."
};

// The same collection as bot/infos.py.
const facts = [
  "O Hoody foi criado em 6 de dezembro de 2025.",
  "O Hoody tem um comando secreto.",
  "O nome Hoody foi inspirado em um agente de Valorant."
];

export function setupUtilityGuides() {
  const section = document.querySelector(".utility-sim");
  const form = section.querySelector("form");
  const result = section.querySelector(".utility-result");
  const chat = result.querySelector(".demo-chat");
  const clock = createClock(chat);
  const expiry = result.querySelector(".utility-expiry");
  const info = chat.querySelector('[data-utility="info"]');
  const ping = chat.querySelector('[data-utility="ping"]');
  const avatar = chat.querySelector('[data-utility="dev"] .greeting img');
  avatar.addEventListener("error", () => { avatar.hidden = true; });
  chat.querySelector("[data-invite]").href = document.querySelector(".footer-invite-button").href;
  let command, timer, resetHelp, sample = 0;

  function reset() {
    clock.stop();
    clearTimeout(timer);
    resetHelp?.();
    form.hidden = false;
    result.hidden = expiry.hidden = true;
    info.querySelector("p").textContent = "";
    sample = 0;
  }

  function open() {
    const target = form.hidden ? chat : form.querySelector("button");
    target.focus({preventScroll:true});
    section.scrollIntoView({block:"start"});
  }

  function updateCard() {
    const panel = command === "info" ? info : ping;
    if (panel === info) {
      const text = info.querySelector("p");
      const options = facts.filter(item => item !== text.textContent);
      text.textContent = options[Math.floor(Math.random() * options.length)];
    } else {
      const readings = [86, 146, 238, 324];
      const ms = readings[sample];
      sample = (sample + 1) % readings.length;
      const [color, label] = ms < 100 ? ["green", "🟢 Excelente"] :
        ms < 200 ? ["blue", "🔵 Boa"] : ms < 300 ? ["amber", "🟡 Regular"] : ["red", "🔴 Alta"];
      ping.dataset.color = color;
      ping.querySelector(".demo-value").textContent = ms + " ms";
      ping.querySelector("p").textContent = label;
    }
    const button = panel.querySelector("button");
    button.disabled = false;
    clearTimeout(timer);
    timer = setTimeout(() => {
      button.disabled = true;
      expiry.hidden = false;
    }, 300000);
  }

  function send() {
    for (const image of chat.querySelectorAll("[data-utility]:not([hidden]) img[data-src]")) {
      image.src = image.dataset.src;
      image.removeAttribute("data-src");
    }
    form.hidden = true;
    result.hidden = false;
    stamp(chat);
    if (command === "help") resetHelp ??= setupHelp(chat);
    if (command === "date" || command === "time") clock.start(command === "date");
    if (command === "info" || command === "ping") updateCard();
    chat.focus({preventScroll:true});
    result.scrollIntoView({block:"nearest"});
  }

  form.addEventListener("submit", event => { event.preventDefault(); send(); });
  result.querySelector(".retry").onclick = () => { reset(); open(); };
  info.querySelector("button").onclick = updateCard;
  ping.querySelector("button").onclick = updateCard;

  for (const start of document.querySelectorAll('[data-group="utilidades"] .try')) {
    start.hidden = false;
    start.onclick = open;
  }

  return function changeUtilityGuide(guide) {
    reset();
    if (guide.dataset.group !== "utilidades") return;
    command = guide.id;
    guide.querySelector(".faq").before(section);
    section.hidden = false;
    const isClock = command === "date" || command === "time";
    for (const panel of chat.querySelectorAll("[data-utility]")) {
      panel.hidden = panel.dataset.utility !== (isClock ? "clock" : command);
    }
    form.querySelector("code").textContent = "/" + command;
    chat.querySelector(".demo-request code").textContent = "/" + command;
    chat.querySelector(".demo-channel strong").textContent = isClock ? "eventos" : "geral";
    section.querySelector("[data-instruction]").textContent = instructions[command];
  };
}
