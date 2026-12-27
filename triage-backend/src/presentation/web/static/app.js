"use strict";
const EXAMPLES = {
  "Real parts of Zephyr": [
    "drivers: can: mcan: wrong timing on nucleo_g474re",
    "Bluetooth: Mesh: provisioning fails on nrf52840dk",
    "spi_nrfx_spim transfer hangs with DMA",
    "usb: cdc_acm: device not enumerated after reset",
    "logging: messages lost when buffer is full",
    "net: tcp: connection hangs after retransmission",
  ],
  "Hard cases": [
    "can: mcux_flexcan: wrong timing calculation",
    "Shell tab-completion with more than two levels of nested dynamic commands fails",
    "it does not work please help",
    "asdfgh qwerty",
  ],
};
const LIVE = [["gather", "Search", "Asking three tools"], ["classify", "Vote", "Counting votes"], ["check_duplicate", "Compare", "Looking for a duplicate"], ["draft", "Draft", "Writing the reply"], ["review", "You", "Your turn next"]];
const PACE = 550; // the steps often finish faster than anyone can read, so each is shown at least this long
const VOTERS = 20; // as many similar bugs as the agent lets vote
const SHOWN = 7;
let current = null;
let wires = [];

function say(id, text, cls) {
  $(id).textContent = text;
  $(id).hidden = !text;
  if (cls !== undefined) $(id).className = cls;
}

async function call(path, body) {
  let response;
  try {
    response = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error("The server did not answer. Check your connection and try again.");
  }
  const data = await response.json().catch(() => ({}));
  if (response.ok) return data;
  if (response.status === 401) throw new Error("This server needs a token, so the page cannot use it.");
  if (typeof data.detail === "string") throw new Error(data.detail);
  throw new Error(data.error?.message ?? "The server could not handle this title. Try a different one.");
}

/* The live run: the server sends each step the moment it ends. */
async function followRun(title, onStep) {
  let response;
  try {
    response = await fetch("/triages/live", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ title }) });
  } catch {
    throw new Error("The server did not answer. Check your connection and try again.");
  }
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    if (response.status === 401) throw new Error("This server needs a token, so the page cannot use it.");
    throw new Error(typeof data.detail === "string" ? data.detail : "The server could not handle this title. Try a different one.");
  }
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let rest = "";
  let triage = null;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    const lines = (rest + value).split("\n");
    rest = lines.pop();
    for (const line of lines) {
      const event = JSON.parse(line);
      if (event.step) onStep(event.step); else triage = event.triage;
    }
  }
  if (!triage) throw new Error("The run stopped before it finished. Try again.");
  return triage;
}
function setLive(i, state, detail, time) {
  const li = $("live").children[i];
  li.className = state;
  if (state === "on") li.setAttribute("aria-current", "step"); else li.removeAttribute("aria-current");
  li.querySelector("span").textContent = detail;
  li.querySelector("small").textContent = time === undefined ? "" : time < 1 ? "under 1 ms" : time.toLocaleString("en") + " ms";
}
function drawLive() {
  $("live").replaceChildren(...LIVE.map(([, name]) => { const li = make("li"); li.append(make("b", name), make("span"), make("small")); return li; }));
}
/* Shows steps in order, each for at least PACE, however fast they arrive. */
function livePlayer() {
  drawLive();
  setLive(0, "on", LIVE[0][2]);
  let shown = Promise.resolve();
  return {
    step(event) {
      const i = LIVE.findIndex(([key]) => key === event.step);
      shown = shown.then(async () => {
        if (!calm.matches) await new Promise((r) => setTimeout(r, PACE));
        setLive(i, "done", event.detail, event.milliseconds);
        setLive(i + 1, "on", LIVE[i + 1][2]);
      });
    },
    finished: () => shown,
  };
}

