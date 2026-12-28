const body = document.body;
const appShell = document.querySelector("#app-shell");
const state = document.querySelector("#state");
const connectionDot = document.querySelector("#connection-dot");
const viewTitle = document.querySelector("#view-title");
const readings = document.querySelector("#readings");
const oxygenReadings = document.querySelector("#oxygen-readings");
const dtcsContent = document.querySelector("#dtcs-content");
const freezeFrameContent = document.querySelector("#freeze-frame-content");
const readinessContent = document.querySelector("#readiness-content");
const vehicleInformationContent = document.querySelector("#vehicle-information-content");
const adapterDiagnosticsContent = document.querySelector("#adapter-diagnostics-content");
const connectionGate = document.querySelector("#connection-gate");
const connectionCopy = document.querySelector("#connection-copy");
const errorModal = document.querySelector("#error-modal");
const errorMessage = document.querySelector("#error-message");
const vehicleName = document.querySelector("#vehicle-name");
const vehicleVin = document.querySelector("#vehicle-vin");
let socket;
let scannerReady = false;
let oxygenRun = 0;
let oxygenTimer;

const viewNames = { overview: "Resumen", "live-data": "Datos en vivo", dtcs: "Códigos DTC", readiness: "Readiness", vehicle: "Vehículo" };
const stateLabels = { disconnected: "Sin conectar", connecting: "Conectando…", initializing: "Inicializando…", ready: "Listo", error: "Error de conexión" };

function setText(element, message) { element.textContent = message; }

function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  const isDark = theme === "dark";
  document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
    button.textContent = isDark ? "Modo claro" : "Modo noche";
    button.setAttribute("aria-pressed", String(isDark));
  });
  localStorage.setItem("garage-scanner-theme", theme);
}

function setConnectionState(value) {
  scannerReady = value === "ready";
  state.textContent = stateLabels[value] || value;
  connectionDot.classList.toggle("is-ready", scannerReady);
  body.classList.toggle("is-connected", scannerReady);
  appShell.setAttribute("aria-hidden", String(!scannerReady));
  connectionGate.hidden = scannerReady;
  document.querySelectorAll("[data-requires-connection]").forEach((control) => { control.disabled = !scannerReady; });
}

function setView(viewId) {
  if (!scannerReady || !viewNames[viewId]) return;
  if (viewId !== "live-data") stopOxygenMonitoring();
  document.querySelectorAll(".view").forEach((view) => { const active = view.id === viewId; view.hidden = !active; view.classList.toggle("is-active", active); });
  document.querySelectorAll("[data-view-link]").forEach((link) => link.classList.toggle("is-active", link.dataset.viewLink === viewId));
  viewTitle.textContent = viewNames[viewId];
}

function showError(message) { errorMessage.textContent = message || "No fue posible completar la conexión."; errorModal.hidden = false; document.querySelector("#retry-connect").focus(); }
function closeError() { errorModal.hidden = true; }

async function finishConnection() {
  setConnectionState("ready");
  closeError();
  await loadVehicle();
  setView("overview");
}

async function refreshState() {
  try { const response = await fetch("/api/status"); const data = await response.json(); setConnectionState(data.state); if (data.state === "ready") { closeError(); await loadVehicle(); } }
  catch { setConnectionState("disconnected"); }
}

async function connectAdapter() {
  const button = document.querySelector("#connect"); button.disabled = true; setText(connectionCopy, "Buscando e inicializando el adaptador…");
  try {
    const response = await fetch("/api/connect", { method: "POST" }); const data = await response.json();
    if (!response.ok) {
      await refreshState();
      if (scannerReady) { await finishConnection(); return; }
      setConnectionState("error"); showError(data.detail); return;
    }
    await finishConnection();
  } catch { setConnectionState("error"); showError("No se pudo comunicar con Gravitar."); }
  finally { button.disabled = false; setText(connectionCopy, "Busca un adaptador ELM327 compatible conectado a esta computadora. El diagnóstico se realiza localmente."); }
}

