"use strict";
const STEP_TIME = 7000;
const NS = "http://www.w3.org/2000/svg";
let run = null;
let now = -1;
let timer = null;

const pretty = (word) => (word === "canbus" ? "can (the wire)" : word);
const percent = (x) => Math.round(Math.round(x * 1000) / 10) + "%"; // the agent itself rounds to three places
function grow(node, share, delay = 0) {
  node.style.width = share * 100 + "%";
  if (!calm.matches) node.animate([{ transform: "scaleX(0)" }, { transform: "scaleX(1)" }], { duration: 600, delay, easing: "ease-out", fill: "backwards" });
  return node;
}
function arrive(node, i) {
  if (!calm.matches) node.animate([{ opacity: 0, transform: "translateX(-14px)" }, { opacity: 1, transform: "none" }], { duration: 320, delay: 130 * i, easing: "ease-out", fill: "backwards" });
  return node;
}
function list(cls, items) {
  const ul = make("ul", undefined, cls);
  ul.append(...items.map(arrive));
  return ul;
}
function bar(share, cls = "fill", delay = 0) {
  const track = make("div", undefined, "track");
  track.append(grow(make("div", undefined, cls), share, delay));
  return track;
}

/* The plan of the system */
const TOOL_X = { issues: 412, docs: 597, hardware: 782, live: 967 };
const BOXES = [
  ["page", 1, 40, 120, 52, "Web page"], ["api", 160, 40, 110, 52, "API"],
  ["gather", 330, 40, 130, 52, "Gather"], ["classify", 480, 40, 130, 52, "Classify"], ["duplicate", 630, 40, 130, 52, "Duplicate"], ["draft", 780, 40, 130, 52, "Draft"], ["review", 930, 40, 130, 52, "Person"],
  ["t-issues", 330, 214, 165, 46, "Search bugs"], ["t-docs", 515, 214, 165, 46, "Search docs"], ["t-hardware", 700, 214, 165, 46, "Look up hardware"], ["t-live", 885, 214, 165, 46, "Read an issue"],
  ["d-issues", 330, 346, 165, 50, "582 fixed bugs", "store"], ["d-docs", 515, 346, 165, 50, "802 doc pages", "store"], ["d-hardware", 700, 346, 165, 50, "Hardware facts", "store"], ["d-live", 885, 346, 165, 50, "GitHub", "store"],
];
const WIRES = {
  "page-api": "M121 66H160", "api-gather": "M270 66H330", "gather-classify": "M460 66H480", "classify-duplicate": "M610 66H630", "duplicate-draft": "M760 66H780", "draft-review": "M910 66H930",
  ...Object.fromEntries(Object.entries(TOOL_X).flatMap(([name, x]) => [
    ["ask-" + name, name === "issues" ? "M395 92V197L412 214" : `M395 92V150L405 160H${x - 10}L${x} 170V214`],
    ["read-" + name, `M${x} 260V346`],
  ])),
};
function draw(tag, attributes, parent = $("plan")) {
  const node = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attributes)) node.setAttribute(k, v);
  parent.append(node);
  return node;
}
function drawPlan() {
  draw("rect", { class: "frame", x: 310, y: 12, width: 769, height: 98 });
  draw("text", { class: "title", x: 322, y: 27 }).textContent = "Agent, run by LangGraph";
  draw("rect", { class: "frame", x: 310, y: 178, width: 769, height: 98 });
  draw("text", { class: "title", x: 1, y: 229 }).textContent = "MCP tool server";
  draw("text", { class: "title", x: 1, y: 251 }).textContent = "four tools, all read-only";
  draw("text", { class: "title", x: 1, y: 371 }).textContent = "Data";
  for (const [id, d] of Object.entries(WIRES)) draw("path", { id: "w-" + id, d });
  for (const [id, x, y, width, height, label, cls] of BOXES) {
    const g = draw("g", { id: "b-" + id });
    draw("rect", { x, y, width, height, rx: 3, ...(cls && { class: cls }) }, g);
    draw("text", { x: x + width / 2, y: y + height / 2 }, g).textContent = label;
  }
}
function pulse(id) {
  if (calm.matches) return;
  const path = $("w-" + id);
  const length = path.getTotalLength();
  const dot = draw("circle", { class: "pulse", r: 7 });
  const begin = performance.now();
  const time = Math.max(450, length * 3);
  const move = (t) => {
    const part = Math.min(1, Math.max(0, t - begin) / time);
    const p = path.getPointAtLength(part * length);
    dot.setAttribute("cx", p.x);
    dot.setAttribute("cy", p.y);
    if (part < 1) requestAnimationFrame(move); else dot.remove();
  };
  requestAnimationFrame(move);
}

