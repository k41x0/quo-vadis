'use strict';

const events=load('activity',[]);
function record(message) {
  events.unshift({at:Date.now(),message});
  events.splice(50);
  save('activity',events);
}
function showActivity() {
  if (!events.length) {
    content.innerHTML='<p>Belum ada aktivitas. Perubahan catatan akan muncul di sini.</p>';
    return;
  }
  content.innerHTML='<div class="row"><small>Hingga 50 aktivitas di browser ini</small><button class="outline">Hapus riwayat</button></div>';
  content.querySelector('button').onclick=()=>{
    if (!confirm('Hapus seluruh riwayat aktivitas di browser ini?')) return;
    events.length=0;
    save('activity',events);
    showActivity();
  };
  for(const e of events) {
    const el=element('div','','item');
    el.append(element('small',new Date(e.at).toLocaleString('id-ID',{dateStyle:'medium',timeStyle:'short'})),element('p',e.message));
    content.append(el);
  }
}

let note=load('note','');
function showNotes() {
  content.innerHTML=`<p>Catatan pribadi di browser ini.</p>
    <textarea id="memo" rows="10" maxlength="30000" placeholder="Tulis ide, tugas, atau tautan…" aria-label="Catatan pribadi"></textarea>
    <div class="row"><small role="status" id="saved"></small><button class="outline" id="download">Unduh .txt</button></div>`;
  const memo=$('#memo');
  memo.value=note;
  let recorded=false;
  memo.oninput=()=>{
    note=memo.value;
    $('#saved').textContent=save('note',note)?'Tersimpan otomatis':'Penyimpanan diblokir. Unduh salinan.';
    if(!recorded) record('Catatan diperbarui');
    recorded=true;
  };
  $('#download').onclick=()=>{
    const link=document.createElement('a');
    link.href=URL.createObjectURL(new Blob([note],{type:'text/plain'}));
    link.download='quo-vadis.txt';
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),1000);
  };
  memo.focus();
}

Object.assign(panels,{notes:showNotes,activity:showActivity});

sprites.monitor = [
  '................','..dd........dd..','..dod......dod..','..doyddddddoyd..',
  '..dooyorroyood..','.dooooroorooood.','.doyyyyyyyyyyod.','.dyyddyyyyddyyd.',
  '.dyyddyyyyddyyd.','.dywwwwrrwwwwyd.','.dwwwwdwwdwwwwd.','..dwwwwwwwwwwd..',
  '...ddyyyyyydd...','.....dddddd.....','................','................',
];
// Tools room is intentionally unavailable. The existing local panels remain independent.

const monitorLabels={ai:'AI accounts',rag:'RAG',agent:'Agents',task:'Tasks',memory:'Memory',system:'Local resources'};
const monitorStates={healthy:'Healthy',warning:'Warning',critical:'Critical',stale:'Stale',unknown:'Belum teramati'};
async function monitorRequest(path='',data) {
  if(!atlasServer)throw new Error('Jalankan python3 serve.py untuk menggunakan Monitoring lokal.');
  const response=await fetch('/api/monitoring'+path,{method:data?'POST':'GET',cache:'no-store',
    headers:data?{'Content-Type':'application/json'}:{},body:data?JSON.stringify(data):undefined});
  const result=await response.json();
  if(!response.ok)throw new Error(result.error||'Monitoring tidak tersedia.');
  return result;
}
function updateCat(data) {
  const cat=$('#cat'), count=data?.alerts.filter(a=>!a.acknowledged).length||0;
  cat.toggleAttribute('data-alert',count>0);
  cat.title=data ? (count ? 'Workspace Monitoring · '+count+' alert' : titles.monitor) : 'Workspace Monitoring · data tidak tersedia';
  cat.setAttribute('aria-label',cat.title);
}
async function refreshCat(){
  if(!atlasServer)return;
  try{updateCat(await monitorRequest());}catch{updateCat(null);}
}
refreshCat();
setInterval(refreshCat,15000);

