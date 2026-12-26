const $ = (s, root = document) => root.querySelector(s), $$ = (s, root = document) => [...root.querySelectorAll(s)];
// Text always goes through textContent: a document can hold anything, HTML included.
const el = (name, props = {}, ...children) => { const { data, ...rest } = props, e = Object.assign(document.createElement(name), rest); Object.assign(e.dataset, data); e.append(...children.filter(c => c != null)); return e; };
const button = (text, action, kind = "") => el("button", { className: `button ${kind}`, type: "button", textContent: text, onclick: action });
/* The sentences are in French where they are used; english.json gives their English. "{name}" stands for a value. */
const ENGLISH = "english.json"; // read_page puts the file here
let language = document.documentElement.lang;
const say = (french, values = {}) => (language === "en" ? ENGLISH[french] ?? french : french).replace(/\{(\w+)\}/g, (all, name) => values[name] ?? all);
const again = sentence => { const french = Object.keys(ENGLISH).find(f => f === sentence || ENGLISH[f] === sentence); return french ? say(french) : sentence; }; // a refusal kept since before the language changed
const plural = (n, one, many) => `${n} ${say((language === "en" ? n !== 1 : n > 1) ? many : one)}`;
const quoted = all => all.map(words => say("« {words} »", { words })).join(", ");
const FIXED = []; // what index.html holds
{ const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); while (walk.nextNode()) { const node = walk.currentNode, french = node.data.trim(); if (!french || node.parentElement.closest("script")) continue; const [before, after] = node.data.split(french); FIXED.push(() => node.data = before + say(french) + after); } }
for (const name of ["placeholder", "aria-label", "title"]) for (const e of $$(`body [${name}]`)) { const french = e.getAttribute(name); FIXED.push(() => e.setAttribute(name, say(french))); }

const TYPES = { PERSONNE: "Personnes", PROFESSIONNEL: "Professionnels", SOCIETE: "Sociétés", ADRESSE: "Adresses", CODE_POSTAL: "Codes postaux", LIEU: "Lieux", COURRIEL: "Courriels", TELEPHONE: "Téléphones", DATE_NAISSANCE: "Dates de naissance", NAS: "Numéros d'assurance sociale", IDENTIFIANT: "Identifiants", LOT: "Lots", INSCRIPTION: "Inscriptions", MINUTE: "Minutes", NEQ: "Entreprises (NEQ)", TAXE: "Numéros de taxe", DOSSIER: "Dossiers de cour", PRIX: "Prix", DATE: "Dates", NUMERO: "Autres" };
const OFFERED = { PERSONNE: "Personne", PROFESSIONNEL: "Professionnel", SOCIETE: "Société", ADRESSE: "Adresse", LIEU: "Lieu", DATE: "Date", DATE_NAISSANCE: "Date de naissance", PRIX: "Prix", TELEPHONE: "Téléphone", COURRIEL: "Courriel", IDENTIFIANT: "Identifiant", LOT: "Lot", NUMERO: "Autre" };
const offer = type => type in OFFERED ? type : "NUMERO";
const NEW_FOLDER = "Nouveau dossier…";
let state = { pairs: [] }, searched = "";

async function call(name, ...args) {
  let answer;
  try { answer = await window.pywebview.api[name](...args); }
  catch { notify(say("L'action a échoué. Rien n'a été approuvé.")); return null; }
  if (answer?.refused) { if (draft && !$("#chooser").open) drawDraft(answer.refused); else notify(answer.refused); return null; } // on the sheet of a new folder: the notice would be behind it
  return answer;
}
async function change(name, ...args) {
  const answer = await call(name, ...args);
  if (answer) { const { pairs, source, copies, problem } = state; state = { pairs, source, copies, problem, ...answer }; draw(); }
  return answer;
}
const attribute = (e, name, on) => on ? e.setAttribute(name, "true") : e.removeAttribute(name);

/* --- Both screens --- */
const screen = () => document.body.dataset.screen;
const nameOf = document => state.pairs.find(p => p.document === document)?.name ?? "";
const cut = path => path.split(/(?<=\/)/).flatMap(part => [part, el("wbr")]); // a long path breaks after a slash
const whereFrom = () => state.origin ?? say(state.pairs.length ? "Plusieurs dossiers" : "Aucun dossier choisi");
function draw() {
  $("#folder").replaceChildren(...[...new Set([state.folder, ...state.folders])].sort().map(f => el("option", { textContent: state.originals[f] ? `${f} (${state.originals[f]})` : f, value: f, selected: f === state.folder })), el("option", { textContent: say(NEW_FOLDER), value: "" }));
  $("#case").replaceChildren(...[["Contient", !state.source && state.originals[state.folder], () => $("[data-to=documents]").click()], ["Originaux", whereFrom(), () => openChooser("source"), "mark"], ["Copies dépersonnalisées", state.copies?.shown, () => openChooser("copies"), "mark copy"]].filter(([, path]) => path).map(([name, path, onclick, mark]) => el("button", { onclick, title: mark ? say("Changer cet endroit") : "" }, el("small", {}, mark ? el("i", { className: mark }) : null, say(name)), ...cut(path))));
  $("#waiting-count").textContent = state.waiting.length || "";
  $("#waiting").replaceChildren(...(state.waiting.length ? state.waiting.map(d => { const b = el("button", { className: "copy", title: nameOf(d), onclick: () => (d === state.document && screen() === "review") || review(d) }, d, el("small", { textContent: nameOf(d) })); attribute(b, "aria-current", d === state.document && screen() === "review"); return b; }) : [el("p", { className: "soft", textContent: say("Aucune copie") })]));
  $$("[data-to]").forEach(b => attribute(b, "aria-current", screen() === b.dataset.to));
  $("#approved").hidden = screen() !== "approved";
  drawDocuments(); drawAttached();
  if (screen() === "review" && state.document) { drawSheets(); drawValues(); drawChecks(); $("#document").textContent = state.document; $("#document-name").textContent = nameOf(state.document); $("#undo").disabled = !state.corrected; }
}
function show(name) { if (name !== screen()) $("#notice").hidden = true; document.body.dataset.screen = name; }

