const icons = {
  send: '<svg viewBox="0 0 24 24"><path d="m22 2-7 20-4-9-9-4 20-7Z"/><path d="M22 2 11 13"/></svg>',
  mic: '<svg viewBox="0 0 24 24"><path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><path d="M12 19v3"/></svg>',
  square: '<svg viewBox="0 0 24 24"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>',
  x: '<svg viewBox="0 0 24 24"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>',
  moon: '<svg viewBox="0 0 24 24"><path d="M12 3a6 6 0 0 0 9 7.4A9 9 0 1 1 12 3Z"/></svg>',
  sun: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.9 4.9 1.4 1.4"/><path d="m17.7 17.7 1.4 1.4"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.3 17.7-1.4 1.4"/><path d="m19.1 4.9-1.4 1.4"/></svg>',
  volume2: '<svg viewBox="0 0 24 24"><path d="M11 5 6 9H2v6h4l5 4V5Z"/><path d="M15.5 8.5a5 5 0 0 1 0 7"/><path d="M19 5a9 9 0 0 1 0 14"/></svg>',
  volumeX: '<svg viewBox="0 0 24 24"><path d="M11 5 6 9H2v6h4l5 4V5Z"/><path d="m22 9-6 6"/><path d="m16 9 6 6"/></svg>',
  pause: '<svg viewBox="0 0 24 24"><path d="M10 4H6v16h4V4Z"/><path d="M18 4h-4v16h4V4Z"/></svg>',
};

const state = {
  config: null,
  sessionId: null,
  traces: [],
  pendingAudio: null,
  audioPreviewUrl: "",
  audioChunks: [],
  audioTranscript: "",
  finalTranscript: "",
  mediaStream: null,
  mediaRecorder: null,
  wavRecorder: null,
  audioContext: null,
  audioSource: null,
  audioProcessor: null,
  audioGain: null,
  audioSamples: [],
  audioSampleRate: 0,
  speechRecognition: null,
  recordingStartedAt: 0,
  recordingTimer: null,
  stopRecordingResolver: null,
  replyAudioEnabled: localStorage.getItem("replyAudioEnabled") !== "false",
  isSending: false,
  isPlayingAudio: false,
  activeAudio: null,
  activeAudioId: "",
  activeAudioButton: null,
  user: null,
  users: [],
  emailDeliveryConfigured: false,
  emailConfig: null,
  activeView: "chat",
};

const $ = (selector) => document.querySelector(selector);
const authGate = $("#authGate");
const loginPanel = $("#loginPanel");
const passwordPanel = $("#passwordPanel");
const appShell = $("#appShell");
const loginForm = $("#loginForm");
const passwordForm = $("#passwordForm");
const stream = $("#messageStream");
const promptInput = $("#promptInput");
const composer = $("#composer");
const traceTable = $("#traceTable");
const recordButton = $("#recordButton");
const discardAudioButton = $("#discardAudioButton");
const audioPreview = $("#audioPreview");
const defaultPrompt = promptInput.value.trim();

function setStatus(node, message, tone = "") {
  if (!node) return;
  node.textContent = message || "";
  node.classList.toggle("is-error", tone === "error");
  node.classList.toggle("is-ok", tone === "ok");
}

async function apiFetch(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      Accept: "application/json",
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...(options.headers || {}),
    },
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    if (!options.skipAuthHandling && response.status === 401) {
      showLogin();
    }
    if (!options.skipAuthHandling && payload.code === "password_change_required") {
      showPasswordPanel(payload.user);
    }
    throw new Error(payload.detail || "Request failed");
  }
  return payload;
}

function showLogin() {
  appShell.hidden = true;
  authGate.hidden = false;
  loginPanel.hidden = false;
  passwordPanel.hidden = true;
  state.user = null;
}

function showPasswordPanel(user = null) {
  appShell.hidden = true;
  authGate.hidden = false;
  loginPanel.hidden = true;
  passwordPanel.hidden = false;
  state.user = user || state.user;
  setStatus($("#passwordStatus"), "");
}

async function showApp(user) {
  state.user = user;
  authGate.hidden = true;
  appShell.hidden = false;
  await loadConfig();
  renderAdminNavigation();
  setView("chat");
}

function isRecording() {
  return state.mediaRecorder?.state === "recording" || state.wavRecorder?.state === "recording";
}

function setIcon(node, name) {
  const icon = node.classList?.contains("icon") ? node : node.querySelector(".icon");
  if (!icon) return;
  icon.dataset.icon = name;
  icon.innerHTML = icons[name] || "";
}

function installIcons() {
  document.querySelectorAll("[data-icon]").forEach((node) => {
    setIcon(node, node.getAttribute("data-icon"));
  });
}

function applyTheme(theme) {
  const normalized = theme === "dark" ? "dark" : "light";
  document.documentElement.dataset.theme = normalized;
  localStorage.setItem("theme", normalized);
  const button = $("#themeButton");
  setIcon(button, normalized === "dark" ? "sun" : "moon");
  button.setAttribute("aria-pressed", String(normalized === "dark"));
}

