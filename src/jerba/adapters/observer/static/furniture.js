import { furniturePicture } from "./pictures.js";

// Colours follow the concept sheets: cream, warm wood, olive and terracotta.
// A block takes [top, south face, east face].
const wood = ["#b98557", "#8e6040", "#7a5136"];
const light = ["#d6a877", "#b3845a", "#9b7049"];
const olive = ["#8fa06a", "#6f824e", "#5e7043"];
const terracotta = ["#cd7f55", "#a8603d", "#8f5032"];
const cream = ["#f4ead2", "#dbcfb3", "#c7bb9e"];
const quilt = ["#c9694e", "#a6523b", "#8f4533"];

// Spot names in the configurations are Dutch; picture names are the English kinds.
export function furnitureKind(key, uses, outdoor) {
  const name = key.toLowerCase();
  const rules = [
    ["koelkast", "fridge"], ["kraam", "stall"], ["toonbank", "counter"], ["schap", "counter"],
    ["schommel", "swing"], ["zandbak", "sandbox"], ["bankje", "bench"], ["kast", "cupboard"],
    ["bed", "bed"], ["werktafel", "desk"], ["werkbank", "desk"], ["bureau", "desk"],
    ["tafel", "table"], ["zitzak", "beanbag"], ["stoel", "chair"], ["bank", "sofa"]
  ];
  for (const [part, kind] of rules) if (name.includes(part)) return kind === "sofa" && outdoor ? "bench" : kind;
  if (uses.includes("sleep")) return "bed";
  if (uses.includes("eat")) return "table";
  if (uses.includes("create")) return "desk";
  if (uses.includes("leisure") || uses.includes("sit")) return outdoor ? "bench" : "sofa";
  return "cupboard";
}

function picture(pen, kind, x, y) {
  const image = furniturePicture(kind);
  if (!image) return false;
  const [cx, cy] = pen.point(x + .5, y + .5);
  const width = 60, height = image.naturalHeight * width / image.naturalWidth;
  pen.ctx.imageSmoothingEnabled = false;
  pen.ctx.drawImage(image, cx - width / 2, cy + 14 - height, width, height);
  return true;
}

function leaves(pen, x, y, z, radius, colors) {
  const [cx, cy] = pen.point(x, y, z), ctx = pen.ctx;
  [[0, 0, 1, 0], [-.45, .25, .7, 1], [.45, .2, .7, 1], [0, -.45, .65, 2]].forEach(([dx, dy, r, c]) => {
    ctx.beginPath();
    ctx.ellipse(cx + dx * radius, cy + dy * radius, r * radius, r * radius * .85, 0, 0, 2 * Math.PI);
    ctx.fillStyle = colors[c]; ctx.fill();
  });
  ctx.beginPath();
  ctx.ellipse(cx - radius * .25, cy - radius * .35, radius * .3, radius * .22, 0, 0, 2 * Math.PI);
  ctx.fillStyle = colors[3]; ctx.fill();
}