async function loadVehicle() {
  vehicleName.textContent = "Vehículo desconocido"; vehicleVin.textContent = "No se encontró información estándar";
  try { const response = await fetch("/api/vehicle"); const data = await response.json(); if (response.ok && data.vin) { vehicleName.textContent = "Vehículo detectado"; vehicleVin.textContent = `VIN: ${data.vin}`; } }
  catch { /* Vehicle information is optional and must not block diagnostics. */ }
}

function createVehicleInformationCard(label, values) {
  const card = document.createElement("article");
  card.className = "vehicle-information-card";
  const heading = document.createElement("p");
  heading.textContent = label;
  const value = document.createElement("strong");
  value.textContent = values.length ? values.join(" · ") : "No disponible";
  if (!values.length) value.classList.add("is-unavailable");
  card.append(heading, value);
  return card;
}

async function loadVehicleInformation() {
  stopMonitoring();
  setText(vehicleInformationContent, "Consultando información del vehículo…");
  try {
    const response = await fetch("/api/vehicle-information");
    const data = await response.json();
    if (!response.ok) { setText(vehicleInformationContent, data.detail); return; }
    vehicleInformationContent.replaceChildren();
    vehicleInformationContent.classList.remove("empty-state");
    vehicleInformationContent.append(
      createVehicleInformationCard("VIN", data.vin ? [data.vin] : []),
      createVehicleInformationCard("ID de calibración", data.calibration_ids),
      createVehicleInformationCard("CVN", data.calibration_verification_numbers),
    );
  } catch {
    setText(vehicleInformationContent, "No se pudo consultar la información del vehículo.");
  }
}

async function loadAdapterDiagnostics() {
  stopMonitoring();
  setText(adapterDiagnosticsContent, "Comprobando el enlace con el vehículo…");
  try {
    const response = await fetch("/api/adapter-diagnostics");
    const data = await response.json();
    if (!response.ok) { setText(adapterDiagnosticsContent, data.detail); return; }
    adapterDiagnosticsContent.replaceChildren();
    adapterDiagnosticsContent.classList.remove("empty-state");
    adapterDiagnosticsContent.classList.add("adapter-diagnostics-grid");
    adapterDiagnosticsContent.append(
      createVehicleInformationCard("Adaptador", [data.adapter_identity]),
      createVehicleInformationCard("Protocolo activo", [data.protocol_description]),
      createVehicleInformationCard("Código de protocolo", [data.protocol_number]),
    );
  } catch {
    setText(adapterDiagnosticsContent, "No se pudo comprobar el enlace con el vehículo.");
  }
}

function stopOxygenMonitoring() {
  oxygenRun += 1;
  clearTimeout(oxygenTimer);
  oxygenTimer = undefined;
  document.querySelector("#read-oxygen").textContent = "Leer sensores seleccionados";
}

function stopMonitoring() { stopOxygenMonitoring(); if (socket) socket.close(); socket = undefined; document.querySelector("#monitor").textContent = "Iniciar monitoreo"; }
function selectedPids(selector) { return [...document.querySelectorAll(selector)].filter((input) => input.checked).map((input) => Number(input.dataset.livePid || input.dataset.oxygenPid)); }

function readingStatus(reading) {
  if (reading.pid === 5 && reading.value >= 110) return { label: "Temperatura alta", tone: "critical" };
  if (reading.pid === 5 && reading.value >= 105) return { label: "Precaución", tone: "warning" };
  return { label: "Normal", tone: "normal" };
}

function createReadingCards(container, values, formatter, statusFor = () => ({ label: "Normal", tone: "normal" })) {
  container.replaceChildren(); container.classList.remove("empty-state");
  values.forEach((value) => {
    const status = statusFor(value); const card = document.createElement("article"); card.className = `metric-card metric-card-${status.tone}`;
    const label = document.createElement("p"); label.textContent = value.name;
    const reading = document.createElement("strong"); reading.textContent = formatter(value);
    const badge = document.createElement("span"); badge.className = "metric-status"; badge.textContent = status.label;
    card.append(label, reading, badge); container.append(card);
  });
}

