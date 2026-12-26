// Orthographic, depth-buffered canvas renderer. No URLs, libraries or GPU required.
const $ = id => document.getElementById(id);
const canvas = $('board'), ctx = canvas.getContext('2d');
const {sin, cos, PI, min, max, round, floor, hypot, ceil} = Math;
const T = 15, thickness = 1.6, textures = {};
let faces, vertices, labels, bounds, selected, ids, depth, frame;
let mode, yaw, pitch, zoom, panX, panY, ratio, W, H, request;

// Draw each board surface once at 15 px/mm, including actual routes and silk.
function texture(name, side) {
  const key = name + side;
  if (textures[key]) return textures[key];
  const b = scene.boards[name], c = document.createElement('canvas');
  c.width = T*b.w; c.height = T*b.h;
  const g = c.getContext('2d');
  g.setTransform(T,0,0,-T,0,c.height);
  g.fillStyle = side===1 ? '#11634f' : '#155747';
  g.fillRect(0,0,b.w,b.h);
  g.strokeStyle = '#29735b'; g.lineCap = 'round';
  for (const [layer,x,y,u,v,w] of b.lines) if (layer===side) {
    g.lineWidth=w; g.beginPath(); g.moveTo(x,y); g.lineTo(u,v); g.stroke();
  }
  function dot(x,y,r,color) {
    g.fillStyle=color; g.beginPath(); g.arc(x,y,r,0,PI*2); g.fill();
  }
  for (const [x,y] of b.via) {
    dot(x,y,.305,'#367761'); dot(x,y,.151,'#0f3d34');
  }
  if (side===1) {
    g.save();
    g.scale(1,-1); g.fillStyle='#e7f4eb'; g.textBaseline='middle';
    for (const [s,x,y,h,origin] of b.silk) {
      g.textAlign = origin==='C'?'center':'left';
      g.font = 'bold ' + h*.031 + 'px Arial';
      g.fillText(s,x,-y);
    }
    g.restore();
    // Short contact shadows from each model footprint.
    g.shadowBlur=T*.32; g.shadowColor='#031a16af';
    for (const [model,x,y,angle] of b.parts) {
      const solid = scene.models[model][0];
      g.save(); g.translate(x+.12,y-.16); g.rotate(angle*PI/180);
      g.beginPath();
      for (let i=4;i<solid.length;i+=3) g.lineTo(solid[i],solid[i+1]);
      g.closePath(); g.fillStyle='#113e34'; g.fill(); g.restore();
    }
    g.shadowBlur=0; g.shadowColor='transparent';
  }
  for (const [x,y,w,h,d,oval] of b.pads) if (side===1 || d) {
    g.fillStyle='#e3b865';
    if (oval) {
      g.beginPath(); g.ellipse(x,y,w/2,h/2,0,0,2*PI); g.fill();
    } else g.fillRect(x-w/2,y-h/2,w,h);
  }
  g.globalCompositeOperation='destination-out';
  for (const [x,y] of b.holes) dot(x,y,1.6,'black');
  for (const [x,y,d] of b.drill) dot(x,y,d/2,'black');
  for (const [x,y,,,d] of b.pads) if (d) dot(x,y,d/2,'black');
  return textures[key] = {w:c.width,h:c.height,rgba:new Uint32Array(g.getImageData(0,0,c.width,c.height).data.buffer)};
}

