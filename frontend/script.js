const chatListEl = document.getElementById("chatList");
const messagesEl = document.getElementById("messages");
const messagesWrapper = document.getElementById("messagesWrapper");
const emptyStateEl = document.getElementById("emptyState");
const chatTitleEl = document.getElementById("chatTitle");
const tokenCounterEl = document.getElementById("tokenCounter");
const promptInput = document.getElementById("promptInput");
const sendBtn = document.getElementById("sendBtn");
const chatForm = document.getElementById("chatForm");
const newChatBtn = document.getElementById("newChatBtn");
const sidebar = document.getElementById("sidebar");
const collapseSidebarBtn = document.getElementById("collapseSidebarBtn");
const openSidebarBtn = document.getElementById("openSidebarBtn");
const themeToggleBtn = document.getElementById("themeToggleBtn");

let activeChatId = null;
let isSending = false;

const ASSISTANT_STAR_SVG = `
  <svg class="assistant-avatar" viewBox="0 0 24 24" fill="none" aria-hidden="true">
    <path d="M12 2L14.2 9.8L22 12L14.2 14.2L12 22L9.8 14.2L2 12L9.8 9.8L12 2Z" fill="currentColor" />
  </svg>
`;

/* Theme */
function initTheme() {
  const saved = localStorage.getItem("theme") || "light";
  document.documentElement.setAttribute("data-theme", saved);
}

themeToggleBtn.addEventListener("click", () => {
  const current = document.documentElement.getAttribute("data-theme");
  const next = current === "dark" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", next);
  localStorage.setItem("theme", next);
});

/* Sidebar toggle */
collapseSidebarBtn.addEventListener("click", () => {
  sidebar.classList.toggle("collapsed");
  openSidebarBtn.style.display = sidebar.classList.contains("collapsed")
    ? "inline-flex"
    : "";
});

openSidebarBtn.addEventListener("click", () => {
  sidebar.classList.remove("collapsed");
  openSidebarBtn.style.display = "";
});

/* Auto-resize textarea */
promptInput.addEventListener("input", () => {
  promptInput.style.height = "auto";
  promptInput.style.height = Math.min(promptInput.scrollHeight, 180) + "px";
  sendBtn.disabled = !promptInput.value.trim() || isSending;
});

promptInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    if (!sendBtn.disabled) {
      chatForm.requestSubmit();
    }
  }
});

/* UI helpers */
function scrollToBottom() {
  messagesWrapper.scrollTop = messagesWrapper.scrollHeight;
}

function appendMessage(role, content) {
  emptyStateEl.style.display = "none";

  const wrapper = document.createElement("div");
  wrapper.className = `message ${role}`;

  if (role === "assistant") {
    wrapper.innerHTML = ASSISTANT_STAR_SVG;
  }

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = content;
  wrapper.appendChild(bubble);

  messagesEl.appendChild(wrapper);
  scrollToBottom();
  return wrapper;
}

function appendThinking() {
  emptyStateEl.style.display = "none";
  const wrapper = document.createElement("div");
  wrapper.className = "message assistant";
  wrapper.innerHTML = `
    ${ASSISTANT_STAR_SVG}
    <div class="thinking"><span></span><span></span><span></span></div>
  `;
  messagesEl.appendChild(wrapper);
  scrollToBottom();
  return wrapper;
}

/* API calls */
async function loadChats() {
  const res = await fetch("/chats");
  if (!res.ok) return;
  const data = await res.json();
  const chats = Array.isArray(data) ? data : data.chats || [];

  chatListEl.innerHTML = "";
  chats.forEach((chat) => {
    const item = document.createElement("div");
    item.className = "chat-item" + (chat.id === activeChatId ? " active" : "");

    const titleSpan = document.createElement("span");
    titleSpan.className = "chat-item-title";
    titleSpan.textContent = chat.title || "New chat";

    const delBtn = document.createElement("button");
    delBtn.className = "delete-chat-btn";
    delBtn.title = "Delete chat";
    delBtn.setAttribute("aria-label", "Delete chat");
    delBtn.innerHTML = `
      <svg viewBox="0 0 24 24" width="14" height="14" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round">
        <polyline points="3 6 5 6 21 6" />
        <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" />
        <path d="M10 11v6" />
        <path d="M14 11v6" />
        <path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2" />
      </svg>
    `;

    delBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      deleteChat(chat.id);
    });

    item.addEventListener("click", () => selectChat(chat.id, chat.title));

    item.appendChild(titleSpan);
    item.appendChild(delBtn);
    chatListEl.appendChild(item);
  });
}

async function deleteChat(chatId) {
  const confirmed = confirm("Delete this chat?");
  if (!confirmed) return;

  const res = await fetch(`/chats/${chatId}`, {
    method: "DELETE",
  });

  if (!res.ok) {
    console.error("Failed to delete chat:", await res.text());
    return;
  }

  if (chatId === activeChatId) {
    activeChatId = null;
    chatTitleEl.textContent = "New chat";
    messagesEl.innerHTML = "";
    emptyStateEl.style.display = "block";
    tokenCounterEl.textContent = "0 tokens";
  }

  await loadChats();
}

async function createNewChat() {
  const res = await fetch("/chats", { method: "POST" });
  if (!res.ok) return null;
  const data = await res.json();
  activeChatId = data.id || data.chat_id;
  chatTitleEl.textContent = data.title || "New chat";
  messagesEl.innerHTML = "";
  emptyStateEl.style.display = "block";
  tokenCounterEl.textContent = "0 tokens";
  await loadChats();
  return activeChatId;
}

async function selectChat(chatId, title) {
  activeChatId = chatId;
  chatTitleEl.textContent = title || "New chat";
  messagesEl.innerHTML = "";
  emptyStateEl.style.display = "none";

  const res = await fetch(`/chats/${chatId}`);
  if (!res.ok) return;
  const data = await res.json();
  const msgs = Array.isArray(data) ? data : data.messages || [];

  if (msgs.length === 0) {
    emptyStateEl.style.display = "block";
  } else {
    msgs.forEach((m) => appendMessage(m.role, m.content));
  }

  await loadChats();
}

newChatBtn.addEventListener("click", () => {
  createNewChat();
  promptInput.focus();
});

chatForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const prompt = promptInput.value.trim();
  if (!prompt || isSending) return;

  isSending = true;
  sendBtn.disabled = true;
  promptInput.value = "";
  promptInput.style.height = "auto";

  if (!activeChatId) {
    await createNewChat();
  }

  appendMessage("user", prompt);
  const thinkingEl = appendThinking();

  try {
    const res = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        chat_id: activeChatId,
        prompt: prompt,
      }),
    });

    thinkingEl.remove();

    if (!res.ok) {
      appendMessage("assistant", "Error: failed to get a response from the server.");
      return;
    }

    const data = await res.json();
    appendMessage("assistant", data.reply);

    if (typeof data.tokens_used === "number") {
      tokenCounterEl.textContent = `${data.tokens_used.toLocaleString()} tokens`;
    }

    if (data.title) {
      chatTitleEl.textContent = data.title;
    }

    await loadChats();
  } catch (err) {
    thinkingEl.remove();
    appendMessage("assistant", "Network error: is your FastAPI server running?");
  } finally {
    isSending = false;
    sendBtn.disabled = !promptInput.value.trim();
    promptInput.focus();
  }
});

initTheme();
loadChats();