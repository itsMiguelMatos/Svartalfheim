import {viewport} from './viewport.js';
const $=id=>document.getElementById(id), angles=[0,45,90,180], names=['Frente','Três quartos','Perfil','Costas'];
const el=(tag,text='')=>{const node=document.createElement(tag);node.textContent=text;return node;};
const opt=(value,label)=>new Option(label,value);
let api,P,cap={},A=0,watchEpoch=0,displayed='',part='',vp,corner=null,drawImage,maskCanvas,ink=0,noticeTimer;
const show=msg=>{clearTimeout(noticeTimer);$('notice').textContent=String(msg?.message||msg);noticeTimer=setTimeout(()=>$('notice').textContent='',8500);};
function bind(id,fn){$(id).onclick=async()=>{try{await fn();}catch(e){show(e);}};}
const rpc=(name,body={},base=P?.head||'',job='')=>api.call(name,P?.id||'',body,base,job);
const asset=(name)=>'file/'+P.id+'/assets/'+name;
const revision=(id,name)=>'file/'+P.id+'/revs/'+id+'/'+name;
const ref=()=>P.refs[String(A)];
const nums=id=>$(id).value.split(',').map(s=>Number(s.trim()));
const selection=()=>{if(!part)throw Error('Selecione uma peça.');return part;};
const actions=items=>rpc('ApplyEdit',{actions:items});
const start=(kind,extra={})=>rpc('StartJob',{kind,model:$('models').value,...extra});
function pick(id,point){if(!P?.revisions[P.head]?.parts.some(x=>x.id===id))return;
 if(corner?.prop){if(corner.id!==id){show('Clique na peça selecionada.');return;}
 const data={op:'add_prop',part_id:id,anchor:[point.x,-point.z,point.y],direction:corner.dir,length:corner.len};corner=null;
 if(confirm('Criar o adereço neste ponto?'))actions([data]).catch(show);return;}
 if(corner){if(corner.id!==id){show('Clique na mesma peça.');return;}const bounds=P.revisions[P.head].parts.find(p=>p.id===id).bounds;
 const uv=[(point.x-bounds[0][0])/(bounds[1][0]-bounds[0][0]),(point.y-bounds[0][2])/(bounds[1][2]-bounds[0][2])].map(v=>Math.max(0,Math.min(1,v)));
 if(!corner.uv){corner.uv=uv;show('Clique no canto oposto da região.');return;}
 const [x,y]=corner.uv;const name=corner.name;corner=null;
 if(confirm('Separar faces em toda a profundidade desse retângulo?'))actions([{op:'split_region',part_id:id,name,rect:[Math.min(x,uv[0]),Math.min(y,uv[1]),Math.max(x,uv[0]),Math.max(y,uv[1])]}]).catch(show);
 }else{part=id;$('parts').value=id;lockLabel();}}
function lockLabel(){$('lock').textContent=P.locks.includes(part)?'Liberar peça':'Bloquear peça';}
function angle(a,orbit=true){A=Number(a);$('angle').value=A;if(orbit)vp?.angle(A);const r=ref();
 for(const b of $('views').children)b.classList.toggle('active',+b.dataset.angle===A);
 if(r)$('refImage').src=asset(r.aligned);else $('refImage').removeAttribute('src');
 if(P.head)$('renderImage').src=revision(P.head,A+'.png');else $('renderImage').removeAttribute('src');
 $('lockView').textContent=r?.locked?'Liberar vista':'Bloquear vista';
 $('mask').disabled=!r||r.locked;$('lockView').disabled=!r;}
