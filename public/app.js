'use strict';

const $ = selector => document.querySelector(selector);
const icons = {
  layers:'M12 3 2 8l10 5 10-5z M2 12l10 5 10-5 M2 16l10 5 10-5',
  flow:'M5 3h5v5H5z M14 16h5v5h-5z M7.5 8v8a2.5 2.5 0 0 0 2.5 2.5h4 M10 5.5h4a2.5 2.5 0 0 1 2.5 2.5v8',
  book:'M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1v14',
  wrench:'M14 4a5.5 5.5 0 0 0-2.4 6.4l-8 7.9a2 2 0 0 0 3 3l8-8a5.5 5.5 0 0 0 6.5-7l-3.9 3.8-3-3L18 3a6 6 0 0 0-4 1z',
  down: 'M5 9l7 7 7-7',
  gear: 'M9 2h6l.6 2.8 2.1 1.3 2.7-.8 2.5 4.5-2.1 2.2v1l2.1 2.2-2.5 4.4-2.7-.8-2.1 1.3L15 22H9l-.6-2.4-2.1-1.2-2.7.7-2.4-4.3 2-2V11l-2-2 2.4-4.1 2.7.8 2.1-1.2z M15.5 12a3.5 3.5 0 1 0-7 0 3.5 3.5 0 0 0 7 0',
  volume: 'M3 9h4l5-5v16l-5-5H3z M16 8q3.8 4 0 8 M19 5q7 7 0 14',
  mute: 'M3 9h4l5-5v16l-5-5H3z M17 10l5 5M22 10l-5 5',
  close: 'M5 5l14 14M19 5L5 19',
  plus: 'M5 12h14M12 5v14',
  minus: 'M5 12h14',
  expand: 'M9 3H3v6M15 3h6v6M21 15v6h-6M9 21H3v-6',
  keyboard: 'M4 5h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V7q0-2 2-2zM6 9h.1M10 9h.1M14 9h.1M18 9h.1M6 12h.1M10 12h.1M14 12h.1M18 12h.1M8 15h8',
};
function icon(name) {
  return `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${icons[name]}"/></svg>`;
}
document.querySelectorAll('[data-icon]').forEach(el => el.innerHTML = icon(el.dataset.icon));

// Pixel lettering and dock sprites are drawn locally, with no external fonts.
function wordmark(canvas) {
  const glyphs = {
    Q:[14,27,27,27,27,27,14,3], u:[0,0,27,27,27,27,15], o:[0,0,14,27,27,27,14],
    V:[27,27,27,27,27,14,4], a:[0,0,14,3,15,27,15], d:[3,3,15,27,27,27,15],
    i:[3,0,3,3,3,3,3], s:[0,0,15,24,14,3,30], ' ':[],
  };
  canvas.width = 47;
  canvas.height = 8;
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = '#f7f2ff';
  let x = 0;
  for (const c of 'Quo Vadis') {
    const w = c === 'i' ? 2 : c === ' ' ? 3 : 5;
    glyphs[c].forEach((bits,y) => {
      for (let n = 0; n < w; n++) if (bits & (1 << n)) ctx.fillRect(x+w-n-1,y,1,1);
    });
    x += w+1;
  }
}
wordmark($('#wordmark'));