function point(x,y,z) {
  const p = {x,y,z,u:0,v:0,d:0};
  vertices.push(p);
  return p;
}
function face(loop,color,id=0,tex=null) {
  const [a,b,c] = loop;
  const u=b.x-a.x, v=b.y-a.y, w=b.z-a.z;
  const x=c.x-b.x, y=c.y-b.y, z=c.z-b.z;
  const i=v*z-w*y, j=w*x-u*z, k=u*y-v*x, m=hypot(i,j,k);
  if (m) faces.push({loop,color,id,tex,nx:i/m,ny:j/m,nz:k/m});
}
function walls(low,high,color,id=0) {
  for (let i=0;i<low.length;i++) {
    const j=(i+1)%low.length;
    face([low[i],low[j],high[j],high[i]],color,id);
  }
}
function assembly(name, offset=0) {
  const base=0, start=vertices.length;
  const b=scene.boards[name], w=b.w, h=b.h, outline=[];
  function edge(xy,col) {
    const lo=xy.map(([x,y])=>point(x,y,base-thickness));
    const hi=xy.map(([x,y])=>point(x,y,base));
    walls(lo,hi,col);
    return [lo,hi];
  }
  for (const [x,y,t] of [[w-2,h-2,0],[2,h-2,1],[2,2,2],[w-2,2,3]]) {
    for (let j=0;j<=6;j++) {
      const a=(t+j/6)*PI/2;
      outline.push([x+2*cos(a),y+2*sin(a)]);
    }
  }
  const [lo,hi]=edge(outline,0x987c49);
  face(hi,0,0,{...texture(name,1),offset});
  face(lo.reverse(),0,0,{...texture(name,2),offset});
  function hole(x,y,r,col) {
    edge(Array.from({length:24},(_,i)=>[x+r*cos(-i*PI/12),y+r*sin(-i*PI/12)]),col);
  }
  for (const [x,y] of b.holes) hole(x,y,1.6,0x836e45);
  for (const [x,y,d] of b.drill) hole(x,y,d/2,0x836e45);
  for (const [x,y,,,d] of b.pads) if (d) hole(x,y,d/2,0xd5a452);

  for (const [model,x,y,angle,ref,value,height] of b.parts) {
    const id=labels.push(name+' / '+ref+'   '+value+'  ·  板面以上约 '+height+' mm')-1;
    const a=cos(angle*PI/180), bsin=sin(angle*PI/180);
    const at=(i,j,k)=>point(x+a*i-bsin*j, y+bsin*i+a*j,base+k);
    for (const solid of scene.models[model]) {
      const [color,dx,dy,dz]=solid, bottom=[],top=[];
      for (let i=4;i<solid.length;i+=3) {
        const u=solid[i],v=solid[i+1],z=solid[i+2];
        bottom.push(at(u,v,z)); top.push(at(u+dx,v+dy,z+dz));
      }
      walls(bottom,top,color,id);
      face(top,color,id); face(bottom.reverse(),color,id);
    }
  }
  for (let i=start;i<vertices.length;i++) vertices[i].x+=offset;
}

// A wiring illustration. Geometry is deliberately independent of the electrical length budget.
function harness(offset) {
  const j1 = name=>scene.boards[name].parts.find(p=>p[4]==='J1');
  const [,a,y]=j1('Core'), [,dx,dy]=j1('Dock'), b=dx+offset;
  for (const [x,v] of [[a,y],[b,dy]]) {
    const box=z=>[[-6.6,-2.5],[6.6,-2.5],[6.6,1.8],[-6.6,1.8]].map(([u,w])=>point(x+u,v+w,z));
    const lo=box(5.6),hi=box(12.1), id=labels.push('XHP-5 · 2.50 mm · 1 对 1 压接')-1;
    walls(lo,hi,0xfff2d7,id); face(hi,0xfff2d7,id);
  }
  const colors=[0xf14a38,0x343c49,0x27b6e8,0x343c49,0xeeb83a];
  const names=['5 V · Dock → Core','GND','TX · Core → Dock','GND','RX · Dock → Core'];
  for (let k=0;k<5;k++) {
    const shift=(k-2)*2.5, id=labels.push('J1 ↔ J1  /  '+(k+1)+' 脚  /  '+names[k])-1;
    let last;
    for (let j=0;j<=56;j++) {
      const t=j/56, q=t*PI;
      const x=a+shift+(b-a)*(.5-.5*cos(q)), v=y+(dy-y)*t-(21+shift*.7)*sin(q)**2;
      const z=12+14*sin(q);
      const ux=(b-a)*.5*sin(q), uz=14*cos(q), m=hypot(ux,uz);
      const ring=Array.from({length:8},(_,i)=>{
        const u=.74*cos(i*PI/4), r=.74*sin(i*PI/4);
        return point(x+u*uz/m,v+r,z-u*ux/m);
      });
      if (last) walls(last,ring,colors[k],id);
      last=ring;
    }
  }
}

