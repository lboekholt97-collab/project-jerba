import { darkness, paintScene, portrait } from "./scene.js";
import { neighborhood, paintNeighborhood } from "./neighborhood.js";
import { loadPictures, onPictures } from "./pictures.js";

const $ = id => document.getElementById(id);
const labels = new Map(Object.entries({
  wait: "Wachten", move: "Lopen", step: "Rondlopen", go: "Naar een plek lopen", eat: "Eten", sleep: "Slapen", leisure: "Lezen",
  create: "Iets maken", take: "Iets pakken", put: "Iets opbergen", give: "Iets geven",
  invite: "Een gesprek beginnen", accept: "In gesprek gaan", say: "Praten",
  decline: "Uitnodiging afslaan", end: "Gesprek afronden", meal: "Samen eten",
  meal_invite: "Uitnodigen voor eten", meal_accept: "Aanschuiven", meal_decline: "Maaltijd afslaan"
}));
const actionLabel = kind => labels.get(kind) || kind || "Vrij";
const needs = [["hunger","Honger"],["energy","Energie"],["leisure","Vrije tijd"]];
let world, roomId, selected, following = false, overview = true, anchors = new Map(), motions = new Map();
let tiles = new Map(), tileSignature;
let mapLayout, mapSignature;
let speech = new Map(), frame = 0, shownRoom, rosterSignature;
// Zoom and pan of the main canvas; reset when the view changes (ADR 0013).
let camera = {zoom: 1, x: 0, y: 0}, cameraView, drag;
const facing = new Map();
// A link such as #kamer=buiten&zoom=3 opens the map zoomed in on one room;
// #weergave=cafe opens the view of one room.
const link = new URLSearchParams(location.hash.slice(1));
let focus = link.get("kamer") ? {room: link.get("kamer"), zoom: Number(link.get("zoom")) || 2.5} : null;
const SITTING = new Set(["leisure", "create", "eat", "meal"]);
const roomById = id => world.rooms.find(r => r.id === id);
const actorById = id => world.actors.find(a => a.id === id);

function node(tag, text, cls) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  return el;
}

// Only animate points confirmed by committed steps of the same walk.
function committedMotion(before, after, events, now) {
  if (!before?.position || !after.position) return;
  if (before.room === after.room &&
    Math.abs(before.position.x-after.position.x)+Math.abs(before.position.y-after.position.y) === 1 &&
    events.some(e => e.actor === after.id && e.kind === "completed" && e.action === "step")) {
    const points = [before,after].map(a => ({...a.position,room:a.room}));
    return {points,start:now,weights:1,duration:260};
  }
  // A walk is a move to another room (ends with a door crossing) or a go to a spot
  // in the same room (ends on the spot). Both report one event per committed tile.
  const steps = events.filter(e => e.actor === after.id && (e.action === "move" || e.action === "go") &&
    (e.kind === "movement_step" || e.kind === "completed"));
  if (!steps.length) return;
  const walk = steps[0].walk, toSpot = steps[0].action === "go";
  if (steps.some(e => e.walk !== walk)) return;
  let destination = before.destination, route = before.route;
  if (walk !== before.walk) {
    if (!events.some(e => e.kind === "started" && e.walk === walk && e.room === before.room)) return;
    if (toSpot) {
      const room = roomById(after.room), done = steps.at(-1).kind === "completed";
      const spot = done ? Object.keys(room?.spots || {}).find(k =>
        room.spots[k].position.x === after.position.x && room.spots[k].position.y === after.position.y)
        : after.spot;
      route = before.approaches?.["spot:" + spot];
    } else {
      destination = steps.at(-1).kind === "completed" ? after.room : after.destination;
      route = before.approaches?.[destination];
    }
    if (!route) return;
  }
  const points = [{...before.position, room: before.room}];
  let index = 0;
  for (const step of steps) {
    const position = step.kind === "completed" && !toSpot
      ? roomById(step.room)?.doorways[before.room] : route[index++];
    if (!position) return;
    points.push({...position, room: step.room});
  }
  const last = points.at(-1);
  if (last.room !== after.room || last.x !== after.position.x || last.y !== after.position.y) return;
  const crosses = before.room !== after.room;
  if (crosses) {
    const door = roomById(before.room)?.doorways[after.room];
    const departure = points.at(-2);
    if (!door || destination !== after.room || departure.x !== door.x || departure.y !== door.y) return;
  }
  // Give the final door-to-door segment enough frames even in a multi-step commit.
  const weights = points.length-1 + (crosses ? 4 : 0);
  return {points, start:now, weights, duration:Math.min(weights * 100, crosses ? 620 : 330)};
}

// Pictures look toward the lower left; walking toward +x mirrors them, walking
// north-west or north-east shows the back.
function look(dx, dy) {
  if (Math.abs(dx) >= Math.abs(dy)) return {pose: dx > 0 ? "front" : "back", flip: true};
  return {pose: dy > 0 ? "front" : "back", flip: false};
}