async function loadDtcs() {
  stopMonitoring(); setText(dtcsContent, "Leyendo códigos…");
  try { const response = await fetch("/api/dtcs"); const data = await response.json(); if (!response.ok) { setText(dtcsContent, data.detail); return; } dtcsContent.replaceChildren(); dtcsContent.classList.remove("empty-state"); Object.entries(data).forEach(([name, codes]) => { const group = document.createElement("article"); group.className = "dtc-group"; const title = document.createElement("h3"); title.textContent = name; const codeList = document.createElement("p"); codeList.textContent = codes.join(", ") || "Sin códigos"; group.append(title, codeList); dtcsContent.append(group); }); }
  catch { setText(dtcsContent, "No se pudieron leer los códigos DTC."); }
}

async function loadFreezeFrame() {
  stopMonitoring();
  setText(freezeFrameContent, "Leyendo freeze frame…");

  try {
    const response = await fetch("/api/freeze-frame");
    const data = await response.json();

    if (!response.ok) {
      setText(freezeFrameContent, data.detail);
      return;
    }

    if (!data.dtc) {
      setText(freezeFrameContent, "El vehículo no tiene freeze frame disponible.");
      return;
    }

    freezeFrameContent.replaceChildren();
    freezeFrameContent.classList.remove("empty-state");
    const summary = document.createElement("p");
    summary.className = "freeze-frame-dtc";
    summary.textContent = `DTC que generó la captura: ${data.dtc}`;
    freezeFrameContent.append(summary);

    const readingsContainer = document.createElement("div");
    readingsContainer.className = "metric-grid";
    freezeFrameContent.append(readingsContainer);

    if (data.readings.length) {
      createReadingCards(readingsContainer, data.readings, (reading) => `${reading.value} ${reading.unit}`, readingStatus);
    } else {
      const unavailable = document.createElement("p");
      unavailable.className = "empty-state";
      unavailable.textContent = "La ECU no proporcionó valores de sensores para esta captura.";
      readingsContainer.append(unavailable);
    }
  } catch {
    setText(freezeFrameContent, "No se pudo leer el freeze frame.");
  }
}

function createReadinessReport(title, report) {
  const section = document.createElement("section"); section.className = "readiness-report"; const heading = document.createElement("div"); const titleElement = document.createElement("h3"); titleElement.textContent = title; const summary = document.createElement("p"); summary.textContent = `MIL: ${report.mil_on ? "encendida" : "apagada"} · Códigos: ${report.diagnostic_trouble_code_count} · Encendido: ${report.ignition_type === "spark" ? "gasolina" : "diésel"}`; heading.append(titleElement, summary); section.append(heading); const monitors = document.createElement("div"); monitors.className = "monitor-grid"; report.monitors.forEach((monitor) => { const card = document.createElement("article"); card.className = "monitor-card"; const name = document.createElement("span"); name.textContent = monitor.name; const status = document.createElement("strong"); status.textContent = !monitor.supported ? "No compatible" : monitor.complete ? "Listo" : "No listo"; status.classList.add(!monitor.supported ? "is-unsupported" : monitor.complete ? "is-ready" : "is-not-ready"); card.append(name, status); monitors.append(card); }); section.append(monitors); return section;
}

async function loadReadiness() {
  stopMonitoring(); setText(readinessContent, "Consultando monitores…");
  try { const response = await fetch("/api/readiness"); const data = await response.json(); if (!response.ok) { setText(readinessContent, data.detail); return; } readinessContent.replaceChildren(); readinessContent.classList.remove("empty-state"); readinessContent.append(createReadinessReport("Desde el último borrado de DTC", data.since_clear)); if (data.current_drive) readinessContent.append(createReadinessReport("Ciclo de conducción actual", data.current_drive)); else { const unavailable = document.createElement("p"); unavailable.className = "empty-state"; unavailable.textContent = "El vehículo no proporciona datos para el ciclo de conducción actual."; readinessContent.append(unavailable); } }
  catch { setText(readinessContent, "No se pudieron leer los monitores de readiness."); }
}

