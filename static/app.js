const fileList = document.getElementById("file-list");
const panel = document.getElementById("chunk-panel");
const panelTitle = document.getElementById("chunk-title");
const chunkList = document.getElementById("chunk-list");
const closeBtn = document.getElementById("chunk-close");

// Chat section
const askForm = document.getElementById("ask-form");
const questionInput = document.getElementById("question");
const askButton = askForm.querySelector("button");
const messages = document.getElementById("messages");

async function loadFiles() {
  const res = await fetch("/api/files");
  const data = await res.json();

  fileList.innerHTML = "";
  for (const name of data.files) {
    const li = document.createElement("li");
    const btn = document.createElement("button");
    btn.textContent = name;
    btn.addEventListener("click", () => showChunks(name, btn));
    li.appendChild(btn);
    fileList.appendChild(li);
  }
}

async function showChunks(name, highlight = null) {
  for (const b of fileList.querySelectorAll("button")) {
    b.classList.remove("active");
  }

  const res = await fetch(`/api/files/${encodeURIComponent(name)}/chunks`);
  if (!res.ok) {
    panelTitle.textContent = `Could not load ${name}`;
    chunkList.innerHTML = "";
    panel.hidden = false;
    return;
  }
  const data = await res.json();

  panelTitle.textContent = `${name} \u00b7 ${data.chunks.length} chunks`;
  chunkList.innerHTML = "";
  for (const c of data.chunks) {
    const card = document.createElement("article");
    card.className = "chunk";
    card.dataset.chunk = c.chunk

    const label = document.createElement("small");
    label.textContent = `chunk ${c.chunk}`;

    const text = document.createElement("p");
    text.textContent = c.text;

    card.append(label, text);
    chunkList.appendChild(card);
  }
  panel.hidden = false;

  if (highlight !== null) {
    const card = chunkList.querySelector(`[data-chunk="${highlight}"]`);
    if (card) {
      card.classList.add("highlight");
      card.scrollIntoView({ block: "center", behavior: "smooth" });
    }
  }
}

closeBtn.addEventListener("click", () => {
  panel.hidden = true;
});

// Chat helper functions
function addMessage(kind) {
  const div = document.createElement("div");
  div.className = `message ${kind}`;
  messages.appendChild(div);
  messages.scrollTop = messages.scrollHeight;
  return div;
}

function setBusy(busy) {
  questionInput.disabled = busy;
  askButton.disabled = busy;
}

function setThinking(box) {
  box.textContent = "";
  const dots = document.createElement("span");
  dots.className = "typing";
  for (let i = 0; i < 3; i++) dots.appendChild(document.createElement("i"));
  box.appendChild(dots);
}

function errorText(data) {
  if (data && typeof data.detail === "string") return data.detail;
  return "Something went wrong. Try again.";
}

function showError(box, message) {
  box.classList.add("error");
  box.textContent = `\u26a0 ${message}`;
}

// answer on the left side with citations rendered
function renderAnswer(box, data) {
  box.textContent = "";
  const p = document.createElement("p");
  p.textContent = data.answer;
  box.appendChild(p);

  const info = document.createElement("div");
  info.className = "reply-info";

  const cited = new Set([...data.answer.matchAll(/\[(\d+)\]/g)].map(m => Number(m[1])));
  for (const s of data.sources.filter(s => cited.has(s.n))) {
    const chip = document.createElement("button");
    chip.className = "chip";
    chip.textContent = `[${s.n}] ${s.source} \u00b7 chunk ${s.chunk}`;
    chip.addEventListener("click", () => showChunks(s.source, s.chunk));
    info.appendChild(chip);
  }

  const meta = document.createElement("small");
  meta.className = "meta";
  const ms = data.search_ms + data.answer_ms;
  meta.textContent = data.cached ? `cached \u00b7 ${ms} ms` : `${(ms / 1000).toFixed(1)} s`;
  info.appendChild(chip);

  box.after(info);
}


// Clicking the send button lead to this
askForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = questionInput.value.trim();
  if (!question) return;

  questionInput.value = "";
  setBusy(true);
  addMessage("user").textContent = question;
  const box = addMessage("assistant");
  box.textContent = "Thinking\u2026";

  try {
    const res = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });

    let data = null;
    try { data = await res.json(); } catch (e) {  }

    if (res.ok) {
      renderAnswer(box, data);
    } else {
      showError(box, errorText(data));
    }
  } catch (err) {
    showError(box, "Could not reach the server! Is it running?");
  } finally {
    setBusy(false);
    questionInput.focus();
    messages.scrollTop = messages.scrollHeight;
  }
});


loadFiles();