/* Everything that points to an area: words in the title, then the similar bugs that voted. */
function evidenceOf(triage) {
  const top = triage.areas.map((a) => a.area);
  const place = (areas) => { const i = areas.map((a) => top.indexOf(a)).filter((x) => x >= 0); return i.length ? Math.min(...i) : top.length; };
  const rows = [];
  triage.areas.forEach((a, target) => a.reasons.forEach((reason) => {
    const words = reason.match(/^title mentions: (.+)$/);
    const driver = reason.match(/^names the driver (.+)$/);
    if (words) rows.push({ target, tag: "Title", text: words[1].replace("canbus", "can"), width: 5 });
    if (driver) rows.push({ target, tag: "Driver", text: driver[1], width: 5 });
  }));
  const voters = triage.evidence.similar_issues.slice(0, VOTERS).filter((s) => s.score > 0);
  const most = Math.max(...voters.map((s) => s.score), 0);
  const ranked = [...voters].sort((a, b) => b.score - a.score);
  // The closest bugs, plus the closest one for any listed area that would otherwise show no reason.
  const chosen = new Set(ranked.slice(0, SHOWN));
  top.forEach((_, i) => { const best = ranked.find((s) => place(s.areas) === i); if (best && ![...chosen].some((s) => place(s.areas) === i) && !rows.some((r) => r.target === i)) chosen.add(best); });
  ranked.filter((s) => chosen.has(s)).forEach((s) => rows.push({
    target: place(s.areas), tag: "#" + s.number, text: s.title, url: s.url,
    duplicate: s.number === triage.duplicate_of, width: 1.5 + 4.5 * (s.score / most),
  }));
  return rows.sort((a, b) => a.target - b.target); // stable, so strongest stays first and wires do not cross
}

function show(triage, moving) {
  current = triage;
  const [first] = triage.areas;
  const rows = evidenceOf(triage);
  $("answer").textContent = first ? plain(first.area) : "No clear area";
  const bugs = first?.reasons.map((r) => r.match(/^(\d+) similar/)?.[1]).find(Boolean);
  $("why").textContent = !first ? "Nothing in this title matches a known bug or area. Name the part of Zephyr that fails, such as a driver or a protocol."
    : first.confidence < 0.2 ? "The evidence is spread thin, so treat this as a weak guess."
    : bugs ? `${bugs === "1" ? "One similar bug was" : bugs + " similar bugs were"} fixed in this area. It holds ${Math.round(first.confidence * 100)}% of the evidence, which is not the same as the chance of being right.`
    : `It holds ${Math.round(first.confidence * 100)}% of the evidence, which is not the same as the chance of being right.`;

  $("evidence").replaceChildren(...rows.map((row) => {
    const li = make("li");
    const box = make("div");
    box.append(row.url ? link(row.text, row.url) : make("strong", row.text));
    const name = triage.areas[row.target] ? plain(triage.areas[row.target].area) : "another area";
    box.append(make("span", "Points to " + name, row.target === 0 ? "to win" : "to"));
    li.append(make("span", row.tag, "tag"), box);
    if (row.duplicate) li.append(make("span", "Possible duplicate", "dupe"));
    return li;
  }));
  const shares = triage.areas.map((a) => ({ name: plain(a.area), share: a.confidence }));
  const rest = 1 - shares.reduce((sum, a) => sum + a.share, 0);
  if (shares.length && rest > 0.005) shares.push({ name: "All other areas", share: rest, other: true });
  $("areas").replaceChildren(...shares.map((a, i) => {
    const li = make("li", undefined, a.other ? "other" : i === 0 ? "win" : "");
    li.append(make("span", a.name, "name"), make("span", Math.round(a.share * 100) + "%", "share"));
    return li;
  }));
  $("map").hidden = !shares.length;
  wires = rows;
  drawWires(moving);
  showFacts(triage);
  $("reply").value = triage.draft.body;
  $("reply").readOnly = false;
  $("actions").hidden = false;
  say("outcome", "");
}

function drawWires(moving) {
  const svg = $("wires");
  svg.replaceChildren();
  if (getComputedStyle(svg).display === "none" || $("map").hidden) return;
  const origin = $("map").getBoundingClientRect();
  const from = [...$("evidence").children].map((n) => n.getBoundingClientRect());
  const to = [...$("areas").children].map((n) => n.getBoundingClientRect());
  const add = (tag, attributes) => {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(attributes)) node.setAttribute(k, v);
    svg.append(node);
    return node;
  };
  const lines = wires.map((wire, i) => {
    const end = to[Math.min(wire.target, to.length - 1)];
    const group = wires.filter((w) => w.target === wire.target);
    const gap = Math.min(11, (end.height - 16) / group.length);
    return { wire, x1: from[i].right - origin.left, y1: from[i].top + from[i].height / 2 - origin.top, x2: end.left - origin.left,
      y2: end.top + end.height / 2 - origin.top + (group.indexOf(wire) - (group.length - 1) / 2) * gap };
  });
  // Going down, the upper wire turns last; going up, the lower one does. That keeps them apart.
  const down = lines.filter((l) => l.y2 >= l.y1).reverse();
  const up = lines.filter((l) => l.y2 < l.y1);
  for (const set of [down, up]) set.forEach((l, i) => {
    const room = l.x2 - l.x1 - 44;
    const x = l.x1 + 22 + (room * (i + 1)) / (set.length + 1);
    const bend = Math.min(9, Math.abs(l.y2 - l.y1) / 2);
    const turn = Math.sign(l.y2 - l.y1) * bend;
    const win = l.wire.target === 0 ? "win" : "";
    const path = add("path", { class: win, "stroke-width": l.wire.width, d: `M${l.x1} ${l.y1}H${x - bend}L${x} ${l.y1 + turn}V${l.y2 - turn}L${x + bend} ${l.y2}H${l.x2}` });
    add("circle", { class: win, cx: l.x1, cy: l.y1, r: 5 });
    if (moving && !calm.matches) {
      const length = path.getTotalLength();
      path.animate([{ strokeDasharray: length, strokeDashoffset: length }, { strokeDasharray: length, strokeDashoffset: 0 }], { duration: 650, easing: "ease-out" });
    }
  });
}