function button(text,fn){const b=el('button',text);b.onclick=()=>Promise.resolve().then(fn).catch(show);return b;}
function render(){const rev=P.revisions[P.head];if(!rev||!rev.parts.some(p=>p.id===part))part=rev?.parts[0]?.id||'';
 $('parts').replaceChildren(...(rev?.parts||[]).map(p=>opt(p.id,p.name+' · '+p.faces+' tri')));$('parts').value=part;lockLabel();
 if(document.activeElement!==$('brief'))$('brief').value=P.brief;
 $('views').replaceChildren(...angles.map((a,i)=>{const r=P.refs[a],b=button('',()=>angle(a));b.dataset.angle=a;
 if(r){const im=el('img');im.src=asset(r.aligned);b.append(im);}b.append(el('span',names[i]+' '+a+'° · '+(r?(r.locked?'bloqueada':r.approved?'aprovada':r.inferred?'inferida':'revisar'):'vazia')));return b;}));
 angle(A,false);
 $('chat').replaceChildren(...P.chat.flatMap(c=>{const n=el('p',(c.role==='user'?'Você':'Ollama')+' · '+c.text+(c.critical?.length?'\nCríticas: '+c.critical.join(' · '):''));
 if(c.role==='assistant'&&!c.actions?.length)n.append(button('Usar como brief',()=>update({op:'brief',text:c.text})));
 if(c.actions?.length){n.append(el('pre',JSON.stringify(c.actions,null,1)));if(c.base===P.head)n.append(button('Aplicar proposta',()=>actions(c.actions)));}return [n];}));
 const old=$('jobs').value;
 $('jobs').replaceChildren(...P.jobs.slice().reverse().map(j=>opt(j.id,j.kind+' · '+j.status)));
 if(old&&P.jobs.some(j=>j.id===old&&['running','queued','pausing','paused'].includes(j.status)))$('jobs').value=old;
 jobStatus();
 $('history').replaceChildren(...Object.entries(P.revisions).reverse().map(([id,m])=>{const b=button(id.slice(0,7),()=>update({op:'checkout',id,base:P.head}));const img=el('img');img.src=revision(id,'0.png');b.prepend(img);b.classList.toggle('active',id===P.head);return b;}));
 const id=P.id+'/'+P.head;
 if(id!==displayed){displayed=id;corner=null;vp?.load(rev?revision(P.head,'mesh.glb'):null,rev?.lod?revision(P.head,'lod.glb'):null).then(()=>{if(displayed===id)vp?.angle(A);}).catch(e=>{displayed='';show(e);});}
 $('empty').hidden=!!rev;
 $('measure').textContent=rev?rev.parts.reduce((s,p)=>s+p.faces,0).toLocaleString('pt-BR')+' triângulos · '+rev.parts.length+' peça(s)'+(rev.metrics[A]?' · IoU '+rev.metrics[A].iou.toFixed(3):''):'Sem malha';
 $('revision').textContent=rev?'Revisão '+P.head.slice(0,8):'Sem revisão';
 $('novel').disabled=!cap.novel||!P.refs[0]?.approved||!P.brief.trim()||angles.every(a=>P.refs[a]);
 $('novel').title=cap.novel_reason||'Condicionamento pela imagem frontal aprovada';
 const ready=angles.every(a=>P.refs[a]?.approved);
 $('generate').textContent=$('provider').value==='hull'?'Reconstruir pelas quatro silhuetas':'Reconstruir pela frente';
 $('generate').disabled=!ready||!cap.blender||($('provider').value==='hull'?!angles.every(a=>P.refs[a]?.calibrated):!cap.modelado);
 $('generate').title=!ready?'Aprove as quatro vistas':!cap.blender?'Blender indisponível':'Verifique o motor e as máscaras';
 for(const id of ['analyze','send','iterate'])$(id).disabled=!cap.models?.length||(id!=='send'&&!cap.vision?.includes($('models').value))||(id==='iterate'&&(!rev||!Object.values(P.refs).some(r=>r.calibrated)));
 for(const id of ['export','scale','split','lock','prop','material'])$(id).disabled=!rev;
 $('undo').disabled=!rev?.parent;$('redo').disabled=!P.redo.length;
}
function jobStatus(){const j=P.jobs.find(j=>j.id===$('jobs').value);
 $('progress').textContent=j?j.stage+' · '+j.detail:'Nenhuma tarefa.';for(const [id,states] of Object.entries({resume:['paused'],pause:['running','queued'],cancel:['running','queued','pausing','paused']}))$(id).disabled=!states.includes(j?.status);}
async function refresh(){const pid=P.id;const next=await api.call('GetProject',pid);if(P.id!==pid)return;P=next;render();}
async function update(b){await rpc('UpdateProject',b);await refresh();}
async function list(id){let all=await api.call('GetProject','');
 if(!all.length){const p=await api.call('CreateProject','',{name:'Oficina'});all=[p];}
 $('projects').replaceChildren(...all.map(p=>opt(p.id,p.name)));const pid=id||all[0].id;$('projects').value=pid;
 const ep=++watchEpoch;P=await api.call('GetProject',pid);render();watch(ep,pid);}
