import { personPicture } from "./pictures.js";

// Figure height in world units; a floor tile is 64 wide and 32 deep.
export const PERSON = 40;
const DRAWN = PERSON / 25;  // the drawn fallback is 25 units tall

const outfits = [
  ["#7a8a4c", "#55602f", "#c98d63"], ["#b4643f", "#7d4128", "#efbf88"],
  ["#4f6a86", "#34475e", "#cb956c"], ["#a8576a", "#743b4a", "#ebba8d"],
  ["#8b6d9c", "#5f4b70", "#aa7658"]
];

export function hash(id) {
  let value = 0;
  for (const char of id) value = (value * 31 + char.codePointAt(0)) >>> 0;
  return (value ^ (value >>> 8)) >>> 0;
}

// The drawn fallback for inhabitants without pictures, feet at the origin.
function drawn(ctx, id, stride, back) {
  const [shirt, shade, skin] = outfits[hash(id) % outfits.length];
  const hair = ["#4a3426", "#7a5232", "#2f2a26", "#c49a5c", "#8c4f2e"][hash(id + "h") % 5];
  ctx.save();
  ctx.scale(DRAWN, DRAWN);
  function box(color, left, top, width, height) {
    ctx.fillStyle = color;
    ctx.fillRect(left, top, width, height);
  }
  box("#3a2c24", -5, -25, 10, 10);                  // outline of the head
  box(skin, -4, -23, 8, 8);
  box(hair, -5, -25, 10, 3);
  if (back) box(hair, -4, -22, 8, 6);
  else { box(hair, -5, -22, 2, 4); box("#3a2c24", -2, -20, 1, 1); box("#3a2c24", 1, -20, 1, 1); }
  box("#3f3a4a", -4, -8, 8, 4);                     // trousers
  box("#353041", -4, -5, 3, 5 - stride);
  box("#4a4456", 1, -5, 3, 5 + stride);
  box("#2b2320", -5, -1 - stride, 4, 2);            // shoes
  box("#2b2320", 1, -1 + stride, 5, 2);
  box(shade, -6, -15, 12, 8);
  box(shirt, -5, -15, 10, 7);
  if (!back) box(skin, -1, -15, 2, 2);
  box(shade, -7, -14, 2, 6); box(skin, -7, -8, 2, 2);
  box(shade, 5, -14, 2, 6); box(skin, 5, -8, 2, 2);
  ctx.restore();
}

function picture(id, pose) {
  const own = personPicture(id, pose);
  if (own) return {image: own, exact: true};
  const front = personPicture(id, "front") || personPicture(id, "back");
  return front ? {image: front, exact: false} : null;
}

// One inhabitant with the feet (or, lying down, the pillow end) at (x, y).
// look = {id, pose: front|back|sit|sleep, flip, stride}
export function figure(ctx, look, x, y) {
  const pose = look.pose || "front", stride = look.stride || 0;
  const found = picture(look.id, pose);
  ctx.save();
  ctx.translate(x, y);
  if (look.flip) ctx.scale(-1, 1);
  if (!found) {
    // Clip at the pillow or seat, then lift the neck or hips onto that line.
    if (pose === "sleep") {
      ctx.beginPath(); ctx.rect(-14, -70, 28, 66); ctx.clip();
      ctx.translate(0, 15 * DRAWN - 4);
    } else if (pose === "sit") {
      ctx.beginPath(); ctx.rect(-14, -70, 28, 61); ctx.clip();
      ctx.translate(0, 6 * DRAWN - 9);
    }
    drawn(ctx, look.id, pose === "sit" || pose === "sleep" ? 0 : stride, pose === "back");
    ctx.restore();
    return;
  }
  const {image, exact} = found;
  ctx.imageSmoothingEnabled = false;
  const w = image.naturalWidth, h = image.naturalHeight;
  if (pose === "sleep" && exact) {
    const width = 56, height = h * width / w;
    ctx.drawImage(image, -width / 2, -height + 4, width, height);
  } else if (pose === "sleep") {
    // Only the head shows above the blanket that the room draws next.
    const part = h * .3, height = PERSON * .3, width = w * PERSON / h;
    ctx.drawImage(image, 0, 0, w, part, -width / 2, -height - 4, width, height);
  } else if (pose === "sit" && !exact) {
    const part = h * .72, height = PERSON * .72, width = w * PERSON / h;
    ctx.drawImage(image, 0, 0, w, part, -width / 2, -height - 9, width, height);
  } else {
    const width = w * PERSON / h;
    ctx.drawImage(image, -width / 2, -PERSON + 2 - (stride ? 1 : 0), width, PERSON);
  }
  ctx.restore();
}

// Head and shoulders for the inspector and the resident list.
export function portrait(canvas, id) {
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.imageSmoothingEnabled = false;
  const own = personPicture(id, "portrait"), front = personPicture(id, "front");
  if (own || front) {
    const image = own || front, w = image.naturalWidth, h = own ? image.naturalHeight : image.naturalHeight * .42;
    const fit = Math.min(canvas.width / w, canvas.height / h);
    ctx.drawImage(image, 0, 0, w, h, (canvas.width - w * fit) / 2, canvas.height - h * fit, w * fit, h * fit);
    return;
  }
  // From the top of the head (-25) to the waist (-8) fills the canvas.
  const k = canvas.height / (18 * DRAWN);
  ctx.save();
  ctx.translate(canvas.width / 2, canvas.height + 7 * DRAWN * k);
  ctx.scale(k, k);
  drawn(ctx, id, 0, false);
  ctx.restore();
}