const sprites = {
  agent: [
    '.......pp.......','......pwwp......','.......pp.......','...pppppppppp...',
    '..pwwwwwwwwwwp..','.pwwppppppppwwp.','.ppllllllllllpp.','vpplltllltlllppv',
    'vpplltllltlllppv','vppllllllllllppv','..pppppppppppp..','...vvvvvvvvvv...',
    '.....ppwwpp.....','....vppttppv....','....vppppppv....','................',
  ],
  atlas: [
    '...........ttt..','.........ttggt..','.......ttggght..','.....ttgggghht..',
    '...ttgggwwgggt..','.ttgggwwgggggt..','.tgggggggggtth..','.tgggggggttwwh..',
    '.tgggggttwwwsh..','.tgggttwwwsshg..','.tgttwwwsshgg...','.ttwwwrshgg.....',
    '.hwwssrrg.......','.hssgg.r........','..gg............','................',
  ],
  tools: [
    '................','...oooooooooo...','..oyyyyyyyyyyo..','.owwwwwwwwwwwo..',
    '.odddddddddddo..','.odttdyyyyyydo..','.odddddddddddo..','..rrrrrrrrrrr...',
    '.oyyyyyyyyyyyo..','.odddddddddddo..','.odttdyyyyyydo..','.odddddddddddo..',
    '.orrrrrrrrrrro..','..rr.......rr...','................','................',
  ],
  notes: [
    '................','..yyyyyyyyyo....','..ywwwwwwyyyo..','..ywwwwwwyyyyo..',
    '..ywwwwwwyyyyyo.','..ywwwwwwwwwwyo.','..ywrrrrrrrwwyo.','..ywwwwwwwwwwyo.',
    '..ywrrrrrrrwwyo.','..ywwwwwwwwwwyo.','..ywrrrrwwwwwyo.','..ywwwwwwwwwwyo.',
    '..yyyyyyyyyyyyo.','..ooooooooooooo.','................','................',
  ],
  activity: [
    '......bbbb......','....bbwwwwbb....','...bwwwwwwwwb...','..bwwwwddwwwwb..',
    '.bwwwwwddwwwwwb.','.bwwwwwddwwwwwb.','bwwwwwwddwwwwwwb','bwwwwwwddwwwwwwb',
    'bwwwwwwwddwwwwwb','bwwwwwwwwddwwwwb','.bwwwwwwwwdwwwb.','.bwwwwwwwwwwwwb.',
    '..bbwwwwwwwwbb..','...bbwwwwwwbb...','....sbbbbbb....','......ssss......',
  ],
  face: [
    '.....llllll.....','...llppllvvll...','..llvvlllvvvll..','..lvvllvllddlll.',
    '.llvlllllvlllll.','.ldllwlldldllll.','.lllddllddllldl.','.llddldeflllell.',
    '.vvllfeeffeeell.','.pvleleddfeledl.','.pvleleddfelldl.','.pvleefffffeell.',
    '..vldfeeeeffdl..','...lldddddddl...','..llvvplllpvvll.','.llvvvvpvpvvvvl.',
  ]
};
function sprite(name,canvas=document.createElement('canvas')) {
  const colors = {p:'#c19bff', v:'#8451d9', w:'#fff5dc', l:'#271b44', d:'#45335a', b:'#91bfff',
    s:'#768ac5', t:'#7dffdb', g:'#28b896', h:'#167277', o:'#fb9857', y:'#ffd47a', r:'#bd5f48',
    e:'#f6bb92', f:'#c67668'};
  canvas.width = canvas.height = 16;
  canvas.setAttribute('aria-hidden','true');
  const ctx = canvas.getContext('2d');
  sprites[name].forEach((line,y) => [...line].forEach((pixel,x) => {
    if (pixel === '.') return;
    ctx.fillStyle = colors[pixel];
    ctx.fillRect(x,y,1,1);
  }));
  return canvas;
}
sprite('face',$('#face'));
const apps = {agent:'Main Agent', library:'Atlas', computer:'Tools', notes:'Catatan', activity:'Aktivitas'};
const roomIcons = {agent:'agent',library:'atlas',computer:'tools'};
const titles = {...apps, collection:'Atlas',rags:'Koleksi Atlas',ragForm:'Tambah RAG', monitor:'Workspace Monitoring', settings:'Pengaturan', models:'Model AI', agents:'Agent workspace', memory:'Memory & chats', space:'K41 HQ', keys:'Pintasan keyboard'};
const dock = $('#dock');
for (const [id,name] of Object.entries(apps)) {
  if (id === 'notes') dock.insertAdjacentHTML('beforeend','<span class="sep"></span>');
  const btn = document.createElement('button');
  if (roomIcons[id]) btn.dataset.room=id;
  else btn.dataset.open=id;
  btn.title = name + ' (' + (Object.keys(apps).indexOf(id)+1) + ')';
  btn.append(sprite(roomIcons[id] || id),name);
  dock.append(btn);
}

function load(key,fallback) {
  try { return JSON.parse(localStorage.getItem('qv.'+key)) ?? fallback }
  catch { return fallback }
}
function save(key,value) {
  try { localStorage.setItem('qv.'+key,JSON.stringify(value)); return true }
  catch { return false }
}
const prefs = {sound:false, calm:false, labels:true, ...load('settings',{})};
const local = ['127.0.0.1','localhost'].includes(location.hostname);
if (!local && location.protocol !== 'file:') $('#local').lastChild.nodeValue = 'Web';
const fmt = new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Jakarta',hour:'2-digit',minute:'2-digit'});
function clock() { $('#clock').innerHTML = fmt.format(new Date())+' <small>WIB</small>' }
clock();
setInterval(clock,10000);

