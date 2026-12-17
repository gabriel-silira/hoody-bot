import {createRollPanel, stamp} from "./demo-chat.js";

// A sample of the bot's collection in bot/piadas.py.
const jokes = [
  "Qual é o café mais perigoso do mundo? O ex-presso!",
  "O que o zero disse para o oito? Belo cinto!",
  "Por que a matemática é triste? Porque tem muitos problemas.",
  "O que o tomate foi fazer no banco? Tirar extrato.",
  "Por que a vaca foi para o espaço? Para ver a Via Láctea.",
  "Por que o computador foi ao médico? Porque estava com um vírus.",
  "Qual é o cúmulo do egoísmo? Guardar a piada só para si.",
  "Por que o pão foi ao psicólogo? Porque se sentia amassado.",
  "Qual é o cúmulo da paciência? Esperar a geladeira descongelar sozinha.",
  "O que o rádio disse para a antena? Estamos sintonizados!",
  "Por que o pão não briga? Porque ele é massa pacífica.",
  "Por que o gato gosta de sentar no teclado? Porque quer digitar miau.",
  "O que a nuvem disse para o vento? Não me leve a mal.",
  "O que o sapato disse para o pé? Para de pisar em mim!",
  "O que o fantasma disse para o outro? Booa noite!",
  "Qual é o cúmulo da limpeza? Lavar a água.",
];

export function setupFunGuides() {
  const section = document.querySelector(".fun-sim");
  const form = section.querySelector("form");
  const nickname = form.elements.nickname;
  const result = section.querySelector(".fun-result");
  const chat = result.querySelector(".demo-chat");
  const expiry = result.querySelector(".fun-expiry");
  const dice = createRollPanel(chat);
  const roll = chat.querySelector('[data-action="roll"]');
  const joke = chat.querySelector('[data-action="joke"]');
  const jokeText = chat.querySelector('[data-panel="piadas"] p');
  let command, timer;

  function open() {
    const target = form.hidden ? chat : command === "hoody" ? nickname : form.querySelector("button");
    target.focus({preventScroll:true});
    section.scrollIntoView({block:"start"});
  }

  function reset() {
    clearTimeout(timer);
    dice.reset();
    form.hidden = false;
    result.hidden = expiry.hidden = true;
    joke.disabled = false;
    jokeText.textContent = "";
  }

  // As in PainelDoAutor, a new interaction renews the five-minute window.
  function repeat() {
    clearTimeout(timer);
    if (command === "piadas") {
      const choices = jokes.filter(text => text !== jokeText.textContent);
      jokeText.textContent = choices[Math.floor(Math.random() * choices.length)];
    } else {
      dice.roll(command);
    }
    timer = setTimeout(() => {
      roll.disabled = joke.disabled = true;
      expiry.hidden = false;
    }, 300000);
  }

  roll.addEventListener("click", repeat);
  joke.addEventListener("click", repeat);
  result.querySelector(".retry").onclick = () => { reset(); open(); };
  form.addEventListener("submit", event => {
    event.preventDefault();
    form.hidden = true;
    result.hidden = false;
    if (command === "hoody") {
      stamp(chat);
      chat.querySelector('[data-panel="hoody"] h4').textContent = "👋 Olá, " + nickname.value.trim() + "!";
    } else {
      if (command === "piadas") stamp(chat);
      repeat();
    }
    chat.focus({preventScroll:true});
    result.scrollIntoView({block:"nearest"});
  });

  for (const start of document.querySelectorAll('[data-group="entretenimento"] .try')) {
    start.hidden = false;
    start.onclick = open;
  }

  return function changeFunGuide(guide) {
    reset();
    if (guide.dataset.group !== "entretenimento") return;
    guide.querySelector(".faq").before(section);
    section.hidden = false;
    command = guide.id;
    const panel = command === "hoody" || command === "piadas" ? command : "roll";
    for (const response of chat.querySelectorAll("[data-panel]")) {
      response.hidden = response.dataset.panel !== panel;
    }
    nickname.disabled = command !== "hoody";
    nickname.closest(".fields").hidden = nickname.disabled;
    form.querySelector("code").textContent = "/" + command;
    chat.querySelector(".demo-request code").textContent = "/" + command;
    chat.querySelector(".demo-channel strong").textContent = panel === "roll" ? "mesa-de-rpg" : "geral";
    section.querySelector("[data-instruction]").textContent = {
      hoody:"Escolha um nome para testar a saudação. No Discord, o Hoody usa seu nome de exibição.",
      piadas:"Envie o comando e use Outra piada para conhecer uma seleção da coleção do Hoody.",
      coinflip:"Escolha cara ou coroa antes de enviar. Depois, lance a moeda de novo no mesmo cartão."
    }[command] || "Envie o comando para rolar o dado. Cada nova jogada atualiza o resultado e o contador no mesmo cartão.";
  };
}