function initTheme() {
  const saved = localStorage.getItem("theme");
  const preferred = window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  applyTheme(saved || preferred);
}

function setHealth(label, tone = "ok") {
  const pill = $("#healthPill");
  const dot = pill.querySelector(".status-dot");
  pill.querySelector("span:last-child").textContent = label;
  dot.classList.toggle("is-warn", tone !== "ok");
}

function updateCounter() {
  $("#charCounter").textContent = `${promptInput.value.length} / ${promptInput.maxLength}`;
}

function updateAudioReplyButton() {
  const button = $("#audioReplyButton");
  button.classList.toggle("is-active", state.replyAudioEnabled);
  button.setAttribute("aria-pressed", String(state.replyAudioEnabled));
  setIcon(button, state.replyAudioEnabled ? "volume2" : "volumeX");
}

function setMessageAudioButton(button, playing) {
  if (!button) return;
  button.classList.toggle("is-playing", playing);
  button.setAttribute("aria-pressed", String(playing));
  button.title = playing ? "Pausar áudio do Hermes" : "Ouvir áudio do Hermes";
  button.setAttribute("aria-label", button.title);
  button.innerHTML = icons[playing ? "pause" : "volume2"];
}

function clearActiveAudio() {
  if (state.activeAudio) {
    state.activeAudio.pause();
  }
  setMessageAudioButton(state.activeAudioButton, false);
  state.activeAudio = null;
  state.activeAudioId = "";
  state.activeAudioButton = null;
  state.isPlayingAudio = false;
}

function toggleAgentAudio(audioOutput, audioId, button, autoplay = false) {
  if (!audioOutput?.data || (autoplay && !state.replyAudioEnabled)) return;

  if (state.activeAudio && state.activeAudioId === audioId) {
    if (state.activeAudio.paused) {
      state.activeAudio
        .play()
        .then(() => {
          state.isPlayingAudio = true;
          setMessageAudioButton(button, true);
        })
        .catch(() => {
          state.isPlayingAudio = false;
          setMessageAudioButton(button, false);
        });
    } else {
      state.activeAudio.pause();
      state.isPlayingAudio = false;
      setMessageAudioButton(button, false);
    }
    return;
  }

  clearActiveAudio();
  const player = new Audio(`data:${audioOutput.mime_type || "audio/ogg"};base64,${audioOutput.data}`);
  state.activeAudio = player;
  state.activeAudioId = audioId;
  state.activeAudioButton = button;

  player.onplay = () => {
    state.isPlayingAudio = true;
    setMessageAudioButton(button, true);
  };
  player.onpause = () => {
    if (state.activeAudioId === audioId && !player.ended) {
      state.isPlayingAudio = false;
      setMessageAudioButton(button, false);
    }
  };
  player.onended = () => {
    if (state.activeAudioId === audioId) {
      clearActiveAudio();
    }
  };
  player.onerror = () => {
    if (state.activeAudioId === audioId) {
      clearActiveAudio();
    }
  };
  player.play().catch(() => {
    if (state.activeAudioId === audioId) {
      clearActiveAudio();
    }
  });
}

function addMessage(role, text, meta, audioOutput = null) {
  const wrapper = document.createElement("article");
  wrapper.className = `message is-${role}`;
  let audioControls = null;

  const avatar = document.createElement("div");
  avatar.className = "message-avatar";
  avatar.textContent = role === "user" ? "EU" : "AI";

  const body = document.createElement("div");
  body.className = "message-body";

  const content = document.createElement("div");
  content.className = "message-text";
  content.textContent = text;
  body.appendChild(content);

  if (meta || role === "agent") {
    const footer = document.createElement("div");
    footer.className = "message-meta";
    const detail = document.createElement("span");
    detail.textContent = meta || "";
    footer.appendChild(detail);

    if (role === "agent" && audioOutput?.data) {
      const audioId = `agent-audio-${Date.now()}-${Math.random().toString(16).slice(2)}`;
      const replay = document.createElement("button");
      replay.className = "message-audio-button";
      replay.type = "button";
      replay.title = "Ouvir áudio do Hermes";
      replay.setAttribute("aria-label", "Ouvir áudio do Hermes");
      replay.setAttribute("aria-pressed", "false");
      replay.innerHTML = icons.volume2;
      replay.addEventListener("click", () => toggleAgentAudio(audioOutput, audioId, replay));
      audioControls = { audioId, button: replay };
      footer.appendChild(replay);
    }
    body.appendChild(footer);
  }

  wrapper.append(avatar, body);
  stream.appendChild(wrapper);
  stream.scrollTop = stream.scrollHeight;
  return audioControls;
}