/* --- Documents --- */
const STATES = { review: "À vérifier", changed: "Original modifié", altered: "Copie modifiée", none: "Sans copie", untracked: "Non suivie", missing: "Original introuvable", match: "Concorde", unreadable: "Format non lu", wait: "En attente", run: "Masquage…" };
const jobs = new Map(); // folder and path -> what the model is doing with this document
let filter = "", running = false;
const key = (path, folder = state.folder) => `${folder}\n${path}`;
const toDo = () => state.pairs.filter(p => ["none", "changed"].includes(p.state) && !jobs.get(key(p.path))?.state);
function day(time) {
  if (!time) return ""; const then = new Date(time), days = Math.round((new Date().setHours(0, 0, 0, 0) - new Date(time).setHours(0, 0, 0, 0)) / 864e5);
  return days === 0 ? say("aujourd'hui") : days === 1 ? say("hier") : say("le {date}", { date: new Intl.DateTimeFormat(language === "en" ? "en-CA" : "fr-CA", { day: "numeric", month: "long", ...(then.getFullYear() !== new Date().getFullYear() && { year: "numeric" }) }).format(then) });
}
function drawDocuments() {
  const { pairs, source, copies } = state, n = toDo().length, count = s => pairs.filter(p => p.state === s).length, known = pairs.length - count("unreadable");
  $("#to-do").textContent = n || "";
  $("#update").textContent = n ? say("Masquer {documents}", { documents: plural(n, "document", "documents") }) : say([...jobs.values()].some(j => j.state) ? "Masquage en cours…" : "Tout est à jour"); $("#update").disabled = !n; $("#update").hidden = !known;
  const nothing = !state.origin && !pairs.length && !state.problem; // then one button is enough, in the middle
  $("#source").textContent = whereFrom(); $("#source-note").textContent = say(nothing ? "Il n'est que lu, jamais modifié." : !source ? "Seulement les documents déjà masqués." : source.exists ? "Lecture seule." : "Ce dossier est introuvable."); $("#choose-source").hidden = nothing; $("#show-source").hidden = !state.origin || source?.exists === false;
  $("#copies").textContent = copies?.shown ?? "";
  $("#tally").replaceChildren(...(known ? [el("b", { textContent: say("{n} sur {total}", { n: count("match"), total: known }) }), el("span", { className: "soft", textContent: say(count("match") > 1 ? "concordent" : "concorde") })] : []));
  const states = Object.keys(STATES).filter(count); if (filter && !states.includes(filter)) filter = "";
  $("#filters").hidden = states.length < 2;
  $("#filters").replaceChildren(...["", ...states].map(s => { const b = el("button", { onclick: () => { filter = s; drawDocuments(); } }, say(s ? STATES[s] : "Tout"), " ", el("span", { textContent: s ? count(s) : pairs.length })); b.setAttribute("aria-pressed", filter === s); return b; }));
  $("#pairs").replaceChildren(...(pairs.length ? pairs.filter(p => !filter || p.state === filter).map(drawPair) : [drawNothing()]));
}
function drawNothing() {
  if (state.problem) return el("div", { className: "nothing" }, el("h2", { textContent: say("Ce dossier ne peut pas être comparé") }), el("p", { className: "soft", textContent: state.problem }));
  return state.source ? el("div", { className: "nothing" }, el("h2", { textContent: say("Aucun document") }), el("p", { className: "soft", textContent: say("Place des fichiers Word, PDF ou texte dans le dossier des originaux.") }))
    : el("div", { className: "nothing" }, el("h2", { textContent: say("Où sont tes documents ?") }), el("p", { className: "soft", textContent: say("Choisis leur dossier. L'outil fera une copie masquée de chacun.") }), button(say("Choisir un dossier"), () => openChooser("source"), "main"));
}
function drawPair(p) {
  const job = jobs.get(key(p.path)), shown = job?.state ?? p.state;
  const [text, action] = { review: ["Vérifier", () => review(p.document)], none: ["Masquer", () => maskAll([p])], changed: ["Refaire la copie", () => maskAll([p])], altered: ["Refaire la copie", () => maskAll([p])], untracked: ["Refaire la copie", () => maskAll([p])], match: ["Donner à l'IA", () => ask([p.document])] }[shown] ?? [];
  const note = say(p.state === "missing" ? "Déplacé ou supprimé" : p.state === "unreadable" ? "Ce format n'est pas encore lu" : "Modifié {day}", { day: day(p.changed_at) });
  return el("div", { className: "row document" },
    el("div", {}, el("span", { className: p.state === "missing" ? "gone" : "", textContent: p.name }), el("small", { textContent: p.place ? `${p.place}, ${note[0].toLowerCase()}${note.slice(1)}` : note }), job?.error ? el("small", { className: "failed", textContent: again(job.error) }) : null),
    el("div", { className: `thread ${shown}` }, el("span", { textContent: say(STATES[shown]) })),
    el("div", {}, p.copied_at ? p.document : el("span", { className: "gone", textContent: say("Aucune copie") }), p.copied_at ? el("small", { textContent: say(p.approved ? "Approuvée {day}" : "Masquée {day}", { day: day(p.copied_at) }) }) : null),
    el("div", { className: "action" }, text ? button(say(text), action) : null));
}
async function maskAll(pairs) { // one after the other: the model gives other answers when it reads two at once
  const folder = state.folder;
  for (const p of pairs) jobs.set(key(p.path), { state: "wait", folder, path: p.path, again: p.state !== "none" });
  drawDocuments(); if (running) return; running = true;
  let done = 0, failed = 0, next;
  while ((next = [...jobs.values()].find(j => j.state === "wait"))) {
    next.state = "run"; drawDocuments();
    let answer; try { answer = await window.pywebview.api.mask_file(next.folder, next.path, next.again); } catch { answer = { refused: say("Le masquage a échoué. Rien n'a été écrit.") }; }
    if (answer.refused) { failed++; jobs.set(key(next.path, next.folder), { error: answer.refused }); } else { done++; jobs.delete(key(next.path, next.folder)); }
    await compare();
  }
  running = false; notify([done && say("{copies} à vérifier.", { copies: plural(done, "copie", "copies") }), failed && `${plural(failed, "document n'a pas été masqué", "documents n'ont pas été masqués")}.`].filter(Boolean).join(" "));
}
const compare = () => change("documents");
$("#update").onclick = () => maskAll(toDo());
$("#compare").onclick = async () => { if (await compare()) notify(say("Chaque original et chaque copie ont été relus.")); };
$("#show-copies").onclick = () => call("show"); $("#show-source").onclick = () => call("show_originals");
const to = name => { close(); show(name); return compare(); };
$$("[data-to]").forEach(b => b.onclick = async () => { await to(b.dataset.to); if (b.dataset.to === "ask") { drawQuestion(); $("#question").focus(); } if (b.dataset.to === "restore") $("#answer").focus(); if (b.dataset.to === "model") listModels(); });
addEventListener("focus", () => { if (screen() === "documents" && state.folder && !running && !$("dialog[open]")) compare(); }); // a file may have changed in Word

