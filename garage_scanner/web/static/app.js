const state = document.querySelector("#state");
const connectionDot = document.querySelector("#connection-dot");
const viewTitle = document.querySelector("#view-title");
const readings = document.querySelector("#readings");
const oxygenReadings = document.querySelector("#oxygen-readings");
const dtcsContent = document.querySelector("#dtcs-content");
let socket;

const viewNames = { summary: "Resumen", "live-data": "Datos en vivo", dtcs: "Códigos DTC" };

function setText(element, message) { element.textContent = message; }

function setView(viewId) {
  document.querySelectorAll(".view").forEach((view) => {
    const active = view.id === viewId;
    view.hidden = !active;
    view.classList.toggle("is-active", active);
  });
  document.querySelectorAll("[data-view-link]").forEach((link) => {
    link.classList.toggle("is-active", link.dataset.viewLink === viewId);
  });
  viewTitle.textContent = viewNames[viewId];
}

function setConnectionState(value) {
  state.textContent = value;
  connectionDot.classList.toggle("is-ready", value === "ready" || value === "monitoring");
}

async function refreshState() {
  try {
    const response = await fetch("/api/status");
    setConnectionState((await response.json()).state);
  } catch { setConnectionState("sin conexión"); }
}

function stopMonitoring() {
  if (socket) socket.close();
  socket = undefined;
  document.querySelector("#monitor").textContent = "Iniciar monitoreo";
}

function selectedPids(selector) {
  return [...document.querySelectorAll(selector)].filter((input) => input.checked).map((input) => Number(input.dataset.livePid || input.dataset.oxygenPid));
}

function createReadingCards(container, values, formatter) {
  container.replaceChildren();
  values.forEach((value) => {
    const card = document.createElement("article");
    card.className = "reading-card";
    const label = document.createElement("p"); label.textContent = value.name;
    const reading = document.createElement("strong"); reading.textContent = formatter(value);
    card.append(label, reading); container.append(card);
  });
}

async function loadDtcs() {
  stopMonitoring(); setText(dtcsContent, "Leyendo códigos…");
  try {
    const response = await fetch("/api/dtcs"); const data = await response.json();
    if (!response.ok) { setText(dtcsContent, data.detail); return; }
    dtcsContent.replaceChildren(); dtcsContent.classList.remove("empty-state");
    Object.entries(data).forEach(([name, codes]) => {
      const group = document.createElement("article"); group.className = "dtc-group";
      const title = document.createElement("h3"); title.textContent = name;
      const codeList = document.createElement("p"); codeList.textContent = codes.join(", ") || "Sin códigos";
      group.append(title, codeList); dtcsContent.append(group);
    });
  } catch { setText(dtcsContent, "No se pudieron leer los códigos DTC."); }
}

async function loadOxygenSensors() {
  const pids = selectedPids("[data-oxygen-pid]");
  if (!pids.length) { setText(oxygenReadings, "Selecciona al menos un sensor de oxígeno."); return; }
  stopMonitoring(); setText(oxygenReadings, "Leyendo sensores de oxígeno…");
  try {
    const query = pids.map((pid) => `pids=${pid}`).join("&");
    const response = await fetch(`/api/oxygen-sensors?${query}`); const data = await response.json();
    if (!response.ok) { setText(oxygenReadings, data.detail); return; }
    createReadingCards(oxygenReadings, data, (reading) => `${reading.voltage.toFixed(3)} V · STFT ${reading.short_term_fuel_trim.toFixed(1)} %`);
  } catch { setText(oxygenReadings, "No se pudieron leer los sensores de oxígeno."); }
}

async function changeConnection(path) {
  if (path.endsWith("disconnect")) stopMonitoring();
  const response = await fetch(path, { method: "POST" }); const data = await response.json();
  setConnectionState(response.ok ? data.state : data.detail);
}

function startMonitoring() {
  const pids = selectedPids("[data-live-pid]");
  if (!pids.length) { setText(readings, "Selecciona al menos un sensor para monitorear."); return; }
  if (socket) { stopMonitoring(); return; }
  socket = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/live-data`);
  socket.onopen = () => { socket.send(JSON.stringify({ pids, interval: 0.5 })); document.querySelector("#monitor").textContent = "Detener monitoreo"; };
  socket.onmessage = ({ data }) => { const payload = JSON.parse(data); if (payload.error) { setConnectionState(`Error: ${payload.error}`); return; } createReadingCards(readings, payload.readings, (reading) => `${reading.value} ${reading.unit}`); };
  socket.onclose = () => { socket = undefined; document.querySelector("#monitor").textContent = "Iniciar monitoreo"; };
}

document.querySelectorAll("[data-view-link]").forEach((link) => link.addEventListener("click", () => setView(link.dataset.viewLink)));
document.querySelector("#connect").onclick = () => changeConnection("/api/connect");
document.querySelector("#summary-connect").onclick = () => changeConnection("/api/connect");
document.querySelector("#disconnect").onclick = () => changeConnection("/api/disconnect");
document.querySelector("#monitor").onclick = startMonitoring;
document.querySelector("#read-oxygen").onclick = loadOxygenSensors;
document.querySelector("#read-dtcs").onclick = loadDtcs;
document.querySelector("#clear-dtcs").onclick = async () => {
  stopMonitoring();
  if (prompt("Escribe CLEAR para borrar códigos almacenados y pendientes, freeze frame y reiniciar readiness.") !== "CLEAR") return;
  const response = await fetch("/api/dtcs/clear", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ confirmation: "CLEAR" }) });
  setConnectionState(response.ok ? "Códigos borrados; readiness reiniciado." : (await response.json()).detail); await loadDtcs();
};

refreshState();