function renderTrace(events) {
  state.traces = events || [];
  traceTable.replaceChildren();
  $("#traceCount").textContent = `${state.traces.length} eventos`;

  if (!state.traces.length) {
    const empty = document.createElement("div");
    empty.className = "trace-row";
    empty.innerHTML = "<strong>aguardando</strong><span class='trace-status warn'>idle</span><code>sem execução ativa</code><code>0 ms</code>";
    traceTable.appendChild(empty);
    return;
  }

  state.traces.forEach((event) => {
    const row = document.createElement("div");
    row.className = "trace-row";

    const label = document.createElement("strong");
    label.textContent = event.label || "event";

    const status = document.createElement("span");
    status.className = `trace-status ${event.status === "pass" ? "" : "warn"}`;
    status.textContent = event.status || "info";

    const detail = document.createElement("code");
    detail.textContent = event.detail || "";

    const duration = document.createElement("code");
    duration.textContent = `${event.duration_ms || 0} ms`;

    row.append(label, status, detail, duration);
    traceTable.appendChild(row);
  });
}

function updateMetrics(metrics = {}) {
  $("#latencyMetric").textContent = `${metrics.latency_ms ?? 0} ms`;
  $("#tokenMetric").textContent = String(metrics.tokens ?? 0);
  $("#costMetric").textContent = String(metrics.estimated_cost ?? 0);
  $("#safetyMetric").textContent = String(metrics.safety ?? "checked");
}

function controlsPayload() {
  return {
    temperature: Number($("#temperatureControl").value),
    audio_response: state.replyAudioEnabled,
  };
}

function sessionDisplayLabel() {
  return state.config?.browser_display_name || state.sessionId || "nova sessão";
}

async function loadConfig() {
  state.config = await apiFetch("api/config");
  if (state.config.browser_session_id) {
    state.sessionId = state.config.browser_session_id;
    $("#sessionLabel").textContent = sessionDisplayLabel();
  }

  $("#sidebarMode").textContent = state.config.mode;
  $("#adapterState").textContent = state.config.agent_configured ? state.config.mode : "não configurado";
  $("#modelState").textContent = state.config.agent_display_name || state.config.agent_model || state.config.mode;
  $("#audioState").textContent = `${state.config.audio_input_enabled ? "STT ativo" : "STT off"} · ${
    state.config.audio_response_enabled ? "TTS ativo" : "TTS off"
  }`;
  $("#guardrailState").textContent = state.config.guardrails_enabled
    ? `${state.config.guardrails_mode} · ${state.config.guardrails_stages.join(",")}`
    : "demo";

  promptInput.maxLength = state.config.max_message_chars;
  recordButton.disabled = !state.config.audio_input_enabled;
  setHealth(state.config.agent_configured ? "pronto" : "pendente", state.config.agent_configured ? "ok" : "warn");
  updateCounter();
  updateAudioControls();
}

async function checkAuth() {
  try {
    const payload = await apiFetch("api/auth/me", { skipAuthHandling: true });
    state.emailDeliveryConfigured = Boolean(payload.email_delivery_configured);
    if (payload.authenticated) {
      if (payload.user?.must_change_password) {
        showPasswordPanel(payload.user);
        return;
      }
      await showApp(payload.user);
      return;
    }
  } catch {
    // Keep the login screen visible.
  }
  showLogin();
}

function renderAdminNavigation() {
  const isAdmin = state.user?.role === "admin";
  document.querySelectorAll("[data-view='users'], [data-view='settings']").forEach((button) => {
    button.hidden = !isAdmin;
  });
}

async function setView(view) {
  const isAdminView = view === "users" || view === "settings";
  if (isAdminView && state.user?.role !== "admin") view = "chat";
  state.activeView = view;
  document.querySelector(".workspace").classList.toggle("is-management", view !== "chat");
  $("#chatContent").hidden = view !== "chat";
  $("#tracePanel").hidden = view !== "chat";
  $("#usersScreen").hidden = view !== "users";
  $("#settingsScreen").hidden = view !== "settings";
  document.querySelectorAll("[data-view]").forEach((button) => {
    button.classList.toggle("is-active", button.dataset.view === view);
  });
  if (view === "users") {
    await loadUsers();
  }
  if (view === "settings") {
    await loadEmailConfig();
  }
}

async function loadUsers() {
  if (state.user?.role !== "admin") return;
  const payload = await apiFetch("api/admin/users");
  state.users = payload.users || [];
  state.emailDeliveryConfigured = Boolean(payload.email_delivery_configured);
  $("#emailDeliveryState").textContent = state.emailDeliveryConfigured ? "email ativo" : "email pendente";
  renderUsers();
}

async function loadEmailConfig() {
  const payload = await apiFetch("api/admin/email-config");
  state.emailConfig = payload.config || {};
  state.emailDeliveryConfigured = Boolean(payload.email_delivery_configured);
  fillEmailConfigForm(state.emailConfig);
}

