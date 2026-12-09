import { drawRoom, resetCanvas, sprite } from "./scene.js";

// Origins on the presentation grid. The simulation owns every local tile and door.
const origins = new Map(Object.entries({
  noord_slaapkamer: [-6,-5], noord_woonkamer: [0,-7], noord_keuken: [7,-7],
  cafe: [-7,0], plein: [0,0], winkel: [7,0],
  zuid_keuken: [-7,7], zuid_woonkamer: [0,7], zuid_slaapkamer: [7,7]
}));
const key = (x,y) => x + "," + y;
const iso = (x,y) => [(x-y)*32, (x+y)*16];

function doorCenter(room, neighbor) {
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

export function neighborhood(rooms) {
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
      const path = street(doorCenter(room,destination), doorCenter(neighbor,room.id),
        occupied, [-8,-8,12,12]);
      if (!path) return;
      streets.push(path);
      links.set(room.id+"/"+destination,path);
      links.set(destination+"/"+room.id,[...path].reverse());
      for (const [x,y] of path) corners.push(iso(x+.5,y+.5));
    }
  }
  const xs = corners.map(p => p[0]), ys = corners.map(p => p[1]);
  return {streets, links, left:Math.min(...xs)-24, right:Math.max(...xs)+24,
    top:Math.min(...ys)-48, bottom:Math.max(...ys)+52};
}

export function paintNeighborhood(canvas, layout, rooms, poses, selected) {
  const ctx = resetCanvas(canvas), width = canvas.clientWidth, height = canvas.clientHeight;
  const scale = Math.min((width-20)/(layout.right-layout.left), (height-24)/(layout.bottom-layout.top));
  const ox = (width-(layout.right+layout.left)*scale)/2;
  const oy = (height-(layout.bottom+layout.top)*scale)/2;
  function screen(x,y) {
    const [u,v] = iso(x,y);
    return [ox+u*scale,oy+v*scale];
  }
  // A continuous plot for each house keeps its three cutaway rooms together.
  for (const [left,top,right,bottom,fill] of [
    [-6.25,-7.3,12.25,-1.65,"#c6d7bd"], [-7.25,6.65,12.25,12.3,"#d1d7be"]
  ]) {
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
  const anchors = [], labels = [];
  for (const room of rooms) {
    const [x,y] = origins.get(room.id), [u,v] = screen(x,y);
    anchors.push(...drawRoom(ctx,room,poses.filter(p => p.room === room.id && !p.crossing),
      selected,u,v,scale));
    const [lx,ly] = screen(x+room.width/2,y+room.height/2);
    labels.push({room, x:lx, y:ly+(room.width+room.height)*8*scale+6});
  }
  for (const actor of poses.filter(p => p.crossing)) {
    const {to, fraction} = actor.crossing;
    const path = layout.links.get(actor.room+"/"+to);
    const at = fraction*(path.length-1), i = Math.floor(at), part = at-i;
    const a = path[i], b = path[Math.min(i+1,path.length-1)];
    const [x,y] = screen(a[0]+(b[0]-a[0])*part+.5,a[1]+(b[1]-a[1])*part+.5);
    sprite(ctx,actor.id,x,y,scale,Math.round(Math.sin(at*Math.PI)));
    anchors.push({id:actor.id,x,y,scale});
  }
  return {anchors,labels};
}