const drawings = {
  bed(pen, x, y) {
    const b = pen.block;
    b(x + .05, y + .01, .9, .07, 0, 24, wood);                 // headboard
    b(x + .07, y + .06, .86, .9, 0, 6, wood);
    b(x + .07, y + .07, .86, .88, 6, 10, cream);
    b(x + .07, y + .36, .86, .6, 10, 12, quilt);
    b(x + .07, y + .55, .86, .07, 12, 12.4, ["#f0c27a", "#d9a75e", "#c99550"]);
    b(x + .17, y + .1, .63, .2, 10, 14, ["#fff7e2", "#e3d6bb", "#d0c3a8"]);
  },
  table(pen, x, y) {
    const b = pen.block;
    for (const [dx, dy] of [[.16, .16], [.78, .16], [.16, .78], [.78, .78]]) b(x + dx, y + dy, .06, .06, 0, 13, wood);
    b(x + .1, y + .1, .8, .8, 13, 15, light);
    b(x + .22, y + .22, .56, .56, 15, 15.4, ["#f3e7c9", "#e0d2b2", "#d2c4a4"]);
    b(x + .56, y + .32, .1, .1, 15.4, 20, ["#f7efe0", "#ddd1bb", "#c7bba5"]);
    b(x + .3, y + .55, .08, .08, 15.4, 22, ["#a5c4c0", "#86a6a2", "#6f8f8b"]);
    leaves(pen, x + .34, y + .59, 25, 3.2, ["#d9694f", "#e79b5a", "#efc36a", "#ffe2a6"]);
  },
  desk(pen, x, y) {
    const b = pen.block;
    b(x + .1, y + .08, .8, .42, 0, 15, wood);
    b(x + .08, y + .06, .84, .46, 15, 17, light);
    b(x + .2, y + .12, .36, .06, 17, 31, ["#3f3a3a", "#2f2b2b", "#262222"]);   // screen
    b(x + .22, y + .18, .32, .01, 19, 29, ["#8fc0c4", "#8fc0c4", "#8fc0c4"]);
    b(x + .68, y + .2, .08, .08, 17, 22, ["#f7efe0", "#ddd1bb", "#c7bba5"]);
    b(x + .35, y + .62, .3, .3, 0, 9, ["#5a5662", "#46424d", "#3a3640"]);   // stool
  },
  sofa(pen, x, y) {
    const b = pen.block;
    b(x + .08, y + .22, .84, .64, 0, 9, olive);
    b(x + .08, y + .12, .84, .18, 9, 22, olive);
    b(x + .06, y + .2, .12, .66, 9, 15, olive);
    b(x + .82, y + .2, .12, .66, 9, 15, olive);
    b(x + .2, y + .32, .28, .44, 9, 11, ["#a5b47d", "#879763", "#788756"]);
    b(x + .52, y + .32, .28, .44, 9, 11, ["#a5b47d", "#879763", "#788756"]);
    b(x + .62, y + .18, .2, .1, 11, 19, ["#e9b65e", "#cf9a47", "#b8873d"]);
  },
  chair(pen, x, y) {
    const b = pen.block;
    b(x + .18, y + .26, .64, .56, 0, 9, terracotta);
    b(x + .18, y + .16, .64, .16, 9, 21, terracotta);
    b(x + .14, y + .24, .1, .58, 9, 14, terracotta);
    b(x + .76, y + .24, .1, .58, 9, 14, terracotta);
  },
  beanbag(pen, x, y) { drawings.chair(pen, x, y); },
  fridge(pen, x, y) {
    const b = pen.block;
    b(x + .18, y + .06, .64, .5, 0, 42, ["#f3ecd8", "#ddd3bb", "#c8bea6"]);
    b(x + .18, y + .555, .64, .01, 27, 27.6, ["#b7ab92", "#b7ab92", "#b7ab92"]);
    b(x + .7, y + .56, .05, .02, 30, 38, ["#9a8f7a", "#9a8f7a", "#857a66"]);
    b(x + .3, y + .2, .1, .1, 42, 45, ["#e2735c", "#c75d48", "#b0503d"]);
  },
  cupboard(pen, x, y) {
    const b = pen.block;
    b(x + .12, y + .05, .76, .45, 0, 36, wood);
    b(x + .1, y + .03, .8, .49, 36, 38, light);
    b(x + .49, y + .5, .02, .01, 4, 33, ["#6e4a31", "#6e4a31", "#6e4a31"]);
    b(x + .2, y + .2, .14, .14, 38, 44, ["#e8d9b5", "#cdbd98", "#b9a985"]);
  },
  counter(pen, x, y) {
    const b = pen.block;
    b(x + .08, y + .1, .84, .5, 0, 18, wood);
    b(x + .06, y + .08, .88, .54, 18, 20, light);
    ["#d1664e", "#e8b35c", "#8fae5d"].forEach((c, i) => b(x + .14 + i * .26, y + .2, .18, .26, 20, 26, [c, "#a97952", "#966e4e"]));
  },
  stall(pen, x, y) {
    const b = pen.block;
    b(x + .08, y + .15, .84, .55, 0, 16, wood);
    ["#d1664e", "#e8b35c", "#8fae5d"].forEach((c, i) => b(x + .14 + i * .25, y + .22, .2, .35, 16, 21, [c, "#a97952", "#966e4e"]));
    b(x + .08, y + .12, .05, .05, 0, 40, wood); b(x + .87, y + .12, .05, .05, 0, 40, wood);
    for (let i = 0; i < 5; i++) b(x + .05 + i * .18, y + .05, .18, .7, 40, 43, [i % 2 ? "#f6ecd2" : "#c4553f", "#d9c9a8", "#8c3e30"]);
  },
  swing(pen, x, y) {
    const b = pen.block;
    b(x + .05, y + .4, .06, .06, 0, 40, wood); b(x + .89, y + .4, .06, .06, 0, 40, wood);
    b(x + .05, y + .4, .9, .06, 40, 43, wood);
    b(x + .35, y + .37, .3, .12, 10, 12, terracotta);
  },
  sandbox(pen, x, y) {
    const b = pen.block;
    b(x + .05, y + .05, .9, .9, 0, 4, wood);
    b(x + .12, y + .12, .76, .76, 4, 4.5, ["#f0dca3", "#d8c084", "#c7ae73"]);
    b(x + .55, y + .3, .14, .14, 4.5, 8, ["#d1664e", "#b8513c", "#a24632"]);
  },
  bench(pen, x, y) {
    const b = pen.block;
    b(x + .14, y + .3, .06, .4, 0, 8, ["#6e5a4a", "#5a4a3d", "#4c3f34"]);
    b(x + .8, y + .3, .06, .4, 0, 8, ["#6e5a4a", "#5a4a3d", "#4c3f34"]);
    for (let i = 0; i < 3; i++) b(x + .1, y + .3 + i * .14, .8, .11, 8, 10, light);
    b(x + .1, y + .24, .8, .06, 10, 20, light);
  },
};

