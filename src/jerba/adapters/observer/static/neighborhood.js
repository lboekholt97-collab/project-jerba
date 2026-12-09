import { PERSON, figure } from "./figures.js";
import { drawRoom, nightfall, resetCanvas } from "./scene.js";

// Fallback origins for the M2c demo, whose configuration has no map positions.
// The simulation owns every local tile and door.
const legacyOrigins = new Map(Object.entries({
  noord_slaapkamer: [-6,-5], noord_woonkamer: [0,-7], noord_keuken: [7,-7],
  cafe: [-7,0], plein: [0,0], winkel: [7,0],
  zuid_keuken: [-7,7], zuid_woonkamer: [0,7], zuid_slaapkamer: [7,7]
}));
const key = (x,y) => x + "," + y;
const iso = (x,y) => [(x-y)*32, (x+y)*16];

function doorCenter(origins, room, neighbor) {
  const [x,y] = origins.get(room.id), door = room.doorways[neighbor];
  return [x+door.x, y+door.y];
}

// Join the two real doors through unoccupied display tiles. Searching both
// directions independently could produce two different paths for the same street.
function street(start, end, occupied, limits) {
  const queue = [start], parents = new Map([[key(...start), null]]);
  const [left, top, right, bottom] = limits;
  for (let i=0; i<queue.length; i++) {
    const [x,y] = queue[i];
    if (x === end[0] && y === end[1]) {
      const path = [];
      for (let at=end; at; at=parents.get(key(...at))) path.push(at);
      return path.reverse();
    }
    for (const [nx,ny] of [[x+1,y],[x,y-1],[x-1,y],[x,y+1]]) {
      const id = key(nx,ny);
      if (nx<left || ny<top || nx>right || ny>bottom || parents.has(id)) continue;
      if (occupied.has(id) && !(nx === end[0] && ny === end[1])) continue;
      parents.set(id, queue[i]);
      queue.push([nx,ny]);
    }
  }
}

// A world whose rooms all carry a map origin (ADR 0012): the outdoor room is the base,
// buildings stand on its blocked tiles and paired doors touch, so a link is one step.
function configured(rooms) {
  const origins = new Map(rooms.map(r => [r.id, [r.map.x, r.map.y]]));
  const corners = [], links = new Map();
  for (const room of rooms) {
    const [x,y] = origins.get(room.id);
    for (const dx of [0,room.width]) for (const dy of [0,room.height]) corners.push(iso(x+dx,y+dy));
    for (const destination of Object.keys(room.doorways)) {
      const neighbor = rooms.find(r => r.id === destination);
      if (!neighbor?.doorways[room.id]) return;
      links.set(room.id+"/"+destination,
        [doorCenter(origins,room,destination), doorCenter(origins,neighbor,room.id)]);
    }
  }
  // The largest room at the origin is the ground everything else stands on.
  const base = rooms.filter(r => r.map.x === 0 && r.map.y === 0)
    .sort((a,b) => b.width*b.height - a.width*a.height)[0];
  const xs = corners.map(p => p[0]), ys = corners.map(p => p[1]);
  return {origins, base: base?.id, streets: [], links, plots: [],
    left:Math.min(...xs)-24, right:Math.max(...xs)+24, top:Math.min(...ys)-48, bottom:Math.max(...ys)+52};
}

export function neighborhood(rooms) {
  if (rooms.length && rooms.every(r => r.map)) return configured(rooms);
  const origins = legacyOrigins;
  if (rooms.length !== origins.size || rooms.some(r => !origins.has(r.id))) return;
  const occupied = new Set(), corners = [], links = new Map(), streets = [];
  for (const room of rooms) {
    const [x,y] = origins.get(room.id);
    if (room.width > 5 || room.height > 5) return;
    for (let dx=0; dx<room.width; dx++) {
      for (let dy=0; dy<room.height; dy++) occupied.add(key(x+dx,y+dy));
    }
    for (const dx of [0,room.width]) {
      for (const dy of [0,room.height]) corners.push(iso(x+dx,y+dy));
    }
  }
  for (const room of rooms) {
    for (const destination of Object.keys(room.doorways)) {
      const neighbor = rooms.find(r => r.id === destination);
      if (!neighbor?.doorways[room.id]) return;
      if (room.id >= destination) continue;
      const path = street(doorCenter(origins,room,destination), doorCenter(origins,neighbor,room.id),
        occupied, [-8,-8,12,12]);
      if (!path) return;
      streets.push(path);
      links.set(room.id+"/"+destination,path);
      links.set(destination+"/"+room.id,[...path].reverse());
      for (const [x,y] of path) corners.push(iso(x+.5,y+.5));
    }
  }
  const xs = corners.map(p => p[0]), ys = corners.map(p => p[1]);
  // A continuous plot for each house keeps its three cutaway rooms together.
  const plots = [[-6.25,-7.3,12.25,-1.65,"#c6d7bd"], [-7.25,6.65,12.25,12.3,"#d1d7be"]];
  return {origins, streets, links, plots, left:Math.min(...xs)-24, right:Math.max(...xs)+24,
    top:Math.min(...ys)-48, bottom:Math.max(...ys)+52};
}

