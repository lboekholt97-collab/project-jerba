import { paintScene, portrait } from "./scene.js";

const $ = id => document.getElementById(id);
const labels = new Map(Object.entries({
  wait: "Wachten", move: "Lopen", eat: "Eten", sleep: "Slapen", leisure: "Lezen",
  create: "Iets maken", take: "Iets pakken", put: "Iets opbergen", give: "Iets geven",
  invite: "Een gesprek beginnen", accept: "In gesprek gaan", say: "Praten",
  decline: "Uitnodiging afslaan", end: "Gesprek afronden", meal: "Samen eten",
  meal_invite: "Uitnodigen voor eten", meal_accept: "Aanschuiven", meal_decline: "Maaltijd afslaan"
}));
const actionLabel = kind => labels.get(kind) || kind || "Vrij";
const needs = [["hunger","Honger"],["energy","Energie"],["leisure","Vrije tijd"]];
let world, roomId, selected, following = false, anchors = [], motions = new Map();
let speech = new Map(), frame = 0, shownRoom, rosterSignature;
const roomById = id => world.rooms.find(r => r.id === id);
const actorById = id => world.actors.find(a => a.id === id);

function node(tag, text, cls) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  return el;
}

// Confirm each waypoint with a committed step of the same walk. On a gap or
// a new walk without its starting snapshot, land directly on the checkpoint.
function committedMotion(before, after, events, now) {
  if (!before?.walk) return;
  const steps = events.filter(e => e.actor === after.id && e.action === "move" &&
    (e.kind === "movement_step" || e.kind === "completed"));
  if (!steps.length || steps.some(e => e.walk !== before.walk)) return;
  const points = [{...before.position, room: before.room}];
  let index = 0;
  for (const step of steps) {
    const position = step.kind === "completed"
      ? roomById(step.room)?.doorways[before.room] : before.route[index++];
    if (!position) return;
    points.push({...position, room: step.room});
  }
  const last = points.at(-1);
  if (last.room !== after.room || last.x !== after.position.x || last.y !== after.position.y) return;
  return {points, start:now, duration:Math.min(steps.length * 140, 330)};
}

function pose(actor, now) {
  const motion = motions.get(actor.id);
  if (motion) {
    const at = (now-motion.start)/motion.duration * (motion.points.length-1);
    if (at < motion.points.length-1) {
      const index = Math.floor(Math.max(0,at)), part = Math.max(0,at)-index;
      const a = motion.points[index], b = motion.points[index+1];
      if (a.room !== b.room) return {id:actor.id, ...a};
      return {id:actor.id, room:a.room, x:a.x+(b.x-a.x)*part, y:a.y+(b.y-a.y)*part,
        stride:Math.round(Math.sin(part*Math.PI*2))};
    }
    motions.delete(actor.id);
  }
  return {id:actor.id, room:actor.room, ...actor.position};
}

function selectActor(id) {
  selected = id;
  roomId = actorById(id).room;
  updateInspector();
  render();
}

function updateInspector() {
  const actor = actorById(selected);
  $("actor-name").textContent = actor.name;
  $("actor-room").textContent = roomById(actor.room).name;
  $("activity").textContent = actor.destination
    ? "Onderweg naar " + roomById(actor.destination).name : actionLabel(actor.activity);
  $("position").textContent = "Tegel (" + actor.position.x + ", " + actor.position.y + ")";
  portrait($("portrait"), actor.id);
  $("follow").disabled = false;
  $("follow").textContent = following ? "Volgen stoppen" : actor.name + " volgen";
  $("follow").setAttribute("aria-pressed", String(following));
  $("needs").replaceChildren(...needs.map(([key,label]) => {
    const row = node("div", undefined, "need"), title = node("div", undefined, "need-title");
    const meter = node("meter");
    meter.min = 0; meter.max = 100; meter.value = actor.needs[key];
    meter.setAttribute("aria-label", label);
    title.append(node("span", label), node("span", actor.needs[key] + " / 100"));
    row.append(title, meter);
    return row;
  }));
  const signature = JSON.stringify(world.actors.map(a => [a.id,a.name]));
  if (signature !== rosterSignature) {
    rosterSignature = signature;
    $("roster").replaceChildren(...world.actors.map(a => {
      const button = node("button", undefined, "resident");
      button.type = "button"; button.dataset.id = a.id;
      const face = node("canvas"); face.width = 32; face.height = 36;
      portrait(face,a.id); button.append(face, document.createTextNode(a.name));
      button.addEventListener("click", () => selectActor(a.id));
      return button;
    }));
  }
  for (const button of $("roster").children) {
    button.setAttribute("aria-pressed", String(button.dataset.id === selected));
  }
}