async function watch(ep,pid){let seq=Number(sessionStorage.getItem(pid)||0);
 while(ep===watchEpoch){try{const e=await api.watch(pid,seq);if(ep!==watchEpoch)return;
 if(e){seq=Number(e.seq);sessionStorage.setItem(pid,seq);if(e.status==='running'&&$('jobs').value===e.job_id){$('progress').textContent=e.stage+' · '+(e.percent===undefined?'':Math.round(e.percent)+'% · ')+e.detail;}
 else await refresh();}}catch(e){show(e);await new Promise(r=>setTimeout(r,1500));}}}
async function engines(){cap=await api.call('GetCapabilities','');$('models').replaceChildren(...(cap.models.length?[...cap.models].sort((a,b)=>Number(cap.vision.includes(b))-Number(cap.vision.includes(a))).map(m=>opt(m,m+(cap.vision.includes(m)?' · visão':' · texto'))):[opt('',cap.ollama==='offline'?'Ollama offline':'Nenhum modelo local')]));
 resources();if(P)render();}
function resources(){$('resources').textContent=(cap.ram_available/2**30).toFixed(1)+' GiB RAM livre · '+(cap.gpu?cap.gpu.name+' · '+cap.gpu.used+'/'+cap.gpu.total+' MiB':'VRAM indisponível')+' · Blender '+(cap.blender?'OK':'ausente')+' · Modelado '+(cap.modelado?'detectado':'ausente');}
const image=src=>new Promise((res,rej)=>{const im=new Image();im.onload=()=>res(im);im.onerror=()=>rej(Error('Imagem indisponível'));im.src=src;});
function paint(){const c=$('paint'),ctx=c.getContext('2d');ctx.clearRect(0,0,c.width,c.height);ctx.drawImage(drawImage,0,0,c.width,c.height);
 ctx.globalCompositeOperation='multiply';ctx.globalAlpha=.72;ctx.drawImage(maskCanvas,0,0);ctx.globalCompositeOperation='source-over';ctx.globalAlpha=1;}
async function editor(){const r=ref();if(!r||r.locked)return;
 drawImage=await image(asset(r.image));const c=$('paint');const k=Math.min(1,650/Math.max(drawImage.width,drawImage.height));c.width=Math.round(drawImage.width*k);c.height=Math.round(drawImage.height*k);
 maskCanvas=document.createElement('canvas');maskCanvas.width=c.width;maskCanvas.height=c.height;const ctx=maskCanvas.getContext('2d');
 if(r.mask)ctx.drawImage(await image(asset(r.mask)),0,0,c.width,c.height);
 else{ctx.drawImage(drawImage,0,0,c.width,c.height);const data=ctx.getImageData(0,0,c.width,c.height);for(let i=0;i<data.data.length;i+=4){const a=data.data[i+3];data.data.set([a,a,a,255],i);}ctx.putImageData(data,0,0);}
 $('align').value=(r.alignment||[.9,0,0]).join(',');$('crop').value=(r.crop||[0,0,1,1]).join(',');$('rotation').value=r.rotation||0;$('calibrated').checked=!!r.calibrated;paint();$('editor').showModal();}
let prev=null;
function brush(e){const c=$('paint'),b=c.getBoundingClientRect(),x=(e.clientX-b.left)*c.width/b.width,y=(e.clientY-b.top)*c.height/b.height,ctx=maskCanvas.getContext('2d');
 ctx.strokeStyle=ink?'white':'black';ctx.lineWidth=+$('brush').value;ctx.lineCap='round';ctx.beginPath();ctx.moveTo(...(prev||[x-.01,y]));ctx.lineTo(x,y);ctx.stroke();prev=[x,y];paint();}
$('paint').onpointerdown=e=>{$('paint').setPointerCapture(e.pointerId);prev=null;brush(e);};$('paint').onpointermove=e=>{if(prev)brush(e);};$('paint').onpointerup=$('paint').onpointercancel=()=>prev=null;
bind('erase',()=>ink=0);bind('restore',()=>ink=1);bind('close',()=>$('editor').close());bind('mask',editor);
bind('approve',async()=>{await update({op:'approve',angle:A,mask:maskCanvas.toDataURL('image/png').split(',')[1],calibrated:$('calibrated').checked,alignment:nums('align')});$('editor').close();});
bind('applyCrop',async()=>{await update({op:'adjust',angle:A,crop:nums('crop'),rotation:+$('rotation').value});$('editor').close();await editor();});
bind('lockView',()=>update({op:'lock_view',angle:A,value:!ref().locked}));
for(const kind of ['sample','sheet','view','import'])bind(kind,async()=>{const asset=await api.choose(P.id,kind);if(!asset)return;
 if(kind==='import')await start('import',{asset});else await update({op:kind==='view'?'view':'sheet',angle:A,asset});});
