// XAI-RA study app.
// Three interface conditions (the independent variable):
//   A  Sentence citations: a citation chip shows the quoted source sentence; the PDF is available, unmarked.
//   B  PDF provenance: the chip jumps to the exact passage in the PDF and outlines it.
//   C  XAI-RA: B + claim-level risk map + skepticism slider.
// Condition order is counterbalanced with a 3x3 Latin square; the paper order stays fixed.

import * as pdfjsLib from "./vendor/pdf.min.mjs";

pdfjsLib.GlobalWorkerOptions.workerSrc = "./vendor/pdf.worker.min.mjs";

const LATIN_SQUARE = [["A", "B", "C"], ["B", "C", "A"], ["C", "A", "B"]];
const DEFAULT_SKEPTICISM = 50;

const TLX = [
  ["mental", "Mental demand", "How mentally demanding was the task?", "Very low", "Very high"],
  ["physical", "Physical demand", "How physically demanding was the task?", "Very low", "Very high"],
  ["temporal", "Temporal demand", "How hurried or rushed was the pace of the task?", "Very low", "Very high"],
  ["performance", "Performance", "How successful were you in accomplishing what you were asked to do?", "Perfect", "Failure"],
  ["effort", "Effort", "How hard did you have to work to accomplish your level of performance?", "Very low", "Very high"],
  ["frustration", "Frustration", "How insecure, discouraged, irritated, stressed, and annoyed were you?", "Very low", "Very high"],
];
const TRUST = [
  ["trust_summary", "I trusted the AI-written claims."],
  ["knew_what_to_check", "I could tell which claims I needed to check."],
  ["confident_decisions", "I am confident in my correct/incorrect decisions."],
];
const SUS = [
  "I think that I would like to use this system frequently.",
  "I found the system unnecessarily complex.",
  "I thought the system was easy to use.",
  "I think that I would need the support of a technical person to be able to use this system.",
  "I found the various functions in this system were well integrated.",
  "I thought there was too much inconsistency in this system.",
  "I would imagine that most people would learn to use this system very quickly.",
  "I found the system very cumbersome to use.",
  "I felt very confident using the system.",
  "I needed to learn a lot of things before I could get going with this system.",
];
const CONDITION_HELP = {
  A: ["Each claim has a <b>Source</b> button. Click it to see the quoted sentence the claim is based on.",
      "The full paper is on the right. You can scroll it, select text, and search it with Ctrl+F / Cmd+F."],
  B: ["Each claim has a <b>Show in paper</b> button. Click it to jump to the passage the claim is based on; it is outlined in blue.",
      "You can scroll, select, and search the paper with Ctrl+F / Cmd+F."],
  C: ["Each claim has a <b>Show in paper</b> button. Click it to jump to the passage the claim is based on; it is outlined in blue.",
      "Claims are colored by how likely they are to need checking: <b>orange, “Check this”</b> or <b>blue, “Likely supported”</b>. The labels are computed automatically and can be wrong.",
      "The <b>Skepticism</b> slider at the bottom changes how many claims get flagged. Move it right to flag more claims, left to flag fewer."],
};

const screen = document.getElementById("screen");
const progress = document.getElementById("progress");
let materials;
let session;

// ------------------------------------------------------------------ utilities
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