async function loadOxygenSensors() {
  if (oxygenTimer !== undefined) {
    stopOxygenMonitoring();
    oxygenTimer = undefined;
    return;
  }
  const pids = selectedPids("[data-oxygen-pid]");
  if (!pids.length) { setText(oxygenReadings, "Selecciona al menos un sensor de oxígeno."); return; }
  stopMonitoring();
  const run = oxygenRun;
  const continuous = document.querySelector("#oxygen-continuous").checked;
  setText(oxygenReadings, "Leyendo sensores de oxígeno…");
  if (continuous) {
    oxygenTimer = null;
    document.querySelector("#read-oxygen").textContent = "Detener lectura de oxígeno";
  }
  async function collect() {
    let stage = "connection";
    try {
      const query = pids.map((pid) => `pids=${pid}`).join("&");
      const response = await fetch(`/api/oxygen-sensors?${query}`, { cache: "no-store" });
      stage = "response";
      const text = await response.text();
      if (run !== oxygenRun) return;
      let data;
      try { data = JSON.parse(text); }
      catch { throw new Error(`El servidor devolvió una respuesta no válida (HTTP ${response.status}). Revisa la consola donde ejecutaste Gravitar.`); }
      if (!response.ok) {
        const detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail || data);
        throw new Error(`Consulta de oxígeno rechazada (HTTP ${response.status}): ${detail}`);
      }
      stage = "render";
      if (!Array.isArray(data)) throw new Error("La respuesta no contiene una lista de sensores. Reinicia el servidor y recarga la página.");
      renderOxygenReadings(data);
      if (continuous) oxygenTimer = setTimeout(collect, 500);
    } catch (error) {
      if (run !== oxygenRun) return;
      const message = stage === "connection"
        ? "No se pudo contactar al servidor de Gravitar. Comprueba que esté ejecutándose y vuelve a conectar el adaptador."
        : stage === "render"
          ? `No se pudo mostrar la lectura: ${error.message}`
          : error.message;
      setText(oxygenReadings, message);
      stopOxygenMonitoring();
    }
  }
  await collect();
}

function renderOxygenReadings(values) {
  oxygenReadings.replaceChildren();
  const labels = { unsupported: "PID no soportado", not_present: "Sensor no instalado según la ECU", no_data: "Sin datos", error: "Error de respuesta" };
  values.forEach((reading) => {
    const card = document.createElement("article");
    card.className = "oxygen-reading-card";
    const title = document.createElement("p");
    title.textContent = `Banco ${reading.bank}, sensor ${reading.sensor}`;
    const value = document.createElement("strong");
    value.textContent = reading.voltage === null ? "—" : `${reading.voltage.toFixed(3)} V`;
    const status = document.createElement("p");
    status.textContent = reading.status === "available"
      ? `STFT: ${reading.short_term_fuel_trim === null ? "No aplica" : `${reading.short_term_fuel_trim.toFixed(1)} %`} · Lectura recibida`
      : labels[reading.status];
    card.append(title, value, status);
    if (reading.location_confirmed === false && reading.status !== "unsupported") {
      const note = document.createElement("p");
      note.textContent = "La ECU no confirma la ubicación; se consultó el PID directamente.";
      card.append(note);
    }
    if (reading.error) {
      const error = document.createElement("p");
      error.textContent = reading.error;
      card.append(error);
    }
    if (reading.raw_response || reading.presence_response) {
      const details = document.createElement("details");
      const summary = document.createElement("summary");
      summary.textContent = "Respuesta de la ECU";
      const raw = document.createElement("pre");
      raw.textContent = [
        reading.presence_response ? `0113 → ${reading.presence_response}` : null,
        reading.raw_response ? `01${reading.pid.toString(16).toUpperCase().padStart(2, "0")} → ${reading.raw_response}` : null,
      ].filter(Boolean).join("\n");
      const help = document.createElement("p");
      help.textContent = "La lectura se pausa al abrir este detalle. Pulsa Leer sensores seleccionados para reanudarla.";
      const copy = document.createElement("button");
      copy.type = "button";
      copy.className = "button button-secondary";
      copy.textContent = "Copiar respuesta";
      copy.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(raw.textContent);
          copy.textContent = "Copiado";
        } catch {
          copy.textContent = "Selecciona el texto para copiarlo";
          const selection = window.getSelection();
          const range = document.createRange();
          range.selectNodeContents(raw);
          selection.removeAllRanges();
          selection.addRange(range);
        }
      });
      details.addEventListener("toggle", () => {
        if (details.open) stopOxygenMonitoring();
      });
      details.append(summary, help, raw, copy);
      card.append(details);
    }
    oxygenReadings.append(card);
  });
}