async function go(folder) {
  close(); $("#folder").value = state.folder;
  if (state.corrected && !(await confirmLeaving())) return;
  if (folder) { filter = ""; show("documents"); if (await change("documents", folder)) forget(); return; }
  draft = { name: nextName(), source: null, copies: null }; $("#new-name").value = draft.name; drawDraft(); $("#new-folder").showModal(); $("#new-name").select();
}
/* A new folder: its name and its two places, on one sheet. Nothing is written before "Créer". */
let draft = null; // the places hold what the chooser said of them
const drafted = () => draft && { name: draft.name, source: draft.source?.path ?? "", copies: draft.copies?.path ?? "" };
function drawDraft(refusal = "") {
  const { name, source, copies } = draft, folder = name.trim() || "…";
  $("#new-source").replaceChildren(...cut(source?.shown ?? say("Aucun dossier choisi"))); $("#new-source-note").textContent = source?.text ?? say("Il n'est que lu, jamais modifié.");
  $("#new-copies").replaceChildren(...cut(copies && !copies.usual ? `${copies.shown}/${folder}` : `${state.root}/${folder}/approved`));
  $("#new-refusal").textContent = refusal; $("#create").disabled = !source || !name.trim();
}
$("#new-name").oninput = e => { draft.name = e.target.value; drawDraft(); };
$("#new-name").onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); $("#create").click(); } };
$("#new-choose-source").onclick = () => openChooser("source"); $("#new-choose-copies").onclick = () => openChooser("copies");
$("#new-folder").onclose = () => { draft = null; };
$("#create").onclick = async () => {
  const { name, source, copies } = drafted(); if (!(await change("new_folder", name, source, copies))) return;
  $("#new-folder").close(); filter = ""; show("documents"); draw(); forget();
};
const nextName = () => { let n = 1; while (state.folders.includes(`dossier_${String(n).padStart(2, "0")}`)) n++; return `dossier_${String(n).padStart(2, "0")}`; };
$("#folder").onchange = e => go(e.target.value);
function answerOf(dialog) { dialog.returnValue = ""; dialog.showModal(); return new Promise(done => { dialog.onclose = () => done(dialog.returnValue === "yes"); }); }
const confirmLeaving = () => answerOf($("#leave"));
$$("#leave button, #unmask button").forEach(b => b.onclick = () => b.closest("dialog").close(b.value));
async function askName(title, note, value) { const d = $("#name"), input = $("input", d); $("h2", d).textContent = title; $("p", d).textContent = note; input.value = value; const answer = answerOf(d); input.select(); return (await answer) ? input.value.trim() : ""; }
$("#name input").onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); $("#name").close("yes"); } };