function fillEmailConfigForm(config) {
  $("#smtpHost").value = config.smtp_host || "";
  $("#smtpPort").value = config.smtp_port || 587;
  $("#smtpFrom").value = config.smtp_from || "";
  $("#smtpUsername").value = config.smtp_username || "";
  $("#smtpPassword").value = "";
  $("#smtpPassword").placeholder = config.smtp_password_configured ? "senha salva, deixe vazio para manter" : "senha SMTP";
  $("#smtpStarttls").checked = config.smtp_use_starttls !== false;
  $("#smtpSsl").checked = Boolean(config.smtp_use_ssl);
  $("#smtpClearPassword").checked = false;
  $("#smtpTimeout").value = config.smtp_timeout_seconds || 10;
}

function emailConfigPayload() {
  return {
    smtp_host: $("#smtpHost").value.trim(),
    smtp_port: Number($("#smtpPort").value || 587),
    smtp_from: $("#smtpFrom").value.trim(),
    smtp_username: $("#smtpUsername").value.trim(),
    smtp_password: $("#smtpPassword").value,
    smtp_use_starttls: $("#smtpStarttls").checked,
    smtp_use_ssl: $("#smtpSsl").checked,
    clear_password: $("#smtpClearPassword").checked,
    smtp_timeout_seconds: Number($("#smtpTimeout").value || 10),
  };
}

function renderUsers() {
  const list = $("#userList");
  list.replaceChildren();
  state.users.forEach((user) => {
    const row = document.createElement("section");
    row.className = "user-row";
    row.dataset.userId = user.id;

    const main = document.createElement("div");
    main.className = "user-row-main";
    const email = document.createElement("strong");
    email.textContent = user.email;
    const meta = document.createElement("span");
    meta.textContent = `${user.role}${user.must_change_password ? " · troca pendente" : ""}${user.active ? "" : " · inativo"}`;
    main.append(email, meta);

    const name = document.createElement("input");
    name.type = "text";
    name.value = user.display_name || "";
    name.maxLength = 80;
    name.setAttribute("aria-label", `Nome de ${user.email}`);

    const role = document.createElement("select");
    role.setAttribute("aria-label", `Perfil de ${user.email}`);
    ["user", "admin"].forEach((value) => {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = value;
      option.selected = user.role === value;
      role.appendChild(option);
    });

    const activeLabel = document.createElement("label");
    activeLabel.className = "check-control";
    const active = document.createElement("input");
    active.type = "checkbox";
    active.checked = Boolean(user.active);
    activeLabel.append(active, document.createTextNode("ativo"));

    const controls = document.createElement("div");
    controls.className = "user-row-controls";
    controls.append(role, activeLabel);

    const actions = document.createElement("div");
    actions.className = "user-actions";
    const save = document.createElement("button");
    save.className = "text-button";
    save.type = "button";
    save.textContent = "Salvar";
    save.addEventListener("click", () => updateUser(user.id, name.value, role.value, active.checked));

    const reset = document.createElement("button");
    reset.className = "text-button";
    reset.type = "button";
    reset.textContent = "Resetar senha";
    reset.addEventListener("click", () => resetPassword(user.id));

    const remove = document.createElement("button");
    remove.className = "text-button";
    remove.type = "button";
    remove.textContent = "Excluir";
    remove.disabled = user.id === state.user?.id;
    remove.addEventListener("click", () => deleteUser(user.id));

    actions.append(save, reset, remove);
    row.append(main, name, controls, actions);
    list.appendChild(row);
  });
}

async function updateUser(userId, displayName, role, active) {
  try {
    await apiFetch(`api/admin/users/${encodeURIComponent(userId)}`, {
      method: "POST",
      body: JSON.stringify({ display_name: displayName, role, active }),
    });
    setStatus($("#userAdminStatus"), "Usuário atualizado.", "ok");
    await loadUsers();
  } catch (error) {
    setStatus($("#userAdminStatus"), error.message, "error");
  }
}

async function resetPassword(userId) {
  try {
    const payload = await apiFetch(`api/admin/users/${encodeURIComponent(userId)}/reset-password`, { method: "POST" });
    setStatus(
      $("#userAdminStatus"),
      payload.email_sent ? "Senha provisória enviada por email." : payload.email_error || "Senha resetada, mas email não enviado.",
      payload.email_sent ? "ok" : "error",
    );
    await loadUsers();
  } catch (error) {
    setStatus($("#userAdminStatus"), error.message, "error");
  }
}

async function deleteUser(userId) {
  try {
    await apiFetch(`api/admin/users/${encodeURIComponent(userId)}`, { method: "DELETE" });
    setStatus($("#userAdminStatus"), "Usuário excluído.", "ok");
    await loadUsers();
  } catch (error) {
    setStatus($("#userAdminStatus"), error.message, "error");
  }
}

function formatDuration(ms) {
  const totalSeconds = Math.max(0, Math.round(ms / 1000));
  const minutes = String(Math.floor(totalSeconds / 60)).padStart(2, "0");
  const seconds = String(totalSeconds % 60).padStart(2, "0");
  return `${minutes}:${seconds}`;
}

function supportedMimeType() {
  const options = ["audio/ogg;codecs=opus", "audio/ogg", "audio/wav", "audio/mp4", "audio/webm;codecs=opus", "audio/webm"];
  return options.find((type) => window.MediaRecorder?.isTypeSupported(type)) || "";
}