function load(name) {
  mode=name; faces=[]; vertices=[]; selected=0;
  labels=['单击器件查看位号和型号'];
  const b=scene.boards[name==='Both'?'Dock':name];
  const together=name==='Both', offset=together?scene.boards.Core.w+16:0;
  bounds={w:b.w+offset,h:b.h,z:together?10:0};
  if (name!=='Core') assembly('Dock',offset);
  if (name!=='Dock') assembly('Core');
  const count=labels.length-1;
  if (together) harness(offset);
  $('info').textContent=labels[0];
  $('stats').textContent=(together?'JST-XH 5P  ·  双板各':b.w+' × '+b.h+' mm  ·  ')+
    b.layers+' 层  ·  '+count+' 个器件';
  for (const e of document.querySelectorAll('[data-board]'))
    e.setAttribute('aria-pressed',e.dataset.board===mode);
  preset(together?'top':'iso');
}

const views={iso:[-.51,.91],top:[0,PI/2],side:[0,0],bottom:[0,-PI/2]};
function preset(v) {
  [yaw,pitch]=views[v];
  zoom=1; panX=panY=0;
  draw();
}
function draw() {
  if (!request) request=requestAnimationFrame(render);
}

function render() {
  request=0;
  const cw=canvas.clientWidth,ch=canvas.clientHeight;
  if (!cw || !ch) return;
  ratio=min(pointers.size?1:2, Math.sqrt(3500000/(cw*ch)));
  W=round(cw*ratio); H=round(ch*ratio);
  if (!frame || W!==canvas.width || H!==canvas.height) {
    canvas.width=W; canvas.height=H;
    frame=ctx.createImageData(W,H);
    ids=new Uint16Array(W*H); depth=new Float32Array(W*H);
  }
  const pixels=new Uint32Array(frame.data.buffer);
  pixels.fill(0); ids.fill(0); depth.fill(-Infinity);
  const A=cos(yaw), B=sin(yaw), C=cos(pitch), S=sin(pitch);
  const {w,h,z}=bounds, wide=Math.abs(A)*w+Math.abs(B)*h;
  const tall=Math.abs(S)*(Math.abs(B)*w+Math.abs(A)*(h+(mode==='Both'?42:0)))+Math.abs(C)*(21+z*2);
  const scale=.92*zoom*min(W/wide,H/tall);
  const ox=W*.5+ratio*panX, oy=H*.5+ratio*panY;
  for (const p of vertices) {
    const x=p.x-w*.5, y=p.y-h*.5, q=B*x+A*y;
    p.u=ox+scale*(x*A-y*B);
    p.v=oy-scale*(q*S+(p.z-z)*C);
    p.d=(p.z-z)*S-q*C;
  }
  const intersections=[], distances=[];
  for (const f of faces) {
    const {nx,ny,nz,tex,loop,color,id}=f;
    const facing=S*nz-C*(B*nx+A*ny);
    if (facing<=1e-7) continue;
    let xMin=W,xMax=0,yMin=H,yMax=0;
    for (const p of loop) {
      xMin=min(xMin,p.u); xMax=max(xMax,p.u);
      yMin=min(yMin,p.v); yMax=max(yMax,p.v);
    }
    if (xMin>W || xMax<0 || yMin>H || yMax<0) continue;
    const light=.55+.38*max(0,-.39*nx-.32*ny+.86*nz)+.17*facing;
    const channel=v=>min(255,round((v&255)*light+3));
    const r=channel(color>>16),g=channel(color>>8),b=channel(color);
    const ink=selected===id && id ? 0xff309bff : 0xff000000|(b<<16)|(g<<8)|r;
    const du=tex?T*A/scale:0, dv=tex?T*B/scale:0;
    // Even-odd span fill handles the concave sections of gull-wing leads.
    for (let y=max(0,ceil(yMin-.5));y<min(H,yMax-.5);y++) {
      const line=y+.5;
      let count=0,a=loop[loop.length-1];
      for (const p of loop) {
        if ((p.v>line)!==(a.v>line)) {
          const t=(line-a.v)/(p.v-a.v), x=a.u+t*(p.u-a.u);
          let i=count++;
          while (i>0 && intersections[i-1]>x) {
            distances[i]=distances[i-1]; intersections[i]=intersections[i-1]; i--;
          }
          distances[i]=a.d+t*(p.d-a.d); intersections[i]=x;
        }
        a=p;
      }
      for (let j=0;j<count;j+=2) {
        const left=intersections[j], right=intersections[j+1];
        const x=max(0,ceil(left-.5)), end=min(W,ceil(right-.5));
        if (end<=x) continue;
        const dd=(distances[j+1]-distances[j])/(right-left);
        let d=distances[j]+(x+.5-left)*dd, u,v;
        if (tex) {
          const q=((oy-line)/scale-(loop[0].z-z)*C)/S, dx=(x+.5-ox)/scale;
          u=(w*.5+A*dx+B*q-tex.offset)*T; v=(h*.5+B*dx-A*q)*T;
        }
        for (let k=y*W+x, stop=y*W+end;k<stop;k++,d+=dd) {
          let rgba=ink;
          if (tex) {
            rgba=tex.rgba[floor(v)*tex.w+floor(u)]; u+=du; v+=dv;
            if (!(rgba>>>24)) continue;
          }
          if (d>=depth[k]) {pixels[k]=rgba; depth[k]=d; ids[k]=id;}
        }
      }
    }
  }
  ctx.putImageData(frame,0,0);
  $('percent').textContent=round(zoom*100)+'%';
  for (const e of document.querySelectorAll('[data-view]')) {
    const [a,b]=views[e.dataset.view];
    e.setAttribute('aria-pressed',yaw===a && pitch===b);
  }
}