/* --- Choosing a folder of this Mac --- */
let purpose = "source", here = null;
async function openChooser(what, path = "") { purpose = what; $("#look-for").value = ""; const answer = await call("browse", purpose, path, drafted()); if (!answer) return; $("#chooser-title").textContent = say(what === "source" ? "Où sont les originaux ?" : "Où mettre les copies approuvées ?"); enter(answer); if (!$("#chooser").open) $("#chooser").showModal(); }
const visit = async path => { const answer = await call("browse", purpose, path, drafted()); if (answer) { $("#look-for").value = ""; enter(answer); } };
function enter(answer) {
  here = answer; const home = here.crumbs[0].path, place = (name, path) => el("button", { textContent: name, title: path, onclick: () => visit(path) });
  $("#shortcuts").replaceChildren(...(here.recent.length ? [el("h2", { textContent: say("Récents") }), ...here.recent.map(r => place(r.name, r.path))] : []), el("h2", { textContent: say("Ce Mac") }), place(say("Départ"), "~"), place(say("Documents"), "~/Documents"), place(say("Bureau"), "~/Desktop"), place(say("Téléchargements"), "~/Downloads"));
  $("#crumbs").replaceChildren(...here.crumbs.flatMap((c, i) => i ? [el("span", { className: "soft", textContent: "/" }), place(c.name, c.path)] : [place(c.name, c.path)]));
  listFolders(here.folders, say("Aucun sous-dossier.")); $("#verdict").className = "verdict" + (here.verdict.ok ? "" : " no"); $("#verdict").textContent = here.verdict.text; $("#choose").disabled = !here.verdict.ok;
}
function listFolders(folders, none, whole) {
  $("#folders").scrollTop = 0;
  $("#folders").replaceChildren(...(folders.length ? folders.map(f => el("button", { onclick: () => visit(f.path) }, el("span", { textContent: whole ? f.shown : f.name }), el("span", { className: "watched" + (purpose === "copies" ? " no" : ""), textContent: f.watched ?? "" }), el("span", { className: "soft", textContent: f.count ? plural(f.count, "document", "documents") : "" }))) : [el("p", { className: "soft", textContent: none })]));
}
let typing;
$("#look-for").oninput = e => { clearTimeout(typing); const words = e.target.value; if (!words.trim()) { enter(here); return; } typing = setTimeout(async () => { const answer = await call("search", words); if (!answer || words !== $("#look-for").value) return; if (answer.path) visit(answer.path); else listFolders(answer.folders, say("Aucun dossier de ce nom."), true); }, 300); };
$("#finder").onclick = async () => { const answer = await call("ask_the_finder", purpose, here.path, drafted()); if (answer?.path) enter(answer); };
$("#new-directory").onclick = async () => { const name = await askName(say("Nouveau dossier"), say("Dans {place}", { place: here.crumbs.map(c => c.name).join("/") }), "Copies"); const answer = name && await call("new_directory", purpose, here.path, name, drafted()); if (answer) enter(answer); };
$("#choose").onclick = async () => {
  if (draft) { draft[purpose] = { path: here.path, shown: here.shown, ...here.verdict }; $("#chooser").close(); drawDraft(); return; }
  if (await change("choose", purpose, here.path)) { $("#chooser").close(); filter = ""; notify(say(purpose === "source" ? "Dossier des originaux choisi." : "Les copies approuvées sont dans ce dossier.")); }
};
$("#close-chooser").onclick = () => $("#chooser").close();
$("#choose-source").onclick = () => openChooser("source"); $("#choose-copies").onclick = () => openChooser("copies");