bind('novel',()=>start('novel'));bind('generate',()=>start('generate',{provider:$('provider').value,resolution:+$('resolution').value}));
bind('iterate',()=>start('iterate',{cycles:+$('cycles').value,minutes:+$('minutes').value,target:+$('target').value,weights:nums('weights')}));
bind('send',async()=>{const message=$('prompt').value.trim();if(!message)return;await rpc('SubmitInstruction',{message,selected:part,model:$('models').value});$('prompt').value='';});
bind('saveBrief',()=>update({op:'brief',text:$('brief').value}));bind('analyze',()=>start('analyze'));
bind('export',async()=>{const path=await api.export(P.id,P.head,$('format').value.toLowerCase(),+$('tri').value,$('clean').checked,$('ground').checked);if(path)show('Arquivo salvo em '+path);});
bind('lock',()=>update({op:'lock',base:P.head,part:selection(),value:!P.locks.includes(part)}));
for(const op of ['undo','redo'])bind(op,()=>update({op,base:P.head}));
for(const [id,name] of Object.entries({pause:'PauseJob',cancel:'CancelJob',resume:'ResumeJob'}))bind(id,()=>rpc(name,{},P.head,$('jobs').value));
bind('material',()=>actions([{op:'set_material',part_id:selection(),color:$('color').value,metallic:+$('metal').value,roughness:+$('rough').value}]));
bind('scale',()=>actions([{op:'scale_region',part_id:selection(),axis:$('axis').value,factor:+$('factor').value,pivot:$('pivot').value}]));
bind('prop',()=>{const id=selection(),s=prompt('Direção X,Y,Z no Blender e comprimento relativo à altura (separados por vírgula)','-0.25,0,-1,0.9');
 if(s){const v=s.split(',').map(Number);if(v.length!==4||v.some(n=>!Number.isFinite(n)))throw Error('São necessários quatro números');corner={prop:true,id,dir:v.slice(0,3),len:v[3]};show('Clique no ponto de encaixe sobre a peça selecionada.');}});
bind('split',()=>{const name=prompt('Nome da região (ex.: canela esquerda)');if(name){corner={id:selection(),name};angle(0);show('Clique em dois cantos opostos sobre a peça, na vista frontal.');}});
bind('newProject',async()=>{const name=prompt('Nome do projeto');if(name){const p=await rpc('CreateProject',{name});await list(p.id);}});
bind('cache',async()=>{const entries=await rpc('UpdateProject',{op:'cache'});$('cacheList').replaceChildren(...entries.map(e=>button('Limpar '+e.key.slice(0,8)+' · '+e.mib+' MiB',async()=>{await rpc('UpdateProject',{op:'cache',key:e.key});$('cache').click();})));if(!entries.length)$('cacheList').textContent='Cache vazio.';});
bind('legacy',async()=>{const n=await api.legacy();if(n!==null){show(n+' malhas na fila. Configuração da v0.4 disponível na próxima abertura.');await list(P.id);}});
for(const [id,kind] of [['locModel','modelado'],['locBlend','blender']])bind(id,async()=>{await api.locate(kind);await engines();});
bind('connect',engines);bind('wire',()=>vp?.wire());bind('frame',()=>angle(A));bind('compare',()=>$('comparison').hidden=!$('comparison').hidden);
$('overlay').oninput=()=>{const im=$('renderImage');$('comparison').classList.toggle('overlaid',+$('overlay').value>0);im.style.opacity=+$('overlay').value||1;};
$('models').onchange=()=>render();$('jobs').onchange=jobStatus;$('provider').onchange=()=>render();$('projects').onchange=()=>list($('projects').value).catch(show);
$('parts').onchange=()=>{part=$('parts').value;corner=null;lockLabel();};$('angle').replaceChildren(...angles.map((a,i)=>opt(a,names[i]+' · '+a+'°')));$('angle').onchange=()=>angle($('angle').value);
async function boot(){api=window.pywebview.api;try{vp=viewport($('viewport'),pick,show);}catch(e){show('Falha WebGL: '+e.message);}
 await list();await engines();
 async function telemetry(){try{Object.assign(cap,await api.call('GetCapabilities','',{telemetry:true}));resources();}catch(e){show(e);}setTimeout(telemetry,8000);}
 setTimeout(telemetry,8000);}
if(typeof window.pywebview?.api?.call==='function')boot().catch(show);else window.addEventListener('pywebviewready',()=>boot().catch(show),{once:true});