const pointers=new Map();
let drag=false, lastSpan=0;
function span() {
  const [a,b]=pointers.values();
  return hypot(a.clientX-b.clientX,a.clientY-b.clientY);
}
function magnify(factor,x=0,y=0) {
  const next=max(.4,min(12,zoom*factor));
  panX=x-(x-panX)*next/zoom; panY=y-(y-panY)*next/zoom;
  zoom=next; draw();
}
canvas.oncontextmenu=e=>e.preventDefault();
canvas.onpointerdown=e=>{
  canvas.setPointerCapture(e.pointerId);
  pointers.set(e.pointerId,e);
  drag=pointers.size>1 || e.button!==0;
  if (pointers.size===2) lastSpan=span();
};
canvas.onpointermove=e=>{
  const last=pointers.get(e.pointerId);
  if (!last) return;
  const dx=e.clientX-last.clientX, dy=e.clientY-last.clientY;
  if (!drag && hypot(dx,dy)<3) return;
  drag=true;
  pointers.set(e.pointerId,e);
  if (pointers.size===2) {
    const dist=span();
    if (lastSpan>0) magnify(dist/lastSpan);
    lastSpan=dist; panX+=dx*.5; panY+=dy*.5;
  } else if (e.shiftKey || (e.buttons&6)) {
    panX+=dx; panY+=dy;
  } else {
    yaw+=dx*.009; pitch=max(-PI/2,min(PI/2,pitch-dy*.009));
  }
  draw();
};
canvas.onpointerup=canvas.onpointercancel=e=>{
  pointers.delete(e.pointerId);
  if (!drag && e.type==='pointerup' && ids) {
    const box=canvas.getBoundingClientRect();
    selected=ids[floor((e.clientY-box.top)*ratio)*W+floor((e.clientX-box.left)*ratio)]||0;
    $('info').textContent=labels[selected];
  }
  draw();
};
canvas.addEventListener('wheel',e=>{
  e.preventDefault();
  const box=canvas.getBoundingClientRect();
  magnify(Math.exp(-.0014*e.deltaY),e.clientX-box.left-box.width/2,e.clientY-box.top-box.height/2);
},{passive:false});
canvas.onkeydown=e=>{
  const arrows={ArrowUp:[0,.12],ArrowDown:[0,-.12],ArrowRight:[.12,0],ArrowLeft:[-.12,0]};
  if (arrows[e.key]) {
    e.preventDefault();
    const [dx,dy]=arrows[e.key];
    yaw+=dx; pitch=max(-PI/2,min(PI/2,pitch+dy)); draw();
  }
};
$('plus').onclick=()=>magnify(1.25);
$('minus').onclick=()=>magnify(.8);
$('reset').onclick=canvas.ondblclick=()=>{
  selected=0; $('info').textContent=labels[0]; preset('iso');
};
for (const e of document.querySelectorAll('[data-view]')) e.onclick=()=>preset(e.dataset.view);
for (const e of document.querySelectorAll('[data-board]')) e.onclick=()=>load(e.dataset.board);
new ResizeObserver(draw).observe(canvas);
load('Core');