let audio;
function chime() {
  if (!prefs.sound || !window.AudioContext) return;
  audio ??= new AudioContext();
  const osc=audio.createOscillator(), amp=audio.createGain();
  const t=audio.currentTime;
  osc.type='triangle';
  osc.frequency.setValueAtTime(720,t);
  osc.frequency.setValueAtTime(980,t+.045);
  amp.gain.setValueAtTime(.06,t);
  amp.gain.exponentialRampToValueAtTime(.001,t+.12);
  osc.connect(amp).connect(audio.destination);
  osc.start();
  osc.stop(t+.13);
}
function settings() {
  document.body.classList.toggle('calm',prefs.calm);
  document.body.classList.toggle('no-labels',!prefs.labels);
  const sound=$('#sound');
  sound.innerHTML=icon(prefs.sound?'volume':'mute');
  sound.setAttribute('aria-pressed',prefs.sound);
  sound.title=prefs.sound?'Matikan suara':'Aktifkan suara';
}
settings();
$('#sound').onclick=()=> {
  prefs.sound=!prefs.sound;
  settings();
  save('settings',prefs);
  chime();
};

const viewport=$('#viewport'), scene=$('#scene');
const clamp=(num,min,max)=>Math.min(max,Math.max(num,min));
let zoom=1, centerX=.5, centerY=.5;
let w,h;
function fit() {
  const vw=viewport.clientWidth,vh=viewport.clientHeight;
  // Keep the desks reachable on narrow phones and allow some floor cropping on widescreens.
  w=Math.max(vw,vh*1.76)*zoom;
  h=Math.max(vh*zoom,w/2.16);
  centerX=clamp(centerX,vw/(2*w),1-vw/(2*w));
  centerY=clamp(centerY,vh/(2*h),1-vh/(2*h));
  Object.assign(scene.style,{width:w+'px',height:h+'px',left:vw/2-w*centerX+'px',top:vh/2-h*centerY+'px'});
  viewport.classList.toggle('pan',w>vw || h>vh);
  $('[data-zoom="0"]').textContent=Math.round(zoom*100)+'%';
  $('[data-zoom="-1"]').disabled=zoom<=1;
  $('[data-zoom="1"]').disabled=zoom>=2;
  $('#zoom').classList.toggle('zoomed',zoom>1);
}
function magnify(step) {
  zoom=step?clamp(zoom+step*.25,1,2):1;
  if(zoom===1) centerX=centerY=.5;
  fit();
}
document.querySelectorAll('[data-zoom]').forEach(b=>b.onclick=()=>magnify(Number(b.dataset.zoom)));
new ResizeObserver(fit).observe(viewport);
fit();
let drag;
viewport.addEventListener('pointerdown',e=>{
  if (e.button!==0) return;
  drag={id:e.pointerId,x:e.clientX,y:e.clientY,cx:centerX,cy:centerY};
});
viewport.addEventListener('pointermove',e=>{
  if (!drag || e.pointerId!==drag.id) return;
  const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
  if (!viewport.classList.contains('drag') && Math.hypot(dx,dy)<6) return;
  viewport.setPointerCapture(e.pointerId);
  viewport.classList.add('drag');
  centerX=drag.cx-dx/w;
  centerY=drag.cy-dy/h;
  fit();
});
for(const type of ['pointerup','pointercancel','lostpointercapture']) viewport.addEventListener(type,e=>{
  if(type==='lostpointercapture' && e.target!==viewport)return;
  drag=null;
  viewport.classList.remove('drag');
});
for (const station of document.querySelectorAll('.station, #cat')) station.addEventListener('focus',()=>{
  if (!station.matches(':focus-visible')) return;
  centerX=(station.offsetLeft+(station.id==='cat'?station.offsetWidth/2:0))/w;
  centerY=station.id==='cat' ? .70 : .45;
  fit();
});
const fullscreen=$('#fullscreen');
if(!document.fullscreenEnabled) fullscreen.hidden=true;
fullscreen.onclick=async()=>{
  try {
    if(document.fullscreenElement) await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  } catch { notify('Layar penuh tidak tersedia di browser ini.') }
};
const lights=[[32,8],[44,2],[63,7],[67,13],[36,20],[40.5,28],[51,22],[59,27],[57,20],[66,24],[86,25],[90,28],[96,32],[97,27],[94,23]];
lights.forEach(([x,y],i)=>{
  const dot=document.createElement('b');
  dot.className=i<4?'star':i>=10?'led':'';
  Object.assign(dot.style,{left:x+'%',top:y+'%',animationDelay:-i*.74+'s'});
  $('.lights').append(dot);
});