function pose(actor, now) {
  if (!actor.position) return null;  // inside a secret room
  const motion = motions.get(actor.id);
  if (motion) {
    const at = Math.max(0,(now-motion.start)/motion.duration) * motion.weights;
    if (at < motion.weights) {
      const index = Math.min(Math.floor(at),motion.points.length-2), part = at-index;
      const a = motion.points[index], b = motion.points[index+1];
      const turned = facing.get(actor.id) || {pose: "front", flip: false};
      if (a.room !== b.room) return {id:actor.id, ...a, ...turned, crossing:{to:b.room, fraction:part/5}};
      const heading = look(b.x-a.x, b.y-a.y);
      facing.set(actor.id, heading);
      return {id:actor.id, room:a.room, x:a.x+(b.x-a.x)*part, y:a.y+(b.y-a.y)*part,
        stride:Math.round(Math.sin(part*Math.PI*2)), ...heading};
    }
    motions.delete(actor.id);
  }
  const spots = Object.values(roomById(actor.room)?.spots || {});
  const here = spots.find(s => s.position.x === actor.position.x && s.position.y === actor.position.y);
  let posture = facing.get(actor.id) || {pose: "front", flip: false};
  if (actor.activity === "sleep") posture = {pose: "sleep", flip: false};
  else if (here && SITTING.has(actor.activity) && here.uses.some(u => u === "sit" || SITTING.has(u))) {
    posture = {pose: "sit", flip: false};
  }
  return {id:actor.id, room:actor.room, ...actor.position, ...posture};
}

function selectActor(id) {
  selected = id;
  if (!overview) roomId = actorById(id).room;
  updateInspector();
  render();
}

function updateInspector() {
  const actor = actorById(selected);
  $("actor-name").textContent = actor.name;
  $("actor-room").textContent = roomById(actor.room).name;
  const spot = actor.spot && roomById(actor.room).spots?.[actor.spot];
  $("activity").textContent = actor.hidden ? "Binnen, niet zichtbaar"
    : actor.destination ? "Onderweg naar " + roomById(actor.destination).name
    : spot ? "Loopt naar " + spot.name.toLowerCase() : actionLabel(actor.activity);
  $("position").textContent = actor.hidden ? "Privéruimte op slot"
    : "Tegel (" + actor.position.x + ", " + actor.position.y + ")";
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
  $("room-name").textContent = overview ? "Hele wereld" : room.name;
  $("rooms").value = overview ? "*" : room.id;
  $("access").textContent = overview ? "Alle kamers" : room.secret ? "Privé · op slot"
    : room.public ? "Openbare ruimte" : "Privéruimte";
  $("feed-title").textContent = overview ? "Recent in de wereld" : "Recent in deze kamer";
  const recent = world.events.filter(e => (overview || e.room === room.id) &&
    (e.kind === "claim" || e.kind === "started" && e.action !== "say")).slice(overview ? -8 : -5).reverse();
  $("feed").replaceChildren(...recent.map(e => {
    const item = node("li"), who = actorById(e.actor)?.name || e.actor;
    const message = e.kind === "claim" ? "“" + e.text + "”" : actionLabel(e.action);
    const where = overview ? " · " + (roomById(e.room)?.name || e.room) : "";
    item.append(node("time", "Tick "+e.tick), node("span", who+" · "+message+where));
    return item;
  }));
  if (!recent.length) {
    $("feed").append(node("li", overview ? "Geen recente activiteit." : "Geen recente activiteit in deze kamer."));
  }
}

// Alternate worlds without a shared layout retain a selectable canvas per room.
function buildOverview() {
  const signature = world.rooms.map(r => r.id).join();
  if (signature === tileSignature) return;
  tileSignature = signature;
  tiles = new Map();
  $("overview").replaceChildren(...world.rooms.map(room => {
    const figure = node("figure", undefined, "tile");
    const caption = node("button", room.name, "tile-name");
    caption.type = "button";
    caption.title = "Alleen " + room.name + " tonen";
    caption.addEventListener("click", () => chooseView(room.id));
    const stage = node("div", undefined, "tile-stage");
    const canvas = node("canvas"), layer = node("div", undefined, "tile-layer");
    canvas.setAttribute("aria-label", "Isometrische kamer " + room.name);
    stage.append(canvas, layer);
    figure.append(caption, stage);
    canvas.addEventListener("click", e => { const a = hit(e, canvas, room.id); if (a) selectActor(a.id); });
    canvas.addEventListener("pointermove", e => { canvas.style.cursor = hit(e, canvas, room.id) ? "pointer" : ""; });
    tiles.set(room.id, {canvas, layer, stage});
    return figure;
  }));
}