function updateAudioControls() {
  const recording = isRecording();
  const status = $("#audioStatus");
  const hint = $("#audioHint");
  const submitButton = composer.querySelector("button[type='submit']");

  recordButton.classList.toggle("is-recording", recording);
  recordButton.setAttribute("aria-label", recording ? "Parar gravação" : "Gravar áudio");
  recordButton.title = recording ? "Parar gravação" : "Gravar áudio";
  setIcon(recordButton, recording ? "square" : "mic");

  if (recording) {
    const elapsed = Date.now() - state.recordingStartedAt;
    status.textContent = `gravando ${formatDuration(elapsed)}`;
    hint.textContent = "captando áudio para o OpenClaw";
  } else if (state.pendingAudio) {
    status.textContent = `áudio anexado ${formatDuration(state.pendingAudio.duration_ms)}`;
    hint.textContent = state.pendingAudio.transcript || state.pendingAudio.mime_type;
  } else {
    status.textContent = "sem áudio";
    hint.textContent = state.config?.audio_input_enabled === false ? "entrada de áudio desativada" : "microfone disponível em HTTPS";
  }

  audioPreview.hidden = !state.pendingAudio;
  discardAudioButton.hidden = !state.pendingAudio || recording;
  submitButton.disabled = state.isSending || recording;
}

function startSpeechRecognition() {
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Recognition) return;

  try {
    const recognition = new Recognition();
    recognition.lang = "pt-BR";
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.onresult = (event) => {
      let interim = "";
      for (let index = event.resultIndex; index < event.results.length; index += 1) {
        const result = event.results[index];
        if (result.isFinal) {
          state.finalTranscript = `${state.finalTranscript} ${result[0].transcript}`.trim();
        } else {
          interim = `${interim} ${result[0].transcript}`.trim();
        }
      }
      state.audioTranscript = `${state.finalTranscript} ${interim}`.trim();
      updateAudioControls();
    };
    recognition.onerror = () => {
      state.speechRecognition = null;
    };
    recognition.start();
    state.speechRecognition = recognition;
  } catch {
    state.speechRecognition = null;
  }
}

function stopSpeechRecognition() {
  if (!state.speechRecognition) return;
  try {
    state.speechRecognition.stop();
  } catch {
    // Browser speech recognition may already be stopped.
  }
  state.speechRecognition = null;
}

function blobToBase64(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onloadend = () => {
      const result = String(reader.result || "");
      resolve(result.includes(",") ? result.split(",", 2)[1] : result);
    };
    reader.onerror = () => reject(reader.error || new Error("Audio read failed"));
    reader.readAsDataURL(blob);
  });
}

function arrayBufferToBase64(buffer) {
  const bytes = new Uint8Array(buffer);
  let binary = "";
  const chunkSize = 0x8000;
  for (let index = 0; index < bytes.length; index += chunkSize) {
    const chunk = bytes.subarray(index, index + chunkSize);
    binary += String.fromCharCode(...chunk);
  }
  return btoa(binary);
}

function flattenAudioSamples(chunks) {
  const totalLength = chunks.reduce((sum, chunk) => sum + chunk.length, 0);
  const samples = new Float32Array(totalLength);
  let offset = 0;
  chunks.forEach((chunk) => {
    samples.set(chunk, offset);
    offset += chunk.length;
  });
  return samples;
}

function downsampleAudio(samples, inputRate, outputRate = 16000) {
  if (!inputRate || inputRate <= outputRate) return { samples, sampleRate: inputRate || outputRate };
  const ratio = inputRate / outputRate;
  const outputLength = Math.floor(samples.length / ratio);
  const output = new Float32Array(outputLength);
  for (let outputIndex = 0; outputIndex < outputLength; outputIndex += 1) {
    const start = Math.floor(outputIndex * ratio);
    const end = Math.min(Math.floor((outputIndex + 1) * ratio), samples.length);
    let sum = 0;
    for (let inputIndex = start; inputIndex < end; inputIndex += 1) {
      sum += samples[inputIndex];
    }
    output[outputIndex] = sum / Math.max(1, end - start);
  }
  return { samples: output, sampleRate: outputRate };
}

function encodeWav(samples, sampleRate) {
  const bytesPerSample = 2;
  const blockAlign = bytesPerSample;
  const buffer = new ArrayBuffer(44 + samples.length * bytesPerSample);
  const view = new DataView(buffer);

  const writeString = (offset, value) => {
    for (let index = 0; index < value.length; index += 1) {
      view.setUint8(offset + index, value.charCodeAt(index));
    }
  };

  writeString(0, "RIFF");
  view.setUint32(4, 36 + samples.length * bytesPerSample, true);
  writeString(8, "WAVE");
  writeString(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * blockAlign, true);
  view.setUint16(32, blockAlign, true);
  view.setUint16(34, 16, true);
  writeString(36, "data");
  view.setUint32(40, samples.length * bytesPerSample, true);

  let offset = 44;
  for (let index = 0; index < samples.length; index += 1) {
    const sample = Math.max(-1, Math.min(1, samples[index]));
    view.setInt16(offset, sample < 0 ? sample * 0x8000 : sample * 0x7fff, true);
    offset += bytesPerSample;
  }
  return buffer;
}