/* --- To the AI --- */
let attached = new Set(), byHand = [], readable = [], asked = { lines: [], text: "", checked: true }, trouble = "", refusal = "", waiting;
const question = () => $("#question").value;
const parts = () => [question(), [...attached], byHand, readable];
async function ask(documents) { attached = new Set(documents); await to("ask"); drawQuestion(); $("#question").focus(); }
function forget() { attached.clear(); byHand = []; readable = []; trouble = ""; $("#question").value = $("#answer").value = ""; drawAttached(); drawQuestion(); drawAnswer(); } // the labels of another folder mean something else
function drawAttached() {
  const copies = state.pairs.filter(p => p.approved);
  for (const d of attached) if (!copies.some(p => p.document === d && p.state !== "altered")) attached.delete(d);
  $("#attached").replaceChildren(...(copies.length ? copies.map(p => { const off = p.state === "altered", note = { altered: "changée depuis son approbation", changed: "l'original a changé depuis" }[p.state]; return el("label", { className: off ? "off" : "" }, el("input", { type: "checkbox", checked: attached.has(p.document), disabled: off, onchange: e => { e.target.checked ? attached.add(p.document) : attached.delete(p.document); drawQuestion(); } }), el("span", {}, p.document, " ", el("small", { className: "soft", textContent: [p.name, note && say(note)].filter(Boolean).join(", ") }))); }) : [el("span", { className: "soft", textContent: say("Aucune copie approuvée dans ce dossier.") })]));
}
function lines(box, all) { box.replaceChildren(...all.map(line => el("div", { className: "line" }, ...line))); }
async function drawQuestion() {
  const sent = JSON.stringify(parts()), answer = await window.pywebview.api.question(...parts()).catch(() => ({ refused: say("L'action a échoué.") }));
  if (sent !== JSON.stringify(parts())) return; // typed further in the meantime
  refusal = answer.refused ?? ""; // told in its place: the person is still typing
  if (refusal) { asked = { lines: [], text: "", checked: false }; $("#message").replaceChildren(); return drawReading(); }
  asked = answer;
  lines($("#message"), asked.lines.map(line => line.map(p => typeof p === "string" ? p : Object.assign(el("span", { className: "label", textContent: `[${p.label}]`, tabIndex: 0 }), { piece: p }))));
  $("#shown-here").hidden = !readable.length;
  $("#shown-here").replaceChildren(say("Laissé lisible :"), " ", ...readable.flatMap(([type, words], i) => [i ? ", " : "", el("button", { className: "link", textContent: words, title: say("Remasquer"), onclick: () => { readable = readable.filter(r => r[1] !== words); drawQuestion(); } })]));
  $("#with").parentElement.hidden = !attached.size && !$("#message .label");
  $("#with").textContent = attached.size ? say("Suivi de la consigne et de {copies}", { copies: plural(attached.size, "copie", "copies") }) : say("Suivi de la consigne");
  drawReading();
}
function drawReading() {
  const note = $("#reading"), empty = !question().trim();
  note.className = refusal ? "no" : asked.checked ? "yes" : trouble ? "no" : "soft";
  note.textContent = refusal || (empty ? "" : asked.checked ? asked.lost?.length ? say("Le modèle a aussi vu {words}. Cherche-le dans la question.", { words: quoted(asked.lost) }) : say("Question relue par le modèle local. Lis-la aussi avant de la copier.") : trouble ? `${again(trouble)}\n${say("Seuls les numéros et les noms du dossier ont été cherchés.")}` : say("Le modèle local relit ta question…"));
  $("#confirm").hidden = !(trouble && !asked.checked && !empty && !refusal);
  $("#give").disabled = !!refusal || (empty && !attached.size) || !(asked.checked || (trouble && $("#confirmed").checked));
}
$("#question").oninput = () => {
  trouble = ""; $("#confirmed").checked = false; asked.checked = false; drawReading(); drawQuestion(); clearTimeout(waiting);
  if (question().trim()) waiting = setTimeout(async () => { const text = question(); let answer; try { answer = await window.pywebview.api.read_question(text); } catch { answer = { refused: say("Le modèle local n'a pas répondu.") }; } if (text !== question()) return; trouble = answer.refused ?? ""; drawQuestion(); }, 700);
};
$("#confirmed").onchange = drawReading;
$("#give").onclick = async () => { close(); const answer = await call("give", ...parts(), $("#confirmed").checked); if (answer) notify(say("Message copié. Colle-le dans ton IA, puis rapporte sa réponse dans « Restaurer ».")); };
$("#message").onclick = e => { const p = e.target.piece; if (!p || !getSelection().isCollapsed) return; const show = () => { close(); readable.push([p.category, p.value]); drawQuestion(); }, times = asked.lines.flat().filter(o => o.label === p.label).length;
  openMenu(`[${p.label}]`, [p.value], p.can_be_shown ? button(say("Laisser lisible dans la question"), show, "wide") : p.is_name ? button(say("Masqué par erreur…"), async () => { close(); if (await confirmUnmasking([p.value], times, say("la question"))) show(); }, "wide") : null, e.target.getBoundingClientRect()); };

/* --- And back --- */
let drawing;
async function drawAnswer() {
  const text = $("#answer").value, answer = await call("answer", text); if (!answer || text !== $("#answer").value) return;
  const wrong = answer.left.length && new RegExp(`(${answer.left.map(l => l.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})`);
  lines($("#restored"), answer.lines.map(line => line.flatMap(p => typeof p !== "string" ? [el("span", { className: "value", textContent: p.value, title: p.label })] : wrong ? p.split(wrong).map((s, i) => i % 2 ? el("span", { className: "wrong", textContent: s }) : s) : [p])));
  $("#restored-count").textContent = !text.trim() ? "" : answer.count ? say("{values} avec la table de {folder}. Ce texte ne retourne jamais à une IA.", { values: plural(answer.count, "valeur restaurée", "valeurs restaurées"), folder: state.folder }) : say("Aucune étiquette de {folder} dans ce texte.", { folder: state.folder });
  $("#restored-left").hidden = !answer.left.length; $("#restored-left").className = "no"; $("#restored-left").textContent = say("Laissé tel quel, inconnu ou déformé : {labels}.", { labels: answer.left.join(", ") });
  $("#copy-answer").disabled = $("#save-answer").disabled = !answer.count;
}
$("#answer").oninput = () => { clearTimeout(drawing); drawing = setTimeout(drawAnswer, 120); };
$("#copy-answer").onclick = async () => { if (await call("copy_answer", $("#answer").value)) notify(say("Copiée, avec les vraies valeurs, sur ce Mac seulement. Ne la donne pas à une IA.")); };
$("#save-answer").onclick = async () => { const answer = await call("save_answer", $("#answer").value); if (answer) { notify(say("Enregistrée sous {name}, sur ce Mac.", { name: answer.name })); call("show_answers"); } };

