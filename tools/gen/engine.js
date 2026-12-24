// 紅筆考卷・判決開場版 的畫面引擎。
// init(spec, narration) 依 spec 把所有場景建好；renderAt(t) 把畫面設到第 t 秒（純函式，同一個 t 永遠得到同一格）。
(function(){
const W=1080,H=1920;
let SPEC,NAR,LINES={},TOTAL=0;
const items=[];   // {el,tin,tout,anim,dur,...}
const scenes=[];  // {el,tin,tout}
const subs=[];    // {tin,html,size}
const EVENTS=[];  // 視覺事件時間（給節奏檢查用）

// ---------- 小工具 ----------
function rng(seed){let a=seed>>>0;return function(){a|=0;a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
const clamp=(x,a=0,b=1)=>Math.max(a,Math.min(b,x));
const easeOut=p=>1-Math.pow(1-p,3);
const easeBack=p=>{const c1=1.70158,c3=c1+1;return 1+c3*Math.pow(p-1,3)+c1*Math.pow(p-1,2)};
function at(ref,base){ // 秒數、"L3"、["L3",0.5]（那一句的 50% 處）
  if(ref===undefined||ref===null) return base;
  if(typeof ref==='number') return ref;
  if(typeof ref==='string') return LINES[ref].start;
  const L=LINES[ref[0]]; return L.start+(ref[1]||0)*(L.end-L.start);
}
function el(tag,cls,html,parent,style){const e=document.createElement(tag);if(cls)e.className=cls;if(html!==undefined&&html!==null)e.innerHTML=html;if(style)Object.assign(e.style,style);if(parent)parent.appendChild(e);return e}
function mark(s){return s.replace(/\[\[(.+?)\]\]/g,'<b>$1</b>')}
function tex(s){return katex.renderToString(s,{throwOnError:true})}
function add(e,tin,o){const it=Object.assign({el:e,tin:tin,tout:Infinity,anim:'pop',dur:0.26},o||{});items.push(it);if(it.anim!=='none'&&!it.quiet)EVENTS.push(+tin.toFixed(2));return it}
function box(e){const r=e.getBoundingClientRect();return {x:r.left,y:r.top,w:r.width,h:r.height,r:r.right,b:r.bottom,cx:r.left+r.width/2,cy:r.top+r.height/2}}
const NS='http://www.w3.org/2000/svg';
function svgOv(parent){const s=document.createElementNS(NS,'svg');s.setAttribute('class','ov');s.setAttribute('viewBox','0 0 1080 1920');parent.appendChild(s);return s}
function path(svg,d,color,width){const p=document.createElementNS(NS,'path');p.setAttribute('d',d);p.setAttribute('stroke',color);p.setAttribute('stroke-width',width);svg.appendChild(p);return p}
function smooth(pts){ // 折線 → 平滑曲線
  let d=`M ${pts[0][0].toFixed(1)} ${pts[0][1].toFixed(1)}`;
  for(let i=1;i<pts.length-1;i++){const mx=(pts[i][0]+pts[i+1][0])/2,my=(pts[i][1]+pts[i+1][1])/2;d+=` Q ${pts[i][0].toFixed(1)} ${pts[i][1].toFixed(1)} ${mx.toFixed(1)} ${my.toFixed(1)}`}
  const l=pts[pts.length-1];d+=` L ${l[0].toFixed(1)} ${l[1].toFixed(1)}`;return d}
function roughLine(R,x1,y1,x2,y2,bow){const n=5,pts=[];const dx=x2-x1,dy=y2-y1,len=Math.hypot(dx,dy),nx=-dy/len,ny=dx/len;
  for(let i=0;i<=n;i++){const p=i/n,b=Math.sin(p*Math.PI)*(bow||0)+(R()-.5)*len*0.012;pts.push([x1+dx*p+nx*b,y1+dy*p+ny*b])}return smooth(pts)}
function roughEllipse(R,cx,cy,rx,ry){const pts=[];const a0=-2.0+R()*0.3,turn=Math.PI*2+0.55;const n=22;
  for(let i=0;i<=n;i++){const p=i/n,a=a0+turn*p,k=1+(R()-.5)*0.05+p*0.05;pts.push([cx+Math.cos(a)*rx*k,cy+Math.sin(a)*ry*k])}return smooth(pts)}
function penEl(parent,color){ // 筆：筆尖在 (0,0)，筆身往右上
  const d=el('div','pen',`<svg viewBox="0 0 150 150" width="150" height="150" style="overflow:visible"><g transform="rotate(-38)"><polygon points="0,0 26,-9 26,9" fill="#f1d9b0" stroke="#1d1d1f" stroke-width="3" stroke-linejoin="round"/><polygon points="0,0 9,-3.2 9,3.2" fill="${color}"/><rect x="26" y="-11" width="150" height="22" rx="4" fill="${color}" stroke="#1d1d1f" stroke-width="3"/><rect x="26" y="-11" width="14" height="22" fill="#fff" stroke="#1d1d1f" stroke-width="3"/></g></svg>`,parent);
  d.style.visibility='hidden';return d}

// ---------- 紙 ----------
function paper(){const c=document.getElementById('paper'),g=c.getContext('2d'),R=rng(7);
  g.fillStyle='#fbf8f0';g.fillRect(0,0,W,H);
  for(let i=0;i<26000;i++){const x=R()*W,y=R()*H,a=R()*0.05;g.fillStyle=R()<0.5?`rgba(120,95,60,${a})`:`rgba(255,255,255,${a*3})`;g.fillRect(x,y,1+R()*2,1+R()*2)}
  for(let i=0;i<240;i++){const x=R()*W,y=R()*H,l=20+R()*70,an=R()*Math.PI;g.strokeStyle=`rgba(140,115,80,${0.03+R()*0.04})`;g.lineWidth=1;g.beginPath();g.moveTo(x,y);g.lineTo(x+Math.cos(an)*l,y+Math.sin(an)*l);g.stroke()}
  const v=g.createRadialGradient(W/2,H/2,H*0.35,W/2,H/2,H*0.75);v.addColorStop(0,'rgba(0,0,0,0)');v.addColorStop(1,'rgba(90,60,20,0.10)');g.fillStyle=v;g.fillRect(0,0,W,H)}

// ---------- 各種場景 ----------
function titleChip(sc,S,text,tone){return el('div','abs title '+(tone||'ink'),text,S)}

function buildVerdict(sc,S,t0){const R=rng(11);
  const h=el('div','abs headline',mark(sc.headline).replace(/<b>/g,'<span class="redtxt">').replace(/<\/b>/g,'</span>'),S);
  const card=el('div','abs card',null,S,{left:'66px',top:'440px',width:'948px',height:'420px',transform:'rotate(-0.8deg)'});
  el('div','abs qlabel',sc.label||'',card,{left:'38px',top:'26px'});
  el('div','abs tex',tex(sc.question),card,{left:'0',top:'160px',width:'100%',textAlign:'center',fontSize:(sc.qSize||146)+'px'});
  el('div','abs','答：',S,{left:'96px',top:'1000px',fontWeight:'900',fontSize:'84px'});
  const ans=el('div','abs hand blue',sc.answer,S,{left:'300px',top:'915px',fontSize:(sc.aSize||200)+'px',lineHeight:'1.25',transform:'rotate(-3deg)',transformOrigin:'left center'});
  const pen=el('div','abs hand red',sc.penalty||'',S,{left:'800px',top:'905px',fontSize:'150px',lineHeight:'1.1',transform:'rotate(-7deg)'});
  let hint=null;if(sc.hint){hint=el('div','abs hand red',sc.hint.text,S,{left:'0',width:'1080px',textAlign:'center',top:'1200px',fontSize:'100px',lineHeight:'1.2',transform:'rotate(-2deg)'})}
  const sv=svgOv(S),p=penEl(S,'#d8281b');
  return function layout(){
    const b=box(ans);const x1=b.x-14,x2=b.r+14,y1=b.y+b.h*0.14,y2=b.b-b.h*0.1;
    const a=path(sv,roughLine(R,x1,y1,x2,y2,-14),'#d8281b',22),c=path(sv,roughLine(R,x2-6,y1+8,x1+4,y2+6,12),'#d8281b',22);
    add(sv,t0+(sc.xAt??0.3),{anim:'draw',paths:[a,c],dur:0.5,pen:p});
    const pt=at(sc.penaltyAt,t0+0.85);add(pen,pt,{anim:'wipe',dur:0.3});
    const pb=box(pen);const s3=svgOv(S);const pc=path(s3,roughEllipse(R,pb.cx,pb.cy+6,pb.w/2+26,pb.h/2-6),'#d8281b',9);add(s3,pt+0.3,{anim:'draw',paths:[pc],dur:0.4,quiet:true});
    const sp=h.querySelector('.redtxt');if(sp&&sc.emphAt){const hb=box(sp);const sv2=svgOv(S);const u1=path(sv2,roughLine(R,hb.x-6,hb.b+6,hb.r+8,hb.b,4),'#d8281b',10),u2=path(sv2,roughLine(R,hb.x+10,hb.b+22,hb.r-4,hb.b+17,-3),'#d8281b',8);
      add(sv2,at(sc.emphAt),{anim:'draw',paths:[u1,u2],dur:0.45})}
    if(hint) add(hint,at(sc.hint.at,t0+5),{anim:'wipe',dur:0.5});
  }}

function buildWork(sc,S,t0){const R=rng(23+sc.lines.length);
  titleChip(sc,S,sc.title,sc.tone);const rows=[],todo=[];
  const top0=sc.top||480,gap=sc.gap||218;
  sc.lines.forEach((ln,i)=>{const row=el('div','abs',null,S,{left:(sc.left||96)+'px',top:(top0+i*gap)+'px',display:'flex',alignItems:'center',gap:(sc.partGap||30)+'px',height:'170px'});rows.push(row);
    ln.parts.forEach(pt=>{let e;
      if(pt.tex) e=el('div','tex',tex(pt.tex),row,{fontSize:(sc.texSize||112)+'px'});
      else if(pt.hand) e=el('div','hand blue',pt.hand,row,{fontSize:(sc.handSize||126)+'px',transform:'rotate(-1.2deg)'});
      else e=el('div','hand red',pt.red,row,{fontSize:(pt.red.length<=1?Math.round((sc.handSize||126)*0.8):(sc.handSize||126))+'px'});
      if(pt.w) e.style.minWidth=pt.w+'px';
      const tin=at(pt.at,null);
      if(tin!==null) add(e,tin,{anim:'wipe',dur:Math.min(0.75,0.1+0.07*(pt.hand||pt.red||'').length)});
      if(pt.circle) todo.push({kind:'circle',e:e,tin:(tin??t0)+0.55});
      if(pt.tickAt) todo.push({kind:'tick',e:e,tin:at(pt.tickAt)});
    });
    if(ln.note) todo.push({kind:'note',row:row,text:ln.note,tin:at(ln.noteAt,t0)});
  });
  (sc.marks||[]).forEach(m=>todo.push({kind:'mark',row:rows[m.line],text:m.text,tin:at(m.at,t0)}));
  const p=penEl(S,'#d8281b');
  return function layout(){todo.forEach(td=>{
    if(td.kind==='note'){const b=box(td.row);const n=el('div','abs note',td.text,S,{left:(b.r+78)+'px',top:(b.cy-58)+'px'});add(n,td.tin,{anim:'pop'})}
    if(td.kind==='tick'){const b=box(td.e);const x=b.r+34,cy=b.cy+6;const s2=svgOv(S);const c=path(s2,smooth([[x,cy],[x+24,cy+36],[x+36,cy+26],[x+92,cy-50]]),'#1f3f95',11);add(s2,td.tin,{anim:'draw',paths:[c],dur:0.3})}
    if(td.kind==='circle'){const b=box(td.e);const s2=svgOv(S);const c=path(s2,roughEllipse(R,b.cx,b.cy+4,b.w/2+20,b.h/2),'#d8281b',11);add(s2,td.tin,{anim:'draw',paths:[c],dur:0.5,pen:p})}
    if(td.kind==='mark'){const b=box(td.row);const s2=svgOv(S);const c=path(s2,roughEllipse(R,b.cx,b.cy+4,b.w/2+36,b.h/2+2),'#d8281b',12);
      const lastRow=rows[rows.length-1].getBoundingClientRect();const ty=Math.max(lastRow.bottom+34,b.b+40);
      const tx=el('div','abs hand red',td.text,S,{left:'440px',top:ty+'px',fontSize:'136px',lineHeight:'1.15',transform:'rotate(-4deg)'});
      const tb=box(tx);const Sx=tb.x+90,Sy=tb.y+6,Ex=b.r-30,Ey=b.b+30,Cx=Math.max(Sx,Ex)+90,Cy=(Sy+Ey)/2;
      const s3=svgOv(S);const ar=path(s3,`M ${Sx} ${Sy} Q ${Cx} ${Cy} ${Ex} ${Ey}`,'#d8281b',10);
      let dx=Ex-Cx,dy=Ey-Cy;const L=Math.hypot(dx,dy);dx/=L;dy/=L;const rot=(a)=>[dx*Math.cos(a)-dy*Math.sin(a),dx*Math.sin(a)+dy*Math.cos(a)];const w1=rot(0.5),w2=rot(-0.5);
      const hd=path(s3,`M ${Ex-w1[0]*46} ${Ey-w1[1]*46} L ${Ex} ${Ey} L ${Ex-w2[0]*46} ${Ey-w2[1]*46}`,'#d8281b',10);
      add(s2,td.tin,{anim:'draw',paths:[c],dur:0.5,pen:p});
      add(tx,td.tin+0.55,{anim:'wipe',dur:0.35,quiet:true});
      add(s3,td.tin+0.95,{anim:'draw',paths:[ar,hd],dur:0.35,quiet:true})}
  })}}

function buildNumberline(sc,S,t0){
  titleChip(sc,S,sc.title,'ink');
  const big=el('div','abs tex',tex(sc.tex),S,{left:'0',top:'470px',width:'1080px',textAlign:'center',fontSize:'156px'});if(sc.texAt)add(big,at(sc.texAt),{anim:'pop'});
  const axis=el('div','abs',null,S,{left:'0',top:'0',width:'1080px',height:'1920px'});if(sc.axisAt)add(axis,at(sc.axisAt),{anim:'wipe',dur:0.5});
  const y=1090,x0=96,x1=984,px=v=>x0+(v-sc.min)/(sc.max-sc.min)*(x1-x0);
  const sv=svgOv(axis);const ax=path(sv,`M ${x0-30} ${y} L ${x1+30} ${y}`,'#1d1d1f',7);
  path(sv,`M ${x1+6} ${y-18} L ${x1+32} ${y} L ${x1+6} ${y+18}`,'#1d1d1f',7);path(sv,`M ${x0-6} ${y-18} L ${x0-32} ${y} L ${x0-6} ${y+18}`,'#1d1d1f',7);
  const shown=new Set([0].concat(sc.points.map(p=>p.x)));
  for(let v=sc.min+1;v<sc.max;v++){const big=shown.has(v);el('div','tick',null,axis,{left:(px(v)-2.5)+'px',top:(y-(big?26:15))+'px',height:(big?52:30)+'px'});
    if(big) el('div','abs nlabel',String(v).replace('-','−'),axis,{left:px(v)+'px',top:(y+44)+'px'})}
  const todo=[];
  sc.points.forEach(p=>{const tin=at(p.at,t0);const X=px(p.x);
    const dot=el('div','abs',null,S,{left:(X-30)+'px',top:(y-30)+'px',width:'60px',height:'60px',borderRadius:'50%',background:'#d8281b',border:'5px solid #1d1d1f'});
    const stem=el('div','abs',null,S,{left:(X-4)+'px',top:(y-190)+'px',width:'8px',height:'160px',background:'#d8281b'});
    const bub=el('div','abs bub tex',tex(p.label),S,{left:X+'px',top:(y-350)+'px'});
    todo.push(bub);add(dot,tin,{anim:'pop'});add(stem,tin+0.08,{anim:'grow',quiet:true,dur:0.18});add(bub,tin+0.2,{anim:'pop',quiet:true});
  });
  return function layout(){todo.forEach(bub=>{const b=box(bub);let dx=0;if(b.x<64)dx=64-b.x;if(b.r>1016)dx=1016-b.r;if(dx)bub.style.left=(parseFloat(bub.style.left)+dx)+'px'})}}

function buildSteps(sc,S,t0){
  titleChip(sc,S,sc.title,'ink');const sv=svgOv(S);const R=rng(5);const todo=[];
  sc.items.forEach((it,i)=>{const e=el('div','abs tex',tex(it.tex),S,{left:(sc.left||110)+'px',top:((sc.top||500)+i*(sc.gap||250))+'px',fontSize:(sc.size||160)+'px'});
    const tin=at(it.at,t0);add(e,tin,{anim:'pop'});if(it.check)todo.push({e:e,tin:tin+0.3})});
  return function layout(){todo.forEach(td=>{const b=box(td.e);const x=b.r+70,yy=b.cy;const c=path(sv,smooth([[x,yy+6],[x+48,yy+62],[x+70,yy+40],[x+170,yy-86]]),'#168a4a',26);const s2=svgOv(S);s2.appendChild(c);add(s2,td.tin,{anim:'draw',paths:[c],dur:0.35})})}}

function buildRule(sc,S,t0){
  titleChip(sc,S,sc.label||'口訣','red');
  const lines=Array.isArray(sc.text)?sc.text:sc.text.split('|');
  const wrap=el('div','abs rulebox',null,S,{top:(sc.top||520)+'px',fontWeight:'900',fontSize:(sc.size||(lines.length>1?170:104))+'px',lineHeight:'1.32'});
  const hls=[];lines.forEach((l,i)=>{const d=el('div',null,l.replace(/\[\[(.+?)\]\]/g,'<span class="hlx">$1</span>'),wrap);const lt=(i>0&&sc.lineAt)?at(sc.lineAt):null;if(lt!==null)add(d,lt,{anim:'pop'});d.querySelectorAll('.hlx').forEach(h=>hls.push([h,lt]))});
  hls.forEach(([h,lt])=>{h.style.backgroundImage='linear-gradient(#ffe14d,#ffe14d)';h.style.backgroundRepeat='no-repeat';h.style.backgroundPosition='0 78%';h.style.backgroundSize='0% 42%';h.style.padding='0 8px';add(h,(lt??t0+0.3)+0.3,{anim:'hl',dur:0.45,always:true,quiet:true})});
  if(sc.tex){const e=el('div','abs tex',tex(sc.tex),S,{left:'0',width:'1080px',textAlign:'center',top:(sc.texTop||1040)+'px',fontSize:(sc.texSize||112)+'px'});add(e,at(sc.texAt,t0+1),{anim:'pop'})}
  return function(){}}

function buildCta(sc,S,t0){
  const wrap=el('div','abs cta',null,S,{top:(sc.top||330)+'px'});
  sc.lines.forEach(l=>el('div',null,l.replace(/\[\[(.+?)\]\]/g,'<span class="redtxt">$1</span>'),wrap));
  const sv=svgOv(S);const cx=540,cy=980;
  const pl=path(sv,`M ${cx-150} ${cy+10} L ${cx+160} ${cy-110} L ${cx+50} ${cy+150} L ${cx-10} ${cy+50} Z`,'#d8281b',16);
  const pl2=path(sv,`M ${cx-10} ${cy+50} L ${cx+160} ${cy-110}`,'#d8281b',14);
  add(sv,t0+0.5,{anim:'draw',paths:[pl,pl2],dur:0.7});
  if(sc.foot){const f=el('div','abs foot',sc.foot,S,{top:(sc.footTop||1220)+'px'});add(f,at(sc.footAt,t0+1.3),{anim:'pop'})}
  return function(){}}

const BUILD={verdict:buildVerdict,work:buildWork,numberline:buildNumberline,steps:buildSteps,rule:buildRule,cta:buildCta};

// ---------- 建立 ----------
window.init=async function(spec,nar){SPEC=spec;NAR=nar;TOTAL=nar.total;nar.lines.forEach(l=>LINES[l.id]=l);
  paper();
  const tags=document.getElementById('tags');el('div','chip series',spec.series||'陷阱題',tags);el('div','chip grade',spec.tag||'',tags);
  const root=document.getElementById('scenes');const layouts=[];
  spec.scenes.forEach((sc,i)=>{const tin=i===0?0:Math.max(0,at(sc.from)-0.1);const S=el('div','scene',null,root);
    scenes.push({el:S,tin:tin,tout:Infinity,first:i===0});if(i>0){scenes[i-1].tout=tin;EVENTS.push(+tin.toFixed(2))}
    layouts.push(BUILD[sc.type](sc,S,tin))});
  // 字幕
  const sub=document.getElementById('sub');
  nar.lines.forEach((l,i)=>{sub.style.fontSize='60px';sub.innerHTML=mark(l.sub);const w=sub.getBoundingClientRect().width;let size=60;if(w>1000)size=Math.max(46,Math.floor(60*1000/w));subs.push({tin:i===0?0:l.start-0.04,html:mark(l.sub),size:size})});
  // 等字型載入後才量位置（手寫字、KaTeX 的寬度要準）
  for(let k=0;k<40;k++){await document.fonts.ready;await new Promise(r=>setTimeout(r,120));if(document.fonts.status==='loaded'&&k>2)break}
  layouts.forEach(f=>f&&f());
  await document.fonts.ready;
  items.forEach(it=>{if(it.paths)it.paths.forEach(p=>{p._len=p.getTotalLength();p.style.strokeDasharray=p._len+' '+(p._len+4)})});
  window.EVENTS=EVENTS.slice().sort((a,b)=>a-b);window.TOTAL=TOTAL;
  renderAt(0);return {total:TOTAL,events:window.EVENTS}};

// ---------- 畫某一秒 ----------
window.renderAt=function(t){
  scenes.forEach(s=>{const on=t>=s.tin&&t<s.tout;s.el.style.visibility=on?'visible':'hidden';
    if(on){const p=s.first?1:easeOut(clamp((t-s.tin)/0.22));s.el.style.transform=`translateY(${(1-p)*70}px)`}});
  items.forEach(it=>{const e=it.el;const on=t>=it.tin&&t<it.tout;
    if(!on&&it.always&&t<it.tin){e.style.backgroundSize='0% 42%';return}
    if(!on){e.style.visibility='hidden';if(it.pen)it.pen.style.visibility='hidden';return}
    if(!it.always)e.style.visibility='inherit';const p=clamp((t-it.tin)/it.dur);
    if(it.anim==='pop'){const k=0.72+0.28*easeBack(p);e.style.scale=k}
    else if(it.anim==='grow'){e.style.transformOrigin='50% 100%';e.style.scale='1 '+easeOut(p)}
    else if(it.anim==='wipe'){e.style.clipPath=`inset(-20% ${(1-p)*100}% -20% -10%)`}
    else if(it.anim==='hl'){e.style.backgroundSize=(easeOut(p)*100)+'% 42%'}
    else if(it.anim==='draw'){const tot=it.paths.reduce((a,q)=>a+q._len,0);let rem=p*tot,tip=null;
      it.paths.forEach(q=>{const d=clamp(rem/q._len);q.style.strokeDashoffset=q._len*(1-d);q.style.visibility=d>0?'inherit':'hidden';if(d>0&&d<1)tip=q.getPointAtLength(q._len*d);rem-=q._len});
      if(it.pen){if(tip&&p<1){it.pen.style.visibility='inherit';it.pen.style.transform=`translate(${tip.x}px,${tip.y}px)`}else it.pen.style.visibility='hidden'}}
  });
  let cur=subs[0];for(const s of subs){if(t>=s.tin)cur=s}
  const sub=document.getElementById('sub');if(sub._cur!==cur){sub.innerHTML=cur.html;sub.style.fontSize=cur.size+'px';sub._cur=cur}
};
})();