/* The steps */
const STEPS = [
  { key: "words", name: "Title", boxes: ["page", "api"], wires: ["page-api", "api-gather"], title: "Break the title into words",
    text: "Rare words say more than common ones. A word seen in 61 old bugs is a weak clue, and one seen in 2 is a strong clue.",
    viz: () => { const most = Math.max(...run.words.map((w) => w.weight)); return list("words", run.words.map((w, i) => { const li = make("li"); li.append(make("b", pretty(w.word)), bar(w.weight / most, "fill", 90 * i), make("span", w.seen ? `in ${w.seen} old bugs` : "never seen before")); return li; })); } },
  { key: "gather", name: "Tools", boxes: ["gather", "t-issues", "t-docs", "t-hardware"], wires: ["ask-issues", "ask-docs", "ask-hardware"], title: "Ask three tools at once",
    text: "The agent has no data of its own. It asks a separate tool server, using a shared standard called MCP. If one tool fails, the others still answer.",
    viz: () => list("calls", run.calls.map((c) => { const li = make("li"); li.append(make("b", c.tool), make("code", JSON.stringify(c.arguments)), make("span", `${c.found} ${c.of} found`, "got")); return li; })) },
  { key: "search", name: "Search", boxes: ["t-issues", "d-issues"], wires: ["read-issues"], title: "Search in two ways, then merge",
    text: "One search looks for the same words. The other looks for words that tend to appear together, stored as vectors in Chroma. Bugs near the top of both lists win.",
    viz: () => { const box = make("div", undefined, "lists"); for (const [name, key, cls] of [["Same words", "keyword"], ["Related words", "vector"], ["Merged", "merged", "both"]]) { const col = make("div", undefined, cls); col.append(make("h3", name), list("", run.search[key].map((r) => { const li = make("li"); li.append(make("b", "#" + r.number), plain(r.area)); li.title = r.title; return li; }))); box.append(col); } return box; } },
  { key: "hardware", name: "Hardware", boxes: ["t-hardware", "d-hardware"], wires: ["read-hardware"], title: "Look up exact facts",
    text: "Which chip is on a board has one right answer, so it is looked up in a map of facts and not searched for. The map is an ontology, built from Zephyr’s own files and asked in SPARQL.",
    viz: () => { const h = run.hardware; const row = (name, role, linkName) => { const li = make("li"); li.append(make("b", name), make("span", role)); if (linkName) li.dataset.link = linkName; return li; }; return list("facts3", [row(h.name, "Board, named in the title"), row(h.socs.join(", "), "Chip", "has chip"), row(plain(h.labels[0]), "Label for the team that knows this chip", "has label")]); } },
  { key: "vote", name: "Vote", boxes: ["classify"], wires: ["gather-classify"], title: "Count the votes",
    text: "Each similar bug votes for the area where it was fixed, and closer matches count more. An area also scores when the title names it.",
    viz: () => { const box = make("div"); const most = Math.max(...run.votes.map((v) => v.votes + v.words + v.driver)); const tally = make("div", undefined, "tally"); run.votes.forEach((v, i) => { const row = make("div", undefined, "row"); const track = make("div", undefined, "track"); track.append(grow(make("div", undefined, "fill"), v.votes / most, 110 * i), grow(make("div", undefined, "fill blue2"), v.words / most, 110 * i + 350)); row.append(make("span", plain(v.area)), track, make("b", percent(v.votes + v.words + v.driver))); tally.append(row); }); const hint = make("p", undefined, "hint"); for (const [cls, text] of [["fill", "Votes from similar bugs"], ["fill blue2", "Words in the title"]]) { const s = make("span"); const i = make("i", undefined, cls); i.style.height = "13px"; s.append(i, text); hint.append(s); } box.append(tally, hint); return box; } },
  { key: "duplicate", name: "Duplicate", boxes: ["duplicate"], wires: ["classify-duplicate"], title: "Has this been reported before?",
    text: "The closest old bug has to share at least 60% of its words, weighted by how rare they are. The bar is high because wrongly calling a new bug a duplicate wastes the reporter’s time.",
    viz: () => { const d = run.duplicate; const box = make("div"); const meter = make("div", undefined, "meter"); const line = make("i"); line.style.left = d.threshold * 100 + "%"; line.append(make("span", percent(d.threshold) + " needed")); meter.append(grow(make("div", undefined, "fill"), d.score), line); box.append(meter, make("p", `Closest: #${d.number} ${d.title}. It scores ${percent(d.score)}, so this bug is treated as new.`)); return box; } },
  { key: "draft", name: "Draft", boxes: ["draft"], wires: ["duplicate-draft"], title: "Write a reply, then check it",
    text: "Every bug number, link, commit and person in a reply must come from what the tools returned. A model’s draft that breaks this is thrown away, and a plain template is used.",
    viz: () => { const box = make("div"); const good = make("div", undefined, "check"), bad = make("div", undefined, "check bad"); good.append(make("b", "This run’s reply: passed"), `“${run.draft.body.split("\n")[1].replaceAll("`", "")}” It lists three old bugs and two pages, all found by the tools.`); bad.append(make("b", "An invented reply: refused"), `“${run.draft.invented}” Caught: ${run.draft.caught.join(", ")}.`); box.append(arrive(good, 0), arrive(bad, 3)); return box; } },
  { key: "review", name: "Person", boxes: ["review"], wires: ["draft-review"], title: "Stop and wait for a person",
    text: "The run is saved to a file and the agent stops. It can wait for days and carry on after a restart. Nothing is posted to GitHub.",
    viz: () => list("ends", [["Approve", "keeps the reply as it is."], ["Edit", "saves the person’s words, and their area if they correct it."], ["Reject", "ends the run without a reply."]].map(([name, text]) => { const li = make("li"); li.append(make("b", name), " " + text); return li; })) },
];

const TOKEN = /("""[\s\S]*?"""|"(?:\\.|[^"\\\n])*")|(#.*)|\b(async|await|def|class|return|raise|if|elif|else|for|in|not|and|or|is|None|True|False|try|except|with|from|import|lambda|continue|SELECT|WHERE|OPTIONAL|BIND|AS)\b|\b(\d+(?:\.\d+)?)\b/g;
function showCode(piece) {
  const url = `${REPO}/blob/main/${piece.file}#L${piece.start}-L${piece.end}`;
  $("where").replaceChildren(link(`${piece.file.replace("triage-backend/src/", "")}, line ${piece.start}`, url));
  const out = [];
  let last = 0;
  for (const m of piece.code.matchAll(TOKEN)) {
    out.push(piece.code.slice(last, m.index), make("span", m[0], m[1] ? "s" : m[2] ? "c" : m[3] ? "k" : "n"));
    last = m.index + m[0].length;
  }
  $("code").replaceChildren(...out, piece.code.slice(last));
  $("code").parentElement.scrollTop = 0;
}

function go(index) {
  now = index;
  const step = STEPS[index];
  const seen = STEPS.slice(0, index);
  for (const [prefix, field] of [["b-", "boxes"], ["w-", "wires"]]) {
    const past = new Set(seen.flatMap((s) => s[field]));
    for (const node of document.querySelectorAll(`#plan [id^="${prefix}"]`)) {
      const id = node.id.slice(2);
      node.setAttribute("class", step[field].includes(id) ? "on" : past.has(id) ? "done" : "");
    }
  }
  step.wires.forEach(pulse);
  [...$("steps").children].forEach((li, i) => { const b = li.firstChild; if (i === index) b.setAttribute("aria-current", "step"); else b.removeAttribute("aria-current"); });
  const viz = make("div", undefined, "viz");
  viz.append(step.viz());
  $("story").replaceChildren(make("h2", step.title), make("p", step.text), viz);
  showCode(run.code[step.key]);
  const box = $("b-" + step.boxes[0]).getBBox();
  const scale = $("plan").getBoundingClientRect().width / 1080;
  $("scroller").scrollTo({ left: (box.x + box.width / 2) * scale - $("scroller").clientWidth / 2, behavior: calm.matches ? "auto" : "smooth" });
}
function stop() {
  clearTimeout(timer);
  timer = null;
  $("play").textContent = now === STEPS.length - 1 ? "Play again" : "Play the run";
}
function playFrom(index) {
  go(index);
  $("play").textContent = "Pause";
  timer = setTimeout(() => (index + 1 < STEPS.length ? playFrom(index + 1) : stop()), STEP_TIME);
}

/* Failures */
const FAILURES = {
  "The server is busy": [["", "Attempt 1", "Busy. Trying again can help."], ["wait", "Wait up to 0.5 seconds"], ["", "Attempt 2", "Still busy."], ["wait", "Wait up to 1 second"], ["ok", "Attempt 3", "It answers, and the run goes on."]],
  "The token is wrong": [["", "Attempt 1", "Refused. The same token will be refused again."], ["stop", "Stop at once", "No retry. The person is told which search is missing."]],
  "The server stays down": [["", "Attempt 1", "No answer."], ["wait", "Wait up to 0.5 seconds"], ["", "Attempt 2", "No answer."], ["wait", "Wait up to 1 second"], ["stop", "Attempt 3", "No answer, so it gives up on this tool."], ["ok", "The run still finishes", "It uses the other tools and tells the person what could not be searched."]],
};
let failure = 0;
async function fail(name) {
  const mine = ++failure;
  for (const b of $("choices").children) b.setAttribute("aria-pressed", String(b.textContent === name));
  $("attempts").replaceChildren();
  for (const [cls, head, text] of FAILURES[name]) {
    const li = make("li", undefined, cls);
    li.append(text ? make("b", head) : head, text ? " " + text : "");
    $("attempts").append(arrive(li, 0));
    if (!calm.matches) await new Promise((r) => setTimeout(r, cls === "wait" ? 1000 : 700));
    if (mine !== failure) return;
  }
}

/* Layers of the code */
const LAYERS = [
  ["bootstrap", "Start and wiring", "Reads the settings and connects the parts.", [["bootstrap/container.py", "Builds the agent, the tools and the storage."], ["bootstrap/env.py", "The only file that reads settings."], ["bootstrap/mcp_server.py", "Runs the tool server on its own."]]],
  ["presentation", "Ways in", "Everything another program or a person talks to.", [["presentation/mcp/triage_mcp_server.py", "The tool server and its four read-only tools."], ["presentation/api/triage_routes.py", "The web API: start, read and review a run."], ["presentation/web/inside.html", "This page."]]],
  ["infrastructure", "Outside tools", "Every library and network call lives here, so it can be swapped.", [["infrastructure/workflow/langgraph_triage_workflow.py", "The five steps as a LangGraph graph."], ["infrastructure/services/tools/mcp_tool_gateway.py", "Calls the tools and sorts their failures."], ["infrastructure/search/hybrid_index.py", "Merges both searches."], ["infrastructure/ontology/rdf_hardware_ontology.py", "Asks the hardware map."], ["infrastructure/services/llm/anthropic_language_model.py", "Optional: Claude. Not used on this site."]]],
  ["domain", "Rules", "Plain Python with no libraries, so each rule can be tested alone.", [["domain/services/area_ranker.py", "Counts the votes."], ["domain/services/citation_guard.py", "Refuses invented bug numbers, links and people."], ["domain/services/duplicate_policy.py", "Decides what counts as a duplicate."], ["domain/use_cases/evaluation/evaluate_triage_usecase.py", "Scores the agent and explains each miss."]]],
];
function showLayer(index) {
  const [folder, name, text, files] = LAYERS[index];
  document.querySelectorAll("#rings button").forEach((b, i) => b.setAttribute("aria-pressed", String(i === index)));
  const ul = make("ul");
  ul.append(...files.map(([path, what]) => { const li = make("li"); li.append(link(path, `${REPO}/blob/main/triage-backend/src/${path}`), make("span", what)); return li; }));
  $("layer").replaceChildren(make("h3", `${name}: ${folder}`), make("p", text), ul);
}

function setUp() {
  drawPlan();
  $("steps").append(...STEPS.map((s, i) => { const li = make("li"); const b = make("button", s.name); b.type = "button"; b.addEventListener("click", () => { go(i); stop(); }); li.append(b); return li; }));
  $("play").addEventListener("click", () => (timer ? stop() : playFrom(now < 0 || now === STEPS.length - 1 ? 0 : now)));
  $("choices").append(...Object.keys(FAILURES).map((name) => { const b = make("button", name, "plain"); b.type = "button"; b.addEventListener("click", () => fail(name)); return b; }));
  fail("The server is busy");
  let holder = $("rings");
  LAYERS.forEach(([folder, name], i) => { const ring = make("div"); const b = make("button", `${name} (${folder})`); b.type = "button"; b.addEventListener("click", () => showLayer(i)); ring.append(b); holder.append(ring); holder = ring; });
  showLayer(3);
  for (const [count, text] of [[5065, "bugs listed in six release notes"], [1042, "have a fix that names them"], [970, "have a clear area"]]) { const row = make("div"); const i = make("i"); i.style.width = (count / 5065) * 62 + "%"; const label = make("span"); label.append(make("b", count.toLocaleString("en")), " " + text); row.append(i, label); $("funnel").append(row); }
  const split = make("div", undefined, "split");
  for (const [count, cls] of [[582, ""], [194, "v"], [194, "t"]]) { const i = make("i", undefined, cls); i.style.width = (count / 5065) * 62 + "%"; split.append(i); }
  const label = make("span"); label.append(make("b", "582"), " to learn from, ", make("b", "194"), " for tuning, ", make("b", "194"), " newest for the final test"); split.append(label); $("funnel").append(split);
  const bars = (id, rows, most, show) => $(id).append(...rows.map(([name, value, best]) => { const row = make("div", undefined, best ? "best" : ""); const cell = make("span"); const i = make("i"); i.style.width = (value / most) * 100 + "%"; i.style.display = "block"; cell.append(i); row.append(make("span", name), cell, make("b", show(value))); return row; }));
  bars("search-bars", [["Same words", 76.3], ["Related words", 73.2], ["Both together", 76.8, true]], 100, (v) => v + "%");
  bars("miss-bars", [["Ranked too low", 57, true], ["Not found by search", 19], ["Area never seen", 1]], 77, String);
}
document.addEventListener("DOMContentLoaded", async () => {
  setUp();
  run = await (await fetch("/static/walkthrough.json")).json();
  $("case").textContent = run.title;
  go(0);
});
