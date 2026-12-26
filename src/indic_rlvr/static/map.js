// Coordinates come only from the demo's street grid. The Python library uses no pixels.
const ink = "#193c42";
const escapeText = s => String(s).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");

function tree(x,y,r) {
  return `<g transform="translate(${x} ${y})">
    <ellipse cy="6" rx="${r+2}" ry="${r}" fill="#738e6650"/>
    <circle r="${r}" fill="#599466" stroke="#4a805e" stroke-width="1.6"/>
    <circle cx="-2" cy="-3" r="${r*.8}" fill="#86b66d"/>
    <circle cx="-4" cy="-5" r="${r*.43}" fill="#a3cc79"/>
  </g>`;
}

function house(x,y,color) {
  return `<g transform="translate(${x} ${y})">
    <rect x="-28" y="-15" width="62" height="48" rx="5" fill="#465c4926"/>
    <rect x="-29" y="-17" width="58" height="43" rx="3" fill="#f6e1af" stroke="#ac926d"/>
    <path d="M-21 15h10v9h-10zM12 15h10v9h-10zM-5 13h11v13H-5z" fill="#46616b"/>
    <rect x="-31" y="-24" width="62" height="36" rx="3" fill="${color}" stroke="#865742" stroke-width="1.2"/>
    <path d="M-30-23L-18-6H18L30-23" fill="#fff3ca" opacity=".35"/>
    <path d="M-30 11L-18-6H18L30 11" fill="#422000" opacity=".12"/>
    <path d="M-18-6H18" stroke="#764d39" stroke-width="2"/>
  </g>`;
}

function block(x,y,n) {
  const colors = ["#d77e52","#e4ae60","#76aaa0","#c97760","#b49977"];
  let scene = `<rect x="-88" y="-62" width="176" height="124" rx="19" fill="#c6d8a7" stroke="#b0c995" stroke-width="2"/>`;
  scene += `<path d="M-84 0H86M0-62V62" stroke="#eadbb0" stroke-width="11"/>`;
  if (n%3===0) {
    scene += `<rect x="-74" y="-46" width="75" height="92" rx="30" fill="#9bcbd0" stroke="#e9dfb8" stroke-width="5"/>
    <path d="M-61 16h27m-12-25h27m-39-11h11" stroke="#d6efdf" stroke-width="3" stroke-linecap="round"/>`;
  } else {
    scene += house(-43,-29,colors[n%5])+house(-43,27,colors[(n+1)%5]);
  }
  scene += house(41,-28,colors[(n+2)%5]);
  scene += tree(32,29,16)+tree(59,39,12)+tree(-76,10,10)+tree(5,-51,11);
  return `<g transform="translate(${x} ${y})">${scene}</g>`;
}

function courier() {
  return `<g transform="translate(0 -6)">
   <ellipse cy="14" rx="32" ry="12" fill="#17303633"/>
   <circle r="31" fill="#ffefb6" stroke="white" stroke-width="4"/>
   <g stroke="${ink}" stroke-width="2.4" stroke-linejoin="round">
    <circle cx="-16" cy="15" r="7" fill="#fff"/><circle cx="16" cy="15" r="7" fill="#fff"/>
    <path d="M-25 11Q-23-3-10 0L3 7H11L14-5L20-6L23 10Z" fill="#df5f31"/>
    <rect x="-25" y="-13" width="15" height="14" rx="2" fill="#e5a74b"/>
    <path d="M-7 2V-8Q-5-15 4-11L10-6L14-7L15-3L6-2L4 3Z" fill="#2a7771"/>
    <circle cx="0" cy="-18" r="8" fill="#be7048"/>
    <path d="M-10-17Q-10-29 0-29Q9-29 10-21L13-19L-3-18V-14H-8Z" fill="#f9af33"/>
   </g></g>`;
}

