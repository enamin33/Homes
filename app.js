'use strict';
const $=id=>document.getElementById(id);
const format=n=>Number(n).toLocaleString('ru-RU',{maximumFractionDigits:2});
const date=s=>s?s.split('-').reverse().join('.'):'—';
const mapUrl=h=>'https://yandex.ru/maps/?text='+encodeURIComponent(h.address);
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const validUrl=s=>typeof s==='string'&&/^https:\/\//i.test(s)?esc(s):'';
const photoUrl=h=>typeof h.cachedPhoto==='string'&&/^photos\/[a-z0-9-]+\.jpg$/.test(h.cachedPhoto)?esc(h.cachedPhoto):'';
const KEY='homes-votes-v1';
let state={id:'',mine:{},people:{}};
try{const x=JSON.parse(localStorage.getItem(KEY)||'null');if(x?.mine&&x?.people)state=x;}catch{}
if(!state.id)state.id=crypto.randomUUID?.()||Date.now().toString(36)+Math.random().toString(36).slice(2);
function save(){try{localStorage.setItem(KEY,JSON.stringify(state));}catch{}}
function totals(id){let values=[state.mine[id],...Object.values(state.people).map(p=>p[id])];return{plus:values.filter(v=>v===1).length,minus:values.filter(v=>v===-1).length};}
function score(h){const v=totals(h.id);return v.plus-v.minus;}
let data=[],budget=false,showArchive=false,leaf,layer;
function visible(){let d=data.filter(h=>(showArchive||h.status!=='archive')&&(!budget||h.price<=25000000));let sort=$('sort').value;return d.sort((a,b)=>{if(sort==='date')return b.added.localeCompare(a.added)||b.rating-a.rating;if(sort==='price')return a.price-b.price;if(sort==='time')return (a.minutes??999)-(b.minutes??999);if(sort==='vote')return score(b)-score(a)||b.rating-a.rating;return b.rating-a.rating||b.added.localeCompare(a.added);});}
function photo(h){const fallback='<div class="placeholder"><strong>⌂</strong>Фото не загрузилось<br><a href="'+validUrl(h.source)+'" target="_blank" rel="noopener">Открыть фото в объявлении ↗</a></div>';return '<div class="photo">'+fallback+(photoUrl(h)?'<img src="'+photoUrl(h)+'" alt="Фото из объявления — '+esc(h.title)+'" referrerpolicy="no-referrer" loading="lazy">':'')+'<span class="tag">'+esc(h.statusLabel)+'</span></div>';}
function card(h){const own=state.mine[h.id]||0,t=totals(h.id);return '<article class="card '+(h.status==='archive'?'archive':'')+'" id="home-'+esc(h.id)+'">'+photo(h)+'<div class="content"><h3>'+esc(h.title)+'</h3><div class="district">'+esc(h.district)+'</div><div class="row"><div class="price">'+format(h.price/1e6)+' млн ₽</div><span class="rank">'+format(h.rating)+' <small>/10</small></span></div><div class="route"><div><span>До Кудрявцева, 14 · авто</span><br><strong>'+esc(h.minutesDisplay??h.minutes??'—')+' мин</strong></div><strong>'+ (h.km!=null?format(h.km)+' км':'')+'</strong></div><div class="facts"><div><strong>'+format(h.area)+' м²</strong><small>дом</small></div><div><strong>'+format(h.land)+'</strong><small>соток</small></div><div><strong>'+format(Math.round(h.price/h.area/1000))+' т.</strong><small>₽ за м²</small></div></div><div class="tiny">Добавлено '+date(h.added)+' · проверено '+date(h.checked)+'</div><p class="note">'+esc(h.note)+'</p><ul class="list">'+h.pros.map(p=>'<li><span class="plus">+</span>'+esc(p)+'</li>').join('')+h.cons.map(p=>'<li><span class="minus">−</span>'+esc(p)+'</li>').join('')+'</ul><div class="tiny">'+esc(h.routeNote)+'</div><div class="actions"><a href="'+validUrl(h.source)+'" target="_blank" rel="noopener">Объявление ↗</a>'+(h.mirror?'<a href="'+validUrl(h.mirror)+'" target="_blank" rel="noopener">Зеркало ↗</a>':'')+'<a href="'+esc(mapUrl(h))+'" target="_blank" rel="noopener">📍 На карте</a></div></div><div class="votes" data-id="'+esc(h.id)+'"><button aria-label="Нравится" aria-pressed="'+(own===1)+'" data-v="1">＋ '+t.plus+'</button><button class="negative" aria-label="Не нравится" aria-pressed="'+(own===-1)+'" data-v="-1">− '+t.minus+'</button><small>Семейные оценки</small></div></article>';}
let mapData=null;
function renderMap(homes){
 const node=$('map'),pins=homes.filter(h=>Array.isArray(h.coords)||Array.isArray(h.approxCoords)).map(h=>({...h,p:h.coords||h.approxCoords,approx:!h.coords}));
 $('maplinks').innerHTML=homes.map(h=>'<a href="'+esc(mapUrl(h))+'" target="_blank" rel="noopener">📍 '+esc(h.title)+(h.approxCoords&&!h.coords?' (≈)':'')+'</a>').join('');
 const exact=pins.filter(h=>!h.approx).length,approx=pins.length-exact;
 $('mapCount').textContent=exact+' точек'+(approx?' · '+approx+' ориентир':'')+(homes.length-pins.length?' · '+(homes.length-pins.length)+' адрес без пина':'');
 if(!pins.length){node.textContent='Нет проверенных точек; адреса доступны под картой.';return;}
 const W=Math.max(280,Math.floor(node.clientWidth||360)),H=W<500?380:420;
 node.style.height=H+'px';
 const cos=Math.cos(55.92*Math.PI/180),project=p=>[p[1]*cos,p[0]],ps=pins.map(h=>project(h.p)),xs=ps.map(p=>p[0]),ys=ps.map(p=>p[1]);
 const cx=(Math.min(...xs)+Math.max(...xs))/2,cy=(Math.min(...ys)+Math.max(...ys))/2;
 const availW=W-(W<500?116:160),availH=H-126;
 const scale=Math.min(availW/Math.max(.016,Math.max(...xs)-Math.min(...xs)),availH/Math.max(.016,Math.max(...ys)-Math.min(...ys)));
 const xy=p=>{const q=project(p);return [W/2+(q[0]-cx)*scale,H/2-(q[1]-cy)*scale]};
 const num=n=>Math.round(n*10)/10;
 const color={green:'#cce1c5',greenline:'#cce1c5',water:'#b6dce7',waterline:'#a6d3e4',road:'#fff',major:'#e7c68c',rail:'#9da3a5'};
 const widths={green:0,greenline:2,water:0,waterline:3,road:1.2,major:3,rail:1.5};
 let shapes=[];
 if(mapData&&Array.isArray(mapData.features)){
  const order=['green','greenline','water','waterline','road','rail','major','label'];
  for(const kind of order){for(const f of mapData.features){
    if(f.kind!==kind)continue;
    if(kind==='label'){const [x,y]=xy(f.p);if(x>8&&x<W-8&&y>10&&y<H-10)shapes.push('<text x="'+num(x)+'" y="'+num(y)+'" class="map-town">'+esc(f.name)+'</text>');continue;}
    if(!Array.isArray(f.p)||f.p.length<2)continue;
    const points=f.p.map(xy),xValues=points.map(p=>p[0]),yValues=points.map(p=>p[1]);
    if(Math.max(...xValues)<-15||Math.min(...xValues)>W+15||Math.max(...yValues)<-15||Math.min(...yValues)>H+15)continue;
    const d=points.map((q,i)=>(i?'L':'M')+num(q[0])+' '+num(q[1])).join(' ');
    const filled=kind==='water'||kind==='green';
    shapes.push('<path d="'+d+(filled?' Z':'')+'" fill="'+(filled?color[kind]:'none')+'" stroke="'+(filled?'none':color[kind])+'" stroke-width="'+widths[kind]+'"'+(kind==='rail'?' stroke-dasharray="5 4"':'')+' stroke-linejoin="round" stroke-linecap="round"/>');
  }}
 }else{
   shapes.push('<text x="12" y="'+(H-14)+'" class="map-town">Схема точек · фон недоступен</text>');
   for(let x=30;x<W;x+=60)shapes.push('<path d="M'+x+' 0V'+H+'" stroke="#dce3d8" stroke-width="1"/>');
   for(let y=30;y<H;y+=60)shapes.push('<path d="M0 '+y+'H'+W+'" stroke="#dce3d8" stroke-width="1"/>');
 }
 let boxes=[],lines=[],labels=[];
 for(const h of pins){
  const [x,y]=xy(h.p),label=(h.approx?'≈ ':'')+format(h.price/1e6)+' млн ₽',bw=Math.max(72,Math.min(105,label.length*7.2+17)),bh=29;
  const offsets=[[0,-41],[0,12],[52,-41],[-52,-41],[52,12],[-52,12],[90,-22],[-90,-22],[0,-78],[0,48],[105,40],[-105,40]];
  const candidates=offsets.map(([dx,dy])=>({x:Math.max(5,Math.min(W-bw-5,x+dx-bw/2)),y:Math.max(5,Math.min(H-bh-18,y+dy))}));
  const intersect=(a,b)=>Math.max(0,Math.min(a.x+bw,b.x+b.w+4)-Math.max(a.x,b.x-4))*Math.max(0,Math.min(a.y+bh,b.y+b.h+4)-Math.max(a.y,b.y-4));
  const chosen=candidates.map((v,i)=>({...v,cost:boxes.reduce((s,b)=>s+intersect(v,b),0)*100+i})).sort((a,b)=>a.cost-b.cost)[0];const bx=chosen.x,by=chosen.y;boxes.push({x:bx,y:by,w:bw,h:bh});
  const fill=h.approx?'#a26c34':h.status==='watch'?'#8e713d':'#35624e';
  lines.push('<line x1="'+num(x)+'" y1="'+num(y)+'" x2="'+num(bx+bw/2)+'" y2="'+num(by+bh/2)+'" stroke="'+fill+'" stroke-width="1.5" '+(h.approx?'stroke-dasharray="4 3"':'')+'/><circle cx="'+num(x)+'" cy="'+num(y)+'" r="5" fill="'+fill+'" stroke="#fff" stroke-width="2"/>');
  labels.push('<a href="#home-'+esc(h.id)+'" aria-label="'+esc(h.title+', '+label+(h.approx?', ориентировочно':''))+'"><title>'+esc(h.title+(h.approx?' · приблизительное место':''))+'</title><rect x="'+num(bx)+'" y="'+num(by)+'" width="'+num(bw)+'" height="'+bh+'" rx="10" fill="'+fill+'" stroke="#fff" stroke-width="1.8"/><text x="'+num(bx+bw/2)+'" y="'+num(by+19)+'" class="map-price">'+esc(label)+'</text></a>');
 }
 node.innerHTML='<svg class="local-map" xmlns="http://www.w3.org/2000/svg" width="'+W+'" height="'+H+'" viewBox="0 0 '+W+' '+H+'" role="group" aria-label="Карта цен домов"><rect width="'+W+'" height="'+H+'" fill="#e9eee4"/><g>'+shapes.join('')+'</g><g>'+lines.join('')+'</g><g>'+labels.join('')+'</g><text x="'+(W-9)+'" y="19" text-anchor="end" class="map-town">↑ С</text></svg>';
}
function render(){const homes=visible();$('count').textContent=homes.length+' из '+data.length;$('grid').innerHTML=homes.length?homes.map(card).join(''):'<p>Нет вариантов в выбранном фильтре.</p>';for(const img of $('grid').querySelectorAll('img')){img.addEventListener('error',()=>img.remove(),{once:true});if(img.complete&&!img.naturalWidth)img.remove();}renderMap(homes);}
function toggle(id){const b=$(id);let value=b.getAttribute('aria-pressed')!=='true';b.setAttribute('aria-pressed',String(value));b.classList.toggle('selected',value);return value;}
$('sort').addEventListener('change',render);$('active').addEventListener('click',()=>{budget=toggle('active');render()});$('archive').addEventListener('click',()=>{showArchive=toggle('archive');render()});
$('grid').addEventListener('click',e=>{const b=e.target.closest('button[data-v]');if(!b)return;const id=b.closest('[data-id]').dataset.id,v=Number(b.dataset.v);if(state.mine[id]===v)delete state.mine[id];else state.mine[id]=v;save();render();});
const dialog=$('shareDialog');
function shareUrl(withVotes){const u=new URL(location.href);u.hash='';if(withVotes)u.hash='votes='+encodeURIComponent(JSON.stringify({id:state.id,mine:state.mine}));return u.href;}
function openShare(v){$('dialogTitle').textContent=v?'Поделиться моими оценками':'Поделиться подборкой';$('dialogText').textContent=v?'Отправьте ссылку члену семьи: при открытии он сможет добавить ваши оценки к своим. Голоса не отправляются на сервер.':'Отправьте ссылку: подборка открывается без регистрации.';$('shareUrl').value=shareUrl(v);$('message').textContent='';$('nativeShare').hidden=!navigator.share;dialog.showModal();}
$('share').addEventListener('click',()=>openShare(false));$('voteShare').addEventListener('click',()=>openShare(true));$('close').addEventListener('click',()=>dialog.close());$('copy').addEventListener('click',async()=>{try{await navigator.clipboard.writeText($('shareUrl').value);$('message').textContent='Ссылка скопирована.';}catch{$('shareUrl').select();$('message').textContent='Скопируйте выделенную ссылку.';}});$('nativeShare').addEventListener('click',async()=>{try{await navigator.share({title:'Дома рядом с Химками',url:$('shareUrl').value})}catch{}});
function importVotes(){if(!location.hash.startsWith('#votes='))return;try{const x=JSON.parse(decodeURIComponent(location.hash.slice(7)));if(!x||typeof x.id!=='string'||!/^[a-zA-Z0-9-]{8,80}$/.test(x.id)||!x.mine||typeof x.mine!=='object'||x.id===state.id)return;const safe={};for(const h of data){const v=x.mine[h.id];if(v===1||v===-1)safe[h.id]=v;}if(confirm('Добавить оценки, полученные по семейной ссылке? Предыдущие оценки того же отправителя будут заменены.')){state.people[x.id]=safe;save();}}catch{}finally{history.replaceState(null,'',location.pathname+location.search);}}
Promise.all([fetch('houses.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error(r.status);return r.json();}),fetch('photo-cache.json',{cache:'no-store'}).then(r=>r.ok?r.json():{}).catch(()=>({})),fetch('map-data.json',{cache:'no-store'}).then(r=>r.ok?r.json():null).catch(()=>null)]).then(([x,photos,m])=>{mapData=m;data=x.houses.map(h=>({...h,cachedPhoto:photos[h.id]?.path}));$('updated').textContent='Обновлено '+date(x.updated);importVotes();render();}).catch(()=>{$('updated').textContent='Ошибка загрузки';$('grid').textContent='Не удалось загрузить подборку. Обновите страницу.';});

let mapTimer;window.addEventListener('resize',()=>{clearTimeout(mapTimer);mapTimer=setTimeout(()=>{if(data.length)renderMap(visible())},100)});