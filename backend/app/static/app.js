"use strict";

const RECORD_MS = 8000;
const $ = (id) => document.getElementById(id);
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

// textContent partout : un titre venu du catalogue ne peut pas injecter de HTML.
function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

const bars = Array.from({ length: 20 }, (_, i) => {
  const bar = document.createElementNS("http://www.w3.org/2000/svg", "rect");
  bar.setAttribute("x", i * 6 + 1);
  bar.setAttribute("width", 3.5);
  bar.setAttribute("rx", 1.5);
  $("bars").append(bar);
  return bar;
});

function drawBars(levels) {
  bars.forEach((bar, i) => {
    const h = 4 + levels[i] * 34;
    bar.setAttribute("height", h);
    bar.setAttribute("y", 20 - h / 2);
  });
}
const REST = bars.map((_, i) => 0.25 + 0.2 * Math.sin(i * 0.9));
drawBars(REST);

function setStatus(text, isError = false) {
  $("status").textContent = text;
  $("status").classList.toggle("error", isError);
}

async function api(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = typeof body.detail === "string" ? body.detail : "La demande a échoué.";
    throw new Error(detail);
  }
  return response.json();
}

async function identify(blob, name) {
  setStatus("Recherche en cours…");
  $("record").disabled = true;
  $("results").hidden = true;
  try {
    const form = new FormData();
    form.append("file", blob, name);
    const { job_id: id } = await api("/v1/identify", { method: "POST", body: form });
    for (let i = 0; i < 120; i++) {
      const job = await api(`/v1/jobs/${id}`);
      if (job.status === "done") return showResult(job.result);
      if (job.status === "failed") throw new Error(job.error);
      await wait(i < 10 ? 200 : 1000);
    }
    throw new Error("La recherche prend trop de temps. Vérifie que le worker est lancé.");
  } catch (error) {
    setStatus(error.message, true);
  } finally {
    $("record").disabled = false;
  }
}

function matchCard(match, kind) {
  const card = el("article", "match");
  card.append(el("p", `kind ${kind}`, kind === "video" ? "Vidéo" : "Musique"));
  card.append(el("h3", "", match.title));
  if (match.author) card.append(el("p", "", match.author));
  const track = el("div", "track");
  const cursor = el("i");
  cursor.style.left = `${Math.min(99, (100 * match.position_s) / match.duration_s)}%`;
  track.append(cursor);
  card.append(track);
  const facts = [
    `Passage à ${clock(match.position_s)} sur ${clock(match.duration_s)}`,
    `confiance ${Math.round(match.confidence * 100)} %`,
  ];
  if (match.framing && match.framing !== "original") facts.push(`cadrage : ${match.framing}`);
  card.append(el("p", "meta", facts.join(", ")));
  if (match.source_url) {
    const link = el("a", "", "Ouvrir la source");
    link.href = match.source_url;
    link.rel = "noopener noreferrer";
    link.target = "_blank";
    card.append(link);
  }
  return card;
}

function showResult(result) {
  const cards = ["music", "video"].filter((k) => result[k]).map((k) => matchCard(result[k], k));
  $("results").replaceChildren(...cards);
  $("results").hidden = cards.length === 0;
  setStatus(
    cards.length
      ? `Trouvé en ${Math.round(result.timings.total_ms)} ms.`
      : "Aucune correspondance. Essaie un extrait plus long ou plus net.",
  );
}

async function record() {
  let stream;
  try {
    // Sans traitement de la voix : il déforme la musique.
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false },
    });
  } catch {
    setStatus("Micro indisponible. Autorise-le dans le navigateur ou choisis un fichier.", true);
    return;
  }
  const context = new AudioContext();
  const analyser = context.createAnalyser();
  analyser.fftSize = 64;
  context.createMediaStreamSource(stream).connect(analyser);
  const levels = new Uint8Array(analyser.frequencyBinCount);

  const recorder = new MediaRecorder(stream);
  const chunks = [];
  recorder.ondataavailable = (event) => chunks.push(event.data);
  const stopped = new Promise((resolve) => (recorder.onstop = resolve));

  $("record").disabled = true;
  $("record-label").textContent = "J'écoute…";
  recorder.start();
  const end = performance.now() + RECORD_MS;
  const animate = () => {
    analyser.getByteFrequencyData(levels);
    drawBars(bars.map((_, i) => levels[i] / 255));
    if (performance.now() < end) requestAnimationFrame(animate);
  };
  animate();
  await wait(RECORD_MS);
  recorder.stop();
  await stopped;

  stream.getTracks().forEach((track) => track.stop());
  await context.close();
  drawBars(REST);
  $("record-label").textContent = "Écouter";
  await identify(new Blob(chunks, { type: recorder.mimeType }), "micro");
}

async function loadCatalog() {
  const query = new URLSearchParams({ q: $("search").value, limit: "30" });
  const [items, stats] = await Promise.all([api(`/v1/catalog?${query}`), api("/v1/stats")]);
  $("stats").textContent =
    `${stats.musics} musiques, ${stats.videos} vidéos, ` +
    `${(stats.audio_fingerprints + stats.video_fingerprints).toLocaleString("fr")} empreintes`;
  const rows = items.map((m) => {
    const row = el("li");
    const name = el("span", "name", m.author ? `${m.title}, ${m.author}` : m.title);
    row.append(name, el("span", "meta", `${m.kind === "video" ? "Vidéo" : "Musique"} ${clock(m.duration_s)}`));
    return row;
  });
  $("catalog").replaceChildren(...(rows.length ? rows : [el("li", "meta", "Aucun média.")]));
}

let searchTimer;
$("search").addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => loadCatalog().catch((e) => setStatus(e.message, true)), 250);
});
$("record").addEventListener("click", record);
$("file").addEventListener("change", (event) => {
  const [file] = event.target.files;
  if (file) identify(file, file.name);
  event.target.value = "";
});
loadCatalog().catch((error) => setStatus(error.message, true));