/* --- The local model --- */
const logo = name => $(`[data-logo=${/qwen/i.test(name) ? "qwen" : /stral/i.test(name) ? "mistral" : "other"}]`, $("#logos").content).cloneNode(true); // Ministral, Devstral, Magistral… are Mistral's
async function listModels() { drawModels(await call("models")); }
function drawModels(view) {
  if (!view) return;
  $("#current-model").replaceChildren(...(view.models.length ? [logo(view.current)] : []), view.current); $(".current-model").classList.toggle("off", !view.models.length); $(".current-model").title = view.problem;
  $("#model-problem").textContent = view.problem; $("#model-problem").hidden = !view.problem;
  $("#models").replaceChildren(...view.models.map(m => {
    const n = m.measure, figures = n ? [el("span", {}, say("{n} sur {total}", { n: n.found, total: n.expected }), el("small", { textContent: say("valeurs trouvées") })), el("span", {}, say("{n} sur {total}", { n: n.names_found, total: n.names_expected }), el("small", { textContent: say("noms et lieux") })), el("span", {}, say("{n} s par texte", { n: n.seconds }), el("small", { textContent: say("{n} textes lus", { n: n.texts }) }))] : [el("span", { className: "never soft", textContent: say("Jamais essayé ici : on ne sait pas ce qu'il manque.") })];
    return el("label", { className: "model" }, el("input", { type: "radio", name: "model", checked: m.chosen, onchange: () => chooseModel(m) }), logo(m.id), el("span", {}, el("b", { textContent: m.title }), n && el("small", { textContent: n.note })), ...figures);
  }));
}
async function chooseModel(m) {
  const view = await call("choose_model", m.id); if (!view) return listModels();
  drawModels(view); notify(say(m.measure ? "{model} lira les prochains documents. Le premier prendra un peu plus de temps." : "{model} n'a jamais été essayé ici. Relis ses copies avec encore plus d'attention.", { model: m.title }));
  if (question().trim()) $("#question").oninput(); // read again, by the new one
}
$("#list-models").onclick = listModels;

/* --- Review --- */
function drawSheets() {
  const fresh = new Set(state.changed ?? []);
  const part = (piece, real) => {
    if (typeof piece === "string") return document.createTextNode(piece);
    const e = el("span", { className: real ? "value" : "label" + (fresh.has(piece.label) ? " fresh" : ""), textContent: real ? piece.value : `[${piece.label}]`, data: { group: piece.group, label: piece.label } });
    e.setAttribute("role", "button"); if (!real) e.tabIndex = 0;
    return e;
  };
  const tab = (side, title, note, extra) => el("div", { className: `tab ${side}` }, el("i", { className: `mark ${side}` }), title, el("small", { textContent: note }), extra);
  const original = state.original ? el("button", { className: "link", textContent: say("Ouvrir l'original"), title: state.original, onclick: () => call("open_original") }) : null;
  const top = $(".desk").scrollTop;
  $("#tabs").replaceChildren(tab("real", say("Vraies valeurs"), say(original ? "restent ici" : "original introuvable"), original), tab("copy", say("Copie à donner"), say("une fois approuvée")));
  $("#sheets").replaceChildren(el("div", { className: "paper real" }), el("div", { className: "paper copy" }),
    ...state.lines.flatMap((line, i) => ["real", "copy"].map(side => el("div", { className: `line ${side}` + (i ? "" : " first") }, ...line.map(p => part(p, side === "real"))))));
  $(".desk").scrollTop = top; highlight();
}
function entry(v, action) {
  const line = el("div", { className: "entry" }, el("div", {}, el("span", { className: "label", textContent: v.group, data: { group: v.group } }), v.count > 1 ? el("span", { className: "times", textContent: say("{n} fois", { n: v.count }) }) : null), ...v.forms.map(f => el("div", { className: "form", textContent: f })), action);
  $(".label", line).onclick = () => find(v.group); return line;
}
function drawValues() {
  const by = Map.groupBy ? Map.groupBy(state.values, v => v.category) : state.values.reduce((m, v) => m.set(v.category, [...(m.get(v.category) ?? []), v]), new Map());
  const box = $("#values"), top = box.scrollTop;
  box.replaceChildren(el("h2", { textContent: plural(state.values.length, "valeur masquée", "valeurs masquées") }),
    ...Object.keys(TYPES).filter(t => by.has(t)).flatMap(t => [el("h3", { textContent: say(TYPES[t]) }), ...by.get(t).map(v => entry(v, v.can_be_shown ? button(say("Laisser lisible"), () => change("reveal", v.label)) : null))]),
    ...(state.readable.length ? [el("h3", { textContent: say("Laissées lisibles par toi") }), ...state.readable.map(v => entry(v, button(say("Remasquer"), () => change("hide", v.label))))] : []));
  box.scrollTop = top;
}
function drawChecks() { // a tick belongs to one copy: it stays after a correction or a change of language, and never goes to another copy
  const box = $("#checks"), copy = `${state.folder}/${state.document}`, seen = quoted(state.lost);
  const ticked = new Set(box.dataset.for === copy ? $$("#checks li").filter(li => $("input", li).checked).map(li => li.dataset.point) : []);
  const shown = state.readable.filter(v => v.is_name).flatMap(v => v.forms);
  const points = [
    ...(shown.length ? [["shown " + JSON.stringify(shown), say("Démasqué : {names}. L'IA pourra le lire.", { names: quoted(shown) })]] : []),
    ...Object.entries(state.left_out).map(([what, n], i) => [`left out ${i}`, say("{what} : {n}. J'ai regardé l'original.", { what, n })]),
    ...(seen ? [["seen " + JSON.stringify(state.lost), say("Le modèle a aussi vu {words}, introuvable tel quel dans le texte. J'ai cherché.", { words: seen })]] : []),
    ["read", say("J'ai lu la copie en entier.")]];
  const drawn = JSON.stringify([copy, points]);
  if (box.dataset.drawn !== drawn || box.dataset.for !== copy) box.replaceChildren(...points.map(([point, text]) => el("li", { data: { point } }, el("label", {}, el("input", { type: "checkbox", checked: ticked.has(point), onchange: ready }), text))));
  box.dataset.for = copy; box.dataset.drawn = drawn; ready();
}
const ready = () => { const boxes = $$("#checks input"); $("#approve").disabled = !boxes.length || !boxes.every(c => c.checked); };
const forgetTicks = () => { $("#checks").replaceChildren(); $("#checks").dataset.for = ""; ready(); };
async function review(document) {
  close();
  if (state.corrected && document !== state.document && !(await confirmLeaving())) return;
  if (document === state.document) { show("review"); draw(); return; }
  forgetTicks(); const before = screen(); show("review");
  if (await change("open", document)) { search(""); $(".desk").scrollTop = 0; } else { show(before); compare(); }
}
$("#approve").onclick = async () => {
  close(); const answer = await call("approve", state.folder, state.document); if (!answer) return;
  forgetTicks(); show("approved"); await compare();
  approvedNow = answer.approved_now; drawApproved();
};
let approvedNow = "";
function drawApproved() {
  const next = state.waiting[0]; if (!approvedNow) return;
  $("#approved").replaceChildren(el("h1", { textContent: say("{document} est approuvé", { document: approvedNow }) }), el("p", { textContent: say("Donne seulement cette copie. La table des vraies valeurs reste sur ce Mac.") }),
    el("div", { className: "buttons" }, next ? button(say("Vérifier {document}", { document: next }), () => review(next), "main") : null, button(say("Donner à l'IA"), () => ask([approvedNow]), next ? "" : "main"), button(say("Documents"), () => to("documents"))));
}
$$("[data-view]").forEach(b => b.onclick = () => { $$("[data-view]").forEach(x => x.setAttribute("aria-pressed", x === b)); document.body.className = b.dataset.view; });
$("#undo").onclick = async () => { close(); if (await change("undo")) refresh(); };

