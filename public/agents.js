'use strict';
async function agentRequest(path='',data) {
  if(!atlasServer)throw new Error('Jalankan server lokal untuk mengelola agent.');
  const response=await fetch('/api/agents'+path,{method:data?'POST':'GET',
    headers:data?{'Content-Type':'application/json'}:{},body:data?JSON.stringify(data):undefined,cache:'no-store'});
  const value=await response.json();
  if(!response.ok)throw new Error(value.error || 'Operasi agent gagal.');
  return value;
}

function openAgentPanel() {
  const root=element('div','','ai-model-panel');
  content.append(root);
  const status=element('p','','ai-errors');status.setAttribute('role','status');root.append(status);
  if(!atlasServer){status.textContent='Kelola agent dari server lokal.';return;}
  const actions=element('div','','row'), editor=element('div',''), list=element('div',''), workflow=element('div','','ai-card');
  root.append(actions,editor,list,workflow);
  let registry, accounts, rags;
  async function perform(fn,button) {
    if(button)button.disabled=true;
    status.textContent='';
    try{await fn();}catch(e){status.textContent=e.message||'Operasi agent gagal.';}
    finally{if(button)button.disabled=false;}
  }
  function edit(profile,main=false) {
    editor.replaceChildren();
    const form=element('form','','ai-form');editor.append(form);
    form.append(element('h3',main?'Konfigurasi Main Agent':profile?'Edit Sub-Agent':'Tambah Sub-Agent'));
    const name=aiInput(form,'Nama',{required:true,maxLength:80,value:main?'Main Agent':profile?.name||'',readOnly:main});
    const instructions=element('textarea','');instructions.rows=5;instructions.maxLength=4000;instructions.value=profile?.instructions||'';
    aiField(form,'Instruksi / kompetensi',instructions);
    const keys=aiInput(form,'Keyword untuk routing otomatis (pisahkan dengan koma)',{maxLength:1600,value:profile?.keywords?.join(', ')||'',disabled:main});
    const models=element('select','');models.add(new Option('Pilih model dari akun',''));
    const options=new Map();
    for(const account of accounts.filter(a=>a.connected))for(const model of account.models.filter(m=>m.enabled)){
      const key=account.id+':'+model.key;
      options.set(key,{id:account.id,revision:account.revision,model:model.key});
      models.add(new Option(account.name+' · '+model.name,key));
      if(profile?.model?.id===account.id&&profile?.model?.model===model.key&&profile?.model?.revision===account.revision)models.value=key;
    }
    models.required=true;aiField(form,'Akun dan model',models);
    const rag=element('select','');rag.add(new Option('Tanpa RAG',''));
    const ragOptions=new Map();
    if(profile?.rag)rag.value='';
    for(const r of rags.filter(r=>r.capabilities?.retrieve)){
      ragOptions.set(r.id,{id:r.id,revision:r.revision??null});
      rag.add(new Option(r.name,r.id));
      if(profile?.rag?.id===r.id&&profile?.rag?.revision===(r.revision??null))rag.value=r.id;
    }
    if(profile?.rag&&!rag.value){
      rag.add(new Option('RAG berubah — pilih ulang','stale'));rag.value='stale';
    }
    aiField(form,'RAG retrieval yang diizinkan',rag);
    const enabled=aiInput(form,'Aktif',{type:'checkbox',checked:profile?.enabled??true});
    const auto=aiInput(form,'Izinkan routing otomatis',{type:'checkbox',checked:profile?.auto??false,disabled:main});
    const limit=aiInput(form,'Batas konteks per inferensi (karakter)',{type:'number',min:6000,max:16000,required:true,value:profile?.context_chars||10000});
    form.append(element('small','Izin saat ini: inferensi teks dan retrieval RAG yang dipilih. Tidak memberi izin eksekusi tool. Model menerima prompt dan bukti pada profil ini.'));
    const submit=element('button','Simpan agent','action');submit.type='submit';
    form.append(submit,aiButton('Batal',()=>editor.replaceChildren()));
    form.onsubmit=e=>{
      e.preventDefault();
      perform(async()=>{
        if(!options.has(models.value)||rag.value==='stale')throw new Error('Pilih ulang model atau RAG.');
        const value={name:name.value.trim(),instructions:instructions.value,keywords:main?[]:keys.value.split(',').map(k=>k.trim()).filter(Boolean),
          model:options.get(models.value),rag:ragOptions.get(rag.value)||null,enabled:enabled.checked,auto:!main&&auto.checked,context_chars:Number(limit.value)};
        const payload={version:registry.version,profile:value};
        if(main||profile)payload.id=main?'main':profile.id;
        await agentRequest('/save',payload);editor.replaceChildren();await refresh();
      },submit);
    };
  }
  function configureWorkflow() {
    workflow.replaceChildren();
    workflow.append(element('h3','Mode kerja'));
    const mode=aiSelect(workflow,'Routing',{direct:'Direct · Main Agent saja',manual:'Manual · pilih Sub-Agent',automatic:'Automatic · keyword dari pilihan'});
    const strategy=aiSelect(workflow,'Eksekusi',{sequential:'Sequential · hasil sebelumnya diteruskan',parallel:'Parallel · konteks independen'});
    const threshold=aiInput(workflow,'Ambang token dilaporkan (opsional, bukan hard cap)',{type:'number',min:1,max:1000000,placeholder:'Tanpa ambang'});
    const picks=element('div','','ai-card'), summary=element('p','');
    workflow.append(picks,summary);
    const use=aiButton('Gunakan mode',()=>{
      const selected=order.slice();
      if(mode.value==='manual'&&!selected.length)return;
      const cfg={version:registry.version,mode:mode.value,strategy:strategy.value,
        selected:mode.value==='direct'?[]:selected,token_budget:threshold.value?Number(threshold.value):null};
      if(strategy.value==='parallel'&&cfg.token_budget){status.textContent='Ambang token hanya tersedia untuk sequential.';return;}
      agent.select({kind:'orchestration',id:'agents:'+JSON.stringify(cfg),name:mode.options[mode.selectedIndex].text.split(' · ')[0],
        description:summary.textContent,config:cfg});dialog.close();switchRoom('agent');
    },'action');
    workflow.append(use);
    let order=[];
    function update() {
      strategy.disabled=mode.value==='direct'||mode.value==='automatic';
      if(strategy.disabled)strategy.value='sequential';
      threshold.disabled=strategy.value==='parallel';
      if(threshold.disabled)threshold.value='';
      picks.replaceChildren();
      if(mode.value!=='direct'){
        for(const p of registry.agents.filter(p=>p.enabled&&(mode.value!=='automatic'||p.auto))){
          const check=aiInput(picks,p.name,{type:'checkbox',checked:order.includes(p.id)});
          check.onchange=()=>{order=check.checked?[...order,p.id]:order.filter(x=>x!==p.id);update();};
        }
      }
      const names=order.map(id=>registry.agents.find(p=>p.id===id)?.name).join(' → ');
      summary.textContent=mode.value==='direct'?'Hanya Main Agent. Tidak ada Sub-Agent dipanggil.':
        mode.value==='manual'?'Urutan pilihan: '+(names||'belum ada')+'. '+(strategy.value==='sequential'?'Hasil sebelumnya dikirim ke agent berikutnya.':'Tidak ada hasil antar-agent yang diteruskan.'):
        'Kandidat yang diizinkan: '+(names||'tidak ada')+'. Keyword cocok unik: satu agent; jika tidak cocok, Main Agent; jika seri, pilih manual.';
      use.disabled=mode.value==='direct'?!registry.main?.enabled:mode.value==='manual'?(!order.length||order.length>8):false;
    }
    mode.onchange=()=>{order=[];update();};strategy.onchange=update;update();
  }
  async function refresh() {
    const [data,models,atlasData]=await Promise.all([agentRequest(),aiRequest(),atlasRequest()]);
    if(!root.isConnected)return;
    registry=data;accounts=models.accounts;rags=atlasData.items;
    actions.replaceChildren(aiButton('+ Sub-Agent',()=>edit(null),'action'),aiButton('Konfigurasi Main Agent',()=>edit(registry.main,true)),aiButton('Muat ulang',()=>perform(refresh)));
    list.replaceChildren();
    if(!registry.main)list.append(element('p','Main Agent belum dikonfigurasi. Mode Atlas dan Model AI tetap dapat dipakai.'));
    if(!registry.agents.length)list.append(element('p','Tidak ada Sub-Agent. Tidak wajib menambahkan Sub-Agent.'));
    for(const p of [registry.main,...registry.agents].filter(Boolean)){
      const card=element('div','','ai-card'),row=element('div','','row');
      const a=accounts.find(a=>a.id===p.model.id), m=a?.models.find(m=>m.key===p.model.model);
      card.append(element('h3',p.name),element('small',(p.enabled?'Aktif':'Nonaktif')+' · '+(a?.name||'Akun hilang')+' · '+(m?.name||'Model hilang')));
      if(!a?.connected||a.revision!==p.model.revision||!m?.enabled)card.append(element('small','Koneksi stale; edit dan pilih ulang model.'));
      if(p.rag)card.append(element('small','RAG: '+(rags.find(r=>r.id===p.rag.id)?.name||'Koleksi hilang')));
      if(p.id!=='main')card.append(element('small',p.auto?'Automatic diizinkan · '+(p.keywords.join(', ')||'tanpa keyword'):'Manual saja'));
      row.append(aiButton('Edit',()=>edit(p,p.id==='main')));
      const toggle=aiButton(p.enabled?'Nonaktifkan':'Aktifkan',()=>perform(async()=>{
        await agentRequest('/enable',{version:registry.version,id:p.id,enabled:!p.enabled});await refresh();
      },toggle));
      const remove=aiButton('Hapus',()=>perform(async()=>{
        if(!confirm('Hapus konfigurasi '+p.name+'?'))return;
        await agentRequest('/delete',{version:registry.version,id:p.id});await refresh();
      },remove));
      row.append(toggle,remove);card.append(row);list.append(card);
    }
    configureWorkflow();
  }
  perform(refresh);
}
panels.agents=openAgentPanel;
