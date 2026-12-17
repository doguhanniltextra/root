// ============================================================
// YARDIMCI FONKSİYONLAR
// ============================================================

function renderMarkdown(text) {
    let html = (text || "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;");

    html = html
        .replace(/^######\s+(.+)$/gm, "<h6>$1</h6>")
        .replace(/^#####\s+(.+)$/gm, "<h5>$1</h5>")
        .replace(/^####\s+(.+)$/gm, "<h4>$1</h4>")
        .replace(/^###\s+(.+)$/gm, "<h3>$1</h3>")
        .replace(/^##\s+(.+)$/gm, "<h2>$1</h2>")
        .replace(/^#\s+(.+)$/gm, "<h1>$1</h1>");

    html = html
        .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
        .replace(/\*(?!\s)([^*\n]+?)\*/g, "<em>$1</em>")
        .replace(/`([^`]+)`/g, "<code>$1</code>");

    html = html.replace(/^(?:\*|-)\s+(.+)$/gm, "<li>$1</li>");
    html = html.replace(/(<li>[\s\S]*?<\/li>)/g, "<ul>$1</ul>");
    html = html.replace(/<\/ul>\s*<ul>/g, "");

    html = html.replace(/\n/g, "<br>");
    html = html.replace(/(<\/h[1-6]>|<\/ul>|<\/li>)<br>/g, "$1");

    return html;
}

function escapeRegExp(str) {
    return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function makeTitleFromText(text) {
    const clean = (text || "").replace(/\s+/g, " ").trim();
    if (!clean) return "Yeni Sohbet";
    return clean.length > 32 ? clean.slice(0, 32) + "…" : clean;
}

const RAG_THINKING_PHRASES = [
    "Thinking...",
    "Investigating...",
    "Scanning documents...",
    "Checking sources...",
    "Cross-referencing...",
    "Analyzing context...",
    "Synthesizing answer...",
];

const CHAT_THINKING_PHRASES = [
    "Thinking...",
    "Reasoning...",
    "Formulating...",
    "Connecting the dots...",
    "Drafting response...",
];

function startThinkingIndicator(el, isRag = false) {
    const pool = isRag ? RAG_THINKING_PHRASES : CHAT_THINKING_PHRASES;
    let lastIdx = -1;

    const pickNext = () => {
        let idx;
        do {
            idx = Math.floor(Math.random() * pool.length);
        } while (pool.length > 1 && idx === lastIdx);
        lastIdx = idx;
        el.innerHTML = `<span class="thinking-status">${pool[idx]}</span>`;
    };

    pickNext();
    const timer = setInterval(pickNext, 2200);
    return () => clearInterval(timer);
}

// ============================================================
// DOM ELEMENTLERİ VE DURUM
// ============================================================

const navBtns = document.querySelectorAll(".nav-btn");
const views = document.querySelectorAll(".view");

const canvas = document.getElementById("canvas");
const ctx = canvas.getContext("2d");
const statusDot = document.getElementById("statusDot");
const statusText = document.getElementById("statusText");
const connDot = document.getElementById("connDot");
const connText = document.getElementById("connText");
const toggleBtn = document.getElementById("toggleBtn");
const userTextEl = document.getElementById("userText");
const answerTextEl = document.getElementById("answerText");
const sourcesTextEl = document.getElementById("sourcesText");

const thinkingSoundToggle = document.getElementById("thinkingSoundToggle");
const autoLoopToggle = document.getElementById("autoLoopToggle");
const wsUrlInput = document.getElementById("wsUrlInput");

const sourceDrawer = document.getElementById("sourceDrawer");
const sourceDrawerTitle = document.getElementById("sourceDrawerTitle");
const sourceDrawerBody = document.getElementById("sourceDrawerBody");
const closeSourceDrawer = document.getElementById("closeSourceDrawer");

const modeBtns = document.querySelectorAll(".mode-btn");
const ragVoicePanel = document.getElementById("rag-voice-panel");
const ragTextPanel = document.getElementById("rag-text-panel");

const ragChatForm = document.getElementById("ragChatForm");
const ragChatInput = document.getElementById("ragChatInput");
const ragChatBox = document.getElementById("ragChatBox");
const clearRagBtn = document.getElementById("clearRagBtn");

const chatForm = document.getElementById("chatForm");
const chatInput = document.getElementById("chatInput");
const chatBox = document.getElementById("chatBox");
const clearChatBtn = document.getElementById("clearChatBtn");

const newSessionBtn = document.getElementById("newSessionBtn");
const sessionListEl = document.getElementById("sessionList");

const wsUrl = `ws://${location.host}/ws`;
wsUrlInput.value = wsUrl;

let ws = null;
let running = false;
let thinkingSoundEnabled = true;
let autoLoopEnabled = true;
let currentState = "idle";
let audioCtx = null;
let analyser = null;
let freqData = null;
let thinkingTimer = null;
let phase = 0;

// ============================================================
// SQLITE TABANLI SOHBET (SESSION) YÖNETİMİ
// ============================================================

let activeView = "rag";
let sessions = { rag: [], chat: [] };
let activeSessionId = { rag: null, chat: null };
let messagesCache = {}; // { [sessionId]: [...messages] }

function getCurrentSession(type) {
    return sessions[type].find((s) => s.id === activeSessionId[type]) || sessions[type][0];
}

async function fetchSessionIndex() {
    const res = await fetch("/api/sessions");
    if (!res.ok) throw new Error("Sohbet listesi alınamadı");
    const data = await res.json();
    sessions = {
        rag: Array.isArray(data.rag) ? data.rag : [],
        chat: Array.isArray(data.chat) ? data.chat : [],
    };

    if (!sessions.rag.length) {
        const created = await createSessionOnServer("rag", "Yeni Sohbet");
        sessions.rag.unshift(created);
    }
    if (!sessions.chat.length) {
        const created = await createSessionOnServer("chat", "Yeni Sohbet");
        sessions.chat.unshift(created);
    }

    if (!activeSessionId.rag || !sessions.rag.some((s) => s.id === activeSessionId.rag)) {
        activeSessionId.rag = sessions.rag[0].id;
    }
    if (!activeSessionId.chat || !sessions.chat.some((s) => s.id === activeSessionId.chat)) {
        activeSessionId.chat = sessions.chat[0].id;
    }
}

async function createSessionOnServer(type, title = "Yeni Sohbet") {
    const res = await fetch("/api/sessions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ type, title }),
    });
    return await res.json();
}

async function createSession(type) {
    const created = await createSessionOnServer(type, "Yeni Sohbet");
    sessions[type].unshift(created);
    activeSessionId[type] = created.id;
    messagesCache[created.id] = [];
    renderSessionList();
    await renderActiveMessages(type);
}

async function renameSession(type, id) {
    const s = sessions[type].find((item) => item.id === id);
    if (!s) return;
    const next = prompt("Sohbet adını düzenle:", s.title);
    if (next === null) return;
    const trimmed = next.trim();
    if (!trimmed) return;

    await fetch(`/api/sessions/${encodeURIComponent(id)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: trimmed }),
    });
    s.title = trimmed;
    s.updatedAt = Date.now();
    renderSessionList();
}

async function deleteSession(type, id) {
    await fetch(`/api/sessions/${encodeURIComponent(id)}`, { method: "DELETE" });
    delete messagesCache[id];
    sessions[type] = sessions[type].filter((s) => s.id !== id);

    if (!sessions[type].length) {
        const created = await createSessionOnServer(type, "Yeni Sohbet");
        sessions[type].unshift(created);
        activeSessionId[type] = created.id;
        messagesCache[created.id] = [];
    } else if (activeSessionId[type] === id) {
        activeSessionId[type] = sessions[type][0].id;
    }

    renderSessionList();
    await renderActiveMessages(type);
}

async function loadSessionMessages(sessionId) {
    if (messagesCache[sessionId]) return messagesCache[sessionId];
    const res = await fetch(`/api/sessions/${encodeURIComponent(sessionId)}/messages`);
    if (!res.ok) return [];
    const data = await res.json();
    messagesCache[sessionId] = Array.isArray(data.messages) ? data.messages : [];
    return messagesCache[sessionId];
}

async function persistMessage(sessionId, payload) {
    const res = await fetch(`/api/sessions/${encodeURIComponent(sessionId)}/messages`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
    });
    if (!res.ok) return null;
    const saved = await res.json();
    if (!messagesCache[sessionId]) messagesCache[sessionId] = [];
    messagesCache[sessionId].push(saved);
    return saved;
}

function renderSessionList() {
    if (!sessionListEl) return;
    const type = activeView === "chat" ? "chat" : "rag";
    sessionListEl.innerHTML = "";

    sessions[type].forEach((s) => {
        const row = document.createElement("div");
        row.className = "session-item" + (s.id === activeSessionId[type] ? " active" : "");

        const titleSpan = document.createElement("span");
        titleSpan.className = "session-title";
        titleSpan.textContent = s.title || "Yeni Sohbet";
        titleSpan.title = "Çift tıkla: yeniden adlandır";
        titleSpan.addEventListener("dblclick", (e) => {
            e.stopPropagation();
            renameSession(type, s.id);
        });
        row.appendChild(titleSpan);

        const actions = document.createElement("div");
        actions.style.cssText = "display:flex; align-items:center; gap:2px; flex-shrink:0;";

        const editBtn = document.createElement("button");
        editBtn.type = "button";
        editBtn.className = "session-del";
        editBtn.textContent = "✎";
        editBtn.title = "Yeniden adlandır";
        editBtn.addEventListener("click", (e) => {
            e.stopPropagation();
            renameSession(type, s.id);
        });
        actions.appendChild(editBtn);

        const delBtn = document.createElement("button");
        delBtn.type = "button";
        delBtn.className = "session-del";
        delBtn.textContent = "×";
        delBtn.title = "Sohbeti sil";
        delBtn.addEventListener("click", (e) => {
            e.stopPropagation();
            deleteSession(type, s.id);
        });
        actions.appendChild(delBtn);

        row.appendChild(actions);

        row.addEventListener("click", async () => {
            activeSessionId[type] = s.id;
            renderSessionList();
            await renderActiveMessages(type);
        });

        sessionListEl.appendChild(row);
    });
}

async function renderActiveMessages(type) {
    const s = getCurrentSession(type);
    if (!s) return;
    const msgs = await loadSessionMessages(s.id);

    if (type === "rag") {
        ragChatBox.innerHTML = "";
        if (!msgs.length) {
            ragChatBox.innerHTML = `<div class="msg msg-assistant">Belgelerine yazılı olarak soru sorabilirsin. Yanıtlar kaynaklarıyla birlikte listelenecek.</div>`;
            return;
        }
        msgs.forEach((entry) => {
            const msgEl = appendRagMsg(entry.role, entry.content || "");
            if (entry.role === "assistant") {
                renderSourceChips(msgEl, entry.source_items, entry.sources, entry.query || "");
            }
        });
    } else {
        chatBox.innerHTML = "";
        if (!msgs.length) {
            chatBox.innerHTML = `<div class="msg msg-assistant">Root hazır. RAG olmadan doğrudan sohbet edebilirsin.</div>`;
            return;
        }
        msgs.forEach((m) => appendMsg(m.role, m.content || ""));
    }
}

if (newSessionBtn) {
    newSessionBtn.addEventListener("click", async () => {
        const type = activeView === "chat" ? "chat" : "rag";
        await createSession(type);
    });
}

// ============================================================
// NAVİGASYON VE AYARLAR
// ============================================================

navBtns.forEach((btn) => {
    btn.addEventListener("click", async () => {
        navBtns.forEach((b) => b.classList.remove("active"));
        views.forEach((v) => v.classList.remove("active"));
        btn.classList.add("active");
        activeView = btn.dataset.view;
        document.getElementById("view-" + activeView).classList.add("active");
        if (activeView === "rag" || activeView === "chat") {
            renderSessionList();
            await renderActiveMessages(activeView);
        }
    });
});

thinkingSoundToggle.addEventListener("click", () => {
    thinkingSoundEnabled = !thinkingSoundEnabled;
    thinkingSoundToggle.classList.toggle("on", thinkingSoundEnabled);
    if (!thinkingSoundEnabled) stopThinkingSound();
});

autoLoopToggle.addEventListener("click", () => {
    autoLoopEnabled = !autoLoopEnabled;
    autoLoopToggle.classList.toggle("on", autoLoopEnabled);
});

async function checkServerStatus() {
    try {
        const res = await fetch("/api/system-check");
        if (res.ok) {
            connDot.style.background = "#34d399";
            connText.textContent = "Bağlı";
            return;
        }
    } catch (_) { }
    connDot.style.background = "#f87171";
    connText.textContent = "Bağlı değil";
}

// ============================================================
// KAYNAK ÖNİZLEME PANELİ (DRAWER) & SARI VURGU
// ============================================================

if (closeSourceDrawer) {
    closeSourceDrawer.addEventListener("click", () => {
        sourceDrawer.classList.remove("open");
    });
}

function highlightKeywordsInHtml(html, query) {
    if (!query) return html;
    const words = query
        .split(/\s+/)
        .map((w) => w.replace(/[^\p{L}\p{N}]/gu, ""))
        .filter((w) => w.length >= 3);

    if (!words.length) return html;
    const uniqueWords = [...new Set(words)];
    const container = document.createElement("div");
    container.innerHTML = html;

    const regex = new RegExp(`(${uniqueWords.map(escapeRegExp).join("|")})`, "giu");
    const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT);
    const textNodes = [];
    while (walker.nextNode()) textNodes.push(walker.currentNode);

    textNodes.forEach((node) => {
        if (!regex.test(node.nodeValue)) return;
        const span = document.createElement("span");
        span.innerHTML = node.nodeValue.replace(regex, `<mark class="source-highlight">$1</mark>`);
        node.parentNode.replaceChild(span, node);
    });

    return container.innerHTML;
}

function openSourceDrawer(item, query) {
    if (!sourceDrawer) return;
    sourceDrawerTitle.textContent = item.title || "Kaynak";
    const rendered = renderMarkdown(item.text || "");
    sourceDrawerBody.innerHTML = highlightKeywordsInHtml(rendered, query);
    sourceDrawer.classList.add("open");

    const firstMark = sourceDrawerBody.querySelector(".source-highlight");
    if (firstMark) {
        firstMark.scrollIntoView({ behavior: "smooth", block: "center" });
    }
}

// ============================================================
// SES, CANVAS VE WEBSOCKET (RAG SESLİ)
// ============================================================

function resizeCanvas() {
    canvas.width = canvas.clientWidth * window.devicePixelRatio;
    canvas.height = canvas.clientHeight * window.devicePixelRatio;
}
window.addEventListener("resize", resizeCanvas);
resizeCanvas();

function initAudioContext() {
    if (!audioCtx) {
        audioCtx = new (window.AudioContext || window.webkitAudioContext)();
        analyser = audioCtx.createAnalyser();
        analyser.fftSize = 128;
        freqData = new Uint8Array(analyser.frequencyBinCount);
    }
    if (audioCtx.state === "suspended") audioCtx.resume();
}

function playThinkingPulse() {
    if (!thinkingSoundEnabled || !audioCtx) return;
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(320, audioCtx.currentTime);
    osc.frequency.exponentialRampToValueAtTime(420, audioCtx.currentTime + 0.18);
    gain.gain.setValueAtTime(0.0001, audioCtx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.03, audioCtx.currentTime + 0.05);
    gain.gain.exponentialRampToValueAtTime(0.0001, audioCtx.currentTime + 0.25);
    osc.connect(gain);
    gain.connect(audioCtx.destination);
    osc.start();
    osc.stop(audioCtx.currentTime + 0.28);
}

function startThinkingSound() {
    stopThinkingSound();
    playThinkingPulse();
    thinkingTimer = setInterval(playThinkingPulse, 950);
}

function stopThinkingSound() {
    if (thinkingTimer) {
        clearInterval(thinkingTimer);
        thinkingTimer = null;
    }
}

function setState(state, label) {
    currentState = state;
    statusText.textContent = label;
    const colors = {
        idle: "#72778a",
        listening: "#38bdf8",
        processing: "#a78bfa",
        speaking: "#34d399",
        error: "#f87171",
    };
    statusDot.style.background = colors[state] || colors.idle;

    if (state === "processing") startThinkingSound();
    else stopThinkingSound();
}

async function playWavBase64(b64) {
    initAudioContext();
    const binary = atob(b64);
    const bytes = new Uint8Array(binary.length);
    for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
    const audioBuffer = await audioCtx.decodeAudioData(bytes.buffer.slice(0));

    return new Promise((resolve) => {
        const source = audioCtx.createBufferSource();
        source.buffer = audioBuffer;
        source.connect(analyser);
        analyser.connect(audioCtx.destination);
        source.onended = resolve;
        source.start(0);
    });
}

function connectWS() {
    ws = new WebSocket(wsUrl);
    ws.onopen = () => {
        if (running) ws.send(JSON.stringify({ action: "listen" }));
    };

    ws.onmessage = async (event) => {
        const data = JSON.parse(event.data);
        if (data.user_text) userTextEl.textContent = data.user_text;

        if (data.state === "listening") {
            setState("listening", "Dinleniyor...");
        } else if (data.state === "processing") {
            setState("processing", "İşleniyor...");
        } else if (data.state === "speaking") {
            setState("speaking", "Konuşuyor...");
            answerTextEl.innerHTML = renderMarkdown(data.answer || "—");
            if (data.sources && data.sources.length) {
                sourcesTextEl.style.display = "block";
                sourcesTextEl.textContent = "Kaynaklar: " + data.sources.join(", ");
            } else {
                sourcesTextEl.style.display = "none";
            }

            if (data.audio_b64) {
                await playWavBase64(data.audio_b64);
            }

            if (running && autoLoopEnabled && ws.readyState === WebSocket.OPEN) {
                ws.send(JSON.stringify({ action: "listen" }));
            } else {
                running = false;
                toggleBtn.classList.remove("active");
                toggleBtn.textContent = "Başlat";
                setState("idle", "Hazır");
            }
        } else if (data.state === "idle") {
            if (running && autoLoopEnabled && ws.readyState === WebSocket.OPEN) {
                ws.send(JSON.stringify({ action: "listen" }));
            } else {
                setState("idle", "Hazır");
            }
        } else if (data.state === "error") {
            setState("error", "Hata: " + data.message);
        }
    };

    ws.onclose = () => {
        running = false;
        toggleBtn.classList.remove("active");
        toggleBtn.textContent = "Başlat";
        setState("idle", "Hazır");
    };
}

toggleBtn.addEventListener("click", () => {
    initAudioContext();
    if (!running) {
        running = true;
        toggleBtn.classList.add("active");
        toggleBtn.textContent = "Durdur";
        if (!ws || ws.readyState !== WebSocket.OPEN) connectWS();
        else ws.send(JSON.stringify({ action: "listen" }));
    } else {
        running = false;
        toggleBtn.classList.remove("active");
        toggleBtn.textContent = "Başlat";
        stopThinkingSound();
        setState("idle", "Durduruldu");
    }
});

function draw() {
    requestAnimationFrame(draw);
    const w = canvas.width;
    const h = canvas.height;
    const midY = h / 2;
    ctx.clearRect(0, 0, w, h);
    phase += 0.06;

    const bars = 40;
    const gap = w / (bars + 6);
    const barW = Math.max(4, gap * 0.52);
    const startX = (w - bars * gap) / 2;

    if (currentState === "speaking" && analyser && freqData) {
        analyser.getByteFrequencyData(freqData);
    }

    for (let i = 0; i < bars; i++) {
        let amp = 5;
        let color = "#232331";

        if (currentState === "listening") {
            amp = 10 + Math.abs(Math.sin(phase * 1.3 + i * 0.28)) * 38;
            color = "#38bdf8";
        } else if (currentState === "processing") {
            amp = 12 + Math.abs(Math.sin(phase * 2.2 - i * 0.35)) * 30;
            color = "#a78bfa";
        } else if (currentState === "speaking" && freqData) {
            const val = freqData[i % freqData.length] / 255;
            amp = 8 + val * (h * 0.65);
            color = "#34d399";
        }

        const x = startX + i * gap;
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.roundRect(x, midY - amp / 2, barW, amp, 4);
        ctx.fill();
    }
}

// ============================================================
// RAG MOD GEÇİŞİ & YAZILI RAG (STREAMING + SQLITE)
// ============================================================

modeBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
        modeBtns.forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");

        if (btn.dataset.ragMode === "voice") {
            ragVoicePanel.classList.add("active");
            ragTextPanel.classList.remove("active");
            resizeCanvas();
        } else {
            ragTextPanel.classList.add("active");
            ragVoicePanel.classList.remove("active");
        }
    });
});

function renderSourceChips(targetEl, sourceItems, sources, query) {
    if (sourceItems && sourceItems.length) {
        const srcDiv = document.createElement("div");
        srcDiv.className = "msg-sources";

        sourceItems.forEach((item, idx) => {
            const chip = document.createElement("button");
            chip.type = "button";
            chip.className = "source-chip" + (idx === 0 ? " best" : "");
            const pct = typeof item.score === "number"
                ? ` <span class="source-score">%${Math.round(item.score * 100)}</span>`
                : "";
            const badge = idx === 0 ? "★ " : "";
            chip.innerHTML = `${badge}${item.title} (${idx + 1})${pct}`;
            chip.addEventListener("click", () => openSourceDrawer(item, query));
            srcDiv.appendChild(chip);
        });

        targetEl.appendChild(srcDiv);
    } else if (sources && sources.length) {
        const srcDiv = document.createElement("div");
        srcDiv.className = "msg-sources";
        srcDiv.textContent = "Kaynaklar: " + sources.join(", ");
        targetEl.appendChild(srcDiv);
    }
}

function appendRagMsg(role, text) {
    const div = document.createElement("div");
    div.className = "msg " + (role === "user" ? "msg-user" : "msg-assistant");
    if (role === "assistant") {
        div.innerHTML = renderMarkdown(text);
    } else {
        div.textContent = text;
    }
    ragChatBox.appendChild(div);
    ragChatBox.scrollTop = ragChatBox.scrollHeight;
    return div;
}

if (clearRagBtn) {
    clearRagBtn.addEventListener("click", async () => {
        const s = getCurrentSession("rag");
        if (!s) return;
        await fetch(`/api/sessions/${encodeURIComponent(s.id)}/messages`, { method: "DELETE" });
        messagesCache[s.id] = [];
        s.title = "Yeni Sohbet";
        renderSessionList();
        await renderActiveMessages("rag");
    });
}

ragChatForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const query = ragChatInput.value.trim();
    if (!query) return;

    const session = getCurrentSession("rag");
    const existing = await loadSessionMessages(session.id);

    if (!existing.length && session.title === "Yeni Sohbet") {
        const newTitle = makeTitleFromText(query);
        session.title = newTitle;
        renderSessionList();
        fetch(`/api/sessions/${encodeURIComponent(session.id)}`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ title: newTitle }),
        });
    }

    ragChatInput.value = "";
    appendRagMsg("user", query);
    await persistMessage(session.id, { role: "user", content: query });

    const pendingMsg = appendRagMsg("assistant", "");
    const stopThinking = startThinkingIndicator(pendingMsg, true);

    let fullAnswer = "";
    let sourceItems = [];
    let sources = [];
    let firstToken = true;

    try {
        const res = await fetch("/rag-chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ query }),
        });

        if (!res.ok || !res.body) {
            throw new Error(`Sunucu hatası (${res.status})`);
        }

        const reader = res.body.getReader();
        const decoder = new TextDecoder("utf-8");
        let buffer = "";

        while (true) {
            const { value, done } = await reader.read();
            if (done) break;
            buffer += decoder.decode(value, { stream: true });

            const lines = buffer.split("\n");
            buffer = lines.pop();

            for (const line of lines) {
                if (!line.trim()) continue;
                let event;
                try {
                    event = JSON.parse(line);
                } catch (_) {
                    continue;
                }

                if (event.type === "token" && event.content) {
                    if (firstToken) {
                        stopThinking();
                        firstToken = false;
                    }
                    fullAnswer += event.content;
                    pendingMsg.innerHTML = renderMarkdown(fullAnswer);
                    ragChatBox.scrollTop = ragChatBox.scrollHeight;
                } else if (event.type === "sources") {
                    sourceItems = event.source_items || [];
                    sources = event.sources || [];
                } else if (event.type === "error") {
                    if (firstToken) {
                        stopThinking();
                        firstToken = false;
                    }
                    fullAnswer += `\n\n[Hata: ${event.content}]`;
                    pendingMsg.innerHTML = renderMarkdown(fullAnswer);
                }
            }
        }

        if (firstToken) stopThinking();
        if (!fullAnswer.trim()) {
            fullAnswer = "Yanıt alınamadı.";
            pendingMsg.innerHTML = renderMarkdown(fullAnswer);
        }

        renderSourceChips(pendingMsg, sourceItems, sources, query);
        await persistMessage(session.id, {
            role: "assistant",
            content: fullAnswer,
            source_items: sourceItems,
            sources,
            query,
        });
        ragChatBox.scrollTop = ragChatBox.scrollHeight;
    } catch (err) {
        stopThinking();
        pendingMsg.textContent = "Bağlantı hatası: " + err.message;
    }
});


function addCacheButtons(msgEl, prompt, response, cache) {
    if (!cache) return;
    const bar = document.createElement("div");
    bar.style.cssText = "display:flex; gap:8px; margin-top:8px;";

    const addBtn = (label, url, body, doneLabel) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn btn-primary";
        btn.textContent = label;
        btn.onclick = async () => {
            btn.disabled = true;
            const r = await fetch(url, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(body),
            });
            btn.textContent = r.ok ? doneLabel : "Hata";
        };
        bar.appendChild(btn);
    };

    if (cache === "hit") {
        addBtn("Önbellekten sil", "/cache/remove", { prompt }, "Silindi");
    } else {
        addBtn("Kaydedilsin mi?", "/cache/save", { prompt, response }, "Kaydedildi");
    }
    addBtn("Bir daha kaydedilmesin", "/cache/block", { prompt }, "Engellendi");
    msgEl.appendChild(bar);
}


// ============================================================
// DOĞRUDAN LLM CHAT (STREAMING + SQLITE)
// ============================================================

function appendMsg(role, text) {
    const div = document.createElement("div");
    div.className = "msg " + (role === "user" ? "msg-user" : "msg-assistant");
    if (role === "assistant") {
        div.innerHTML = renderMarkdown(text);
    } else {
        div.textContent = text;
    }
    chatBox.appendChild(div);
    chatBox.scrollTop = chatBox.scrollHeight;
    return div;
}

if (clearChatBtn) {
    clearChatBtn.addEventListener("click", async () => {
        const s = getCurrentSession("chat");
        if (!s) return;
        await fetch(`/api/sessions/${encodeURIComponent(s.id)}/messages`, { method: "DELETE" });
        messagesCache[s.id] = [];
        s.title = "Yeni Sohbet";
        renderSessionList();
        await renderActiveMessages("chat");
    });
}

chatForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = chatInput.value.trim();
    if (!text) return;

    const session = getCurrentSession("chat");
    const existing = await loadSessionMessages(session.id);

    if (!existing.length && session.title === "Yeni Sohbet") {
        const newTitle = makeTitleFromText(text);
        session.title = newTitle;
        renderSessionList();
        fetch(`/api/sessions/${encodeURIComponent(session.id)}`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ title: newTitle }),
        });
    }

    chatInput.value = "";
    appendMsg("user", text);
    await persistMessage(session.id, { role: "user", content: text });

    const pendingMsg = appendMsg("assistant", "");
    const stopThinking = startThinkingIndicator(pendingMsg, false);

    let fullReply = "";
    let firstToken = true;

    try {
        const historyForApi = (messagesCache[session.id] || []).map((m) => ({
            role: m.role,
            content: m.content,
        }));

        const res = await fetch("/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ messages: historyForApi }),
        });

        if (!res.ok || !res.body) {
            throw new Error(`Sunucu hatası (${res.status})`);
        }

        const reader = res.body.getReader();
        const decoder = new TextDecoder("utf-8");

        while (true) {
            const { value, done } = await reader.read();
            if (done) break;
            const chunk = decoder.decode(value, { stream: true });
            if (!chunk) continue;

            if (firstToken) {
                stopThinking();
                firstToken = false;
            }
            fullReply += chunk;
            pendingMsg.innerHTML = renderMarkdown(fullReply);
            chatBox.scrollTop = chatBox.scrollHeight;
        }

        if (firstToken) stopThinking();
        if (!fullReply.trim()) {
            fullReply = "Yanıt alınamadı.";
            pendingMsg.innerHTML = renderMarkdown(fullReply);
        }

        await persistMessage(session.id, { role: "assistant", content: fullReply });
        addCacheButtons(pendingMsg, text, fullReply, res.headers.get("X-Cache"));
    } catch (err) {
        stopThinking();
        pendingMsg.textContent = "Bağlantı hatası: " + err.message;
    }
    chatBox.scrollTop = chatBox.scrollHeight;
});

// ============================================================
// SİSTEM KONTROLÜ (SETTINGS)
// ============================================================

const runCheckBtn = document.getElementById("runCheckBtn");
const systemCheckList = document.getElementById("systemCheckList");

async function runSystemCheck() {
    if (!systemCheckList) return;
    systemCheckList.innerHTML = `<div style="color:#9ca3af; font-size:13px;">Taranıyor...</div>`;
    try {
        const res = await fetch("/api/system-check");
        const data = await res.json();
        systemCheckList.innerHTML = "";

        data.checks.forEach((item) => {
            const row = document.createElement("div");
            row.style.cssText = "display:flex; justify-content:space-between; align-items:center; padding:10px 12px; border:1px solid var(--border); border-radius:8px; background:#14141d;";

            const left = document.createElement("div");
            left.innerHTML = `
                <div style="font-size:14px; font-weight:600; color:#fff;">
                    <span style="display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:8px; background:${item.ok ? "#34d399" : "#f87171"};"></span>
                    ${item.name}
                </div>
                <div style="font-size:12px; color:#9ca3af; margin-top:2px; margin-left:16px;">${item.detail}</div>
            `;
            row.appendChild(left);

            if (item.can_start && item.start_target) {
                const startBtn = document.createElement("button");
                startBtn.className = "btn btn-primary";
                startBtn.textContent = "Başlat";
                startBtn.style.cssText = "padding:6px 12px; font-size:12px;";
                startBtn.onclick = async () => {
                    startBtn.disabled = true;
                    startBtn.textContent = "Başlatılıyor...";
                    const r = await fetch(`/api/start-service/${item.start_target}`, { method: "POST" });
                    const d = await r.json();
                    alert(d.message);
                    setTimeout(runSystemCheck, 4000);
                };
                row.appendChild(startBtn);
            }

            systemCheckList.appendChild(row);
        });
    } catch (err) {
        systemCheckList.innerHTML = `<div style="color:#f87171; font-size:13px;">Tarama hatası: ${err.message}</div>`;
    }
}

if (runCheckBtn) {
    runCheckBtn.addEventListener("click", runSystemCheck);
}

// ============================================================
// BAŞLATMA
// ============================================================

(async () => {
    await fetchSessionIndex();
    renderSessionList();
    await renderActiveMessages("rag");
    await renderActiveMessages("chat");
    checkServerStatus();
    setInterval(checkServerStatus, 10000);
    draw();
})();
