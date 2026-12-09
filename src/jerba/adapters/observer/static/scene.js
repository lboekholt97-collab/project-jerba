// All geometry is in tile coordinates. A sprite's visual offset never changes its tile.
const outfits = [
  ["#6379a1", "#394963", "#bd825c"], ["#ba7950", "#7d4d38", "#efbf88"],
  ["#588e77", "#375f55", "#cb956c"], ["#aa6877", "#794557", "#ebba8d"],
  ["#8b7ca5", "#5f5778", "#aa7658"]
];

function hash(id) {
  let value = 0;
  for (const char of id) value = (value * 31 + char.codePointAt(0)) >>> 0;
  return (value ^ (value >>> 8)) >>> 0;
}

export function sprite(ctx, id, x, y, scale, stride = 0) {
  const [shirt, shade, skin] = outfits[hash(id) % outfits.length];
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale, scale);
  function box(color, left, top, width, height) {
    ctx.fillStyle = color;
    ctx.fillRect(left, top, width, height);
  }
  box("#403d39", -5, -24, 9, 8);
  box(skin, -4, -22, 9, 7);
  box("#484139", -5, -24, 9, 3);
  box("#484139", -5, -21, 2, 4);
  box("#463e38", 2, -20, 1, 1);
  box("#34534f", -4, -8, 8, 4);
  box("#334b49", -4, -5, 3, 5 - stride);
  box("#44605b", 1, -5, 3, 5 + stride);
  box("#263d39", -5, -1 - stride, 4, 2);
  box("#263d39", 1, -1 + stride, 5, 2);
  box(shade, -6, -15, 11, 9);
  box(shirt, -3, -15, 8, 8);
  box(skin, -1, -15, 3, 2);
  box(shirt, -7, -14, 3, 6);
  box(skin, -7, -8, 3, 3);
  box(shade, 5, -14, 2, 6);
  box(skin, 5, -8, 2, 3);
  ctx.restore();
}

