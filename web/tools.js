// Reconciliation and law search views. Uses $ and el from the main page.
// All text from files and documents is set with textContent, never innerHTML.

const MAX_FILE = 8 * 1024 * 1024;

function showView(name) {
  for (const view of ["desk", "recon", "law"]) {
    $("view-" + view).hidden = view !== name;
    $("nav-" + view).classList.toggle("active", view === name);
  }
}

async function post(url, body) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (response.status === 401) location.href = "/login";
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Request failed.");
  return data;
}

function table(headings, rows) {
  const node = el("table");
  const head = el("tr");
  head.append(...headings.map(text => el("th", "", text)));
  node.append(head, ...rows.map(cells => {
    const row = el("tr");
    row.append(...cells.map(text => el("td", "", text)));
    return row;
  }));
  return node;
}

function readFile(input) {
  const file = input.files[0];
  if (!file) return Promise.reject(new Error("Choose both files."));
  if (file.size > MAX_FILE) return Promise.reject(new Error(file.name + " is larger than 8 MB."));
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve({ name: file.name, data: reader.result.split(",")[1] || "" });
    reader.onerror = () => reject(new Error("Could not read " + file.name));
    reader.readAsDataURL(file);
  });
}

function downloadCsv(rows) {
  const keys = ["status", "gstin", "supplier", "invoice", "date", "books_tax", "portal_tax", "note", "action"];
  // A leading = + - @ would be run as a formula by Excel.
  const safe = value => '"' + String(value).replace(/^([=+\-@\t\r])/, "'$1").replace(/"/g, '""') + '"';
  const text = [keys, ...rows.map(row => keys.map(key => row[key]))]
    .map(cells => cells.map(safe).join(",")).join("\r\n");
  const link = el("a");
  link.href = URL.createObjectURL(new Blob(["﻿" + text], { type: "text/csv" }));
  link.download = "reconciliation.csv";
  link.click();
  URL.revokeObjectURL(link.href);
}

function showReconciliation(result) {
  const out = $("recon-out");
  out.replaceChildren();
  for (const warning of result.warnings) out.append(el("div", "credit no", warning));
  out.append(el("h3", "", "Summary"),
    table(["Status", "Invoices", "Tax in books (₹)", "Tax in GSTR-2B (₹)"],
      result.summary.map(s => [s.status, s.count, s.books_tax, s.portal_tax])));

  const button = el("button", "plain", "Download as CSV");
  button.onclick = () => downloadCsv(result.rows);
  const only = el("label", "", " Show matched invoices too");
  const box = el("input");
  box.type = "checkbox";
  only.prepend(box);
  const holder = el("div", "scroll");
  const draw = () => {
    const rows = result.rows.filter(r => box.checked || r.status !== "Matched");
    holder.replaceChildren(rows.length ? table(
      ["Status", "Supplier", "Invoice", "Date", "Books tax", "2B tax", "Details", "What to do"],
      rows.map(r => [r.status, `${r.supplier}\n${r.gstin}`, r.invoice, r.date, r.books_tax, r.portal_tax, r.note, r.action])
    ) : el("p", "", "Everything matched."));
  };
  box.onchange = draw;
  out.append(el("h3", "", "Invoices"), button, only, holder);
  draw();
}

$("recon-form").onsubmit = async event => {
  event.preventDefault();
  const button = $("recon-go");
  button.disabled = true;
  $("recon-out").replaceChildren(el("p", "", "Matching…"));
  try {
    const [register, statement] = await Promise.all([readFile($("register")), readFile($("statement"))]);
    showReconciliation(await post("/api/reconcile", { register, statement }));
  } catch (error) {
    $("recon-out").replaceChildren(el("div", "credit no", error.message));
  }
  button.disabled = false;
};

$("law-form").onsubmit = async event => {
  event.preventDefault();
  const question = $("law-input").value.trim();
  if (!question || $("law-go").disabled) return;
  $("law-go").disabled = true;
  const out = $("law-out");
  out.replaceChildren(el("p", "", "Searching… the first search after a restart takes a little longer."));
  try {
    const { passages } = await post("/api/law", { question });
    const card = el("div", "msg bot");
    const button = el("button", "plain", "Summarise with Mistral");
    button.onclick = async () => {
      card.replaceChildren(el("div", "", "Mistral is reading the top passages…"));
      try {
        const { answer } = await post("/api/law/summary", { question });
        card.replaceChildren(el("div", "", answer),
          el("div", "source", "Written by Mistral from the top passages. It can be wrong: check it against them."));
      } catch (error) {
        card.replaceChildren(el("div", "", error.message), button);
      }
    };
    card.append(button);
    out.replaceChildren(el("h3", "", "Provisions found"), ...passages.map((p, i) => {
      const details = el("details");
      details.open = i === 0;
      const link = el("a", "", `Open page ${p.page} of the PDF`);
      link.href = `/law/${encodeURIComponent(p.file)}#page=${p.page}`;
      link.target = "_blank";
      link.rel = "noopener";
      details.append(el("summary", "", `[${i + 1}] ${p.doc}: ${p.ref || "page " + p.page} ${p.title}`),
        el("div", "passage", p.text), link);
      return details;
    }), card);
  } catch (error) {
    out.replaceChildren(el("div", "credit no", error.message));
  }
  $("law-go").disabled = false;
};

$("nav-desk").onclick = () => showView("desk");
$("nav-recon").onclick = () => showView("recon");
$("nav-law").onclick = () => showView("law");
