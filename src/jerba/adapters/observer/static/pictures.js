// Pictures made by `jerba assets` (ADR 0013). Anything missing falls back to drawing.
let listing = {shared: {furniture: [], items: []}, inhabitants: {}};
const cache = new Map();
let changed = () => {};

export function onPictures(callback) { changed = callback; }

export async function loadPictures() {
  try {
    const response = await fetch("/api/assets", {signal: AbortSignal.timeout(5000)});
    if (response.ok) listing = await response.json();
  } catch { /* drawing fallback */ }
  changed();
}

function load(url) {
  let image = cache.get(url);
  if (!image) {
    image = new Image();
    image.onload = () => changed();
    image.src = url;
    cache.set(url, image);
  }
  return image.complete && image.naturalWidth ? image : null;
}

export function personPicture(id, pose) {
  const names = listing.inhabitants[id]?.sprites || [];
  return names.includes(pose) ? load(`/assets/inhabitants/${id}/sprites/${pose}.png`) : null;
}

export function furniturePicture(kind) {
  return listing.shared.furniture.includes(kind) ? load(`/assets/shared/furniture/${kind}.png`) : null;
}