export function portrait(canvas, id) {
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  sprite(ctx, id, canvas.width / 2, canvas.height * .91, canvas.height / 30);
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

export function paintScene(canvas, room, actors, selected) {
  const width = canvas.clientWidth, height = canvas.clientHeight;
  if (!width || !height) return [];
  const ctx = resetCanvas(canvas);
  const w = room.width, h = room.height, span = w + h;
  const scale = Math.min((width - 30) / (32 * span + 22), (height - 16) / (16 * span + 77), 2.4);
  const ox = width / 2 - (w - h) * 16 * scale;
  const oy = (height - (16 * span + 61) * scale) / 2 + 46 * scale;
  return drawRoom(ctx, room, actors, selected, ox, oy, scale);
}

// Options: skip = tiles ("x,y") whose blocked furnishing another layer draws (buildings
// on the shared map); actors = false draws only floor, walls and furniture;
// actorsOnly = true draws only the inhabitants, for interleaving with buildings.
export function drawRoom(ctx, room, actors, selected, ox, oy, scale, options = {}) {
  const w = room.width, h = room.height, span = w + h;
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
    face(colors[1], [d, c, point(x + dx,y + dy,base), point(x,y + dy,base)]);
    face(colors[2], [b, c, point(x + dx,y + dy,base), point(x + dx,y,base)]);
    face(colors[0], [a, b, c, d]);
  }
  const outdoor = room.id === "plein" || room.id === "buiten";
  let floor = ["#e6ce9f", "#efdab3"];
  if (outdoor) floor = ["#bdc9b0", "#cbd3bd"];
  if (room.id.startsWith("zuid_") || room.id.includes("slaapkamer")) floor = ["#dec1ab", "#e7cdb9"];
  if (room.id.includes("keuken")) floor = ["#d9d6c4", "#e8e5d4"];
  if (room.id.includes("schuur")) floor = ["#b9b2a4", "#c8c1b2"];
  if (room.id === "cafe") floor = ["#ba9b7e", "#d9bc99"];
  if (room.id === "winkel") floor = ["#b2c8c0", "#cee0d5"];
  const only = !!options.actorsOnly;
  if (!options.skip && !only) face("#b3c9b9", [[0,0], [w * 32 + 6,w * 16 + 7], [(w-h)*32,span*16+15], [-h*32-6,h*16+7]]);
  const doors = new Set(Object.values(room.doorways).map(p => p.x + "," + p.y));
  if (!only) {
  block(0, 0, w, h, -8, 0, [floor[0], "#a88663", "#89705d"]);
  for (let x = 0; x < w; x++) {
    for (let y = 0; y < h; y++) {
      if (options.skip?.has(x + "," + y)) continue;
      face(floor[(x+y)%2], [point(x,y),point(x+1,y),point(x+1,y+1),point(x,y+1)], "#b9a784");
      if (doors.has(x + "," + y)) {
        // A doormat on the door tile; the wall above it is left open.
        block(x+.14,y+.14,.72,.72,0,1,["#c58d5c","#a8744a","#a8744a"]);
        block(x+.26,y+.26,.48,.48,1,1.4,["#d9a46f","#b8875a","#b8875a"]);
      }
    }
  }
  const wall = outdoor ? 6 : 32;
  for (let x = 0; x < w; x++) {
    if (doors.has(x + ",0")) continue;
    block(x,-.09,1,.09,0,wall,["#b4c5ac","#cad3b4","#899e8c"]);
    block(x,-.09,1,.11,wall,wall+2,["#e3e5c9","#aabda3","#a0b29d"]);
    block(x,0,1,.025,0,2,["#a0ae95","#a0ae95","#a0ae95"]);
    if (!outdoor && x % 4 === 1) {
      block(x+.17,0,.62,.045,12,26,["#ae815e","#ad805e","#805e49"]);
      block(x+.22,.046,.52,.02,14,24,["#c9e6d9","#b1d6cd","#779a8d"]);
      block(x+.47,.067,.04,.015,14,24,["#faf0ce","#f5e6c6","#d4caaa"]);
      if (room.id === "cafe" || room.id === "winkel") {
        const accent = room.id === "cafe" ? "#b86244" : "#378071";
        for (let stripe=0; stripe<5; stripe++) {
          block(x+.08+stripe*.17,.01,.17,.33,24,28,
            [stripe%2 ? "#f8eaca" : accent, stripe%2 ? "#e4d7b6" : accent,"#827e69"]);
        }
      }
    }
  }
  for (let y = 0; y < h; y++) {
    if (doors.has("0," + y)) continue;
    block(-.09,y,.09,1,0,wall,["#d2d7b8","#9eafa0","#aabfae"]);
    block(-.09,y,.11,1,wall,wall+2,["#e7e8ce","#a9b79e","#bccbb0"]);
    block(0,y,.025,1,0,2,["#9bad9b","#9bad9b","#8fa595"]);
  }
  }
  function furnishing(p) {
    const x = p.x, y = p.y;
    if (room.id.includes("slaapkamer")) {
      block(x+.07,y+.03,.86,.94,0,5,["#bc9169","#88684e","#755c4c"]);
      block(x+.07,y+.04,.86,.92,5,9,["#f2e7cb","#d2c7af","#c0b59b"]);
      block(x+.07,y+.32,.86,.64,9,11,["#809da0","#698a8b","#577677"]);
      block(x+.17,y+.09,.63,.18,9,12,["#fff3d4","#dfd2b7","#c7bca4"]);
    } else if (outdoor || room.id.includes("woonkamer")) {
      block(x+.22,y+.22,.56,.56,0,11,["#b58965","#ae795b","#92634d"]);
      block(x+.44,y+.44,.12,.12,11,25,["#956f46","#8a6743","#795c3f"]);
      block(x+.11,y+.16,.7,.65,19,32,["#91ad71","#739664","#5a8059"]);
      block(x+.26,y+.27,.49,.5,30,39,["#acbe83","#91ac73","#809c69"]);
    } else if (room.id === "winkel") {
      block(x+.1,y+.18,.78,.62,0,22,["#916c52","#b08a65","#8e694e"]);
      for (let i=0; i<3; i++) {
        block(x+.15+i*.23,y+.25,.19,.38,22,28,
          [["#ca6850","#e7ad59","#8b9b66"][i],"#a97952","#966e4e"]);
      }
    } else if (room.id.includes("keuken")) {
      block(x+.05,y+.08,.9,.82,0,17,["#d7c7a6","#b7aa8b","#9a8f76"]);
      block(x+.03,y+.05,.94,.87,17,20,["#dddcd0","#bdc4b8","#a3ada4"]);
      block(x+.23,y+.29,.48,.42,20,21,["#8baba7","#8baba7","#7a9794"]);
      block(x+.43,y+.18,.07,.07,21,28,["#becbc1","#809991","#6e827e"]);
    } else {
      block(x+.13,y+.1,.74,.8,0,13,["#b89167","#997656","#83654e"]);
      block(x+.06,y+.05,.88,.9,13,16,["#ddbc8b","#bd9c75","#aa8965"]);
      block(x+.35,y+.34,.23,.22,16,21,["#e6e5cb","#bccfc2","#98b4a9"]);
    }
  }
  function furniture(key, spot) {
    const {x, y} = spot.position, uses = spot.uses || [];
    const wood = ["#b58965","#946b4f","#7f5c45"], top = ["#d4ad80","#b38c66","#9c7858"];
    if (key.includes("koelkast")) {
      block(x+.18,y+.06,.64,.5,0,40,["#eef0ea","#d3d8d1","#b9c1bb"]);
      block(x+.7,y+.12,.04,.1,22,34,["#8e9a97","#8e9a97","#7b8885"]);
    } else if (key === "kast") {
      block(x+.12,y+.05,.76,.45,0,34,wood);
      block(x+.12,y+.05,.76,.45,34,36,top);
    } else if (key.includes("kraam")) {
      block(x+.08,y+.15,.84,.55,0,16,wood);
      for (let i=0; i<3; i++) block(x+.14+i*.25,y+.22,.2,.35,16,21,[["#cf5b45","#e5b04f","#8fae5d"][i],"#a97952","#966e4e"]);
      for (let i=0; i<5; i++) block(x+.05+i*.18,y+.05,.18,.7,40,43,[i%2 ? "#f6ecd2" : "#c4553f","#d9c9a8","#8c3e30"]);
      block(x+.08,y+.12,.05,.05,0,40,wood); block(x+.87,y+.12,.05,.05,0,40,wood);
    } else if (key.includes("schap") || key.includes("toonbank")) {
      block(x+.08,y+.1,.84,.5,0,20,["#916c52","#b08a65","#8e694e"]);
      block(x+.06,y+.08,.88,.54,20,22,top);
      for (let i=0; i<3; i++) block(x+.15+i*.25,y+.2,.18,.3,22,27,[["#ca6850","#e7ad59","#8b9b66"][i],"#a97952","#966e4e"]);
    } else if (key.includes("schommel")) {
      block(x+.05,y+.4,.06,.06,0,38,wood); block(x+.89,y+.4,.06,.06,0,38,wood);
      block(x+.05,y+.4,.9,.06,38,41,wood);
      block(x+.35,y+.37,.3,.12,10,12,["#c4553f","#a3442f","#8c3e30"]);
    } else if (key.includes("zandbak")) {
      block(x+.05,y+.05,.9,.9,0,4,["#e8d39a","#c9ae74","#b69a62"]);
    } else if (uses.includes("sleep")) {
      block(x+.07,y+.03,.86,.94,0,5,["#bc9169","#88684e","#755c4c"]);
      block(x+.07,y+.04,.86,.92,5,9,["#f2e7cb","#d2c7af","#c0b59b"]);
      block(x+.07,y+.32,.86,.64,9,11,["#809da0","#698a8b","#577677"]);
      block(x+.17,y+.09,.63,.18,9,12,["#fff3d4","#dfd2b7","#c7bca4"]);
    } else if (uses.includes("eat")) {
      block(x+.45,y+.45,.1,.1,0,12,wood);
      block(x+.1,y+.1,.8,.8,12,14,top);
    } else if (uses.includes("create")) {
      block(x+.1,y+.05,.8,.4,0,15,wood);
      block(x+.08,y+.03,.84,.44,15,17,top);
      block(x+.62,y+.1,.06,.06,17,27,["#6b6f6a","#5b5f5a","#4b4f4a"]);
      block(x+.56,y+.08,.18,.12,27,30,["#f1d07a","#d4b25f","#c09f50"]);
    } else if (uses.includes("leisure") || uses.includes("sit")) {
      const fabric = outdoor ? wood : ["#7f9fb2","#637f90","#566f7e"];
      block(x+.12,y+.2,.76,.6,0,8,fabric);
      block(x+.12,y+.12,.76,.14,8,20,fabric);
    }
  }
  const overlaps = new Map(), anchors = [];
  const skip = options.skip || new Set();
  const objects = only ? [] : room.blocked.filter(p => !skip.has(p.x + "," + p.y))
    .map(p => ({depth: p.x+p.y+1, draw: () => furnishing(p)}));
  for (const [key, spot] of only ? [] : Object.entries(room.spots || {})) {
    objects.push({depth: spot.position.x+spot.position.y+.99, draw: () => furniture(key, spot)});
  }
  for (const actor of options.actors === false ? [] : actors) {
    const key = actor.x + "," + actor.y;
    if (!overlaps.has(key)) overlaps.set(key, []);
    overlaps.get(key).push(actor);
  }
  for (const group of overlaps.values()) {
    group.forEach((a, index) => {
      const offset = (index - (group.length-1)/2) * Math.min(11, 30/group.length);
      objects.push({depth: a.x + a.y + 1.01, draw() {
        const [cx, cy] = point(a.x+.5, a.y+.5);
        const x = cx + offset;
        ctx.beginPath(); ctx.ellipse(x,cy,9,3.8,0,0,2*Math.PI);
        ctx.fillStyle = "#304e4140"; ctx.fill();
        if (a.id === selected) {
          ctx.lineWidth = 1.5; ctx.strokeStyle = "#246e59"; ctx.stroke();
        }
        sprite(ctx,a.id,x,cy,1,a.stride || 0);
        anchors.push({id:a.id,x:ox+x*scale,y:oy+cy*scale,scale});
      }});
    });
  }
  objects.sort((a,b) => a.depth-b.depth).forEach(obj => obj.draw());
  ctx.restore();
  return anchors;
}