export function paintFurniture(pen, kind, x, y) {
  if (!picture(pen, kind, x, y)) (drawings[kind] || drawings.cupboard)(pen, x, y);
}

// Blocked tiles without a spot: a bookcase indoors, a tree outdoors.
export function paintBlocked(pen, setting, x, y) {
  const b = pen.block;
  if (setting === "outdoor") {
    if (picture(pen, "tree", x, y)) return;
    b(x + .43, y + .43, .14, .14, 0, 26, ["#8a6242", "#76523a", "#634430"]);
    leaves(pen, x + .5, y + .5, 44, 22, ["#6f9a4c", "#5f8a42", "#86ad5a", "#a9c878"]);
    return;
  }
  if (setting === "kitchen") { drawings.counter(pen, x, y); return; }
  if (picture(pen, "plant", x, y)) return;
  b(x + .1, y + .06, .8, .4, 0, 40, wood);
  b(x + .1, y + .06, .8, .4, 40, 42, light);
  const books = ["#c9694e", "#6f8a9c", "#e0b25d", "#8fa06a", "#a8576a", "#f1e4c4"];
  for (const shelf of [6, 19, 31]) {
    for (let i = 0; i < 6; i++) b(x + .14 + i * .12, y + .38, .1, .08, shelf, shelf + 7 + (i * 7) % 3, [books[(i + shelf) % 6], books[(i + shelf) % 6], "#5a4030"]);
  }
}

export function plant(pen, x, y) {
  if (picture(pen, "plant", x - .5, y - .5)) return;
  pen.block(x - .12, y - .12, .24, .24, 0, 9, terracotta);
  leaves(pen, x, y, 18, 8, ["#6f9a4c", "#5f8a42", "#86ad5a", "#a9c878"]);
}

export function lamp(pen, x, y) {
  if (picture(pen, "lamp", x - .5, y - .5)) { pen.light(x, y, 36, 70); return; }
  pen.block(x - .1, y - .1, .2, .2, 0, 2, ["#6e5a4a", "#5a4a3d", "#4c3f34"]);
  pen.block(x - .02, y - .02, .04, .04, 2, 30, ["#6e5a4a", "#5a4a3d", "#4c3f34"]);
  pen.block(x - .13, y - .13, .26, .26, 30, 38, ["#f6dfa6", "#ecc87e", "#d9b26a"]);
  pen.light(x, y, 34, 70);
}

// A flat rug in the middle of a living room or bedroom.
export function rug(pen, left, top, right, bottom) {
  const f = (color, inset) => pen.face(color, [
    pen.point(left + inset, top + inset, -.2), pen.point(right - inset, top + inset, -.2),
    pen.point(right - inset, bottom - inset, -.2), pen.point(left + inset, bottom - inset, -.2)]);
  if (picture(pen, "rug", (left + right) / 2 - .5, (top + bottom) / 2 - .5)) return;
  f("#a9533d", 0); f("#e3b66b", .1); f("#b9614a", .17); f("#d98f5f", .35);
}

// Drawn over a sleeping inhabitant who has no lying-down picture.
export function blanket(pen, x, y) {
  pen.block(x + .07, y + .36, .86, .6, 10, 14, quilt);
  pen.block(x + .07, y + .55, .86, .07, 14, 14.4, ["#f0c27a", "#d9a75e", "#c99550"]);
}