/* --- Finding: a value and its label light up together --- */
const pair = group => $$("#sheets [data-group]").forEach(e => e.classList.toggle("paired", e.dataset.group === group));
$("#sheets").onmouseover = e => { if ($("#menu").hidden) pair(e.target.dataset.group); };
$("#sheets").onmouseleave = () => { if ($("#menu").hidden) pair(); };
function find(group) { pair(group); $$(`#sheets [data-group="${group}"]`).find(e => e.offsetParent)?.scrollIntoView({ block: "center", behavior: "smooth" }); }
function highlight() {
  $$(".found").forEach(m => { const p = m.parentNode; m.replaceWith(...m.childNodes); p.normalize(); });
  const words = searched.trim(); if (!words) return;
  const pattern = new RegExp(words.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/\s+/g, "\\s+"), "giu");
  for (const line of $$(".line")) for (const node of [...line.childNodes]) {
    if (node.nodeType !== 3) continue;
    const hits = [...node.data.matchAll(pattern)]; if (!hits.length) continue;
    const parts = []; let at = 0; for (const h of hits) { parts.push(node.data.slice(at, h.index), el("mark", { className: "found", textContent: h[0] })); at = h.index + h[0].length; }
    node.replaceWith(...parts, node.data.slice(at));
  }
}

/* --- Masking what the tool missed --- */
function search(words) { $("#words").value = words; refresh(); }
async function refresh() {
  const words = $("#words").value; searched = words; highlight(); $$(".found").find(m => m.offsetParent)?.scrollIntoView({ block: "nearest" });
  const answer = words.trim() && state.document ? await call("look", words) : null;
  if (words !== $("#words").value) return; // typed further in the meantime
  $("#add-button").disabled = !answer?.count; if (answer) $("#type").value = offer(answer.category);
  $("#count").textContent = !answer ? "" : answer.count ? say("Encore lisible {n} fois dans la copie.", { n: answer.count }) : say("Absente de la copie, ou déjà masquée.");
}
$("#words").oninput = refresh;
$("#add").onsubmit = async e => { e.preventDefault(); const words = $("#words").value; if (!$("#add-button").disabled && await mask($("#type").value, words)) search(""); };
async function mask(type, words) { const answer = await change("mask", type, words); if (answer) notify(say("Masqué {n} fois : {labels}", { n: answer.changed.length, labels: `[${[...new Set(answer.changed)].join("], [")}]` })); return answer; }

