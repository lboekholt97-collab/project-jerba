// All geometry is in tile coordinates. A picture's visual offset never changes its tile.
import { PERSON, figure, hash } from "./figures.js";
import { personPicture } from "./pictures.js";
import { blanket, furnitureKind, lamp, paintBlocked, paintFurniture, plant, rug } from "./furniture.js";

export { portrait } from "./figures.js";

const WALL = 46, DOOR = 36, FRONT = 9;
const trim = ["#8e6040", "#7a5136", "#6a4630"];
const doorWood = ["#a8703f", "#8a5a33", "#774c2b"];

export function setting(room) {
  const id = room.id;
  if (id === "plein" || id === "buiten") return "outdoor";
  if (id.includes("schuur")) return "shed";
  if (id.includes("slaapkamer")) return "bedroom";
  if (id.includes("woonkamer") || id.includes("woonkeuken")) return "living";
  if (id.includes("keuken")) return "kitchen";
  if (id === "cafe") return "cafe";
  if (id === "winkel") return "shop";
  return "room";
}

const floors = {
  bedroom: ["#dcb78b", "#d3ad80"], living: ["#d4aa7a", "#cba073"], room: ["#dcb78b", "#d3ad80"],
  cafe: ["#bb8b61", "#b18157"], kitchen: ["#f0e5c9", "#c8d2ab"], shop: ["#e7d7b4", "#dccaa4"],
  shed: ["#b9ad98", "#b0a48f"]
};
// Plaster above a wainscot; the exterior of the low front walls is brick.
const wainscots = {cafe: "#8f4f3a", shop: "#7f9a6a", kitchen: "#a9bfa8", shed: "#8a6a4c"};

// 0 by day, 1 at night, from the simulated clock "HH:MM".
export function darkness(time) {
  const [h, m] = (time || "12:00").split(":").map(Number), t = h + m / 60;
  if (t >= 7 && t <= 18) return 0;
  if (t > 18 && t < 20.5) return (t - 18) / 2.5;
  if (t > 5 && t < 7) return (7 - t) / 2;
  return 1;
}

export function resetCanvas(canvas) {
  const width = canvas.clientWidth, height = canvas.clientHeight;
  const ratio = Math.min(window.devicePixelRatio || 1, 2);
  const px = Math.round(width * ratio), py = Math.round(height * ratio);
  if (canvas.width !== px || canvas.height !== py) { canvas.width = px; canvas.height = py; }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  ctx.clearRect(0, 0, width, height);
  return ctx;
}

// Night tint over the painted world only, then warm light from lamps and lit windows.
export function nightfall(ctx, width, height, night, lights) {
  if (night <= 0) return;
  ctx.save();
  ctx.globalCompositeOperation = "source-atop";
  ctx.fillStyle = `rgba(26,30,72,${.5 * night})`;
  ctx.fillRect(0, 0, width, height);
  ctx.globalCompositeOperation = "lighter";
  ctx.beginPath(); ctx.rect(0, 0, width, height); ctx.clip();
  for (const [x, y, r] of lights) {
    const glow = ctx.createRadialGradient(x, y, 0, x, y, r);
    glow.addColorStop(0, `rgba(255,186,96,${.42 * night})`);
    glow.addColorStop(1, "rgba(255,186,96,0)");
    ctx.fillStyle = glow;
    ctx.fillRect(x - r, y - r, 2 * r, 2 * r);
  }
  ctx.restore();
}