function showFacts(triage) {
  const chains = triage.evidence.hardware.map((h) => {
    const box = make("div", undefined, "chain");
    const step = (name, role) => { const d = make("div"); d.append(make("b", name), make("span", role)); box.append(d); };
    step(h.name, h.kind === "Soc" ? "Chip" : h.kind);
    if (h.kind === "Board" && h.socs.length) step(h.socs.join(", "), h.socs.length > 1 ? "Chips on this board" : "Chip on this board");
    if (h.labels.length) step(h.labels.map(plain).join(", "), h.kind === "Driver" ? "Area of this driver" : "Platform of this chip");
    return box;
  });
  const missing = triage.evidence.unavailable;
  $("hardware").replaceChildren(...(chains.length ? chains : [make("p", missing.includes("hardware") ? "The hardware lookup failed, so this was not checked." : "No board, chip or driver is named, so the reply asks for the board.")]));
  const docs = triage.evidence.docs.map((d) => { const li = make("li"); li.append(link(d.title, d.url)); return li; });
  $("docs").replaceChildren(...(docs.length ? docs : [make("li", missing.includes("documentation") ? "The documentation search failed, so this was not checked." : "No page matches this title.")]));
  say("notice", missing.includes("similar issues") ? "The search for similar bugs failed, so this answer rests on the title alone." : "");
}

function markExample() {
  for (const b of $("examples").querySelectorAll("button")) b.setAttribute("aria-pressed", String(b.textContent === $("title").value));
}

$("form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if ($("run").disabled) return;
  markExample();
  $("run").disabled = true;
  $("run").textContent = "Running";
  $("routing").classList.add("busy");
  say("notice", "");
  if ($("live").getBoundingClientRect().bottom > innerHeight * 0.75) $("routing").scrollIntoView({ behavior: calm.matches ? "auto" : "smooth" });
  const slow = setTimeout(() => say("notice", "The free server is waking up. This can take a minute or two."), 5000);
  try {
    const player = livePlayer();
    const triage = await followRun($("title").value.trim(), (step) => { clearTimeout(slow); say("notice", ""); player.step(step); });
    await player.finished();
    show(triage, true);
    setLive(4, "on", "Approve, edit or reject below");
    $("routing").focus({ preventScroll: true });
  } catch (error) {
    clearTimeout(slow);
    if (current) showSaved(current);
    say("notice", error.message);
    $("notice").scrollIntoView({ behavior: "auto", block: "center" });
  }
  $("routing").classList.remove("busy");
  $("run").disabled = false;
  $("run").textContent = "Find the area";
});

async function decide(action) {
  const text = $("reply").value.trim();
  const edited = action === "approve" && text !== current.draft.body.trim();
  $("approve").disabled = $("reject").disabled = true;
  try {
    // The example on first load is a saved run, so it has to be started before it can be reviewed.
    if (!current.id) current = { ...current, id: (await call("/triages", { title: current.issue.title })).id };
    const done = await call(`/triages/${current.id}/review`, { action: edited ? "edit" : action, reviewer: "Demo visitor", edited_body: edited ? text : null });
    $("actions").hidden = true;
    $("reply").readOnly = true;
    setLive(4, "done", done.status === "rejected" ? "Rejected" : edited ? "Approved with edits" : "Approved");
    if (done.status === "rejected") say("outcome", "Reply rejected. The run is finished.", "outcome off");
    else say("outcome", edited ? "Reply approved with your edits. The run is finished." : "Reply approved. The run is finished.", "outcome");
  } catch (error) {
    say("outcome", error.message, "outcome bad");
  }
  $("approve").disabled = $("reject").disabled = false;
}
$("approve").addEventListener("click", () => decide("approve"));
$("reject").addEventListener("click", () => decide("reject"));