function showRoom(room) {
  $("room-name").textContent = room.name;
  $("rooms").value = room.id;
  $("access").textContent = room.public ? "Openbare ruimte" : "Privéruimte";
  const recent = world.events.filter(e => e.room === room.id &&
    (e.kind === "claim" || e.kind === "started" && e.action !== "say")).slice(-5).reverse();
  $("feed").replaceChildren(...recent.map(e => {
    const item = node("li"), who = actorById(e.actor)?.name || e.actor;
    const message = e.kind === "claim" ? "“" + e.text + "”" : actionLabel(e.action);
    item.append(node("time", "Tick "+e.tick), node("span", who+" · "+message));
    return item;
  }));
  if (!recent.length) $("feed").append(node("li", "Geen recente activiteit in deze kamer."));
}

function render() {
  cancelAnimationFrame(frame);
  if (!world) return;
  const now = performance.now(), poses = world.actors.map(a => pose(a,now));
  if (following) roomId = poses.find(a => a.id === selected).room;
  const room = roomById(roomId);
  if (shownRoom !== roomId) { showRoom(room); shownRoom = roomId; }
  const here = poses.filter(a => a.room === roomId);
  $("occupancy").textContent = here.length + (here.length === 1 ? " inwoner" : " inwoners") + " in beeld";
  anchors = paintScene($("scene"), room, here, selected);
  for (const [id, bubble] of speech) {
    if (now >= bubble.until) { bubble.el.remove(); speech.delete(id); continue; }
    const anchor = anchors.find(a => a.id === id);
    bubble.el.hidden = !anchor || bubble.room !== roomId;
    if (!bubble.el.hidden) {
      const x = Math.min($("stage").clientWidth - bubble.el.offsetWidth - 4, anchor.x - 12);
      bubble.el.style.left = Math.max(4,x) + "px";
      bubble.el.style.top = Math.max(2,anchor.y - 26*anchor.scale - bubble.el.offsetHeight) + "px";
    }
  }
  if (motions.size) frame = requestAnimationFrame(render);
}

function receive(next, fresh) {
  const previous = world;
  world = next;
  const continuous = !fresh && previous && next.cursor > previous.cursor &&
    previous.cursor >= next.oldest-1 && next.decisions >= previous.decisions;
  const events = continuous ? next.events.filter(e => e.sequence > previous.cursor) : [];
  const now = performance.now();
  motions.clear();
  if (continuous && !document.hidden && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
    for (const actor of world.actors) {
      const motion = committedMotion(previous.actors.find(a => a.id === actor.id), actor, events, now);
      if (motion) motions.set(actor.id,motion);
    }
  }
  if (!continuous) { speech.clear(); $("bubbles").replaceChildren(); }
  for (const e of events.filter(e => e.kind === "claim")) {
    speech.get(e.actor)?.el.remove();
    const el = node("div", "“" + e.text + "”", "bubble");
    el.setAttribute("aria-label", (actorById(e.actor)?.name || e.actor) + ": " + e.text);
    $("bubbles").append(el);
    speech.set(e.actor, {el, room:e.room, until:now+6000});
    setTimeout(render, 6050);
  }
  if (!actorById(selected)) {
    const counts = new Map();
    for (const a of next.actors) counts.set(a.room,(counts.get(a.room) || 0)+1);
    const busy = [...counts].sort((a,b) => b[1]-a[1])[0][0];
    selected = next.actors.find(a => a.room === busy).id;
  }
  if (!roomById(roomId)) roomId = actorById(selected).room;
  if (!previous || fresh) {
    $("rooms").replaceChildren(...world.rooms.map(r => new Option(r.name,r.id)));
    $("rooms").disabled = false;
  }
  $("tick").textContent = "Tick " + world.tick;
  $("day").textContent = "Dag " + world.day;
  $("time").textContent = world.time;
  shownRoom = null;
  updateInspector(); render();
}

$("rooms").addEventListener("change", e => {
  roomId = e.target.value; following = false; updateInspector(); render();
});
$("follow").addEventListener("click", () => {
  following = !following; updateInspector(); render();
});
function hit(event) {
  const rect = $("scene").getBoundingClientRect();
  const x = event.clientX-rect.left, y = event.clientY-rect.top;
  return anchors.slice().reverse().find(a =>
    Math.abs(x-a.x) < 9*a.scale && y >= a.y-25*a.scale && y <= a.y+4*a.scale);
}
$("scene").addEventListener("click", e => { const a = hit(e); if (a) selectActor(a.id); });
$("scene").addEventListener("pointermove", e => { $("scene").style.cursor = hit(e) ? "pointer" : ""; });
new ResizeObserver(render).observe($("stage"));
document.addEventListener("visibilitychange", () => { motions.clear(); render(); });

let connected = false;
async function poll() {
  try {
    const fresh = !connected;
    const query = fresh ? "" : "?since="+world.cursor;
    const response = await fetch("/api/world"+query, {signal:AbortSignal.timeout(5000)});
    if (!response.ok) throw new Error("offline");
    if (response.status !== 204) receive(await response.json(), fresh);
    connected = true;
    $("connection").textContent = "Verbonden"; $("connection").className = "online";
  } catch {
    connected = false; $("connection").textContent = "Opnieuw verbinden…"; $("connection").className = "";
  }
  setTimeout(poll,connected ? 350 : 1200);
}
poll();