// view = {camera: {zoom, x, y}, night, secrets, occupied}; the camera zooms the
// fitted map around the centre of the canvas and pans in CSS pixels.
export function paintNeighborhood(canvas, layout, rooms, poses, selected, view = {}) {
  const ctx = resetCanvas(canvas), width = canvas.clientWidth, height = canvas.clientHeight;
  const camera = view.camera || {zoom: 1, x: 0, y: 0}, lights = [];
  const fit = Math.min((width-20)/(layout.right-layout.left), (height-24)/(layout.bottom-layout.top));
  const scale = fit * camera.zoom;
  const ox = width/2 + camera.x - (layout.right+layout.left)/2*scale;
  const oy = height/2 + camera.y - (layout.bottom+layout.top)/2*scale;
  const options = room => ({lights, night: view.night || 0, secrets: view.secrets,
    occupied: view.occupied?.has(room.id)});
  function screen(x,y) {
    const [u,v] = iso(x,y);
    return [ox+u*scale,oy+v*scale];
  }
  for (const [left,top,right,bottom,fill] of layout.plots) {
    ctx.beginPath();
    ctx.moveTo(...screen(left,top));
    for (const corner of [[right,top],[right,bottom],[left,bottom]]) ctx.lineTo(...screen(...corner));
    ctx.closePath();
    ctx.fillStyle = fill; ctx.fill();
    ctx.strokeStyle = "#b0c1a6"; ctx.lineWidth = scale; ctx.stroke();
  }
  ctx.lineJoin = "round";
  ctx.lineCap = "round";
  for (const [thickness,color] of [[22,"#abb69b"],[17,"#eddec2"]]) {
    ctx.strokeStyle = color; ctx.lineWidth = thickness*scale;
    for (const path of layout.streets) {
      ctx.beginPath();
      path.forEach(([x,y],i) => {
        const [u,v] = screen(x+.5,y+.5);
        if (i) ctx.lineTo(u,v); else ctx.moveTo(u,v);
      });
      ctx.stroke();
    }
  }
  const anchors = [], labels = [], origins = layout.origins;
  const standing = id => poses.filter(p => p.room === id && !p.crossing);
  const label = room => {
    const [x,y] = origins.get(room.id);
    const [lx,ly] = screen(x+room.width/2,y+room.height/2);
    // Configured maps pack buildings tightly: label the centre, not below the room.
    labels.push({room, x:lx, y:layout.base ? ly-6 : ly+(room.width+room.height)*8*scale+6});
  };
  const base = rooms.find(r => r.id === layout.base);
  const buildings = rooms.filter(r => r !== base)
    .sort((a,b) => origins.get(a.id)[0]+origins.get(a.id)[1] - origins.get(b.id)[0]-origins.get(b.id)[1]);
  if (base) {
    // Ground first, without the tiles under buildings; outdoor people are drawn
    // after the last building they stand in front of (south or east of it).
    const under = new Set();
    for (const r of buildings) {
      const [x,y] = origins.get(r.id);
      for (let dx=0; dx<r.width; dx++) for (let dy=0; dy<r.height; dy++) under.add((x+dx)+","+(y+dy));
    }
    const [u,v] = screen(0,0);
    drawRoom(ctx,base,[],selected,u,v,scale,{...options(base),skip:under,actors:false});
    const after = new Map(buildings.map((_,i) => [i,[]])), before = [];
    for (const p of standing(base.id)) {
      let last = -1;
      buildings.forEach((r,i) => {
        const [x,y] = origins.get(r.id);
        if (p.x >= x+r.width || p.y >= y+r.height) last = i;
      });
      (last < 0 ? before : after.get(last)).push(p);
    }
    anchors.push(...drawRoom(ctx,base,before,selected,u,v,scale,{skip:under,actorsOnly:true}));
    buildings.forEach((room,i) => {
      const [x,y] = origins.get(room.id), [bu,bv] = screen(x,y);
      anchors.push(...drawRoom(ctx,room,standing(room.id),selected,bu,bv,scale,options(room)));
      anchors.push(...drawRoom(ctx,base,after.get(i),selected,u,v,scale,{skip:under,actorsOnly:true}));
      label(room);
    });
    label(base);
  } else {
    for (const room of rooms) {
      const [x,y] = origins.get(room.id), [u,v] = screen(x,y);
      anchors.push(...drawRoom(ctx,room,standing(room.id),selected,u,v,scale,options(room)));
      label(room);
    }
  }
  for (const actor of poses.filter(p => p.crossing)) {
    const {to, fraction} = actor.crossing;
    const path = layout.links.get(actor.room+"/"+to);
    const at = fraction*(path.length-1), i = Math.floor(at), part = at-i;
    const a = path[i], b = path[Math.min(i+1,path.length-1)];
    const [x,y] = screen(a[0]+(b[0]-a[0])*part+.5,a[1]+(b[1]-a[1])*part+.5);
    ctx.save(); ctx.translate(x,y); ctx.scale(scale,scale);
    figure(ctx,{id:actor.id,pose:actor.pose,flip:actor.flip,stride:Math.round(Math.sin(at*Math.PI))},0,0);
    ctx.restore();
    anchors.push({id:actor.id,x,y,top:y-PERSON*scale,scale});
  }
  nightfall(ctx,width,height,view.night || 0,lights);
  return {anchors,labels};
}