const dialog=$('dialog'), content=$('#content');
let toastTimer;
function notify(message) {
  $('#toast').textContent=message;
  clearTimeout(toastTimer);
  toastTimer=setTimeout(()=>$('#toast').textContent='',2500);
}
function element(tag,text,cls) {
  const node=document.createElement(tag);
  node.textContent=text;
  if(cls) node.className=cls;
  return node;
}

const modeLabels={
  extract:'Petikan sumber', service:'Jawaban External RAG', model:'Model lokal', ai:'Model AI · tanpa RAG', orchestration:'Selective agent routing', memory:'Memory workspace',
  fallback:'Model tidak tersedia atau jawaban tidak valid · Petikan sumber',
  ambiguous:'Pilih konsep', insufficient:'Bukti belum cukup'
};

function renderMessage({text,cls='reply',result}) {
  const bubble=element('div','',cls);
  if(result) {
    bubble.append(element('small',modeLabels[result.mode],'answer-mode'));
    if(result.mode==='orchestration') {
      const m=result.metrics;
      bubble.append(element('small',result.routing+' · '+m.model_calls+' inferensi · '+m.not_selected+' Sub-Agent tidak dipilih','answer-mode'));
      const u=m.known_usage;
      bubble.append(element('small','Token '+(m.usage_complete?'dilaporkan':'dilaporkan sebagian')+': '+u.prompt_tokens+' masuk · '+u.completion_tokens+' keluar','answer-mode'));
      if(m.budget_reached)bubble.append(element('small','Ambang token tercapai; bukan batas biaya keras.','answer-mode'));
      for(const step of result.steps) {
        const item=element('details','','reference');
        item.open=true;
        item.append(element('summary',step.name+' · '+step.status+(step.model?' · '+step.account+' / '+step.model:'')));
        if(step.memory)item.append(element("small","Memory: "+step.memory.memory_count+" · History: "+step.memory.history_count+" · "+step.memory.chars+" karakter"));
        if(step.model_usage)item.append(element('small','Token: '+step.model_usage.prompt_tokens+' masuk · '+step.model_usage.completion_tokens+' keluar'));
        if(step.truncated)item.append(element('small','Output dipotong pada batas karakter.'));
        item.append(element('pre',step.answer || step.error || ''));
        for(const source of step.sources||[]) {
          const ref=element('details','','reference');
          ref.append(element('summary',source.title+' · '+source.collection));
          if(source.path)ref.append(element('small',source.path+' · baris '+source.start+'–'+source.end));
          ref.append(element('pre',source.evidence||source.excerpt||''));
          item.append(ref);
        }
        bubble.append(item);
      }
    }
    if(result.mode==='ai')bubble.append(element('small',result.account+' · '+result.model,'answer-mode'));
    if(result.memory)bubble.append(element('small','Memory: '+result.memory.memory_count+' · History: '+result.memory.history_count+' · '+result.memory.chars+' karakter','answer-mode'));
    if(result.effective_query)bubble.append(element('small','Konteks pertanyaan: '+result.effective_query,'answer-mode'));
    if(result.metrics?.generation_attempted && result.metrics.model_usage) {
      const {prompt_tokens,completion_tokens}=result.metrics.model_usage;
      bubble.append(element('small','Token model: '+prompt_tokens+' masuk · '+completion_tokens+' keluar','answer-mode'));
    }
  }
  if(result?.mode!=='orchestration')bubble.append(document.createTextNode(text));
  result?.sources.forEach((source,i)=>{
    if(source.evidence && !source.excerpt) {
      const item=element('details','','reference');
      item.append(element('summary',`[${i+1}] ${source.title}`),element('pre',source.evidence));
      bubble.append(item);
      return;
    }
    if(!source.excerpt) {
      bubble.append(element('div',`[${i+1}] ${source.title}`,'reference'));
      return;
    }
    const item=element('details','','reference');
    item.append(element('summary',`[${i+1}] ${source.title}`),
      element('small',`${source.path} · baris ${source.start}–${source.end}`+
        (source.resource_id?` · ${source.resource_id} · ${source.revision}`:"")),
      element('pre',source.excerpt));
    bubble.append(item);
  });
  return bubble;
}

