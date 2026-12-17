import {stamp} from "./demo-chat.js";

const timeZone = "America/Sao_Paulo";
const timeFormat = new Intl.DateTimeFormat("pt-BR", { timeZone, timeStyle:"medium" });
const dateFormat = new Intl.DateTimeFormat("pt-BR", { timeZone, dateStyle:"short" });
const longDate = new Intl.DateTimeFormat("pt-BR", { timeZone, dateStyle:"full" });

export function createClock(panel) {
  const clockValue = panel.querySelector("[data-clock]");
  const clockBox = clockValue.closest(".demo-response");
  let showDate, clockStart, clockState, timer;
  let inView = false;
  function refreshClock() {
    const now = new Date();
    const finished = now - clockStart >= 300000;
    clockValue.textContent = showDate ? dateFormat.format(now) :
      timeFormat.format(finished ? clockStart + 300000 : now);
    const state = showDate ? longDate.format(now) : finished ? "done" : "live";
    if (clockState !== state) {
      clockState = state;
      clockBox.querySelector("h4").textContent = showDate ? "📅 Data de hoje" : finished ? "🕐 Última atualização" : "🕐 Horário atual";
      clockBox.dataset.color = showDate || finished ? "blue" : "green";
      clockBox.querySelector("p").textContent = showDate ? state[0].toUpperCase() + state.slice(1) + "." : "🇧🇷 Horário de Brasília";
      clockBox.querySelector("small").hidden = showDate;
      clockBox.querySelector("small").textContent = finished ? "✅ Concluído" : "🟢 Ao vivo por 5 minutos";
    }
    return !finished && !showDate;
  }

  function sync() {
    clearTimeout(timer);
    if (inView && !document.hidden && refreshClock()) {
      timer = setTimeout(sync, 1000 - Date.now() % 1000);
    }
  }
  const observer = new IntersectionObserver(entries => {
    inView = entries[entries.length - 1].isIntersecting;
    sync();
  });

  function stop() {
    clearTimeout(timer);
    inView = false;
    observer.disconnect();
    document.removeEventListener("visibilitychange", sync);
  }

  function start(date) {
    stop();
    showDate = date;
    clockStart = Date.now();
    refreshClock();
    if (!showDate) {
      observer.observe(clockBox);
      document.addEventListener("visibilitychange", sync);
    }
  }

  return {start, stop};
}