function seededShuffle(items, seed) {
  const a = [...items];
  let s = seed * 9301 + 49297;
  for (let i = a.length - 1; i > 0; i--) {
    s = (s * 9301 + 49297) % 233280;
    const j = Math.floor((s / 233280) * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

function storageKey() { return `xaira_P${session.participant}`; }
function persist() {
  try { localStorage.setItem(storageKey(), JSON.stringify(session)); } catch (e) { /* storage unavailable: data still downloads at the end */ }
}

function downloadResults() {
  const blob = new Blob([JSON.stringify(session, null, 1)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `P${String(session.participant).padStart(2, "0")}_results.json`;
  document.body.appendChild(a);
  a.click();
  a.remove();
}

// ------------------------------------------------------------------ flow
const steps = [];
let stepIndex = 0;

function buildSteps() {
  const practice = materials.papers.find((p) => p.role === "practice");
  const tasks = materials.papers.filter((p) => p.role === "task");
  steps.length = 0;
  steps.push({ kind: "overview" });
  if (practice) {
    steps.push({ kind: "intro", condition: "A", practice: true, paper: practice });
    steps.push({ kind: "task", condition: "A", practice: true, paper: practice });
  }
  session.order.forEach((cond, i) => {
    steps.push({ kind: "intro", condition: cond, practice: false, paper: tasks[i], number: i + 1 });
    steps.push({ kind: "task", condition: cond, practice: false, paper: tasks[i], number: i + 1 });
    steps.push({ kind: "questionnaire", condition: cond, number: i + 1 });
  });
  steps.push({ kind: "final" });
}

function next() {
  stepIndex += 1;
  session.stepIndex = stepIndex;
  persist();
  render();
}

function render() {
  const step = steps[stepIndex];
  const total = steps.length;
  progress.textContent = session ? `Participant ${session.participant} · step ${stepIndex + 1} of ${total}` : "";
  window.scrollTo(0, 0);
  ({ overview: renderOverview, intro: renderIntro, task: renderTask,
     questionnaire: renderQuestionnaire, final: renderFinal })[step.kind](step);
}

// ------------------------------------------------------------------ setup (researcher)
function renderSetup() {
  progress.textContent = "Researcher setup";
  screen.innerHTML = `
    <section class="page">
      <h1>Session setup</h1>
      <p class="note">Researcher only. Enter the participant number before handing over the computer.</p>
      ${materials.papers.some((p) => p.scoring_backend !== "hf") ? `<p style="color:#b42318;font-weight:600">
        Test materials loaded (risk scores from the lexical test backend, not the real models). Do not run real participants with these.</p>` : ""}
      <label for="pid">Participant number</label>
      <input id="pid" type="number" min="1" max="99" value="1">
      <p>Condition order (Latin square row): <span id="order-view" class="order"></span></p>
      <p class="note">Papers are always shown in the same order; the Latin square rotates which interface each paper is read with.</p>
      <button class="primary" id="start">Start session</button>
      <button class="secondary" id="resume" style="margin-left:8px">Resume saved session</button>
      <p class="note" id="resume-note"></p>
    </section>`;
  const pid = document.getElementById("pid");
  const show = () => {
    const row = LATIN_SQUARE[(Math.max(1, +pid.value) - 1) % 3];
    document.getElementById("order-view").innerHTML = row.map((c) => `<span>${c}</span>`).join("");
  };
  pid.addEventListener("input", show);
  show();
  document.getElementById("start").onclick = () => {
    const p = Math.max(1, +pid.value);
    session = {
      participant: p, order: LATIN_SQUARE[(p - 1) % 3], startedAt: new Date().toISOString(),
      userAgent: navigator.userAgent, screen: `${window.innerWidth}x${window.innerHeight}`,
      materialsBackend: [...new Set(materials.papers.map((x) => x.scoring_backend))].join(","),
      blocks: [], final: null, stepIndex: 0,
    };
    buildSteps();
    stepIndex = 0;
    persist();
    render();
  };
  document.getElementById("resume").onclick = () => {
    let saved = null;
    try { saved = JSON.parse(localStorage.getItem(`xaira_P${Math.max(1, +pid.value)}`)); } catch (e) { saved = null; }
    if (!saved) { document.getElementById("resume-note").textContent = "No saved session for that participant in this browser."; return; }
    session = saved;
    buildSteps();
    stepIndex = session.stepIndex || 0;
    if (steps[stepIndex].kind === "task") {
      // restart an interrupted task from its beginning
      session.blocks = session.blocks.filter((b) => !(b.paper === steps[stepIndex].paper.id && !b.endedAt));
    }
    render();
  };
}

function renderOverview() {
  screen.innerHTML = `
    <section class="page">
      <h1>Checking AI-written research summaries</h1>
      <p>An AI system has written short claims about research papers. <b>Some of the claims are wrong.</b></p>
      <p>For each claim, decide whether it is <b>Correct</b> or <b>Incorrect</b> according to the paper. You can check the paper as much or as little as you like. Work the way you would if you were using these claims in your own research: aim to be accurate without wasting time.</p>
      <p>You will first do a short practice round, then three tasks, each with a different interface. After each task you will answer a short questionnaire.</p>
      <p class="note">There are no trick questions about the interface itself, and we are testing the interfaces, not you.</p>
      <button class="primary" id="go">Continue</button>
    </section>`;
  document.getElementById("go").onclick = next;
}

function renderIntro(step) {
  const title = step.practice ? "Practice round" : `Task ${step.number} of 3: Interface ${step.number}`;
  screen.innerHTML = `
    <section class="page">
      <h1>${title}</h1>
      <p>Paper: <b>${esc(step.paper.title)}</b> <span class="note">(${esc(step.paper.authors)})</span></p>
      <h2>How this interface works</h2>
      <ul class="feature-list">${CONDITION_HELP[step.condition].map((t) => `<li>${t}</li>`).join("")}</ul>
      <p>Mark every claim <b>Correct</b> or <b>Incorrect</b>, then press <b>Finish task</b>.</p>
      ${step.practice ? '<p class="note">The practice round is not scored. Ask the researcher any questions now.</p>' : ""}
      <button class="primary" id="go">Start</button>
    </section>`;
  document.getElementById("go").onclick = next;
}

// ------------------------------------------------------------------ PDF viewer
async function mountPdf(url, scroller, log) {
  const doc = await pdfjsLib.getDocument(url).promise;
  const width = scroller.clientWidth - 24;
  const pages = [];
  for (let i = 1; i <= doc.numPages; i++) {
    const page = await doc.getPage(i);
    const base = page.getViewport({ scale: 1 });
    const scale = Math.min(width / base.width, 2);
    const viewport = page.getViewport({ scale });
    const div = document.createElement("div");
    div.className = "pdf-page";
    div.style.width = `${viewport.width}px`;
    div.style.height = `${viewport.height}px`;
    div.style.setProperty("--scale-factor", scale);
    div.dataset.index = i - 1;
    scroller.appendChild(div);
    const textDiv = document.createElement("div");
    textDiv.className = "textLayer";
    div.appendChild(textDiv);
    // Text layer for every page up front, so the browser's find (Ctrl+F) can reach the whole paper.
    new pdfjsLib.TextLayer({ textContentSource: page.streamTextContent(), container: textDiv, viewport }).render();
    pages.push({ page, viewport, scale, div, drawn: false });
  }

  const draw = async (p) => {
    if (p.drawn) return;
    p.drawn = true;
    const dpr = window.devicePixelRatio || 1;
    const canvas = document.createElement("canvas");
    canvas.width = Math.floor(p.viewport.width * dpr);
    canvas.height = Math.floor(p.viewport.height * dpr);
    canvas.style.width = `${p.viewport.width}px`;
    canvas.style.height = `${p.viewport.height}px`;
    p.div.prepend(canvas);
    await p.page.render({ canvasContext: canvas.getContext("2d"), viewport: p.viewport,
                          transform: dpr !== 1 ? [dpr, 0, 0, dpr, 0, 0] : null }).promise;
  };
  const observer = new IntersectionObserver((entries) => {
    entries.forEach((e) => { if (e.isIntersecting) draw(pages[+e.target.dataset.index]); });
  }, { root: scroller, rootMargin: "800px 0px" });
  pages.forEach((p) => observer.observe(p.div));

  let lastScrollLog = 0;
  scroller.addEventListener("scroll", () => {
    const now = performance.now();
    if (now - lastScrollLog < 1000) return;
    lastScrollLog = now;
    const visible = pages.findIndex((p) => p.div.offsetTop + p.div.offsetHeight > scroller.scrollTop + 40);
    log("scroll", { page: visible });
  });
  scroller.addEventListener("copy", () => log("copy_text", {}));

  return {
    highlight(boxes) {
      scroller.querySelectorAll(".hl").forEach((n) => n.remove());
      let first = null;
      boxes.forEach((b) => {
        const p = pages[b.page];
        if (!p) return;
        const [x0, y0, x1, y1] = b.rect;
        const hl = document.createElement("div");
        hl.className = "hl";
        Object.assign(hl.style, { left: `${x0 * p.scale - 3}px`, top: `${y0 * p.scale - 2}px`,
                                  width: `${(x1 - x0) * p.scale + 6}px`, height: `${(y1 - y0) * p.scale + 4}px` });
        p.div.appendChild(hl);
        if (!first) first = { p, top: y0 * p.scale };
      });
      if (first) scroller.scrollTo({ top: first.p.div.offsetTop + first.top - 120, behavior: "smooth" });
    },
  };
}

// ------------------------------------------------------------------ task screen
function renderTask(step) {
  const paper = step.paper;
  const cond = step.condition;
  const t0 = performance.now();
  const claims = seededShuffle(paper.claims, session.participant * 31 + paper.id.length * 7 + paper.claims.length);
  const block = {
    condition: cond, paper: paper.id, practice: step.practice, number: step.number ?? 0,
    startedAt: new Date().toISOString(), endedAt: null, durationMs: null,
    claimOrder: claims.map((c) => c.id), decisions: {}, events: [],
    skepticismStart: cond === "C" ? DEFAULT_SKEPTICISM : null, questionnaire: null,
  };
  session.blocks.push(block);
  const log = (type, data = {}) => { block.events.push({ t: Math.round(performance.now() - t0), type, ...data }); };
  let skepticism = DEFAULT_SKEPTICISM;
  let selected = null;

  screen.innerHTML = `
    <div class="task">
      <section class="claims-pane">
        <div class="task-head">
          <div class="paper-title">${esc(paper.title)}</div>
          <div class="paper-authors">${esc(paper.authors)}${step.practice ? " · Practice" : ` · Interface ${step.number}`}</div>
          <div class="instructions">Mark each claim Correct or Incorrect according to the paper. Some claims are wrong.</div>
        </div>
        <div class="claims" id="claims"></div>
        ${cond === "C" ? `
        <div class="skepticism">
          <div class="lbl"><span>Skepticism</span><span id="flag-count"></span></div>
          <input type="range" id="skep" min="0" max="100" step="1" value="${DEFAULT_SKEPTICISM}" aria-label="Skepticism">
          <div class="help">Left: flag fewer claims. Right: flag more claims.</div>
        </div>` : ""}
        <div class="task-foot">
          <span class="note" id="done-count"></span>
          <button class="primary" id="finish" disabled>Finish task</button>
        </div>
      </section>
      <section class="source-pane">
        ${cond === "A" ? '<div class="quote" id="quote" hidden></div>' : ""}
        <div class="pdf-hint">${cond === "A" ? "Full paper (scroll, select, or search with Ctrl+F / Cmd+F)" : "Paper: the passage for the claim you open is outlined in blue"}</div>
        <div class="pdf-scroll" id="pdf"></div>
      </section>
    </div>`;

  const list = document.getElementById("claims");
  const isFlagged = (c) => c.risk >= 1 - skepticism / 100;

  function drawClaims() {
    list.innerHTML = claims.map((c, i) => {
      const decision = block.decisions[c.id]?.decision;
      let riskClass = "";
      let riskLabel = "";
      if (cond === "C") {
        const flagged = isFlagged(c);
        riskClass = flagged ? "flagged" : "unflagged";
        riskLabel = `<span class="risk-label">${flagged ? "Check this" : "Likely supported"}</span>`;
      }
      const chip = cond === "A" ? `Source [p. ${c.evidence.page + 1}]` : `Show in paper (p. ${c.evidence.page + 1})`;
      return `
        <article class="claim ${riskClass} ${selected === c.id ? "selected" : ""}" data-id="${c.id}">
          <div class="row"><span class="num">Claim ${i + 1}</span>${riskLabel}</div>
          <div class="text">${esc(c.text)}</div>
          <div class="row">
            <button class="cite" data-act="evidence">${chip}</button>
            <div class="decide">
              <button class="correct ${decision === "correct" ? "on" : ""}" data-act="correct">Correct</button>
              <button class="incorrect ${decision === "incorrect" ? "on" : ""}" data-act="incorrect">Incorrect</button>
            </div>
          </div>
        </article>`;
    }).join("");
    const done = Object.keys(block.decisions).length;
    document.getElementById("done-count").textContent = `${done} of ${claims.length} decided`;
    document.getElementById("finish").disabled = done < claims.length;
    if (cond === "C") {
      document.getElementById("flag-count").textContent = `${claims.filter(isFlagged).length} of ${claims.length} flagged`;
    }
  }

  let viewer = null;
  const pdfReady = mountPdf(paper.pdf, document.getElementById("pdf"), log).then((v) => { viewer = v; log("pdf_ready"); });

  list.addEventListener("click", async (e) => {
    const card = e.target.closest(".claim");
    if (!card) return;
    const claim = claims.find((c) => c.id === card.dataset.id);
    const act = e.target.closest("button")?.dataset.act;
    if (selected !== claim.id) log("select", { claim: claim.id });
    selected = claim.id;
    if (act === "evidence") {
      log("evidence_open", { claim: claim.id, ...(cond === "C" ? { flagged: isFlagged(claim) } : {}) });
      if (cond === "A") {
        const q = document.getElementById("quote");
        q.hidden = false;
        q.innerHTML = `<div class="src">Source, page ${claim.evidence.page + 1}</div>“${esc(claim.evidence.text)}”`;
      } else {
        await pdfReady;
        viewer.highlight(claim.evidence.boxes);
      }
    } else if (act === "correct" || act === "incorrect") {
      const prev = block.decisions[claim.id];
      const t = Math.round(performance.now() - t0);
      block.decisions[claim.id] = {
        decision: act, firstAt: prev?.firstAt ?? t, lastAt: t, changes: prev ? prev.changes + (prev.decision !== act ? 1 : 0) : 0,
        ...(cond === "C" ? { flaggedAtDecision: isFlagged(claim), skepticismAtDecision: skepticism } : {}),
      };
      log("decide", { claim: claim.id, decision: act });
      persist();
    }
    drawClaims();
  });

  if (cond === "C") {
    const slider = document.getElementById("skep");
    slider.addEventListener("input", () => { skepticism = +slider.value; drawClaims(); });
    slider.addEventListener("change", () => log("skepticism", { value: skepticism, flagged: claims.filter(isFlagged).length }));
  }

  document.getElementById("finish").onclick = () => {
    block.endedAt = new Date().toISOString();
    block.durationMs = Math.round(performance.now() - t0);
    block.skepticismEnd = cond === "C" ? skepticism : null;
    log("finish");
    next();
  };
  log("start");
  drawClaims();
}

// ------------------------------------------------------------------ questionnaires
function renderQuestionnaire(step) {
  const block = [...session.blocks].reverse().find((b) => !b.practice && b.number === step.number);
  const likert = (name, n, left, right) => `
    <div class="likert">${Array.from({ length: n }, (_, i) => `
      <label><input type="radio" name="${name}" value="${i + 1}" required>${i + 1}</label>`).join("")}</div>
    <div class="likert-ends"><span>${left}</span><span>${right}</span></div>`;
  screen.innerHTML = `
    <form class="page" id="qform">
      <h1>About Interface ${step.number}</h1>
      <p class="note">Answer about the task you just finished.</p>
      <h2>Workload (NASA-TLX)</h2>
      ${TLX.map(([k, title, q, l, r]) => `
        <div class="q"><div class="q-text">${title}</div><div class="q-help">${q}</div>
          <div class="scale-row"><span>${l}</span><input type="range" name="tlx_${k}" min="0" max="100" step="5" value="50"><span>${r}</span></div>
          <label class="note" style="font-weight:400"><input type="checkbox" name="touched_${k}" required> I have set this slider</label>
        </div>`).join("")}
      <h2>Trust</h2>
      ${TRUST.map(([k, q]) => `<div class="q"><div class="q-text">${q}</div>${likert(k, 7, "Strongly disagree", "Strongly agree")}</div>`).join("")}
      <h2>Usability (SUS)</h2>
      ${SUS.map((q, i) => `<div class="q"><div class="q-text">${i + 1}. ${q}</div>${likert(`sus${i + 1}`, 5, "Strongly disagree", "Strongly agree")}</div>`).join("")}
      <button class="primary" type="submit">Continue</button>
    </form>`;
  const form = document.getElementById("qform");
  form.querySelectorAll('input[type=range]').forEach((r) => r.addEventListener("input", () => {
    form.querySelector(`[name=touched_${r.name.slice(4)}]`).checked = true;
  }));
  form.onsubmit = (e) => {
    e.preventDefault();
    const f = new FormData(form);
    block.questionnaire = {
      tlx: Object.fromEntries(TLX.map(([k]) => [k, +f.get(`tlx_${k}`)])),
      trust: Object.fromEntries(TRUST.map(([k]) => [k, +f.get(k)])),
      sus: SUS.map((_, i) => +f.get(`sus${i + 1}`)),
    };
    next();
  };
}

function renderFinal() {
  screen.innerHTML = `
    <form class="page" id="fform">
      <h1>Last questions</h1>
      <p>Rank the three interfaces from the one you would most like to use (1) to the least (3).</p>
      ${[1, 2, 3].map((n) => `
        <label>Interface ${n}</label>
        <select name="rank${n}" required><option value="">Choose a rank</option><option>1</option><option>2</option><option>3</option></select>`).join("")}
      <label for="why">Why did you rank them this way?</label>
      <textarea id="why" name="why" rows="3"></textarea>
      <label for="how">How did you decide which claims to check in the paper?</label>
      <textarea id="how" name="how" rows="3"></textarea>
      <label for="other">Anything else you noticed?</label>
      <textarea id="other" name="other" rows="2"></textarea>
      <p class="note" id="rank-error"></p>
      <button class="primary" type="submit">Finish and save</button>
    </form>`;
  document.getElementById("fform").onsubmit = (e) => {
    e.preventDefault();
    const f = new FormData(e.target);
    const ranks = [1, 2, 3].map((n) => f.get(`rank${n}`));
    if (new Set(ranks).size !== 3) { document.getElementById("rank-error").textContent = "Give each interface a different rank."; return; }
    session.final = {
      ranking: Object.fromEntries([1, 2, 3].map((n, i) => [session.order[i], +ranks[i]])),
      why: f.get("why"), how: f.get("how"), other: f.get("other"), finishedAt: new Date().toISOString(),
    };
    persist();
    downloadResults();
    progress.textContent = "Done";
    screen.innerHTML = `
      <section class="page">
        <h1>Thank you!</h1>
        <p>The session is complete. Please let the researcher know.</p>
        <p class="note">Researcher: the results file <b>P${String(session.participant).padStart(2, "0")}_results.json</b> was downloaded. Move it into the <code>results/</code> folder.</p>
        <button class="secondary" id="again">Download results again</button>
      </section>`;
    document.getElementById("again").onclick = downloadResults;
  };
}

// ------------------------------------------------------------------ start
fetch("data/materials.json")
  .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
  .then((m) => { materials = m; renderSetup(); })
  .catch(() => {
    screen.innerHTML = `<section class="page"><h1>Study materials not found</h1>
      <p>Run <code>python pipeline/build_materials.py</code>, then start the app from the <code>app</code> folder with
      <code>python3 -m http.server 8000</code> and open <code>http://localhost:8000</code>.</p></section>`;
  });