function discardAudio() {
  state.pendingAudio = null;
  state.audioTranscript = "";
  state.finalTranscript = "";
  if (state.audioPreviewUrl) {
    URL.revokeObjectURL(state.audioPreviewUrl);
    state.audioPreviewUrl = "";
  }
  audioPreview.removeAttribute("src");
  updateAudioControls();
}

async function startRecording() {
  if (!state.config?.audio_input_enabled) return;
  if (!navigator.mediaDevices?.getUserMedia) {
    $("#audioStatus").textContent = "gravação indisponível";
    $("#audioHint").textContent = "este navegador não expõe getUserMedia";
    return;
  }

  discardAudio();
  if (promptInput.value.trim() === defaultPrompt) {
    promptInput.value = "";
    updateCounter();
  }

  try {
    const mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true });
    if (window.AudioContext || window.webkitAudioContext) {
      await startWavRecording(mediaStream);
      return;
    }
    startMediaRecorder(mediaStream);
  } catch (error) {
    $("#audioStatus").textContent = "microfone bloqueado";
    $("#audioHint").textContent = error.message || "permissão negada pelo navegador";
    updateAudioControls();
  }
}

async function startWavRecording(mediaStream) {
  const AudioContextCtor = window.AudioContext || window.webkitAudioContext;
  const audioContext = new AudioContextCtor();
  await audioContext.resume();

  const source = audioContext.createMediaStreamSource(mediaStream);
  const gain = audioContext.createGain();
  gain.gain.value = 0;

  state.mediaStream = mediaStream;
  state.audioContext = audioContext;
  state.audioSource = source;
  state.audioProcessor = null;
  state.audioGain = gain;
  state.audioSamples = [];
  state.audioSampleRate = audioContext.sampleRate || 48000;
  state.audioTranscript = "";
  state.finalTranscript = "";
  state.recordingStartedAt = Date.now();
  state.wavRecorder = { state: "recording" };

  if (audioContext.audioWorklet && window.AudioWorkletNode) {
    await audioContext.audioWorklet.addModule("static/pcm-recorder-worklet.js");
    state.audioProcessor = new AudioWorkletNode(audioContext, "pcm-recorder", {
      numberOfInputs: 1,
      numberOfOutputs: 1,
      channelCount: 1,
    });
    state.audioProcessor.port.onmessage = (event) => {
      if (state.wavRecorder?.state === "recording") {
        state.audioSamples.push(new Float32Array(event.data));
      }
    };
  } else {
    state.audioProcessor = audioContext.createScriptProcessor(4096, 1, 1);
    state.audioProcessor.onaudioprocess = (event) => {
      if (state.wavRecorder?.state !== "recording") return;
      const channel = event.inputBuffer.getChannelData(0);
      state.audioSamples.push(new Float32Array(channel));
    };
  }

  source.connect(state.audioProcessor);
  state.audioProcessor.connect(gain);
  gain.connect(audioContext.destination);
  stopSpeechRecognition();
  state.recordingTimer = window.setInterval(updateAudioControls, 250);
  updateAudioControls();
}

function startMediaRecorder(mediaStream) {
  if (!window.MediaRecorder) {
    mediaStream.getTracks().forEach((track) => track.stop());
    throw new Error("este navegador não expõe captura WAV nem MediaRecorder");
  }

  const mimeType = supportedMimeType();
  const recorder = new MediaRecorder(mediaStream, mimeType ? { mimeType } : undefined);

  state.mediaStream = mediaStream;
  state.mediaRecorder = recorder;
  state.audioChunks = [];
  state.audioTranscript = "";
  state.finalTranscript = "";
  state.recordingStartedAt = Date.now();

  recorder.ondataavailable = (event) => {
    if (event.data?.size) state.audioChunks.push(event.data);
  };
  recorder.onerror = () => {
    $("#audioStatus").textContent = "falha na gravação";
    stopRecording();
  };
  recorder.onstop = async () => {
    clearInterval(state.recordingTimer);
    state.recordingTimer = null;
    stopSpeechRecognition();
    state.mediaStream?.getTracks().forEach((track) => track.stop());

    const duration_ms = Date.now() - state.recordingStartedAt;
    const type = recorder.mimeType || mimeType || "audio/webm";
    const blob = new Blob(state.audioChunks, { type });
    state.mediaRecorder = null;
    state.mediaStream = null;
    state.recordingStartedAt = 0;

    if (!blob.size) {
      $("#audioStatus").textContent = "nenhum áudio captado";
      updateAudioControls();
      state.stopRecordingResolver?.();
      state.stopRecordingResolver = null;
      return;
    }

    const data = await blobToBase64(blob);
    state.pendingAudio = {
      mime_type: type.split(";", 1)[0],
      data,
      duration_ms,
      transcript: "",
    };
    state.audioPreviewUrl = URL.createObjectURL(blob);
    audioPreview.src = state.audioPreviewUrl;
    updateAudioControls();
    state.stopRecordingResolver?.();
    state.stopRecordingResolver = null;
  };

  recorder.start(250);
  stopSpeechRecognition();
  state.recordingTimer = window.setInterval(updateAudioControls, 250);
  updateAudioControls();
}