// Mounted once. A room switch keeps the draft, transcript and pending question in this tab.
const atlasServer=local && location.protocol==='http:';
function showAgent() {
  const room=$('#agent'), field=$('#prompt'), form=$('#prompt-form');
  const send=form.querySelector('button'), suggestions=$('#agent .chips');
  $('#agent-title').prepend(sprite('agent'));
  $('.compass-link').prepend(sprite('atlas'));
  if(!atlasServer) $('.agent-start p').textContent='Perintah lokal tersedia. Untuk bertanya ke Atlas Compass, jalankan python3 serve.py dan buka http://127.0.0.1:4141.';

  // One user-selected conversation can continue across model/agent switches.
  // Server-side actor and workspace boundaries determine which history is injected.
  const intro=$('.agent-start p'), original=intro.textContent;
  const initial={name:$('.compass-link span').textContent,kind:'builtin'};
  let defaultRag=initial;
  const active={rag:initial,log:$('#agent .log')};
  function select(rag) {
    if(active.busy){notify('Tunggu tugas aktif selesai sebelum mengganti mode.');return false;}
    if(active.rag.id!==rag.id)active.externalMode=null;
    active.rag=rag;
    const next=active;
    $('.compass-link span').textContent=['ai','orchestration'].includes(rag.kind)?'Atlas / RAG':rag.name;
    $('.compass-link').title='Pilih sumber RAG';
    $('.ai-link span').textContent=rag.kind==='ai'?rag.name:'Model AI';
    $('.ai-link').title=rag.kind==='ai'?rag.description:'Pilih dan kelola model AI';
    $('.agent-link span').textContent=rag.kind==='orchestration'?rag.name:'Agents';
    const builtin=rag.kind==='builtin';
    suggestions.hidden=!builtin;
    $('.agent-start h3').textContent=builtin?'Mau mulai dari mana?':rag.name;
    intro.textContent=builtin ? original : (rag.description || 'Ajukan pertanyaan tentang koleksi ini.');
    $('#agent .destination')?.remove();
    $('#agent .external-mode')?.remove();
    if(rag.kind==='service') {
      const notice=element('small','Pertanyaan dikirim ke '+rag.endpoint,'destination');
      $('#prompt-form').prepend(notice);
      if(rag.capabilities?.retrieve && rag.capabilities?.ask) {
        const modes=element('select','','external-mode');
        modes.setAttribute('aria-label','Mode External RAG');
        modes.add(new Option('Retrieval · Atlas', 'retrieve'));
        modes.add(new Option('Jawaban · External RAG', 'ask'));
        modes.value=next.externalMode || 'retrieve';
        modes.onchange=()=>{next.externalMode=modes.value};
        $('#prompt-form').prepend(modes);
      }
    }
    updateControls();
    return true;
  }

  function updateControls() {
    send.disabled=active.busy || !field.value.trim();
    suggestions.querySelectorAll('button').forEach(button=>button.disabled=Boolean(active.busy));
  }
  function resizePrompt() {
    field.style.height='auto';
    field.style.height=field.scrollHeight+'px';
    $('#prompt-count').textContent=field.value.length+' / 500';
    updateControls();
  }
  field.addEventListener('input',resizePrompt);
  let promptWidth=0;
  new ResizeObserver(([entry])=>{
    if(promptWidth!==entry.contentRect.width) {
      promptWidth=entry.contentRect.width;
      resizePrompt();
    }
  }).observe(form);

  function message(text,cls,result,session=active) {
    room.classList.add('started');
    const log=session.log;
    const bubble=renderMessage({text,cls,result});
    log.append(bubble);
    if(log.childElementCount>30)log.firstElementChild.remove();
    if(session===active)log.scrollTop=result ? bubble.offsetTop : log.scrollHeight;
    else session.scroll=Number.MAX_SAFE_INTEGER;
    return bubble;
  }

  async function ask(query) {
    if(!atlasServer)return message('Buka Quo Vadis melalui server lokal untuk bertanya.');
    const session=active;
    session.busy=true;
    updateControls();
    const pending=message('Mencari jawaban…','reply');
    try {
      if(session.rag.kind==='orchestration') {
        const result=await memoryInfer('agent',{...session.rag.config,query});
        pending.remove();message(result.answer,'reply',result,session);return;
      }
      if(session.rag.kind==='ai') {
        const result=await memoryInfer('ai',{id:session.rag.accountId,revision:session.rag.revision,model:session.rag.modelKey,query});
        pending.remove();message(result.answer,'reply',result,session);return;
      }
      if(!session.rag.id)await refreshRags();
      if(!session.rag.id)throw new Error('Pilih atau tambahkan RAG di rak Atlas.');
      const request={id:session.rag.id,revision:session.rag.revision,query};
      if(session.rag.kind==='service' && session.rag.connector && session.externalMode)request.external_mode=session.externalMode;
      const result=await memoryInfer('rag',request);
      pending.remove();
      message(result.answer,'reply',result,session);
    } catch(error) {
      pending.remove();
      message(error.message,'reply',null,session);
    } finally {
      session.busy=false;
      updateControls();
    }
  }
  function run(input) {
    const raw=input.trim();
    if(!raw || active.busy)return;
    message(raw,'user');
    if(input===field.value)field.value='';
    resizePrompt();
    const cmd=raw.replace(/^\/?(?:buka\s+)?/i,'');
    if(/^(?:panduan|bantuan)$/i.test(cmd)) return openPanel('collection');
    if(/^koleksi$/i.test(cmd)) return openPanel('rags');
    if(/^(?:memory|kelola memory|chat history)$/i.test(cmd)) return openPanel('memory');
    if(/^(?:agents?|sub-agent|kelola agent)$/i.test(cmd)) return openPanel('agents');
    if(/^(?:model ai|kelola model)$/i.test(cmd)) return openPanel('models');
    if(/^atlas$/i.test(cmd)) return switchRoom('library');
    if(/^tools$/i.test(cmd)) return switchRoom('computer');
    if(/^kantor$/i.test(cmd)) return switchRoom('office');
    if(/^monitoring$/i.test(cmd)) return openPanel('monitor');
    if(/^(?:catatan|notes?)$/i.test(cmd)) return openPanel('notes');
    if(/^(?:aktivitas|riwayat)$/i.test(cmd)) return openPanel('activity');
    if(/^pengaturan$/i.test(cmd)) return openPanel('settings');
    return ask(raw);
  }
  form.onsubmit=e=>{e.preventDefault();run(field.value)};
  field.onkeydown=e=>{
    if(e.key==='Enter' && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      if(!send.disabled && !e.repeat) form.requestSubmit();
    }
  };
  const topics=atlasServer ? [
    ['layers','Arsitektur','Bagaimana arsitektur Quo Vadis?'],
    ['flow','Alur kerja','Jelaskan logic flow Quo Vadis.'],
    ['book','Integrasi RAG','Bagaimana cara integrasi RAG sendiri ke Atlas?'],
    ['wrench','Integrasi tool','Bagaimana cara menambahkan tool sendiri?']
  ] : [['book','Panduan'],['flow','Monitoring'],['layers','Catatan']];
  for(const [symbol,label,query] of topics) {
    const btn=element('button',label,'outline');
    btn.insertAdjacentHTML('afterbegin',icon(symbol));
    btn.title=query || label;
    btn.onclick=()=>run(query || label);
    suggestions.append(btn);
  }
  return {
    select,
    get current() {return active.rag},
    get busy() {return active.busy},
    setDefault(rag) {
      defaultRag=rag || {name:'Pilih RAG',description:'Buka rak Atlas untuk memilih atau menambahkan koleksi.'};
      if(active.rag.kind==='builtin' || !active.rag.id) {
        // refreshRags may run during the first prompt; do not change a selected AI/agent.
        if(active.busy)active.rag=defaultRag;else select(defaultRag);
      }
    },
    forgetAccount(accountId) {
      // Selected revisions remain stale rather than switching silently.
    },
    forget(id) {
      if(active.rag.id===id&&!active.busy)select(defaultRag);
    },
    loadConversation(info,turns) {
      if(active.busy){notify('Tunggu tugas aktif selesai.');return false;}
      active.log.replaceChildren();
      field.value='';resizePrompt();
      for(const t of turns||[]) {
        message(t.question,'user');
        message(t.actor+' · '+t.answer,'reply');
      }
      room.classList.toggle('started',active.log.childElementCount>0);
      $('.memory-link span').textContent=info?(info.temporary?'Temporary Chat':info.title):'Memory';
      return true;
    }
  };
}
const agent=showAgent();

