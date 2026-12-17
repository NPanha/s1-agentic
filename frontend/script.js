const chat = document.getElementById("chat");
const chatList = document.getElementById("chat-list");
const newChatBtn = document.getElementById("new-chat-btn");
const form = document.getElementById("form");
const input = document.getElementById("prompt");
const sendBtn = document.getElementById("send-btn");
const tokensEl = document.getElementById("tokens");

let activeChatId = null;

function addMsg(sender, text, cls) {
  const div = document.createElement("div");
  div.className = `msg ${cls}`;
  div.textContent = `${sender}: ${text}`;
  chat.appendChild(div);
  chat.scrollTop = chat.scrollHeight;
  return div;
}

async function loadChats() {
  const res = await fetch("/chats");
  const chats = await res.json();

  chatList.innerHTML = "";
  for (const c of chats) {
    const item = document.createElement("div");
    item.className = "chat-item" + (c.id === activeChatId ? " active" : "");
    item.textContent = c.title;
    item.title = c.title;
    item.addEventListener("click", () => selectChat(c.id));
    chatList.appendChild(item);
  }
  return chats;
}

async function createNewChat() {
  const res = await fetch("/chats", { method: "POST" });
  const data = await res.json();
  activeChatId = data.chat_id;
  chat.innerHTML = "";
  tokensEl.textContent = "Tokens: 0 / 8192";
  await loadChats();
  input.focus();
}

async function selectChat(chatId) {
  activeChatId = chatId;
  const res = await fetch(`/chats/${chatId}`);
  if (!res.ok) return;

  const messages = await res.json();
  chat.innerHTML = "";
  for (const m of messages) {
    if (m.role === "user") {
      addMsg("You", m.content, "user");
    } else if (m.role === "assistant") {
      addMsg("Gemma 4", m.content, "bot");
    }
  }
  tokensEl.textContent = "Tokens: — / 8192";
  await loadChats();
}

newChatBtn.addEventListener("click", createNewChat);

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const text = input.value.trim();
  if (!text) return;

  if (!activeChatId) {
    await createNewChat();
  }

  addMsg("You", text, "user");
  input.value = "";
  sendBtn.disabled = true;
  const statusDiv = addMsg("Gemma 4", "Thinking...", "bot");

  try {
    const res = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chat_id: activeChatId, prompt: text }),
    });

    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }

    const data = await res.json();
    statusDiv.textContent = `Gemma 4: ${data.reply}`;
    tokensEl.textContent = `Tokens: ${data.tokens_used} / 8192`;
    await loadChats();
  } catch (err) {
    statusDiv.textContent = `Error: ${err.message}`;
  } finally {
    sendBtn.disabled = false;
    input.focus();
  }
});

// Boot: load existing threads or start a fresh one
(async () => {
  const chats = await loadChats();
  if (chats.length > 0) {
    await selectChat(chats[0].id);
  } else {
    await createNewChat();
  }
})();