function drawMap(data, inspect=-1) {
  const places = Object.fromEntries(data.places.map(p=>[p.id,p]));
  const center = places[data.location];
  const person = data.knowledge?.[inspect];
  const review = data.done;
  const maxX = Math.max(...data.places.map(p=>p.x));
  const maxY = Math.max(...data.places.map(p=>p.y));
  const x = p => review ? 75 + (p.x/maxX)*610 : 380+(p.x-center.x)*239;
  const y = p => review ? 56 + (p.y/maxY)*398 : 255+(p.y-center.y)*183;
  let svg = `<svg viewBox="0 0 760 510" preserveAspectRatio="xMidYMid meet" xmlns="http://www.w3.org/2000/svg">
    <defs><pattern id="grass" width="18" height="18" patternUnits="userSpaceOnUse"><circle cx="8" cy="8" r="1" fill="#73945c40"/></pattern></defs>
    <rect x="-800" y="-800" width="2360" height="2110" fill="url(#grass)"/>`;
  if (!review) {
    for(let i=-2;i<=1;i++) for(let j=-2;j<=1;j++) {
      const n = Math.abs(17*(i+center.x)+7*(j+center.y)+data.seed);
      svg += block(380+(i+.5)*239,255+(j+.5)*183,n);
    }
  }
  function line(a,b,color,width,dash="") {
    const from=places[a],to=places[b];
    return `<line x1="${x(from)}" y1="${y(from)}" x2="${x(to)}" y2="${y(to)}" stroke="${color}" stroke-width="${width}" stroke-dasharray="${dash}" stroke-linecap="round"/>`;
  }
  for(const [color,width,dash] of [["#cbb898",55,""],["#faebcf",50,""],["#b69f79",2,"9 12"]]) {
    for(const [a,b] of data.roads) svg+=line(a,b,color,review?width/4:width,dash);
  }
  if(review) {
    for (let i=1;i<data.trail.length;i++) svg+=line(data.trail[i-1],data.trail[i],"#dd6944",8);
    for (let i=1;i<data.best.length;i++) svg+=line(data.best[i-1],data.best[i],"#16558a",4,"6 7");
    for (const [a,b] of person?.roads || []) svg+=line(a,b,"#278b59",4);
  }
  for(const p of data.places) {
    const me = p.id===center.id;
    const active = !review && data.exits.includes(p.id);
    const clickable = active ? `class="destination" data-node="${p.id}"` : "";
    svg += `<g transform="translate(${x(p)} ${y(p)})" ${clickable}>`;
    if (review) {
      const color = p.id===data.goal ? "#ae4329" : person?.known.includes(p.id) ? "#16744a" : ink;
      const font = maxX>6 ? 10 : 13;
      svg += `<circle r="11" fill="${color}" stroke="#fff" stroke-width="3"/><text text-anchor="middle" y="27" fill="${ink}" font-weight="bold" font-size="${font}" stroke="#f5f3df" stroke-width="3" paint-order="stroke">${escapeText(p.name)}</text>`;
    } else if(me || active) {
      const w = Math.max(108,p.name.length*9.2+24);
      svg += me ? courier() : `<circle r="14" fill="#2479a5" stroke="#fff" stroke-width="4"/><circle r="4" fill="#fff"/>`;
      const top = me?29:17;
      svg += `<rect class="sign" x="${-w/2}" y="${top}" rx="9" width="${w}" height="34" fill="${me?ink:"#fffef5"}" stroke="${ink}" stroke-width="1.5"/>
      <text x="0" y="${top+23}" font-weight="700" font-size="17" text-anchor="middle" fill="${me?"white":ink}">${escapeText(p.name)}</text>`;
      if(me && data.people.length) {
        svg+=`<g transform="translate(49 -15)"><circle r="17" fill="#126457" stroke="white" stroke-width="2"/><circle cy="-4" r="4" fill="white"/><path d="M-8 8Q-7-4 0 1Q7-4 8 8Z" fill="white"/></g>`;
      }
    } else svg+=`<circle r="6" fill="${ink}"/>`;
    svg+="</g>";
  }
  document.getElementById("map").innerHTML=svg+"</svg>";
}
