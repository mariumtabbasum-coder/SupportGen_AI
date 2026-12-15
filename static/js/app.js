const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

const storage = {
  get(key) { try { return localStorage.getItem(key); } catch { return null; } },
  set(key, value) { try { localStorage.setItem(key, value); } catch { /* Storage may be disabled. */ } }
};
const sessionId = storage.get("supportgen_session") || `sg-${Math.random().toString(36).slice(2)}`;
storage.set("supportgen_session", sessionId);
const sidebar = $("#sidebar");
const overlay = $("#overlay");
let toastTimer;

function toast(message) {
  const element = $("#toast");
  element.textContent = message;
  element.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => element.classList.remove("show"), 3000);
}

function closeDrawer() {
  sidebar.classList.remove("open");
  overlay.classList.remove("show");
  $("#menuToggle").setAttribute("aria-expanded", "false");
}

function navigate(view) {
  if (!$("#view-" + view)) return;
  $$(".view").forEach(section => section.classList.toggle("active", section.id === `view-${view}`));
  $$(".nav-item").forEach(button => {
    const active = button.dataset.view === view;
    button.classList.toggle("active", active);
    if (active) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  });
  $("#crumb").textContent = view === "assistant" ? "Assistant" : view.charAt(0).toUpperCase() + view.slice(1);
  closeDrawer();
  if (view === "escalations") loadTickets();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

$$('.nav-item').forEach(button => button.addEventListener("click", () => navigate(button.dataset.view)));
$$('[data-view]').filter(button => !button.classList.contains("nav-item"))
  .forEach(button => button.addEventListener("click", () => navigate(button.dataset.view)));
$$('[data-open-chat]').forEach(button => button.addEventListener("click", () => navigate("assistant")));

$("#menuToggle").addEventListener("click", () => {
  const open = !sidebar.classList.contains("open");
  sidebar.classList.toggle("open", open);
  overlay.classList.toggle("show", open);
  $("#menuToggle").setAttribute("aria-expanded", String(open));
});
overlay.addEventListener("click", closeDrawer);
$("#notificationsButton").addEventListener("click", () => toast("You're all caught up. There are no new notifications."));
document.addEventListener("keydown", event => {
  if (event.key === "Escape") {
    closeDrawer();
    closeMenus();
  }
});

function closeMenus(except = null) {
  [["#reportMenu", "#reportMenuToggle"], ["#profileMenu", "#profileMenuToggle"]].forEach(([menuSelector, toggleSelector]) => {
    const menu = $(menuSelector);
    if (menu !== except) {
      menu.hidden = true;
      $(toggleSelector).setAttribute("aria-expanded", "false");
    }
  });
}

function toggleMenu(menuSelector, toggleSelector) {
  const menu = $(menuSelector);
  const shouldOpen = menu.hidden;
  closeMenus(menu);
  menu.hidden = !shouldOpen;
  $(toggleSelector).setAttribute("aria-expanded", String(shouldOpen));
}

$("#reportMenuToggle").addEventListener("click", event => {
  event.stopPropagation();
  toggleMenu("#reportMenu", "#reportMenuToggle");
});
$("#profileMenuToggle").addEventListener("click", event => {
  event.stopPropagation();
  toggleMenu("#profileMenu", "#profileMenuToggle");
});
document.addEventListener("click", event => {
  if (!event.target.closest(".menu-wrap, .profile")) closeMenus();
});

$("#reportMenu").addEventListener("click", async event => {
  const action = event.target.closest("[data-report-action]")?.dataset.reportAction;
  if (!action) return;
  closeMenus();
  const summary = "SupportGen resolution breakdown: 87.4% AI resolved, 9.2% human assisted, 3.4% unresolved.";
  if (action === "analytics") return navigate("analytics");
  if (action === "copy") {
    try {
      await navigator.clipboard.writeText(summary);
      toast("Report summary copied.");
    } catch {
      const field = document.createElement("textarea");
      field.value = summary;
      field.style.position = "fixed";
      field.style.opacity = "0";
      document.body.append(field);
      field.select();
      const copied = document.execCommand("copy");
      field.remove();
      toast(copied ? "Report summary copied." : "Could not copy the report summary.");
    }
  }
  if (action === "download") {
    const csv = "Metric,Value\r\nAI resolved,87.4%\r\nHuman assisted,9.2%\r\nUnresolved,3.4%\r\n";
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "supportgen-resolution-breakdown.csv";
    link.click();
    URL.revokeObjectURL(url);
    toast("CSV report downloaded.");
  }
});

$("#profileMenu").addEventListener("click", event => {
  const action = event.target.closest("[data-profile-action]")?.dataset.profileAction;
  closeMenus();
  if (action === "settings") navigate("settings");
  if (action === "chat") navigate("assistant");
});

const inboxSearch = $("#inboxSearch");
const inboxStatus = $("#inboxStatus");
function filterInbox() {
  const query = inboxSearch.value.trim().toLocaleLowerCase();
  const selectedStatus = inboxStatus.value;
  let visible = 0;
  $$("#inboxTable tbody tr").forEach(row => {
    const matchesText = row.textContent.toLocaleLowerCase().includes(query);
    const matchesStatus = selectedStatus === "all" || row.cells[3].textContent.trim().toLocaleLowerCase() === selectedStatus;
    row.hidden = !(matchesText && matchesStatus);
    if (!row.hidden) visible += 1;
  });
  $("#inboxEmpty").hidden = visible !== 0;
}
inboxSearch.addEventListener("input", filterInbox);
inboxStatus.addEventListener("change", filterInbox);

async function loadServiceStatus() {
  try {
    const response = await fetch("/api/health");
    const data = await response.json();
    Object.entries(data.services || {}).forEach(([service, connected]) => {
      const badgeName = service === "gemini_configured" ? "gemini" : service;
      const badge = $(`[data-service-status="${badgeName}"]`);
      if (!badge) return;
      badge.textContent = service === "database" ? "Local database" : service === "gemini_configured"
        ? connected ? "API key configured" : "Configure in .env"
        : connected ? "Connected" : "Configure in .env";
      badge.classList.toggle("resolved", connected);
      badge.classList.toggle("pending", !connected);
    });
  } catch {
    $("[data-service-status=gemini]").textContent = "Status unavailable";
    $("[data-service-status=pinecone]").textContent = "Status unavailable";
  }
}
loadServiceStatus();

function escapeHTML(value) {
  return String(value).replace(/[&<>"']/g, character => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[character]);
}

function addMessage(role, content, sources = []) {
  const wrap = $("#chatMessages");
  $(".welcome-message", wrap)?.remove();
  const item = document.createElement("div");
  item.className = `message ${role === "user" ? "user" : "assistant"}`;
  const sourceMarkup = sources.length
    ? `<div class="source-list">Knowledge sources: ${sources.map(source => escapeHTML(source.question)).join(" · ")}</div>`
    : "";
  item.innerHTML = `<div class="msg-avatar">${role === "user" ? "U" : "✧"}</div><div><div class="msg-bubble">${escapeHTML(content)}${sourceMarkup}</div><div class="msg-meta">${role === "user" ? "You" : "SupportGen AI"} · just now</div></div>`;
  wrap.append(item);
  wrap.scrollTop = wrap.scrollHeight;
}

async function sendMessage(message) {
  if (!message.trim()) return;
  addMessage("user", message.trim());
  $("#chatInput").value = "";
  const wrap = $("#chatMessages");
  const typing = document.createElement("div");
  typing.className = "typing";
  typing.textContent = "SupportGen AI is searching the knowledge base and preparing a response…";
  wrap.append(typing);
  wrap.scrollTop = wrap.scrollHeight;
  $("#chatInput").disabled = true;
  $(".send-btn").disabled = true;
  try {
    const response = await fetch("/api/chat", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: message.trim(), session_id: sessionId })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Unable to send message.");
    typing.remove();
    addMessage("assistant", data.answer, data.sources || []);
    if (data.ticket) toast(`Human support ticket #${data.ticket.id} created.`);
  } catch (error) {
    typing.remove();
    addMessage("assistant", `${error.message} Please check the server configuration and try again.`);
  } finally {
    $("#chatInput").disabled = false;
    $(".send-btn").disabled = false;
    $("#chatInput").focus();
  }
}

$("#chatForm").addEventListener("submit", event => {
  event.preventDefault();
  sendMessage($("#chatInput").value);
});
$(".suggestions").addEventListener("click", event => {
  const suggestion = event.target.closest("button");
  if (suggestion) sendMessage(suggestion.textContent);
});
$("#clearChat").addEventListener("click", () => {
  storage.set("supportgen_session", `sg-${Math.random().toString(36).slice(2)}`);
  window.location.reload();
});

const faqItems = [
  ["Orders", "How can I track my order?", "Track an order from My Account → Orders or use the shipping confirmation email."],
  ["Returns", "What is your return policy?", "Eligible unused items can be returned within 30 days of delivery."],
  ["Payments", "Which payment methods are accepted?", "Available payment methods are displayed at checkout."],
  ["Shipping", "How long does delivery take?", "Estimated delivery dates are shown at checkout and in order confirmation."],
  ["Account", "How can I reset my password?", "Use Forgot Password on the sign-in page and follow the secure reset link."],
  ["Support", "How can I speak to a human support agent?", "Ask SupportGen AI to create a support ticket for the human support team."]
];
$("#faqList").innerHTML = faqItems.map(([category, question, answer]) =>
  `<article class="faq-item"><small>${escapeHTML(category)}</small><b>${escapeHTML(question)}</b><p>${escapeHTML(answer)}</p></article>`
).join("");

$("#seedKnowledge").addEventListener("click", async () => {
  const button = $("#seedKnowledge");
  button.disabled = true;
  button.textContent = "Indexing…";
  try {
    const response = await fetch("/api/knowledge/seed", { method: "POST" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Indexing failed.");
    $("#indexStatus").textContent = `Successfully indexed ${data.indexed} FAQ entries into Pinecone.`;
    toast("Knowledge base indexed successfully.");
  } catch (error) {
    $("#indexStatus").textContent = `Indexing failed: ${error.message}`;
    toast("Could not index knowledge base.");
  } finally {
    button.disabled = false;
    button.textContent = "↥ Index FAQ knowledge";
  }
});

async function loadTickets() {
  const list = $("#ticketList");
  try {
    const response = await fetch("/api/tickets");
    const data = await response.json();
    if (!response.ok) throw new Error("Ticket service unavailable.");
    if (!data.tickets.length) {
      list.innerHTML = '<div class="empty-state">No support tickets yet. Ask the AI assistant to create a ticket or submit an escalation request.</div>';
      return;
    }
    list.innerHTML = data.tickets.map(ticket => `<article class="ticket-card">
      <b>#${ticket.id} · ${escapeHTML(ticket.subject)}</b>
      <span class="status ${ticket.priority === "High" ? "pending" : "resolved"}">${escapeHTML(ticket.priority)}</span>
      <small>${escapeHTML(ticket.customer)} · ${escapeHTML(ticket.email || "No email")} · ${escapeHTML(ticket.created_at)}</small>
      <p>${escapeHTML(ticket.message)}</p></article>`).join("");
  } catch {
    list.innerHTML = '<div class="empty-state">Could not load tickets. Check the server connection.</div>';
  }
}
$("#refreshTickets").addEventListener("click", loadTickets);
loadTickets();

async function restoreHistory() {
  try {
    const response = await fetch(`/api/history?session_id=${encodeURIComponent(sessionId)}`);
    if (!response.ok) return;
    const data = await response.json();
    if (!data.messages?.length) return;
    $(".welcome-message", $("#chatMessages"))?.remove();
    data.messages.forEach(item => {
      if (item.role === "user" || item.role === "assistant") addMessage(item.role, item.content, item.sources || []);
    });
  } catch { /* Keep the welcome screen when chat history is unavailable. */ }
}
restoreHistory();