function showSettings() {
  for (const [key,label] of Object.entries({labels:'Label karakter',sound:'Efek suara',calm:'Kurangi animasi'})) {
    const wrap=element('label',label,'setting');
    const toggle=document.createElement('input');
    toggle.type='checkbox';
    toggle.checked=prefs[key];
    toggle.onchange=()=>{
      prefs[key]=toggle.checked;
      settings();
      save('settings',prefs);
      if(key==='sound')chime();
    };
    wrap.append(toggle);
    content.append(wrap);
  }
  content.insertAdjacentHTML('beforeend','<button class="outline" data-open="keys">Pintasan keyboard</button><small>Preferensi disimpan di browser ini.</small>');
}
function showKeys() {
  const shortcuts=[...Object.values(apps).map((label,i)=>[i+1,label]),['M','Workspace Monitoring'],['+ / −','Zoom kantor'],['0','Atur ulang tampilan'],['Esc','Tutup panel atau kembali ke kantor'],['?','Pintasan keyboard']];
  if(document.fullscreenEnabled)shortcuts.push(['F','Layar penuh']);
  for(const [key,label] of shortcuts) {
    const row=element('div',label,'row');
    row.append(element('kbd',key));
    content.append(row);
  }
  content.append(element('p','Geser kantor untuk menjelajahi bagian yang berada di luar layar.'));
}
function showSpace() {
  content.innerHTML=`<p>Pilih ruang</p>
    <nav class="room-menu" aria-label="Pilih ruang"></nav>
    <button class="outline" data-open="monitor">Workspace Monitoring</button>
    <button class="outline" data-open="settings">Pengaturan workspace</button>`;
  for(const [id,{name}] of Object.entries(rooms)) {
    const btn=element('button',name,'outline');
    btn.dataset.room=id;
    if(id===currentRoom)btn.setAttribute('aria-current','page');
    $('.room-menu').append(btn);
  }
}

