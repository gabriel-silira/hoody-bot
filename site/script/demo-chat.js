export const stamp = panel => {
  const time = panel.querySelector("time");
  const now = new Date();
  time.dateTime = now.toISOString();
  time.textContent = "Hoje às " + now.toLocaleTimeString("pt-BR", {timeStyle:"short"});
};

// The home and command guides use the same result, animation and fallback.
export function createRollPanel(games) {
  const rollButton = games.querySelector('[data-action="roll"]');
  const canvas = games.querySelector("canvas");
  const result = games.querySelector("[data-roll]");
  let rolls = 0, spin;
  async function roll(game) {
    if (spin) return;
    const controller = new AbortController();
    spin = controller;
    const sides = game === "coinflip" ? 0 : Number(game.slice(1));
    const value = sides ? 1 + Math.floor(Math.random() * sides) : Math.random() < .5 ? "Cara" : "Coroa";
    const box = rollButton.closest(".demo-response");
    stamp(games);
    games.querySelector(".demo-request code").textContent = "/" + game;
    box.dataset.color = "blue";
    box.querySelector("h4").textContent = sides ? "🎲 Dado de " + sides + " lados" : "🪙 Cara ou coroa";
    box.querySelector("[data-count]").textContent = ++rolls;
    rollButton.disabled = true;
    rollButton.textContent = sides ? "⏳ Rolando…" : "⏳ Jogando…";
    canvas.hidden = true;
    result.textContent = sides ? "Rolando o dado…" : "Jogando a moeda…";
    try {
      const { play } = await import("./sorteios.js");
      if (!controller.signal.aborted) await play(canvas, sides, value, controller.signal);
    } catch {
      // Same text-only fallback as the bot when a media attachment is unavailable.
      if (!controller.signal.aborted) canvas.hidden = true;
    }
    if (controller.signal.aborted) return;
    result.textContent = "Resultado da jogada · " + value;
    box.dataset.color = value === sides ? "green" : "blue";
    rollButton.textContent = sides ? "🎲 Rolar novamente" : "🔄 Jogar novamente";
    rollButton.disabled = false;
    spin = null;
  }

  function reset() {
    spin?.abort();
    spin = null;
    rolls = 0;
    canvas.hidden = true;
  }

  return {roll, reset, get started() { return rolls > 0; }, get busy() { return Boolean(spin); }};
}
