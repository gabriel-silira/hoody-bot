export const demoTracks = [
  {title:"Steller Dreams", artist:"Synth-thetic", file:"steller-dreams", seconds:153},
  {title:"Exploration Theme", artist:"Cleyton Kauffman", file:"exploration-theme", seconds:134},
  {title:"Our Expanse", artist:"Bobjt", file:"our-expanse", seconds:105}
];

export function createMusicPlayer(music, {initial = [], limitForward = false, onTrackChange} = {}) {
  const tracks = [...initial];
  const control = name => music.querySelector('[data-action="' + name + '"]');
  const audio = music.querySelector("audio");
  const message = music.querySelector(".audio-message");
  audio.volume = 0.25;
  const queue = music.querySelector(".demo-queue");
  const detail = music.querySelector(".queue-detail");
  const progress = music.querySelector("progress");
  const elapsed = music.querySelector("[data-elapsed]");
  const format = s => Math.floor(s / 60) + ":" + String(Math.floor(s % 60)).padStart(2,"0");
  let track = 0;

  function updatePosition() {
    const second = Math.floor(audio.currentTime);
    if (elapsed.textContent !== format(second)) elapsed.textContent = format(second);
    if (progress.value !== second) progress.value = second;
  }
  function updatePlayback() {
    if (!tracks.length) return;
    const finished = audio.ended && track === tracks.length - 1;
    music.querySelector("h4").textContent = finished ? "🎧 Fim da fila" : audio.paused ? "⏸️ Em pausa" : "🎧 Tocando agora";
    music.querySelector(".demo-response").dataset.color = audio.paused ? "amber" : "blue";
    control("pause").textContent = finished ? "▶️ Reiniciar" : audio.paused ? "▶️ Retomar" : "⏸️ Pausar";
  }
  function updateQueue() {
    const current = tracks[track];
    const upcoming = tracks.slice(track + 1);
    music.querySelector("[data-track]").textContent = current.title;
    music.querySelector("[data-artist]").textContent = current.artist;
    music.querySelector("[data-duration]").textContent = format(current.seconds);
    progress.max = current.seconds;
    control("previous").disabled = track === 0;
    control("next").disabled = !upcoming.length;
    queue.querySelector("strong").textContent = upcoming.length ? "A seguir · " + upcoming.length : "Fila vazia";
    queue.querySelector("ol").replaceChildren(...upcoming.slice(0, 3).map(item => {
      const li = document.createElement("li");
      li.textContent = item.title;
      return li;
    }));
    detail.textContent = ["📋 Fila de músicas", "Agora · " + current.title,
      upcoming.length ? "A seguir · " + upcoming.length : "Fila vazia · Use /music para adicionar músicas.",
      ...upcoming.map((item,i) => (i+1) + ". " + item.title + " · " + format(item.seconds))
    ].join("\n");
  }

  function playTrack(index = audio.ended ? (track + 1) % tracks.length : track) {
    if (music.closest("[hidden]") || document.hidden || !tracks[index]) return;
    message.hidden = true;
    if (track !== index || !audio.src || audio.error || audio.ended) {
      if (track !== index) onTrackChange?.();
      track = index;
      audio.src = "audio/" + tracks[track].file + ".mp3";
      updateQueue();
      updatePosition();
    }
    audio.play().catch(error => {
      if (error.name === "AbortError" || music.closest("[hidden]")) return;
      message.textContent = error.name === "NotAllowedError"
        ? "Selecione Retomar para ouvir a música."
        : "Não foi possível tocar a faixa. Tente novamente ou escolha outra.";
      message.hidden = false;
      updatePlayback();
    });
  }

  audio.addEventListener("loadedmetadata", () => {
    if (!Number.isFinite(audio.duration)) return;
    progress.max = audio.duration;
    music.querySelector("[data-duration]").textContent = format(audio.duration);
  });
  audio.addEventListener("timeupdate", updatePosition);
  audio.addEventListener("play", updatePlayback);
  audio.addEventListener("pause", updatePlayback);
  audio.addEventListener("ended", () => {
    if (!audio.ended || !tracks.length) return;
    if (track + 1 < tracks.length && !document.hidden && !music.closest("[hidden]")) playTrack(track + 1);
    else updatePlayback();
  });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) audio.pause();
  });
  window.addEventListener("pagehide", () => audio.pause());

  music.querySelector(".demo-controls").addEventListener("click", event => {
    message.hidden = true;
    switch (event.target.closest("button")?.dataset.action) {
      case "previous": return playTrack(track - 1);
      case "next": return playTrack(track + 1);
      case "pause": return audio.paused ? playTrack() : audio.pause();
      case "rewind": audio.currentTime = Math.max(0, audio.currentTime - 10); break;
      case "forward":
        if (audio.currentTime + 10 >= audio.duration && limitForward) {
          message.textContent = "Faltam 10 segundos ou menos para o fim da faixa.";
          message.hidden = false;
          return;
        }
        if (Number.isFinite(audio.duration)) audio.currentTime = Math.min(audio.duration, audio.currentTime + 10);
        break;
      case "loop":
        setLoop(!audio.loop);
        break;
      case "queue":
        showQueue(detail.hidden);
        break;
    }
  });

  function setLoop(enabled) {
    audio.loop = enabled;
    control("loop").textContent = enabled ? "🔂 Repetindo" : "🔂 Repetir";
    control("loop").setAttribute("aria-pressed", String(enabled));
  }

  function showQueue(visible) {
    detail.hidden = !visible;
    control("queue").setAttribute("aria-expanded", String(visible));
  }

  function clear() {
    audio.pause();
    if (audio.hasAttribute("src")) {
      audio.removeAttribute("src");
      audio.load();
    }
    tracks.length = 0;
    track = 0;
    setLoop(false);
    showQueue(false);
    message.hidden = true;
  }

  function enqueue(items) {
    if (audio.ended || audio.error) clear();
    const start = !tracks.length;
    tracks.push(...items);
    if (start) playTrack(0);
    else updateQueue();
    return {start, pending:tracks.length - track - 1};
  }

  return {audio, playTrack, enqueue, clear};
}