// camera = {zoom, x, y}: a zoom factor on the fitted scale and a pan in CSS pixels.
export function paintScene(canvas, room, actors, selected, view = {}) {
  const width = canvas.clientWidth, height = canvas.clientHeight;
  if (!width || !height) return [];
  const ctx = resetCanvas(canvas), camera = view.camera || {zoom: 1, x: 0, y: 0};
  const w = room.width, h = room.height, span = w + h;
  const fit = Math.min((width - 30) / (32 * span + 22), (height - 16) / (16 * span + 77), 2.4);
  const scale = fit * camera.zoom;
  const ox = width / 2 + camera.x - (w - h) * 16 * scale;
  const oy = height / 2 + camera.y - ((16 * span + 61) / 2 - 46) * scale;
  const lights = [];
  const anchors = drawRoom(ctx, room, actors, selected, ox, oy, scale,
    {lights, night: view.night || 0, secrets: view.secrets, occupied: view.occupied?.has(room.id)});
  nightfall(ctx, width, height, view.night || 0, lights);
  return anchors;
}

function doorSide(room, p) {
  if (p.y === 0) return "north";
  if (p.x === 0) return "west";
  if (p.y === room.height - 1) return "south";
  if (p.x === room.width - 1) return "east";
}

// Shortest walks between the doors: drawn as the garden paths.
const pathCache = new Map();
function paths(room) {
  const key = room.id + JSON.stringify([room.width, room.height, room.doorways, room.blocked]);
  if (pathCache.has(key)) return pathCache.get(key);
  const w = room.width, h = room.height, blocked = new Set(room.blocked.map(p => p.x + "," + p.y));
  const ends = Object.values(room.doorways);
  const marked = new Set();
  for (const start of ends) {
    const parents = new Map([[start.x + "," + start.y, null]]), queue = [[start.x, start.y]];
    for (let i = 0; i < queue.length; i++) {
      const [x, y] = queue[i];
      for (const [nx, ny] of [[x + 1, y], [x - 1, y], [x, y + 1], [x, y - 1]]) {
        const id = nx + "," + ny;
        if (nx < 0 || ny < 0 || nx >= w || ny >= h || parents.has(id)) continue;
        parents.set(id, x + "," + y);
        if (!blocked.has(id)) queue.push([nx, ny]);
      }
    }
    for (const end of ends) {
      for (let at = end.x + "," + end.y; at && parents.has(at); at = parents.get(at)) marked.add(at);
    }
  }
  pathCache.set(key, marked);
  return marked;
}