// Shared Discord preview. The markup contains only fixed text from the bot.
const helpMarkup = `
<div class="demo-response">
    <h4>📘 Central de ajuda</h4>
    <p><strong>21 comandos</strong> · Toque em <strong>Detalhes</strong> para ver as instruções em privado.</p>
    <div class="help-category">
        <div>
            <h5>🛡️ Moderação</h5>
            <div class="help-commands"><code>/ban</code> <code>/unban</code> <code>/kick</code> <code>/timeout</code></div>
        </div>
        <button type="button" aria-label="Detalhes de Moderação" aria-expanded="false" aria-controls="help-moderacao">Detalhes</button>
    </div>
    <div class="help-category">
        <div>
            <h5>🎧 Música</h5>
            <div class="help-commands"><code>/join</code> <code>/music</code> <code>/leave</code></div>
        </div>
        <button type="button" aria-label="Detalhes de Música" aria-expanded="false" aria-controls="help-musica">Detalhes</button>
    </div>
    <div class="help-category">
        <div>
            <h5>🎲 Entretenimento</h5>
            <div class="help-commands"><code>/hoody</code> <code>/coinflip</code> <code>/d6</code> <code>/d20</code> <code>/d100</code> <code>/piadas</code></div>
        </div>
        <button type="button" aria-label="Detalhes de Entretenimento" aria-expanded="false" aria-controls="help-entretenimento">Detalhes</button>
    </div>
    <div class="help-category">
        <div>
            <h5>🧰 Utilidades</h5>
            <div class="help-commands"><code>/help</code> <code>/site</code> <code>/dev</code> <code>/servers</code> <code>/info</code> <code>/ping</code> <code>/date</code> <code>/time</code></div>
        </div>
        <button type="button" aria-label="Detalhes de Utilidades" aria-expanded="false" aria-controls="help-utilidades">Detalhes</button>
    </div>
</div>
<div class="help-reply" role="region" tabindex="-1" hidden>
    <div class="demo-author"><img src="images/hoody-perfil.webp?v=2" alt="" width="40" height="40" loading="lazy">Hoody <span>APP</span> <time></time></div>
    <div class="demo-response" id="help-moderacao" hidden>
        <h4>🛡️ Moderação</h4>
        <p><strong>/ban</strong> · Confirma e aplica um banimento<br>
            <code>/ban member:@usuário reason:ameaças</code></p>
        <p><strong>/unban</strong> · Remove o banimento de um usuário após confirmação<br>
            <code>/unban user:@usuário reason:recurso aceito</code></p>
        <p><strong>/kick</strong> · Expulsa um membro sem bani-lo após confirmação<br>
            <code>/kick member:@usuário reason:ofensas</code></p>
        <p><strong>/timeout</strong> · Aplica ou remove um timeout após confirmação<br>
            <code>/timeout member:@usuário minutes:5 reason:mensagens repetidas</code></p>
        <p class="demo-note">Você tem 60 segundos para confirmar ou cancelar no painel privado.<br>
            Para remover um timeout, use:<br>
            <code>/timeout member:@usuário minutes:0</code></p>
    </div>
    <div class="demo-response" id="help-musica" hidden>
        <h4>🎧 Música</h4>
        <p><strong>/join</strong> · Entra no seu canal de voz</p>
        <p><strong>/music</strong> · Toca ou enfileira uma música, um arquivo ou uma lista pública<br>
            Escolha <strong>um campo por pedido</strong>.</p>
        <p><strong><code>song</code></strong> · Digite o nome da música ou cole o link de um vídeo do YouTube ou de uma faixa do Spotify.<br>
            <code>/music song:nome da música</code></p>
        <p><strong><code>file</code></strong> · Anexe um arquivo de áudio em MP3, OGG, WAV, M4A ou FLAC pelo Discord.<br>
            <code>/music file:arquivo.mp3</code></p>
        <p><strong><code>playlist</code></strong> · Cole o link de uma lista pública do YouTube ou Spotify. O Hoody considera as primeiras 100 músicas.<br>
            <code>/music playlist:&lt;link da playlist&gt;</code></p>
        <p><strong>/leave</strong> · Encerra a reprodução, limpa a fila e sai do canal</p>
        <p class="demo-note">O áudio das faixas do Spotify vem do YouTube.<br>
            <br>
            Use o painel para pausar, retomar, avançar ou voltar 10 segundos, trocar de faixa ou repetir a música. Toque em <strong>📋 Fila</strong> para consultar a lista em privado.</p>
    </div>
    <div class="demo-response" id="help-entretenimento" hidden>
        <h4>🎲 Entretenimento</h4>
        <p><strong>/hoody</strong> · Receba uma saudação do Hoody</p>
        <p><strong>/coinflip</strong> · Sorteia cara ou coroa</p>
        <p><strong>/d6</strong> · Rola um dado de 6 lados</p>
        <p><strong>/d20</strong> · Rola um dado de 20 lados</p>
        <p><strong>/d100</strong> · Rola um dado de 100 lados</p>
        <p><strong>/piadas</strong> · Exclusivo do Hoody · Conta uma piada aleatória da nossa coleção</p>
    </div>
    <div class="demo-response" id="help-utilidades" hidden>
        <h4>🧰 Utilidades</h4>
        <p><strong>/help</strong> · Mostra todos os comandos e como usá-los</p>
        <p><strong>/site</strong> · Mostra o endereço do site do Hoody</p>
        <p><strong>/dev</strong> · Mostra quem criou o Hoody</p>
        <p><strong>/servers</strong> · Mostra em quantos servidores o Hoody está presente</p>
        <p><strong>/info</strong> · Mostra uma curiosidade sobre o Hoody</p>
        <p><strong>/ping</strong> · Mostra a latência do Hoody em milissegundos</p>
        <p><strong>/date</strong> · Mostra a data de hoje no horário de Brasília</p>
        <p><strong>/time</strong> · Mostra o horário de Brasília ao vivo por 5 minutos</p>
    </div>
    <div class="help-privacy">Só você pode ver esta mensagem. <button type="button">Dispensar mensagem</button></div>
</div>`;

export function setupHelp(help) {
  help.querySelector("[data-help]").outerHTML = helpMarkup;
  const helpReply = help.querySelector(".help-reply");
  const helpButtons = help.querySelectorAll(".help-category button");
  let openCategory;

  function dismissReply(restoreFocus = true) {
    if (!openCategory) return;
    const button = openCategory;
    openCategory = null;
    button.setAttribute("aria-expanded", "false");
    helpReply.hidden = true;
    if (!restoreFocus) return;
    button.focus({ preventScroll: true });
    button.scrollIntoView({ block: "nearest" });
  }

  for (const button of helpButtons) {
    button.addEventListener("click", () => {
      if (openCategory === button) return dismissReply();
      openCategory?.setAttribute("aria-expanded", "false");
      openCategory = button;
      button.setAttribute("aria-expanded", "true");
      const id = button.getAttribute("aria-controls");
      for (const message of helpReply.querySelectorAll(".demo-response")) {
        message.hidden = message.id !== id;
      }
      stamp(helpReply);
      helpReply.setAttribute("aria-label", button.getAttribute("aria-label"));
      helpReply.hidden = false;
      helpReply.focus({ preventScroll: true });
      helpReply.scrollIntoView({ block: helpReply.offsetHeight > innerHeight - 40 ? "start" : "nearest" });
    });
  }
  helpReply.querySelector("button").addEventListener("click", () => dismissReply());
  helpReply.addEventListener("keydown", event => {
    if (event.key === "Escape") dismissReply();
  });

  return () => dismissReply(false);
}
