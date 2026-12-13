"use strict";

const list = document.getElementById("notes");
const search = document.getElementById("search");
const form = document.getElementById("new-note");

// Notes are rendered with textContent only: user content is never parsed as HTML.
function render(notes) {
  list.replaceChildren();
  for (const n of notes) {
    const li = document.createElement("li");
    const h = document.createElement("h2");
    h.textContent = n.title;
    const p = document.createElement("p");
    p.textContent = n.body;
    const t = document.createElement("time");
    t.textContent = n.created_at ? new Date(n.created_at).toLocaleString("en-GB") : "";
    li.append(h, p, t);
    list.append(li);
  }
}

async function load() {
  const q = search.value.trim();
  const res = await fetch("/api/notes" + (q ? "?q=" + encodeURIComponent(q) : ""));
  if (res.ok) render(await res.json());
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const res = await fetch("/api/notes", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      title: document.getElementById("title").value,
      body: document.getElementById("body").value,
    }),
  });
  if (res.ok) {
    form.reset();
    load();
  }
});

let timer;
search.addEventListener("input", () => {
  clearTimeout(timer);
  timer = setTimeout(load, 250);
});

load();