function place(box) { const m = $("#menu"); m.hidden = false; m.style.left = `${Math.max(10, Math.min(box.left, innerWidth - 342))}px`; const below = box.bottom + 8; m.style.top = `${Math.max(10, below + m.offsetHeight > innerHeight - 10 ? box.top - m.offsetHeight - 8 : below)}px`; }
function close() { $("#menu").hidden = true; pair(); }
function showLabel(e) {
  const group = e.dataset.group, v = state.values.find(x => x.group === group); if (!v) return;
  pair(group);
  openMenu(`[${v.label}]`, document.body.classList.contains("copy-only") ? [] : v.forms, v.can_be_shown ? button(say("Laisser lisible dans la copie"), () => { close(); change("reveal", v.label); }, "wide") : v.is_name ? button(say("Masqué par erreur…"), () => unmask(e.dataset.label), "wide") : null, e.getBoundingClientRect());
}
/* A name is shown only once the person has read, in full, what the AI will read. */
function confirmUnmasking(forms, times, where, others = []) {
  const d = $("#unmask"); $("h2", d).textContent = say("Démasquer {words} ?", { words: quoted(forms) });
  $("p", d).textContent = say("L'IA pourra lire ces mots, {n} fois dans {where}. Démasque-les seulement s'ils ne désignent personne à protéger.", { n: times, where });
  $("#unmask-others").textContent = others.length ? say("Reste masqué : {words}.", { words: quoted(others) }) : ""; $("#unmask-others").hidden = !others.length;
  return answerOf(d);
}
async function unmask(label) {
  close(); const name = await call("about", label);
  if (!name || !(await confirmUnmasking(name.forms, name.count, say("la copie"), name.others))) return;
  if (await change("reveal", label, true)) notify(say("Démasqué {n} fois. « Annuler » revient en arrière.", { n: name.count }));
}
function openMenu(title, forms, action, box) {
  $("#menu").replaceChildren(el("h2", { textContent: title }), ...forms.map(f => el("p", { className: "soft", textContent: f })), action ?? el("p", { className: "soft", style: "margin-top: 8px", textContent: say("Ce type d'information reste toujours masqué.") }));
  place(box);
}
async function showSelection() {
  const s = getSelection(), n = s.anchorNode; if (s.isCollapsed || !n?.parentElement?.closest("#sheets .line, #message .line")) return;
  const asking = screen() === "ask", where = say(asking ? "la question" : "la copie");
  if (n === s.focusNode && n.nodeType === 3) { // the selection grows to whole words
    let [a, b] = [s.anchorOffset, s.focusOffset].sort((x, y) => x - y); const t = n.data, letter = /[\p{L}\p{N}]/u;
    while (a < b && !letter.test(t[a])) a++; while (b > a && !letter.test(t[b - 1])) b--;
    if (a < b) { while (a > 0 && letter.test(t[a - 1])) a--; while (b < t.length && letter.test(t[b])) b++; }
    const r = document.createRange(); r.setStart(n, a); r.setEnd(n, b); s.removeAllRanges(); s.addRange(r);
  }
  const words = s.toString().trim(); if (!words) return;
  const box = s.getRangeAt(0).getBoundingClientRect(), answer = await call("look", words, asking ? asked.text : ""); if (!answer) return;
  if (!answer.count) { notify(say("Une partie est déjà masquée, ou ce n'est pas un mot entier. Sélectionne seulement le reste.")); return; }
  $("#menu").replaceChildren(el("h2", { textContent: say("Masquer {words}", { words: quoted([words]) }) }), el("p", { className: "soft", textContent: say(answer.count > 1 ? "{n} fois dans {where}, sous la même étiquette." : "Une seule fois dans {where}.", { n: answer.count, where }) }),
    el("div", { className: "types" }, ...Object.entries(OFFERED).map(([type, name]) => button(say(name), () => { close(); getSelection().removeAllRanges(); if (asking) { byHand.push([type, words]); drawQuestion(); } else mask(type, words); }, type === offer(answer.category) ? "main" : ""))));
  place(box); $("#menu .main").focus({ preventScroll: true });
}
$("#sheets").onmousedown = e => { const side = e.target.closest(".line"); document.body.classList.toggle("selecting-copy", !!side?.classList.contains("copy")); document.body.classList.toggle("selecting-real", !!side?.classList.contains("real")); };
document.addEventListener("mousedown", e => { if (!e.target.closest("#menu")) close(); });
document.addEventListener("mouseup", e => { if (e.target.closest("#menu, aside, nav, dialog")) return; setTimeout(() => { const chip = e.target.closest?.("#sheets [data-group]"); if (getSelection().isCollapsed && chip) showLabel(chip); else showSelection(); }); });
document.addEventListener("keydown", e => {
  if (e.key === "Escape") close();
  if (e.key === "F1" || (e.key === "?" && e.metaKey)) { e.preventDefault(); help(); }
  if (e.key === "Enter" && e.target.matches("#sheets .label")) showLabel(e.target);
  if (e.key === "z" && e.metaKey && !e.target.matches("#words") && !$("#undo").disabled && screen() === "review") { e.preventDefault(); $("#undo").click(); }
});
document.addEventListener("contextmenu", e => e.preventDefault()); // no "search the web" for a name
$(".desk").onscroll = () => { $("#menu").hidden = true; };

let timer;
function notify(text) { const n = $("#notice"); n.textContent = text; n.hidden = false; clearTimeout(timer); timer = setTimeout(() => n.hidden = true, 4200); }
/* --- The language --- */
function translate() {
  document.documentElement.lang = language; FIXED.forEach(put => put());
  const type = $("#type").value; $("#type").replaceChildren(...Object.entries(OFFERED).map(([value, name]) => el("option", { value, textContent: say(name) }))); if (type) $("#type").value = type;
  $$("[data-language]").forEach(b => b.setAttribute("aria-pressed", b.dataset.language === language));
}
$$("[data-language]").forEach(b => b.onclick = async () => { // nothing is lost: corrections, question, answer and ticks stay
  if (b.dataset.language === language || !(await call("choose_language", b.dataset.language))) return;
  close(); $("#notice").hidden = true; language = b.dataset.language; translate();
  const type = $("#type").value; await compare(); drawApproved(); await refresh(); $("#type").value = type; drawQuestion(); drawAnswer(); listModels();
});
$("#version").onclick = () => $("#about").showModal();
function help() { // at the section of the screen on view
  if ($("dialog[open]")) return; close(); const here = screen() === "approved" ? "review" : screen();
  $$("#help details").forEach(d => d.open = d.dataset.help === here); $("#help").showModal(); $("#help").scrollTop = 0;
}
$("#show-help").onclick = help;
translate();
const start = async () => { if (await compare()) { search(""); drawQuestion(); drawAnswer(); listModels(); } };
window.pywebview?.api?.documents ? start() : addEventListener("pywebviewready", start);
