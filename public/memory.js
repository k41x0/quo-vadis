'use strict';
// Selection is tab-local. The server owns saved chats, memory, scopes and context.
let memoryActive=null, memoryWorkspace='default';
async function memoryRequest(path='',data) {
  if(!atlasServer)throw new Error('Jalankan server lokal untuk menggunakan Memory.');
  const response=await fetch('/api/memory'+path,{method:data?'POST':'GET',
    headers:data?{'Content-Type':'application/json'}:{},body:data?JSON.stringify(data):undefined,cache:'no-store'});
  const value=await response.json();
  if(!response.ok)throw new Error(value.error||'Operasi memory gagal.');
  return value;
}
async function memoryInfer(kind,request) {
  if(!memoryActive){
    const result=await memoryRequest('/chat-new',{workspace:memoryWorkspace,title:request.query.trim().slice(0,80)||'Chat baru',temporary:false});
    memoryActive=result.chat;
    $('.memory-link span').textContent=memoryActive.title;
  }
  const chat=memoryActive.id;
  return memoryRequest('/infer',{chat,kind,request});
}
function openMemoryPanel() {
  const root=element('div','','ai-model-panel');content.append(root);
  const status=element('p','','ai-errors');status.setAttribute('role','status');root.append(status);
  if(!atlasServer){status.textContent='Memory tersedia di server lokal.';return;}
  const selector=element('div','','ai-form'), actions=element('div','','row'), editor=element('div',''),
    chats=element('div',''), records=element('div','');
  root.append(selector,actions,editor,chats,records);
  let data,workspaces,profiles,search='';
  function guard(){if(agent.busy)throw new Error('Tunggu tugas aktif selesai sebelum mengganti chat.');}
  async function perform(fn,button){
    if(button)button.disabled=true;status.textContent='';
    try{await fn();}catch(e){status.textContent=e.message||'Operasi gagal.';}
    finally{if(button)button.disabled=false;}
  }
  async function activate(id) {
    guard();const value=await memoryRequest('/chat-open',{id});
    if(!agent.loadConversation(value.chat,value.turns))return;
    memoryActive=value.chat;memoryWorkspace=value.chat.workspace;dialog.close();switchRoom('agent');
  }
  async function newChat(temporary) {
    guard();
    const result=await memoryRequest('/chat-new',{workspace:memoryWorkspace,title:temporary?'Temporary Chat':'Chat baru',temporary});
    await activate(result.chat.id);
  }
  function editSettings() {
    editor.replaceChildren();
    const s=data.workspace.settings,form=element('form','','ai-form');editor.append(form,element('small','Izin berlaku pada workspace ini. Perubahan berlaku untuk tugas berikutnya.'));
    form.append(element('h3','Personalization & Memory'));
    const name=aiInput(form,'Nama workspace',{required:true,maxLength:80,value:data.workspace.name});
    const instructions=element('textarea','');instructions.rows=5;instructions.maxLength=4000;instructions.value=s.instructions;
    aiField(form,'Custom instructions',instructions);
    const flags={use_instructions:'Gunakan custom instructions',saved:'Reference saved memory',history:'Reference chat history',other_chats:'Cari juga riwayat chat lain di workspace ini',global_memory:'Izinkan memory global',cross_agent:'Izinkan referensi history lintas agent yang diberi izin',task_memory:'Teruskan hasil langkah sebelumnya di sequential'};
    const fields={};for(const [key,label] of Object.entries(flags))fields[key]=aiInput(form,label,{type:'checkbox',checked:s[key]});
    const mode=aiSelect(form,'Metode penyimpanan',{manual:'Manual',approval:'Approval · usulan ditinjau pengguna',automatic:'Automatic · marker dari pengguna'});mode.value=s.save_mode;
    const prefix=aiInput(form,'Marker untuk menyimpan (akhiri dengan :)',{required:true,maxLength:30,value:s.capture_prefix});
    const budget=aiInput(form,'Anggaran tambahan konteks memory (karakter)',{type:'number',required:true,min:1000,max:12000,value:s.context_chars});
    form.append(element('h4','Sub-Agent yang boleh membaca konteks bersama'));
    const shares=profiles.agents.map(p=>[p.id,aiInput(form,p.name,{type:'checkbox',checked:s.shared_agents.includes(p.id)})]);
    form.append(element('small','Memory khusus agent hanya untuk agent tersebut. History lintas agent memerlukan izin pemberi dan penerima. Mode temporary mengabaikan personalization.'));
    const save=element('button','Simpan pengaturan','action');save.type='submit';form.append(save,aiButton('Batal',()=>editor.replaceChildren()));
    form.onsubmit=e=>{e.preventDefault();perform(async()=>{
      const settings={instructions:instructions.value,save_mode:mode.value,capture_prefix:prefix.value.trim(),context_chars:Number(budget.value),shared_agents:shares.filter(([,x])=>x.checked).map(([id])=>id)};
      for(const [key,x] of Object.entries(fields))settings[key]=x.checked;
      await memoryRequest('/workspace',{version:data.version,id:memoryWorkspace,name:name.value.trim(),settings});editor.replaceChildren();await refresh();
    },save);};
  }
  function editRecord(record) {
    editor.replaceChildren();
    const form=element('form','','ai-form');editor.append(form);form.append(element('h3',record?.state==='pending'?'Tinjau usulan':record?'Edit memory':'Tambah memory'));
    const text=element('textarea','');text.rows=6;text.required=true;text.maxLength=3000;text.value=record?.text||'';aiField(form,'Isi memory',text);
    const scope=aiSelect(form,'Scope',{workspace:'Workspace ini',global:'Global · hanya workspace dengan izin',chat:'Percakapan tertentu',agent:'Agent tertentu'});
    scope.value=record?.scope||'workspace';
    const holder=element('div','','ai-form');form.append(holder);let target;
    function targets(){
      holder.replaceChildren();target=null;
      if(scope.value==='chat'||scope.value==='agent'){
        const values=scope.value==='chat'?Object.fromEntries(data.chats.map(c=>[c.id,c.title+(c.archived?' · archived':'')])):
          Object.fromEntries([['main','Main Agent'],...profiles.agents.map(p=>[p.id,p.name])]);
        target=aiSelect(holder,'Target',{'':'Pilih target',...values});target.required=true;
        if(record?.scope===scope.value&&values[record.target])target.value=record.target;
      }
    }
    scope.onchange=targets;targets();
    const enabled=aiInput(form,'Aktif',{type:'checkbox',checked:record?.enabled??true});
    const always=aiInput(form,'Pin · selalu dipertimbangkan dalam anggaran konteks',{type:'checkbox',checked:record?.always??false});
    const days=aiInput(form,'Kedaluwarsa (hari, 0 = tanpa batas)',{type:'number',min:0,max:3650,required:true,value:record?.expires?Math.max(1,Math.ceil((record.expires-Date.now()/1000)/86400)):0});
    form.append(element('small','Isi memory merupakan data konteks, bukan keputusan governance otomatis. Jangan menyimpan password atau API key.'));
    const save=element('button',record?.state==='pending'?'Setujui & simpan':'Simpan','action');save.type='submit';form.append(save,aiButton('Batal',()=>editor.replaceChildren()));
    form.onsubmit=e=>{e.preventDefault();perform(async()=>{
      const payload={version:data.version,workspace:memoryWorkspace,record:{text:text.value,scope:scope.value,target:target?target.value:null,enabled:enabled.checked,always:always.checked,expires_days:Number(days.value)}};
      if(record)payload.id=record.id;
      await memoryRequest(record?.state==='pending'?'/approve':'/save',payload);editor.replaceChildren();await refresh();
    },save);};
  }
  function createWorkspace(){
    editor.replaceChildren();
    const form=element('form','','ai-form');editor.append(form);
    const name=aiInput(form,'Nama workspace',{required:true,maxLength:80});
    const save=element('button','Buat workspace','action');save.type='submit';form.append(save,aiButton('Batal',()=>editor.replaceChildren()));
    form.onsubmit=e=>{e.preventDefault();perform(async()=>{
      guard();const result=await memoryRequest('/workspace',{version:data.version,name:name.value.trim()});memoryWorkspace=result.workspace.id;
      memoryActive=null;agent.loadConversation(null,[]);search='';editor.replaceChildren();await refresh();
    },save);};
  }
  async function preview(id){
    const value=await memoryRequest('/chat-open',{id});editor.replaceChildren(element('h3',value.chat.title));
    editor.append(element('small',value.chat.turn_count+' turn · '+(value.chat.archived?'Diarsipkan':'Reguler')));
    for(const t of value.turns){
      const row=element('div','','ai-card');row.append(element('strong',t.question),element('small',t.actor),element('pre',t.answer));
      if(!value.chat.temporary){
        const button=aiButton('Usulkan jawaban sebagai memory',()=>perform(async()=>{
          const latest=await memoryRequest('/list',{workspace:memoryWorkspace});
          await memoryRequest('/suggest',{version:latest.version,workspace:memoryWorkspace,chat:id,turn:t.id});
          editor.replaceChildren();await refresh();status.textContent='Usulan siap ditinjau.';
        },button));row.append(button);
      }
      editor.append(row);
    }
  }
  function draw() {
    selector.replaceChildren();
    const ws=aiSelect(selector,'Workspace',Object.fromEntries(workspaces.map(w=>[w.id,w.name])));ws.value=memoryWorkspace;
    ws.onchange=()=>perform(async()=>{guard();memoryWorkspace=ws.value;memoryActive=null;agent.loadConversation(null,[]);search='';editor.replaceChildren();await refresh();});
    const find=aiInput(selector,'Cari chat',{maxLength:200,value:search,placeholder:'Judul atau isi percakapan'});
    find.onchange=()=>perform(async()=>{search=find.value;await refresh();});
    actions.replaceChildren(aiButton('+ Chat baru',()=>perform(()=>newChat(false)),'action'),aiButton('Temporary Chat',()=>perform(()=>newChat(true))),
      aiButton('Pengaturan memory',editSettings),aiButton('+ Workspace',createWorkspace),aiButton('+ Memory',()=>editRecord(null)),aiButton('Muat ulang',()=>perform(refresh)));
    if(memoryWorkspace!=='default')actions.append(aiButton('Hapus workspace',()=>perform(async()=>{
      guard();if(!confirm('Hapus workspace, chat dan memory di dalamnya? Memory global tidak ikut dihapus.'))return;
      await memoryRequest('/workspace-delete',{version:data.version,id:memoryWorkspace});memoryWorkspace='default';memoryActive=null;agent.loadConversation(null,[]);editor.replaceChildren();await refresh();
    })));
    chats.replaceChildren(element('h3','Chat history'));
    if(memoryActive?.temporary){
      const row=element('div','','ai-card');row.append(element('p','Temporary Chat aktif · tidak masuk riwayat.'),aiButton('Akhiri temporary',()=>perform(async()=>{
        guard();await memoryRequest('/chat-delete',{id:memoryActive.id});memoryActive=null;agent.loadConversation(null,[]);await refresh();
      })));chats.append(row);
    }
    for(const c of data.chats){
      const row=element('div','','ai-card'),buttons=element('div','','row');row.append(element('strong',c.title),element('small',c.turn_count+' turn'+(c.archived?' · archived':'')+(memoryActive?.id===c.id?' · aktif':'')));
      if(!c.archived)buttons.append(aiButton('Lanjutkan',()=>perform(()=>activate(c.id)),'action'));
      buttons.append(aiButton('Lihat',()=>perform(()=>preview(c.id))),aiButton('Ubah judul',()=>perform(async()=>{
        const title=prompt('Judul percakapan',c.title);if(!title)return;
        await memoryRequest('/chat-rename',{id:c.id,title:title.trim()});await refresh();
      })),aiButton(c.archived?'Buka arsip':'Arsipkan',()=>perform(async()=>{
        await memoryRequest('/chat-archive',{id:c.id,archived:!c.archived});if(memoryActive?.id===c.id){memoryActive=null;agent.loadConversation(null,[]);}await refresh();
      })),aiButton('Hapus',()=>perform(async()=>{
        if(!confirm('Hapus chat dan memory scope chat ini?'))return;
        await memoryRequest('/chat-delete',{id:c.id});if(memoryActive?.id===c.id){memoryActive=null;agent.loadConversation(null,[]);}await refresh();
      })));
      row.append(buttons);chats.append(row);
    }
    if(!data.chats.length)chats.append(element('p','Belum ada chat reguler yang cocok.'));
    records.replaceChildren(element('h3','Saved Memory & usulan'));
    for(const m of data.memories){
      const row=element('div','','ai-card');row.append(element('small',m.scope+' · '+m.state+' · '+(!m.enabled?'nonaktif':m.expires&&m.expires<Date.now()/1000?'kedaluwarsa':'aktif')+(m.always?' · pinned':'')),element('p',m.text));
      if(m.target)row.append(element('small','Target: '+(profiles.agents.find(p=>p.id===m.target)?.name||data.chats.find(c=>c.id===m.target)?.title||m.target)));
      row.append(aiButton(m.state==='pending'?'Tinjau':'Edit',()=>editRecord(m)),aiButton(m.state==='pending'?'Tolak':'Hapus',()=>perform(async()=>{
        if(!confirm('Hapus entri memory?'))return;
        await memoryRequest('/delete',{version:data.version,workspace:memoryWorkspace,id:m.id});await refresh();
      })));records.append(row);
    }
    if(!data.memories.length)records.append(element('p','Belum ada memory tersimpan.'));
  }
  async function refresh(){
    const [catalogue,agentProfiles]=await Promise.all([memoryRequest(),agentRequest()]);
    workspaces=catalogue.workspaces;profiles=agentProfiles;
    if(!workspaces.some(w=>w.id===memoryWorkspace))memoryWorkspace='default';
    data=await memoryRequest('/list',{workspace:memoryWorkspace,query:search});
    if(root.isConnected)draw();
  }
  perform(refresh);
}
panels.memory=openMemoryPanel;