async function stopWavRecording() {
  const duration_ms = Date.now() - state.recordingStartedAt;
  state.wavRecorder = { state: "inactive" };
  clearInterval(state.recordingTimer);
  state.recordingTimer = null;
  stopSpeechRecognition();

  try {
    state.audioSource?.disconnect();
    state.audioProcessor?.disconnect();
    state.audioGain?.disconnect();
  } catch {
    // Audio nodes may already be disconnected when the browser stops capture.
  }
  state.mediaStream?.getTracks().forEach((track) => track.stop());
  await state.audioContext?.close?.();

  const rawSamples = flattenAudioSamples(state.audioSamples);
  const { samples, sampleRate } = downsampleAudio(rawSamples, state.audioSampleRate, 16000);
  const wavBuffer = encodeWav(samples, sampleRate);
  const blob = new Blob([wavBuffer], { type: "audio/wav" });

  state.mediaStream = null;
  state.audioContext = null;
  state.audioSource = null;
  state.audioProcessor = null;
  state.audioGain = null;
  state.audioSamples = [];
  state.audioSampleRate = 0;
  state.recordingStartedAt = 0;

  if (!samples.length || !blob.size) {
    $("#audioStatus").textContent = "nenhum áudio captado";
    updateAudioControls();
    return;
  }

  state.pendingAudio = {
    mime_type: "audio/wav",
    data: arrayBufferToBase64(wavBuffer),
    duration_ms,
    transcript: "",
  };
  state.audioPreviewUrl = URL.createObjectURL(blob);
  audioPreview.src = state.audioPreviewUrl;
  updateAudioControls();
}

function stopRecording() {
  return new Promise((resolve) => {
    if (state.wavRecorder?.state === "recording") {
      state.stopRecordingResolver = resolve;
      stopWavRecording()
        .catch((error) => {
          $("#audioStatus").textContent = "falha na gravação";
          $("#audioHint").textContent = error.message || "não foi possível gerar WAV";
        })
        .finally(() => {
          updateAudioControls();
          state.stopRecordingResolver?.();
          state.stopRecordingResolver = null;
        });
      return;
    }

    const recorder = state.mediaRecorder;
    if (!recorder || recorder.state !== "recording") {
      resolve();
      return;
    }
    state.stopRecordingResolver = resolve;
    recorder.stop();
    updateAudioControls();
  });
}

async function sendPrompt(event) {
  event.preventDefault();
  if (isRecording()) return;

  const message = promptInput.value.trim();
  const audio = state.pendingAudio;
  if (!message && !audio) return;

  state.isSending = true;
  updateAudioControls();
  const visibleUserText = message || audio?.transcript || "Áudio enviado";
  addMessage("user", visibleUserText, audio ? "áudio" : "texto");
  promptInput.value = "";
  updateCounter();
  renderTrace([
    { label: "Request", status: "pass", detail: audio ? "text/audio payload accepted by browser" : "text payload accepted by browser", duration_ms: 0 },
    { label: "Backend", status: "warn", detail: "awaiting agent response", duration_ms: 0 },
  ]);

  try {
    const payload = await apiFetch("api/agent/message", {
      method: "POST",
      body: JSON.stringify({
        message,
        audio,
        session_id: state.sessionId,
        controls: controlsPayload(),
      }),
    });

    state.sessionId = payload.session_id;
    $("#sessionLabel").textContent = sessionDisplayLabel();
    const audioControls = addMessage("agent", payload.answer, `${payload.mode} · ${payload.metrics?.latency_ms ?? 0} ms`, payload.audio);
    updateMetrics(payload.metrics);
    renderTrace(payload.trace);
    setHealth("executado");
    if (payload.audio && audioControls) {
      toggleAgentAudio(payload.audio, audioControls.audioId, audioControls.button, true);
    }
    discardAudio();
  } catch (error) {
    addMessage("agent", `Falha controlada: ${error.message}`, "backend");
    renderTrace([{ label: "Error", status: "warn", detail: error.message, duration_ms: 0 }]);
    setHealth("atenção", "warn");
  } finally {
    state.isSending = false;
    updateAudioControls();
  }
}