// Options: skip = tiles ("x,y") another layer covers (buildings on the shared map);
// actors = false draws no inhabitants; actorsOnly = true draws the inhabitants with
// the nearby things in front of them, for interleaving with buildings; lights
// collects glow points; secrets = ids of rooms nobody may look into; occupied =
// someone is inside this (secret) room.
export function drawRoom(ctx, room, actors, selected, ox, oy, scale, options = {}) {
  const w = room.width, h = room.height, kind = setting(room), outdoor = kind === "outdoor";
  const only = !!options.actorsOnly, night = options.night || 0;
  ctx.save();
  ctx.translate(ox, oy);
  ctx.scale(scale, scale);
  ctx.lineJoin = "round";
  function point(x, y, z = 0) { return [(x - y) * 32, (x + y) * 16 - z]; }
  function face(color, corners, edge) {
    ctx.beginPath();
    corners.forEach(([x, y], i) => i ? ctx.lineTo(x, y) : ctx.moveTo(x, y));
    ctx.closePath();
    ctx.fillStyle = color; ctx.fill();
    if (edge) { ctx.lineWidth = .55; ctx.strokeStyle = edge; ctx.stroke(); }
  }
  function block(x, y, dx, dy, base, top, colors) {
    const a = point(x, y, top), b = point(x + dx, y, top);
    const c = point(x + dx, y + dy, top), d = point(x, y + dy, top);
    face(colors[1], [d, c, point(x + dx, y + dy, base), point(x, y + dy, base)]);
    face(colors[2], [b, c, point(x + dx, y + dy, base), point(x + dx, y, base)]);
    face(colors[0], [a, b, c, d]);
  }
  function light(x, y, z, radius) {
    if (only || !options.lights) return;
    const [u, v] = point(x, y, z);
    options.lights.push([ox + u * scale, oy + v * scale, radius * scale]);
  }
  function lock(x, y, z, size = 1) {
    const [u, v] = point(x, y, z);
    ctx.save(); ctx.translate(u, v); ctx.scale(size, size);
    ctx.lineWidth = 1.6; ctx.strokeStyle = "#4b4038";
    ctx.beginPath(); ctx.arc(0, -4, 2.6, Math.PI, 0); ctx.stroke();
    ctx.fillStyle = "#4b4038"; ctx.fillRect(-4.2, -4.4, 8.4, 7.4);
    ctx.fillStyle = "#e2b24d"; ctx.fillRect(-3.4, -3.6, 6.8, 5.8);
    ctx.fillStyle = "#4b4038"; ctx.fillRect(-.6, -2.4, 1.2, 2.8);
    ctx.restore();
  }
  const pen = {ctx, point, face, block, light};
  const secrets = options.secrets || new Set();
  const skip = options.skip || new Set();
  const blockedSet = new Set(room.blocked.map(p => p.x + "," + p.y));
  const spotAt = new Set(Object.values(room.spots || {}).map(s => s.position.x + "," + s.position.y));
  const doors = Object.entries(room.doorways).map(([to, p]) =>
    ({...p, to, side: doorSide(room, p), locked: secrets.has(to)}));
  const doorAt = new Map(doors.map(d => [d.x + "," + d.y, d]));
  const lit = night > .35 && actors.length > 0;

  if (room.secret) {
    if (!only) closed();
    ctx.restore();
    return [];
  }

  function floor() {
    const slab = outdoor ? ["#a9c27a", "#9c7a55", "#87684a"] : ["#d4aa7a", "#b97f5c", "#a46d4d"];
    if (!options.skip) block(0, 0, w, h, -8, 0, slab);
    const tiles = floors[kind] || floors.room, walks = outdoor ? paths(room) : null;
    for (let x = 0; x < w; x++) {
      for (let y = 0; y < h; y++) {
        const id = x + "," + y;
        if (skip.has(id)) continue;
        const corners = [point(x, y), point(x + 1, y), point(x + 1, y + 1), point(x, y + 1)];
        const n = hash(room.id + id);
        if (!outdoor) {
          face(tiles[(x + y) % 2], corners, "#8a5a3a30");
          if (kind !== "kitchen" && kind !== "shop") {
            ctx.strokeStyle = "#7a4e3018"; ctx.lineWidth = .6;
            for (const part of [.34, .67]) {
              ctx.beginPath(); ctx.moveTo(...point(x, y + part)); ctx.lineTo(...point(x + 1, y + part)); ctx.stroke();
            }
          }
        } else if (walks.has(id) && !blockedSet.has(id)) {
          face(["#dfc99c", "#d8c193", "#e4cfa4"][n % 3], corners);
          for (let i = 0; i < 3; i++) {
            const [u, v] = point(x + .2 + ((n >> (i * 3)) % 7) / 10, y + .2 + ((n >> (i * 4 + 1)) % 7) / 10);
            ctx.beginPath(); ctx.ellipse(u, v, 4, 2, 0, 0, 2 * Math.PI);
            ctx.fillStyle = "#c9ad7d"; ctx.fill();
          }
        } else {
          face(["#a9c27a", "#a2bd72", "#afc680", "#9fb96e"][n % 4], corners);
          if (n % 5 === 0) {
            const [u, v] = point(x + .3 + (n % 4) / 10, y + .5);
            ctx.strokeStyle = "#7f9f55"; ctx.lineWidth = 1;
            ctx.beginPath(); ctx.moveTo(u - 3, v); ctx.lineTo(u - 2, v - 4); ctx.moveTo(u, v); ctx.lineTo(u + 1, v - 5);
            ctx.moveTo(u + 3, v); ctx.lineTo(u + 4, v - 3); ctx.stroke();
          }
          if (n % 9 === 1 && !blockedSet.has(id)) {
            ["#f4f0e4", "#f0b6c0", "#f3d36b"].forEach((c, i) => {
              const [u, v] = point(x + .3 + i * .18, y + .35 + (i % 2) * .25);
              ctx.fillStyle = c; ctx.fillRect(u - 1.5, v - 1.5, 3, 3);
            });
          }
        }
        const door = doorAt.get(id);
        if (door && !outdoor) {
          block(x + .14, y + .14, .72, .72, 0, 1, ["#c58d5c", "#a8744a", "#a8744a"]);  // doormat
        }
      }
    }
    if ((kind === "living" || kind === "bedroom") && w >= 3 && h >= 3) {
      const rx = Math.min(1.4, w * .28), ry = Math.min(1.1, h * .24), cy = h / 2 + .3;
      rug(pen, w / 2 - rx, cy - ry, w / 2 + rx, cy + ry);
    }
  }

  // The leaf of a door, open into the room, or shut with a padlock.
  function leaf(door) {
    const {x, y, side, locked} = door;
    const knob = (u, v) => { if (!locked) block(u, v, .05, .05, 17, 19.5, ["#e2b24d", "#c99a3c", "#b08532"]); };
    if (side === "north") {
      if (locked) { block(x + .1, -.07, .8, .05, 1, DOOR - 1, doorWood); lock(x + .5, -.02, 17); }
      else { block(x + .1, 0, .06, .72, 1, DOOR - 1, doorWood); knob(x + .16, .6); }
    } else if (side === "west") {
      if (locked) { block(-.07, y + .1, .05, .8, 1, DOOR - 1, doorWood); lock(-.02, y + .5, 17); }
      else { block(0, y + .1, .72, .06, 1, DOOR - 1, doorWood); knob(.6, y + .16); }
    } else if (side === "south") {
      if (locked) { block(x + .1, h - .07, .8, .05, 1, DOOR - 1, doorWood); lock(x + .5, h, 17); }
      else { block(x + .84, h - .76, .06, .7, 1, DOOR - 1, doorWood); knob(x + .79, h - .66); }
    } else if (side === "east") {
      if (locked) { block(w - .07, y + .1, .05, .8, 1, DOOR - 1, doorWood); lock(w, y + .5, 17); }
      else { block(w - .76, y + .84, .7, .06, 1, DOOR - 1, doorWood); knob(w - .66, y + .79); }
    }
  }

  function pane(side, i) {
    const glass = lit ? ["#ffd98a", "#ffd98a", "#ffd98a"] : ["#bcd9d3", "#bcd9d3", "#a8c8c2"];
    const curtain = kind === "bedroom" ? ["#b8604a", "#a8533e", "#8f4533"] : ["#e7c97f", "#d9b86b", "#c4a35b"];
    if (side === "north") {
      block(i + .18, -.03, .64, .03, 17, 37, trim);
      block(i + .23, 0, .54, .01, 20, 34, glass);
      block(i + .49, .01, .02, .01, 20, 34, trim);
      block(i + .16, .01, .12, .02, 16, 38, curtain); block(i + .72, .01, .12, .02, 16, 38, curtain);
      block(i + .14, 0, .72, .08, 15, 17, trim);
      if (lit) light(i + .5, .1, 27, 46);
    } else {
      block(-.03, i + .18, .03, .64, 17, 37, trim);
      block(0, i + .23, .01, .54, 20, 34, glass);
      block(.01, i + .49, .01, .02, 20, 34, trim);
      block(.01, i + .16, .02, .12, 16, 38, curtain); block(.01, i + .72, .02, .12, 16, 38, curtain);
      block(0, i + .14, .08, .72, 15, 17, trim);
      if (lit) light(.1, i + .5, 27, 46);
    }
  }

  function backWalls() {
    const plaster = kind === "cafe" ? ["#f1d8b0", "#efd6ad", "#e3c79c"] : ["#f2e4c6", "#f0e1c2", "#e5d3b0"];
    const panel = wainscots[kind] || "#c7996b", panels = [panel, panel, panel];
    for (let x = 0; x < w; x++) {
      const door = doorAt.get(x + ",0");
      if (door?.side === "north") {
        block(x, -.1, 1, .1, DOOR, WALL, plaster);
        block(x + .02, -.12, .1, .15, 0, DOOR, trim); block(x + .88, -.12, .1, .15, 0, DOOR, trim);
        block(x + .02, -.12, .96, .15, DOOR, DOOR + 3, trim);
        leaf(door);
      } else {
        block(x, -.1, 1, .1, 0, WALL, plaster);
        block(x, -.1, 1, .12, 0, 14, panels);
        block(x, -.1, 1, .13, 14, 15.5, trim);
        if (x % 3 === 1 && x < w - 1) pane("north", x);
      }
      block(x, -.12, 1, .14, WALL, WALL + 3, trim);
    }
    for (let y = 0; y < h; y++) {
      const door = doorAt.get("0," + y);
      if (door?.side === "west") {
        block(-.1, y, .1, 1, DOOR, WALL, plaster);
        block(-.12, y + .02, .15, .1, 0, DOOR, trim); block(-.12, y + .88, .15, .1, 0, DOOR, trim);
        block(-.12, y + .02, .15, .96, DOOR, DOOR + 3, trim);
        leaf(door);
      } else {
        block(-.1, y, .1, 1, 0, WALL, plaster);
        block(-.1, y, .12, 1, 0, 14, panels);
        block(-.1, y, .13, 1, 14, 15.5, trim);
        if (y % 3 === 1 && y < h - 1) pane("west", y);
      }
      block(-.12, y, .14, 1, WALL, WALL + 3, trim);
    }
  }

  // The low front walls (south and east), one object per tile for depth sorting.
  function frontWall(side, i) {
    const brick = ["#d9b48c", "#c98f6a", "#b97f5c"];
    const door = doors.find(d => d.side === side && (side === "south" ? d.x === i : d.y === i));
    const south = side === "south";
    const [x, y, dx, dy] = south ? [i, h - .1, 1, .1] : [w - .1, i, .1, 1];
    if (!door) { block(x, y, dx, dy, 0, FRONT, brick); return; }
    if (south) {
      block(i + .02, h - .12, .1, .14, 0, DOOR, trim); block(i + .88, h - .12, .1, .14, 0, DOOR, trim);
      block(i + .02, h - .12, .96, .14, DOOR, DOOR + 3, trim);
    } else {
      block(w - .12, i + .02, .14, .1, 0, DOOR, trim); block(w - .12, i + .88, .14, .1, 0, DOOR, trim);
      block(w - .12, i + .02, .14, .96, DOOR, DOOR + 3, trim);
    }
    leaf(door);
  }

  function fence(side, i) {
    const white = ["#f4ead6", "#e2d5bc", "#cfc2a8"];
    if (side === "north" || side === "south") {
      const y = side === "north" ? -.05 : h - .05;
      block(i + .45, y, .1, .1, 0, 14, white);
      block(i, y + .02, 1, .06, 5, 7, white); block(i, y + .02, 1, .06, 10, 12, white);
    } else {
      const x = side === "west" ? -.05 : w - .05;
      block(x, i + .45, .1, .1, 0, 14, white);
      block(x + .02, i, .06, 1, 5, 7, white); block(x + .02, i, .06, 1, 10, 12, white);
    }
  }

  // A secret room: a shed with a roof. Nobody, not even the viewer, sees inside.
  function closed() {
    const H = WALL - 6, R = H + 20, o = .2;
    const planks = ["#8c6a4e", "#9b6b47", "#87593a"];
    block(0, 0, w, h, -6, 0, ["#b9ad98", "#9c8a72", "#87765f"]);
    block(0, 0, w, h, 0, H, planks);
    ctx.strokeStyle = "#5e3f2a55"; ctx.lineWidth = .8;
    for (let i = .25; i < w; i += .25) {
      ctx.beginPath(); ctx.moveTo(...point(i, h, 0)); ctx.lineTo(...point(i, h, H)); ctx.stroke();
    }
    for (let i = .25; i < h; i += .25) {
      ctx.beginPath(); ctx.moveTo(...point(w, i, 0)); ctx.lineTo(...point(w, i, H)); ctx.stroke();
    }
    // A curtained window that glows while someone is inside.
    const glow = options.occupied ? (night > .35 ? "#ffd98a" : "#e9c98d") : "#4e4038";
    block(w / 2 - .32, h - .01, .64, .03, 14, 30, trim);
    block(w / 2 - .26, h + .01, .52, .01, 16, 28, [glow, glow, glow]);
    block(w / 2 - .26, h + .02, .2, .01, 16, 28, ["#b8604a", "#b8604a", "#b8604a"]);
    block(w / 2 + .06, h + .02, .2, .01, 16, 28, ["#b8604a", "#b8604a", "#b8604a"]);
    if (options.occupied && night > .35) light(w / 2, h, 22, 50);
    for (const door of doors) {
      if (door.side === "south") { block(door.x + .12, h, .76, .03, 0, DOOR - 2, doorWood); lock(door.x + .5, h + .03, 18, 1.6); }
      if (door.side === "east") { block(w, door.y + .12, .03, .76, 0, DOOR - 2, doorWood); lock(w + .03, door.y + .5, 18, 1.6); }
    }
    // The padlock is also on the face you can see when the door is round the back.
    if (!doors.some(d => d.side === "south" || d.side === "east")) lock(w / 2 + .8, h + .03, 22, 1.8);
    face("#9a4a33", [point(-o, -o, H - 4), point(w + o, -o, H - 4), point(w + o, h / 2, R), point(-o, h / 2, R)]);
    face("#9b6b47", [point(w, 0, H), point(w, h, H), point(w, h / 2, R)]);
    face("#b85a3c", [point(-o, h / 2, R), point(w + o, h / 2, R), point(w + o, h + o, H - 4), point(-o, h + o, H - 4)]);
    ctx.strokeStyle = "#8f432c"; ctx.lineWidth = 1;
    for (let t = 1; t < 5; t++) {
      const y = h / 2 + (h / 2 + o) * t / 5, z = R - (R - H + 4) * t / 5;
      ctx.beginPath(); ctx.moveTo(...point(-o, y, z)); ctx.lineTo(...point(w + o, y, z)); ctx.stroke();
    }
    block(-o, h / 2 - .06, w + 2 * o, .12, R - 1, R + 2, ["#7a3a27", "#6d3322", "#5f2c1d"]);
    if (options.occupied) {
      block(w * .7, h * .3, .3, .3, R - 10, R + 12, ["#b06a4c", "#9a5a3e", "#874e35"]);
      const [u, v] = point(w * .7 + .15, h * .3 + .15, R + 18);
      [[0, 0, 4], [3, -6, 5], [1, -13, 6]].forEach(([dx, dy, r]) => {
        ctx.beginPath(); ctx.arc(u + dx, v + dy, r, 0, 2 * Math.PI);
        ctx.fillStyle = "#f2ede4aa"; ctx.fill();
      });
    }
  }

  if (!only) {
    floor();
    if (outdoor) for (let x = 0; x < w; x++) fence("north", x);
    if (outdoor) for (let y = 0; y < h; y++) fence("west", y);
    if (!outdoor) backWalls();
  }

  const objects = [];
  for (const p of room.blocked) {
    if (skip.has(p.x + "," + p.y)) continue;
    objects.push({x: p.x, y: p.y, depth: p.x + p.y + 1, draw: () => paintBlocked(pen, kind, p.x, p.y)});
  }
  for (const [key, spot] of Object.entries(room.spots || {})) {
    const {x, y} = spot.position;
    const thing = furnitureKind(key, spot.uses || [], outdoor);
    objects.push({x, y, depth: x + y + .99, draw: () => paintFurniture(pen, thing, x, y)});
  }
  if (!outdoor && kind !== "shed") {
    const free = (x, y) => x >= 0 && y >= 0 && x < w && y < h &&
      ![blockedSet, spotAt].some(s => s.has(x + "," + y)) && !doorAt.has(x + "," + y);
    if (free(0, 0)) objects.push({x: 0, y: 0, depth: .6, draw: () => plant(pen, .3, .3)});
    else if (free(w - 1, 0)) objects.push({x: w - 1, y: 0, depth: w - .4, draw: () => plant(pen, w - .3, .3)});
    if (kind !== "kitchen" && kind !== "shop" && free(0, h - 1) && h > 2) {
      objects.push({x: 0, y: h - 1, depth: h - .4, draw: () => lamp(pen, .3, h - .7)});
    }
  }
  for (let i = 0; i < w; i++) {
    objects.push({x: i, y: h - 1, depth: i + h + .5, front: true,
      draw: () => outdoor ? fence("south", i) : frontWall("south", i)});
  }
  for (let i = 0; i < h; i++) {
    objects.push({x: w - 1, y: i, depth: w + i + .5, front: true,
      draw: () => outdoor ? fence("east", i) : frontWall("east", i)});
  }

  const people = [], anchors = [], groups = new Map();
  for (const actor of options.actors === false ? [] : actors) {
    const key = Math.round(actor.x * 4) + "," + Math.round(actor.y * 4);
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(actor);
  }
  for (const group of groups.values()) {
    group.forEach((a, index) => {
      const offset = (index - (group.length - 1) / 2) * Math.min(14, 36 / group.length);
      people.push({x: a.x, y: a.y, depth: a.x + a.y + 1.01, draw() {
        const sleeping = a.pose === "sleep", sitting = a.pose === "sit";
        const [cx, cy] = point(a.x + .5, a.y + (sleeping ? .25 : sitting ? .55 : .5), sleeping ? 11 : 0);
        const x = cx + offset;
        if (!sleeping) {
          ctx.beginPath(); ctx.ellipse(x, cy, 11, 4.6, 0, 0, 2 * Math.PI);
          ctx.fillStyle = "#3a2a1a30"; ctx.fill();
        }
        if (a.id === selected) {
          const [sx, sy] = point(a.x + .5, a.y + .5);
          ctx.beginPath(); ctx.ellipse(sx + offset, sy, 13, 5.6, 0, 0, 2 * Math.PI);
          ctx.lineWidth = 1.6; ctx.strokeStyle = "#2f6d57"; ctx.stroke();
        }
        figure(ctx, {id: a.id, pose: a.pose, flip: a.flip, stride: a.stride}, x, cy);
        if (sleeping) {
          if (!personPicture(a.id, "sleep")) blanket(pen, a.x, a.y);
          ctx.fillStyle = "#4f6a86"; ctx.font = "bold 8px monospace";
          ctx.fillText("z", x + 10, cy - 16); ctx.fillText("Z", x + 15, cy - 24);
        }
        const top = sleeping ? cy - 14 : sitting ? cy - PERSON - 7 : cy - PERSON;
        anchors.push({id: a.id, x: ox + x * scale, y: oy + cy * scale, top: oy + top * scale, scale});
      }});
    });
  }
  let drawing;
  if (only) {
    // Redraw nearby things that stand in front of someone, so a person behind a
    // tree or fence is not painted over it.
    const near = o => people.some(p => o.depth > p.depth && Math.abs(o.x - p.x) <= 2 && Math.abs(o.y - p.y) <= 2);
    drawing = [...people, ...objects.filter(near)];
  } else drawing = [...objects, ...people];
  drawing.sort((a, b) => a.depth - b.depth).forEach(o => o.draw());
  ctx.restore();
  return anchors;
}
