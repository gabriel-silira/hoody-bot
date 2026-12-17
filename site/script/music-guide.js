import {createMusicPlayer, demoTracks} from "./music-player.js";

// Voice channels, links and attachments are examples. Only the local MP3s play.
export function setupMusicGuides(navigate) {
  const music = document.querySelector("#music .music-sim");
  const playerPanel = music.querySelector("#demo-music");
  const feedback = music.querySelector(".music-feedback");
  const player = createMusicPlayer(playerPanel, {
    limitForward:true,
    onTrackChange:() => { feedback.textContent = ""; }
  });
  const musicActions = music.querySelector(".music-actions");
  const request = music.querySelector("form");
  const {mode, selection} = request.elements;
  // Before the first command, /leave can demonstrate a session on its own.
  // Merely reading that guide must not connect the other simulations.
  let channel;
  const voiceChannel = joining => !joining && channel === undefined ? "Geral" : channel;

  function stamp(panel) {
    const time = panel.querySelector("time");
    const now = new Date();
    time.dateTime = now.toISOString();
    time.textContent = "Hoje às " + now.toLocaleTimeString("pt-BR", {timeStyle:"short"});
  }

  function open(section) {
    const target = section.querySelector("form").hidden
      ? section.querySelector(".demo-chat") : section.querySelector("select");
    target.focus({preventScroll:true});
    section.scrollIntoView({block:"start"});
  }

  for (const section of document.querySelectorAll(".music-sim")) {
    section.hidden = false;
    const start = section.closest(".guide").querySelector(".try");
    start.hidden = false;
    start.onclick = () => open(section);
    section.querySelector("[data-simulate]").onclick = event => {
      const id = event.currentTarget.dataset.simulate;
      navigate(id);
      open(document.querySelector("#" + id + " .music-sim"));
    };
  }

  function updatePreview() {
    const value = mode.value === "playlist" ? "link da playlist" : selection.value;
    request.querySelector("code").textContent = "/music " + mode.value + ":" + value;
  }
  function updateChoices() {
    const type = mode.value;
    const labels = {playlist:"Playlist", song:"Faixa", file:"Arquivo de exemplo"};
    selection.closest("label").querySelector("span").textContent = labels[type];
    const options = type === "playlist" ? [new Option("Hoody · " + demoTracks.length + " faixas")] :
      demoTracks.map(track => new Option(type === "file" ? track.file + ".mp3" : track.title));
    selection.replaceChildren(...options);
    updatePreview();
  }
  mode.addEventListener("change", updateChoices);
  selection.addEventListener("change", updatePreview);
  updateChoices();

  request.addEventListener("submit", event => {
    event.preventDefault();
    const playlist = mode.value === "playlist";
    const items = playlist ? demoTracks : [demoTracks[selection.selectedIndex]];
    channel ||= "Geral";
    playerPanel.hidden = musicActions.hidden = false;
    playerPanel.querySelector("[data-channel]").textContent = "🔊 " + channel;
    stamp(playerPanel);
    const {start, pending} = player.enqueue(items);
    feedback.textContent = playlist ? items.length + " músicas adicionadas · " + pending + " na fila"
      : start ? "Reprodução iniciada · " + items[0].title
      : "Na fila · posição " + pending + " · " + items[0].title;
    playerPanel.scrollIntoView({block:"nearest"});
  });

  function disconnect() {
    player.clear();
    channel = null;
    feedback.textContent = "";
    playerPanel.hidden = musicActions.hidden = true;
  }

  function showVoiceState(form) {
    const connected = voiceChannel(form.closest(".guide").id === "join");
    form.elements.channel.value = connected || "Geral";
    form.querySelector(".voice-state").textContent = connected
      ? "Hoody conectado a " + connected + "." : "Hoody desconectado.";
  }

  for (const form of document.querySelectorAll(".voice-request")) {
    const section = form.closest(".music-sim");
    const joining = section.closest(".guide").id === "join";
    const result = section.querySelector(".voice-result");
    const chat = result.querySelector(".demo-chat");
    const response = chat.querySelector(".demo-response");
    result.querySelector("[data-retry]").onclick = () => {
      result.hidden = true;
      form.hidden = false;
      showVoiceState(form);
      open(section);
    };
    form.addEventListener("submit", event => {
      event.preventDefault();
      const chosen = form.elements.channel.value;
      const connected = voiceChannel(joining);
      let error;
      if (chosen === "none") error = "Entre em um canal de voz comum para usar os controles de música.";
      else if (connected && chosen !== connected) error = "Entre no mesmo canal de voz do Hoody para controlar a reprodução.";
      else if (chosen === "restricted") error = "Preciso das permissões Conectar e Falar nesse canal.";
      else if (!joining && !connected) error = "Não estou em um canal de voz.";

      if (!error) {
        if (joining) channel = chosen;
        else disconnect();
      }
      response.dataset.color = error ? "amber" : joining ? "green" : "blue";
      response.querySelector("h4").textContent = error ? "Aviso" : joining ? "Conectado" : "Desconectado";
      response.querySelector("p").textContent = error || (joining
        ? "🔊 " + channel + " · Use /music para tocar." : "Saí do canal e limpei a fila.");
      stamp(chat);
      form.hidden = true;
      result.hidden = false;
      result.querySelector("[data-simulate]").hidden = Boolean(error && joining);
      chat.focus({preventScroll:true});
      chat.scrollIntoView({block:"nearest"});
    });
  }

  new IntersectionObserver(([entry]) => {
    if (!entry.isIntersecting) player.audio.pause();
  }).observe(music);

  return function changeGuide(guide) {
    player.audio.pause();
    const voiceForm = guide.querySelector(".voice-request");
    if (!voiceForm) return;
    voiceForm.hidden = false;
    guide.querySelector(".voice-result").hidden = true;
    showVoiceState(voiceForm);
  };
}