function bindControls() {
  loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    setStatus($("#loginStatus"), "validando...");
    try {
      const payload = await apiFetch("api/auth/login", {
        method: "POST",
        body: JSON.stringify({
          email: $("#loginEmail").value,
          password: $("#loginPassword").value,
        }),
        skipAuthHandling: true,
      });
      $("#loginPassword").value = "";
      if (payload.user?.must_change_password) {
        showPasswordPanel(payload.user);
        return;
      }
      await showApp(payload.user);
    } catch (error) {
      setStatus($("#loginStatus"), error.message, "error");
    }
  });

  passwordForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const newPassword = $("#newPassword").value;
    const confirmPassword = $("#confirmPassword").value;
    if (newPassword !== confirmPassword) {
      setStatus($("#passwordStatus"), "As senhas não conferem.", "error");
      return;
    }
    setStatus($("#passwordStatus"), "atualizando...");
    try {
      const payload = await apiFetch("api/auth/change-password", {
        method: "POST",
        body: JSON.stringify({
          current_password: $("#currentPassword").value,
          new_password: newPassword,
        }),
      });
      passwordForm.reset();
      await showApp(payload.user);
    } catch (error) {
      setStatus($("#passwordStatus"), error.message, "error");
    }
  });

  $("#logoutButton").addEventListener("click", async () => {
    clearActiveAudio();
    await apiFetch("api/auth/logout", { method: "POST", skipAuthHandling: true }).catch(() => ({}));
    stream.replaceChildren();
    renderTrace([]);
    state.activeView = "chat";
    showLogin();
  });

  document.querySelectorAll("[data-view]").forEach((button) => {
    button.addEventListener("click", () => {
      setView(button.dataset.view);
    });
  });

  $("#userCreateForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    setStatus($("#userAdminStatus"), "criando usuário...");
    try {
      const payload = await apiFetch("api/admin/users", {
        method: "POST",
        body: JSON.stringify({
          email: $("#newUserEmail").value,
          display_name: $("#newUserName").value,
          role: $("#newUserRole").value,
        }),
      });
      event.target.reset();
      setStatus(
        $("#userAdminStatus"),
        payload.email_sent ? "Usuário criado e email enviado." : payload.email_error || "Usuário criado, mas email não enviado.",
        payload.email_sent ? "ok" : "error",
      );
      await loadUsers();
    } catch (error) {
      setStatus($("#userAdminStatus"), error.message, "error");
    }
  });

  $("#smtpStarttls").addEventListener("change", () => {
    if ($("#smtpStarttls").checked) $("#smtpSsl").checked = false;
  });
  $("#smtpSsl").addEventListener("change", () => {
    if ($("#smtpSsl").checked) $("#smtpStarttls").checked = false;
  });

  $("#testEmailConfigButton").addEventListener("click", async () => {
    setStatus($("#emailConfigStatus"), "testando conexão SMTP...");
    try {
      const payload = await apiFetch("api/admin/email-config/test", {
        method: "POST",
        body: JSON.stringify(emailConfigPayload()),
      });
      setStatus($("#emailConfigStatus"), payload.detail || "Conexão SMTP validada.", "ok");
    } catch (error) {
      setStatus($("#emailConfigStatus"), error.message, "error");
    }
  });

  $("#emailConfigForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    setStatus($("#emailConfigStatus"), "salvando configurações...");
    try {
      const payload = await apiFetch("api/admin/email-config", {
        method: "POST",
        body: JSON.stringify(emailConfigPayload()),
      });
      state.emailConfig = payload.config;
      state.emailDeliveryConfigured = Boolean(payload.email_delivery_configured);
      fillEmailConfigForm(state.emailConfig);
      setStatus($("#emailConfigStatus"), "Configurações salvas.", "ok");
    } catch (error) {
      setStatus($("#emailConfigStatus"), error.message, "error");
    }
  });

  composer.addEventListener("submit", sendPrompt);
  promptInput.addEventListener("input", updateCounter);

  $("#clearButton").addEventListener("click", () => {
    clearActiveAudio();
    stream.replaceChildren();
    state.sessionId = state.config?.browser_session_id || null;
    $("#sessionLabel").textContent = sessionDisplayLabel();
    updateMetrics({});
    renderTrace([]);
    discardAudio();
  });

  $("#themeButton").addEventListener("click", () => {
    const current = document.documentElement.dataset.theme;
    applyTheme(current === "dark" ? "light" : "dark");
  });

  $("#audioReplyButton").addEventListener("click", () => {
    state.replyAudioEnabled = !state.replyAudioEnabled;
    localStorage.setItem("replyAudioEnabled", String(state.replyAudioEnabled));
    updateAudioReplyButton();
  });

  recordButton.addEventListener("click", () => {
    if (isRecording()) {
      stopRecording();
    } else {
      startRecording();
    }
  });

  discardAudioButton.addEventListener("click", discardAudio);

  $("#temperatureControl").addEventListener("input", (event) => {
    $("#temperatureOutput").textContent = event.target.value;
  });
}

installIcons();
initTheme();
bindControls();
updateAudioReplyButton();
renderTrace([]);
updateMetrics({});
checkAuth().catch((error) => {
  showLogin();
  setStatus($("#loginStatus"), error.message, "error");
});