async function disconnectAdapter() { stopMonitoring(); await fetch("/api/disconnect", { method: "POST" }); setConnectionState("disconnected"); vehicleName.textContent = "Vehículo desconocido"; vehicleVin.textContent = "Conecta el adaptador para identificarlo"; }

function startMonitoring() {
  stopOxygenMonitoring();
  const pids = selectedPids("[data-live-pid]"); if (!pids.length) { setText(readings, "Selecciona al menos un sensor para monitorear."); return; } if (socket) { stopMonitoring(); return; }
  socket = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/live-data`);
  socket.onopen = () => { socket.send(JSON.stringify({ pids, interval: 0.5 })); document.querySelector("#monitor").textContent = "Detener monitoreo"; };
  socket.onmessage = ({ data }) => { const payload = JSON.parse(data); if (payload.error) { showError(payload.error); return; } createReadingCards(readings, payload.readings, (reading) => `${reading.value} ${reading.unit}`, readingStatus); };
  socket.onclose = () => { socket = undefined; document.querySelector("#monitor").textContent = "Iniciar monitoreo"; };
}

document.querySelectorAll("[data-view-link]").forEach((link) => link.addEventListener("click", (event) => { event.preventDefault(); setView(link.dataset.viewLink); }));
document.querySelectorAll("[data-theme-toggle]").forEach((button) => button.addEventListener("click", () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark")));
document.querySelector("#connect").onclick = connectAdapter; document.querySelector("#retry-connect").onclick = () => { closeError(); connectAdapter(); }; document.querySelector("#close-error").onclick = closeError;
document.querySelector("#disconnect").onclick = disconnectAdapter; document.querySelector("#monitor").onclick = startMonitoring; document.querySelector("#read-oxygen").onclick = loadOxygenSensors; document.querySelector("#read-dtcs").onclick = loadDtcs; document.querySelector("#read-readiness").onclick = loadReadiness;
document.querySelector("#read-freeze-frame").onclick = loadFreezeFrame;
document.querySelector("#read-vehicle-information").onclick = loadVehicleInformation;
document.querySelector("#read-adapter-diagnostics").onclick = loadAdapterDiagnostics;
document.querySelector("#clear-dtcs").onclick = async () => { stopMonitoring(); if (prompt("Escribe CLEAR para borrar códigos almacenados y pendientes, freeze frame y reiniciar readiness.") !== "CLEAR") return; const response = await fetch("/api/dtcs/clear", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ confirmation: "CLEAR" }) }); if (response.ok) { await loadDtcs(); } else { showError((await response.json()).detail); } };

setTheme(localStorage.getItem("garage-scanner-theme") || "light");
refreshState();
window.addEventListener("pagehide", stopMonitoring);
document.addEventListener("visibilitychange", () => { if (document.hidden) stopMonitoring(); });