function chooseView(value) {
  following = false;
  overview = value === "*";
  if (!overview) roomId = value;
  updateInspector(); render();
}

// Following moves the camera so the selected inhabitant is in the middle.
function centre(paint, list) {
  const anchor = list.find(a => a.id === selected), canvas = $("scene");
  if (!anchor) return list;
  const dx = canvas.clientWidth/2 - anchor.x, dy = canvas.clientHeight/2 - (anchor.y+anchor.top)/2;
  if (Math.abs(dx) + Math.abs(dy) < 1) return list;
  camera.x += dx; camera.y += dy;
  return paint();
}

function render() {
  cancelAnimationFrame(frame);
  if (!world) return;
  const now = performance.now(), poses = world.actors.map(a => pose(a,now)).filter(Boolean);
  if (following && !overview) roomId = actorById(selected).room;
  const room = roomById(roomId);
  const viewKey = (overview ? "*" : "") + roomId;
  if (shownRoom !== viewKey) { showRoom(room); shownRoom = viewKey; }
  if (cameraView !== viewKey) { camera = {zoom: focus?.zoom || 1, x: 0, y: 0}; cameraView = viewKey; }
  const view = {camera, night: darkness(world.time),
    secrets: new Set(world.rooms.filter(r => r.secret).map(r => r.id)),
    occupied: new Set(world.actors.filter(a => a.hidden).map(a => a.room))};
  const mapped = overview && mapLayout;
  $("viewport").hidden = overview && !mapped;
  $("overview").hidden = !overview || !!mapped;
  $("stage").classList.toggle("neighborhood", !!mapped);
  $("map-labels").hidden = !mapped;
  let views;
  if (overview) {
    if (mapped) {
      views = [];
    } else {
      buildOverview();
      views = world.rooms.map(r => ({room:r, ...tiles.get(r.id)}));
    }
    $("occupancy").textContent = poses.length + (poses.length === 1 ? " inwoner" : " inwoners") +
      " in " + world.rooms.length + " kamers";
  } else {
    views = [{room, canvas:$("scene"), layer:$("bubbles"), stage:$("stage")}];
    const here = poses.filter(a => a.room === roomId).length;
    $("occupancy").textContent = room.secret ? "Op slot: binnen niet zichtbaar"
      : here + (here === 1 ? " inwoner" : " inwoners") + " in beeld";
  }
  anchors = new Map();
  for (const tile of views) {
    const own = tile.canvas === $("scene") ? view : {...view, camera: undefined};
    anchors.set(tile.room.id, paintScene(tile.canvas, tile.room,
      poses.filter(a => a.room === tile.room.id), selected, own));
  }
  if (!overview && following) {
    anchors.set(roomId, centre(() => paintScene($("scene"), room,
      poses.filter(a => a.room === roomId), selected, view), anchors.get(roomId)));
  }
  const layers = new Map(views.map(v => [v.room.id, v]));
  if (mapped) {
    const paintMap = () => paintNeighborhood($("scene"),mapLayout,world.rooms,poses,selected,view);
    let painted = paintMap();
    if (following) centre(() => (painted = paintMap()).anchors, painted.anchors);
    const target = focus && painted.labels.find(l => l.room.id === focus.room);
    if (target) {
      camera.x += $("scene").clientWidth/2 - target.x; camera.y += $("scene").clientHeight/2 - target.y;
      focus = null;
      painted = paintMap();
    }
    anchors.set("*",painted.anchors);
    const labels = $("map-labels");
    painted.labels.forEach(({room,x,y},i) => {
      let button = labels.children[i];
      if (!button) {
        button = node("button",room.name);
        button.type = "button";
        button.dataset.room = room.id;
        button.onclick = () => chooseView(room.id);
        labels.append(button);
      }
      button.style.left = x+"px";
      button.style.top = y+"px";
    });
    for (const room of world.rooms) layers.set(room.id,{stage:$("stage"),layer:$("bubbles")});
  }
  for (const [id, bubble] of speech) {
    if (now >= bubble.until) { bubble.el.remove(); speech.delete(id); continue; }
    const view = layers.get(bubble.room);
    const anchor = anchors.get(mapped ? "*" : bubble.room)?.find(a => a.id === id);
    if (view && bubble.el.parentNode !== view.layer) view.layer.append(bubble.el);
    bubble.el.hidden = !view || !anchor;
    if (!bubble.el.hidden) {
      const x = Math.min(view.stage.clientWidth - bubble.el.offsetWidth - 4, anchor.x - 12);
      bubble.el.style.left = Math.max(4,x) + "px";
      bubble.el.style.top = Math.max(2,anchor.top - 4 - bubble.el.offsetHeight) + "px";
    }
  }
  if (motions.size) frame = requestAnimationFrame(render);
}

