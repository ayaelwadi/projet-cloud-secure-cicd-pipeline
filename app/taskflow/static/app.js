"use strict";

// User content is only ever rendered with textContent: it is never parsed as HTML (no innerHTML),
// which, together with the CSP (script-src 'self'), removes client-side XSS.

const ORDER = ["todo", "in_progress", "done"];
const PRIORITY_LABEL = { low: "Basse", medium: "Moyenne", high: "Haute" };
const form = document.getElementById("new-task");
const search = document.getElementById("search");
const filterPriority = document.getElementById("filter-priority");
const errorBox = document.getElementById("error");

function showError(message) {
  errorBox.textContent = message;
  errorBox.hidden = !message;
}

function today() {
  return new Date().toISOString().slice(0, 10);
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function card(task) {
  const li = el("li", "card priority-" + task.priority);
  li.append(el("h3", null, task.title));
  if (task.description) li.append(el("p", null, task.description));

  const meta = el("div", "meta");
  meta.append(el("span", "badge", PRIORITY_LABEL[task.priority] || task.priority));
  if (task.due_date) {
    const late = task.status !== "done" && task.due_date < today();
    meta.append(el("time", late ? "late" : null, (late ? "En retard : " : "Échéance : ") + task.due_date));
  }
  li.append(meta);

  const actions = el("div", "actions");
  const idx = ORDER.indexOf(task.status);
  if (idx > 0) actions.append(moveButton(task, ORDER[idx - 1], "← Reculer"));
  if (idx < ORDER.length - 1) actions.append(moveButton(task, ORDER[idx + 1], "Avancer →"));
  li.append(actions);
  return li;
}

function moveButton(task, status, label) {
  const b = el("button", "move", label);
  b.type = "button";
  b.addEventListener("click", async () => {
    const res = await fetch("/api/tasks/" + encodeURIComponent(task.id), {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    });
    if (!res.ok) return showError("Impossible de déplacer la tâche.");
    refresh();
  });
  return b;
}

function render(tasks) {
  for (const status of ORDER) {
    const ul = document.querySelector(`.column[data-status="${status}"] ul`);
    ul.replaceChildren(...tasks.filter((t) => t.status === status).map(card));
  }
}

async function loadTasks() {
  const params = new URLSearchParams();
  const q = search.value.trim();
  if (q) params.set("q", q);
  if (filterPriority.value) params.set("priority", filterPriority.value);
  const res = await fetch("/api/tasks" + (params.size ? "?" + params : ""));
  if (res.ok) render(await res.json());
}

async function loadStats() {
  const res = await fetch("/api/stats");
  if (!res.ok) return;
  const stats = await res.json();
  for (const dd of document.querySelectorAll("[data-stat]")) {
    dd.textContent = String(stats[dd.dataset.stat] ?? 0);
  }
}

function refresh() {
  showError("");
  loadTasks();
  loadStats();
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const res = await fetch("/api/tasks", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      title: document.getElementById("title").value,
      description: document.getElementById("description").value,
      priority: document.getElementById("priority").value,
      due_date: document.getElementById("due").value || null,
    }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    return showError("Tâche refusée : " + (body.detail || res.status));
  }
  form.reset();
  refresh();
});

let timer;
search.addEventListener("input", () => {
  clearTimeout(timer);
  timer = setTimeout(loadTasks, 250);
});
filterPriority.addEventListener("change", loadTasks);

refresh();