const panels={settings:showSettings,keys:showKeys,space:showSpace};
function openPanel(id,value) {
  dialog.classList.toggle('monitor',id==='monitor');
  dialog.classList.toggle('folio',id==='collection');
  const title=$('#title');
  title.replaceChildren();
  if(sprites[id]) title.append(sprite(id));
  title.append(titles[id]);
  content.replaceChildren();
  if(!dialog.open)dialog.showModal();
  panels[id](value);
  content.scrollTop=0;
  chime();
}
document.addEventListener('click',e=>{
  const btn=e.target.closest('[data-open]');
  if(btn)openPanel(btn.dataset.open);
});
$('#close').onclick=()=>dialog.close();
dialog.addEventListener('click',e=>{
  const bounds=dialog.getBoundingClientRect();
  if(e.target===dialog && (e.clientX<bounds.left||e.clientX>bounds.right||e.clientY<bounds.top||e.clientY>bounds.bottom)) dialog.close();
});
document.addEventListener('keydown',e=>{
  if(e.ctrlKey||e.metaKey||e.altKey||dialog.open||e.repeat||e.isComposing)return;
  if(e.target.matches?.('textarea,input,select')||e.target.isContentEditable)return;
  if(/^[1-5]$/.test(e.key))dock.querySelectorAll('button')[Number(e.key)-1].click();
  if(e.key.toLowerCase()==='m')openPanel('monitor');
  if(e.key==='?')openPanel('keys');
  if(e.key.toLowerCase()==='f' && document.fullscreenEnabled)fullscreen.click();
  if($('#viewport').inert)return;
  if(e.key==='+'||e.key==='=')magnify(1);
  if(e.key==='-')magnify(-1);
  if(e.key==='0')magnify(0);
});