function receive(next, fresh) {
  const previous = world;
  world = next;
  const signature = JSON.stringify(next.rooms);
  if (signature !== mapSignature) {
    mapSignature = signature;
    mapLayout = neighborhood(next.rooms);
    tileSignature = null;
    $("map-labels").replaceChildren();
  }
  const continuous = !fresh && previous && next.cursor > previous.cursor &&
    previous.cursor >= next.oldest-1 && next.decisions >= previous.decisions;
  const events = continuous ? next.events.filter(e => e.sequence > previous.cursor) : [];
  const now = performance.now();
  if (continuous && !document.hidden && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
    for (const actor of world.actors) {
      const before = previous.actors.find(a => a.id === actor.id);
      const motion = committedMotion(before, actor, events, now);
      if (motion) motions.set(actor.id,motion);
      else if (before?.room !== actor.room || before.position?.x !== actor.position?.x ||
        before.position?.y !== actor.position?.y) motions.delete(actor.id);
    }
  } else motions.clear();
  if (!continuous) {
    for (const bubble of speech.values()) bubble.el.remove();
    speech.clear();
  }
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
    $("rooms").replaceChildren(new Option("Hele wereld","*"), ...world.rooms.map(r => new Option(r.name,r.id)));
    $("rooms").disabled = false;
  }
  if (!previous && roomById(link.get("weergave"))) { overview = false; roomId = link.get("weergave"); }
  $("tick").textContent = "Tick " + world.tick;
  $("day").textContent = "Dag " + world.day;
  $("time").textContent = world.time;
  shownRoom = null;
  updateInspector(); render();
}

$("rooms").addEventListener("change", e => chooseView(e.target.value));
$("follow").addEventListener("click", () => {
  following = !following;
  if (following && !(overview && mapLayout)) { overview = false; roomId = actorById(selected).room; }
  if (following && overview && mapLayout) camera.zoom = Math.max(camera.zoom, 2.4);
  updateInspector(); render();
});
function hit(event, canvas, room) {
  const rect = canvas.getBoundingClientRect();
  const x = event.clientX-rect.left, y = event.clientY-rect.top;
  return (anchors.get(overview && mapLayout ? "*" : room) || []).slice().reverse().find(a =>
    Math.abs(x-a.x) < Math.max(7,12*a.scale) && y >= a.top && y <= a.y+5*a.scale);
}

// Zoom around a point of the canvas (CSS pixels): that point stays where it is.
function zoomAt(factor, mx, my) {
  const canvas = $("scene"), cx = canvas.clientWidth/2, cy = canvas.clientHeight/2;
  const zoom = Math.min(8, Math.max(.75, camera.zoom * factor)), ratio = zoom / camera.zoom;
  camera.x = mx - cx - (mx - cx - camera.x) * ratio;
  camera.y = my - cy - (my - cy - camera.y) * ratio;
  camera.zoom = zoom;
  render();
}
$("scene").addEventListener("wheel", e => {
  e.preventDefault();
  const rect = $("scene").getBoundingClientRect();
  zoomAt(Math.exp(-e.deltaY * .0015), e.clientX - rect.left, e.clientY - rect.top);
}, {passive: false});
$("scene").addEventListener("pointerdown", e => {
  drag = {id: e.pointerId, x: e.clientX, y: e.clientY, panX: camera.x, panY: camera.y, moved: false};
});
$("scene").addEventListener("pointermove", e => {
  if (drag?.id === e.pointerId) {
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if (!drag.moved && Math.abs(dx) + Math.abs(dy) > 5) {
      drag.moved = true;
      following = false;
      $("scene").setPointerCapture(e.pointerId);
      updateInspector();
    }
    if (drag.moved) { camera.x = drag.panX + dx; camera.y = drag.panY + dy; render(); }
  }
  $("scene").style.cursor = drag?.moved ? "grabbing" : hit(e, $("scene"), roomId) ? "pointer" : "grab";
});
$("scene").addEventListener("pointerup", e => {
  if (drag?.id === e.pointerId && !drag.moved) { const a = hit(e, $("scene"), roomId); if (a) selectActor(a.id); }
  drag = null;
});
$("scene").addEventListener("pointercancel", () => { drag = null; });
const centreOfScene = () => [$("scene").clientWidth/2, $("scene").clientHeight/2];
$("zoom-in").addEventListener("click", () => zoomAt(1.4, ...centreOfScene()));
$("zoom-out").addEventListener("click", () => zoomAt(1/1.4, ...centreOfScene()));
$("zoom-reset").addEventListener("click", () => { camera = {zoom: 1, x: 0, y: 0}; following = false; updateInspector(); render(); });
onPictures(() => { rosterSignature = null; if (world) { updateInspector(); render(); } });
loadPictures();
new ResizeObserver(render).observe($("stage"));
new ResizeObserver(render).observe($("overview"));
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