async function showMonitor() {
  const root=element('div','','stack');content.append(root);
  const status=element('p','Memuat monitoring…');status.setAttribute('role','status');root.append(status);
  const actions=element('div','','row'), panel=element('div','','stack');root.append(actions,panel);
  let data, catalog={};
  const run=async fn=>{
    status.textContent='';for(const b of actions.querySelectorAll('button'))b.disabled=true;
    try{await fn();}catch(e){status.textContent=e.message;}
    finally{for(const b of actions.querySelectorAll('button'))b.disabled=false;}
  };
  const refresh=async()=>{data=await monitorRequest();updateCat(data);render();};
  function label(category,id){return catalog[category]?.find(x=>x.id===id)?.name||id;}
  function render(){
    panel.replaceChildren();
    const enabled=Object.entries(data.config.categories).filter(([,r])=>r.enabled);
    panel.append(element('p',enabled.length ? 'Monitoring pasif aktif untuk '+enabled.map(([k])=>monitorLabels[k]).join(', ')+'.' : 'Monitoring belum diaktifkan. Atur komponen yang ingin dipantau.'));
    const summary=element('div','','domain-counts');
    for(const [value,title] of [[data.event_count,'Observasi'],[data.active,'Berjalan'],[data.alerts.filter(a=>!a.acknowledged).length,'Alert baru']]){
      const tile=element('div','');tile.append(element('b',value),element('small',title));summary.append(tile);
    }
    panel.append(summary,element('p','Usage teramati: '+data.usage.prompt_tokens+' input / '+data.usage.completion_tokens+' output tokens; '+data.usage.unknown+' observasi usage tidak dilaporkan. Bukan tagihan provider.'));
    for(const [category] of enabled){
      const section=element('div','','item');section.append(element('strong',monitorLabels[category]));
      const targets=data.targets.filter(t=>t.category===category);
      if(!targets.length)section.append(element('p','Belum ada observasi. Tidak berarti offline.'));
      for(const t of targets){
        const line=element('div','','row');
        line.append(element('span',label(category,t.target)),element('small',monitorStates[t.status]+' · '+t.count+' observasi'+(t.active?' · '+t.active+' berjalan':'')));
        section.append(line);
        if(t.latest)section.append(element('small',new Date(t.latest.at*1000).toLocaleString()+' · '+t.latest.duration_ms+' ms · '+Object.entries(t.latest.metrics).map(([k,v])=>k+': '+v).join(' · ')));
      }
      panel.append(section);
    }
    if(data.alerts.length)panel.append(element('h3','Alerts'));
    for(const a of data.alerts){
      const item=element('div','','item');item.append(element('p',monitorLabels[a.category]+' / '+label(a.category,a.target)+' · '+a.reasons.join(', ')),
        a.acknowledged?element('small','Diakui; kondisi belum tentu selesai.'):aiButton('Akui alert',()=>run(async()=>{data=await monitorRequest('/ack',{id:a.id});updateCat(data);render();})));
      panel.append(item);
    }
    if(data.events.length)panel.append(element('h3','Observasi terakhir (maks. 100)'));
    for(const e of data.events){
      const item=element('div','','item');
      item.append(element('small',new Date(e.at*1000).toLocaleString()),element('p',monitorLabels[e.category]+' / '+label(e.category,e.target)+' · '+e.status+' · '+e.duration_ms+' ms'));panel.append(item);
    }
    if(data.config.categories.system.enabled && (!data.config.categories.system.targets.length||data.config.categories.system.targets.includes('local')))
      panel.prepend(aiButton('Ambil sampel resource lokal',()=>run(async()=>{data=await monitorRequest('/sample',{});render();updateCat(data);})));
  }
  async function settings(){
    const config=JSON.parse(JSON.stringify(data.config));
    panel.replaceChildren(element('p','Pilih kategori dan target. Tidak ada permintaan model atau pemeriksaan situs tambahan.'));
    const registries=await Promise.allSettled([aiRequest(),atlasRequest(),agentRequest(),memoryRequest()]);
    if(!root.isConnected)return;
    const values=registries.map(r=>r.status==='fulfilled'?r.value:{});
    if(registries.some(r=>r.status==='rejected'))status.textContent='Sebagian registry tidak tersedia; target tersimpan tetap dipertahankan.';
    catalog={ai:values[0].accounts||[],rag:values[1].items||[],agent:[{id:'main',name:'Main Agent'},...(values[2].agents||[])],
      memory:values[3].workspaces||[],task:[{id:'orchestration',name:'Orchestration'}],system:[{id:'local',name:'Local process'}]};
    const form=element('form','','ai-form');panel.append(form);
    function numeric(parent,label,object,key,min,max){
      const input=aiInput(parent,label,{type:'number',min,max,value:object[key],required:true});
      input.oninput=()=>{object[key]=Number(input.value);};
    }
    function check(parent,label,object,key){
      const input=element('input','');input.type='checkbox';input.checked=object[key];input.onchange=()=>{object[key]=input.checked;};aiField(parent,label,input);
    }
    numeric(form,'Retensi (hari)',config,'retention_days',1,90);
    numeric(form,'Sampling resource otomatis (detik; 0 = manual, 15–3600)',config,'sample_seconds',0,3600);
    const selectors=[];
    for(const [category,rule] of Object.entries(config.categories)){
      const card=element('fieldset','','ai-card');card.append(element('legend',monitorLabels[category]));form.append(card);
      check(card,'Aktifkan',rule,'enabled');check(card,'Alert',rule,'alerts');check(card,'Simpan metrik numerik',rule,'record_metrics');
      const all=element('input','');all.type='checkbox';all.checked=!rule.targets.length;aiField(card,'Semua target kategori ini',all);
      const select=element('select','');select.multiple=true;select.disabled=all.checked;
      const choices=new Map(catalog[category].map(x=>[x.id,x.name]));
      for(const id of rule.targets)if(!choices.has(id))choices.set(id,id+' (profil tidak tersedia)');
      for(const [id,name] of choices){const option=new Option(name,id);option.selected=rule.targets.includes(id);select.add(option);}
      all.onchange=()=>{select.disabled=all.checked;};aiField(card,'Target pilihan',select);selectors.push([rule,all,select]);
      numeric(card,'Kegagalan beruntun sebelum alert',rule,'failure_threshold',1,20);
      numeric(card,'Ambang latency ms (0 = mati)',rule,'latency_ms',0,600000);
      numeric(card,'Stale menit (0 = mati)',rule,'stale_minutes',0,43200);
      if(category==='system'){
        numeric(card,'CPU % satu core (0 = mati)',rule,'cpu_percent',0,10000);
        numeric(card,'Peak RSS MB (0 = mati)',rule,'peak_rss_mb',0,1000000);
        numeric(card,'Disk terpakai % (0 = mati)',rule,'disk_used_percent',0,100);
      }
    }
    const submit=element('button','Simpan pengaturan','action');form.append(submit);
    form.onsubmit=event=>{
      event.preventDefault();
      run(async()=>{
        for(const [rule,all,select] of selectors){
          rule.targets=all.checked?[]:Array.from(select.selectedOptions,o=>o.value);
          if(!all.checked&&!rule.targets.length)throw new Error('Pilih target atau aktifkan semua target.');
        }
        submit.disabled=true;
        try{data=await monitorRequest('/settings',config);updateCat(data);render();}finally{submit.disabled=false;}
      });
    };
  }
  function clearPanel(){
    panel.replaceChildren(element('p','Hapus observasi lokal. Pengaturan tetap disimpan.'));
    const select=aiSelect(panel,'Kategori',{all:'Semua',...monitorLabels});
    panel.append(aiButton('Hapus observasi',()=>run(async()=>{
      if(!confirm('Hapus observasi '+select.value+'?'))return;
      data=await monitorRequest('/clear',{category:select.value});updateCat(data);render();
    })));
  }
  actions.append(aiButton('Refresh',()=>run(refresh)),aiButton('Pengaturan',()=>run(settings)),aiButton('Hapus data',clearPanel));
  try{await refresh();status.textContent='';}catch(e){status.textContent=e.message;actions.replaceChildren();}
}
panels.monitor=showMonitor;
