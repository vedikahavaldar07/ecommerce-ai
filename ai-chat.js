const API_URL = "http://127.0.0.1:8000";
const chatPanel = document.getElementById("chat-panel");
const chatMessages = document.getElementById("chat-messages");
const chatInput = document.getElementById("chat-input");
const history = [];
const formatChatPrice = value => "₹" + Number(value).toLocaleString("en-IN");

document.getElementById("chat-toggle").addEventListener("click", () => {
  chatPanel.classList.toggle("open");
  chatPanel.setAttribute("aria-hidden", !chatPanel.classList.contains("open"));
  chatInput.focus();
});
document.getElementById("close-chat").addEventListener("click", () => {
  chatPanel.classList.remove("open");
  chatPanel.setAttribute("aria-hidden","true");
});

function addMessage(text, type="bot") {
  const div = document.createElement("div");
  div.className = `chat-message ${type}`;
  div.textContent = text;
  chatMessages.appendChild(div);
  chatMessages.scrollTop = chatMessages.scrollHeight;
  return div;
}

function renderChatProducts(productList) {
  productList.forEach(p => {
    const div = document.createElement("div");
    div.className = "chat-product";
    div.innerHTML = `<img src="${p.image_url}" alt=""><div><strong>${p.name}</strong><span>${formatChatPrice(p.price)}</span><br><small>${p.availability ? "In stock" : "Out of stock"}</small></div>`;
    chatMessages.appendChild(div);
  });
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

document.getElementById("chat-form").addEventListener("submit", async event => {
  event.preventDefault();
  const message = chatInput.value.trim();
  if (!message) return;
  addMessage(message, "user");
  chatInput.value = "";
  const thinking = addMessage("Thinking...", "bot");
  try {
    const response = await fetch(`${API_URL}/api/ai/chat`, {
      method:"POST",
      headers:{ "Content-Type":"application/json" },
      body:JSON.stringify({message, history:history.slice(-5)})
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Assistant request failed.");
    thinking.remove();
    addMessage(data.response, "bot");
    renderChatProducts(data.products || []);
    history.push({role:"user",content:message},{role:"assistant",content:data.response});
  } catch (error) {
    thinking.remove();
    addMessage(error.message, "error");
  }
});