/* The live strip for a run that is already on the page. */
function showSaved(triage) {
  const e = triage.evidence;
  const first = triage.areas[0];
  drawLive();
  setLive(0, "done", `${e.similar_issues.length} bugs, ${e.docs.length} doc passages, ${e.hardware.map((h) => h.name).join(", ") || "no hardware named"}`);
  setLive(1, "done", first ? `${plain(first.area)}, ${Math.round(first.confidence * 100)}% of the evidence` : "no area found");
  setLive(2, "done", triage.duplicate_of ? "looks like #" + triage.duplicate_of : "looks new");
  setLive(3, "done", `${triage.draft.body.split(/\s+/).length} words, by ${triage.draft.written_by}`);
  setLive(4, "on", "Approve, edit or reject below");
}
for (const [name, titles] of Object.entries(EXAMPLES)) {
  const group = make("div");
  group.setAttribute("role", "group");
  group.setAttribute("aria-label", name);
  group.append(make("p", name), ...titles.map((text) => {
    const b = make("button", text);
    b.type = "button";
    b.addEventListener("click", () => { $("title").value = text; $("form").requestSubmit(); });
    return b;
  }));
  $("examples").append(group);
}
new ResizeObserver(() => drawWires(false)).observe($("map"));
document.fonts.ready.then(() => drawWires(false));
markExample();
fetch("/static/example.json").then((r) => r.json()).then((triage) => { if (!current) { show(triage, false); showSaved(triage); } });

/* The test: one square for each bug, so any result can be checked against the real answer. */
const RESULT = { first: "Right on the first guess", top3: "Right within three guesses", miss: "Missed" };
function resultOf(bug) {
  if (bug.truth.includes(bug.guesses[0])) return "first";
  return bug.guesses.some((g) => bug.truth.includes(g)) ? "top3" : "miss";
}
function setUpExam(bugs) {
  const order = ["first", "top3", "miss"];
  const sorted = bugs.map((bug) => ({ ...bug, result: resultOf(bug) })).sort((a, b) => order.indexOf(a.result) - order.indexOf(b.result));
  const squares = sorted.map((bug, i) => {
    const b = make("button", undefined, bug.result);
    b.type = "button";
    b.tabIndex = i ? -1 : 0; // one stop for the Tab key; the arrow keys move inside the grid
    b.setAttribute("aria-label", `Bug ${bug.number}: ${RESULT[bug.result].toLowerCase()}`);
    b.addEventListener("click", () => pick(i));
    return b;
  });
  const pick = (i, focus) => {
    const bug = sorted[i];
    squares.forEach((s, k) => { s.tabIndex = k === i ? 0 : -1; s.setAttribute("aria-pressed", String(k === i)); });
    if (focus) squares[i].focus();
    const real = make("p"), said = make("p"), title = make("h3");
    title.append(link(`#${bug.number} ${bug.title}`, `https://github.com/zephyrproject-rtos/zephyr/issues/${bug.number}`));
    real.append(make("span", "Real fix"), make("b", bug.truth.map(plain).join(", ")));
    said.append(make("span", "Agent said"), make("b", bug.guesses.map(plain).join(", ") || "nothing"));
    const run = make("button", "Run this bug live", "blue");
    run.type = "button";
    run.addEventListener("click", () => { $("title").value = bug.title; $("form").requestSubmit(); $("form").scrollIntoView({ behavior: calm.matches ? "auto" : "smooth", block: "center" }); });
    $("picked").replaceChildren(make("p", RESULT[bug.result], "verdict " + bug.result), title, real, said, run);
  };
  $("grid").replaceChildren(...squares);
  $("grid").addEventListener("keydown", (event) => {
    const columns = getComputedStyle($("grid")).gridTemplateColumns.split(" ").length;
    const step = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: columns, ArrowUp: -columns }[event.key];
    const next = squares.indexOf(document.activeElement) + step;
    if (!step || !squares[next]) return;
    event.preventDefault();
    pick(next, true);
  });
  $("random").addEventListener("click", () => pick(Math.floor(Math.random() * sorted.length)));
  for (const kind of order) $("count-" + kind).textContent = sorted.filter((b) => b.result === kind).length;
}
fetch("/static/exam.json").then((r) => r.json()).then(setUpExam);
