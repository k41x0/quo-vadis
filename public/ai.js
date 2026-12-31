'use strict';

// Profiles and catalog selectors are backend-owned. Credentials never enter browser storage.
const aiLabels={chatgpt:'ChatGPT · sign-in',openai:'OpenAI API',anthropic:'Claude API',gemini:'Gemini API',standard:'Standard API (OpenAI-compatible)',custom:'Custom JSON adapter'};
async function aiRequest(path='',data) {
  if(!atlasServer)throw new Error('Jalankan server lokal untuk mengelola akun AI.');
  const response=await fetch('/api/ai'+path,{method:data?'POST':'GET',
    headers:data?{'Content-Type':'application/json'}:{},body:data?JSON.stringify(data):undefined,cache:'no-store'});
  const value=await response.json();
  if(!response.ok)throw new Error(value.error || 'Permintaan AI gagal.');
  return value;
}
function aiButton(label,callback,cls='outline') {
  const button=element('button',label,cls);button.type='button';button.onclick=callback;return button;
}
function aiField(form,label,control) {
  const wrap=element('label',label);wrap.append(control);form.append(wrap);return control;
}
function aiInput(form,label,options={}) {
  const control=element('input','');Object.assign(control,options);return aiField(form,label,control);
}
function aiSelect(form,label,values) {
  const control=element('select','');for(const [id,name] of Object.entries(values))control.add(new Option(name,id));
  return aiField(form,label,control);
}
function openModelPanel() {
  const root=element('div','','ai-model-panel');
  content.append(root);
  const error=element('p','','ai-errors');error.setAttribute('role','status'); root.append(error);
  if(!atlasServer){error.textContent='Kelola AI dari server lokal Quo Vadis.';return;}
  const actions=element('div','','row'), list=element('div',''), editor=element('div','');
  root.append(actions,editor,list);
  const run=async (fn, button)=>{
    if(button)button.disabled=true;error.textContent='';
    try{await fn();}catch(e){error.textContent=e.message || 'Operasi AI gagal.';}
    finally{if(button)button.disabled=false;}
  };
  function login(account) {
    return async()=>{
      editor.replaceChildren();
      const status=element('p','Menyiapkan login resmi…');editor.append(status);
      try {
        const {authorize_url}=await aiRequest('/login',account?{id:account.id}:{});
        const url=new URL(authorize_url);
        if(url.origin!=='https://auth.openai.com')throw new Error('Alamat login tidak tepercaya.');
        const link=element('a','Continue with ChatGPT','outline');link.href=url.href;link.target='_blank';link.rel='noopener noreferrer';
        status.textContent='Login dan setujui akses melalui tab resmi, lalu muat ulang daftar akun.';
        editor.append(link);
      } catch(e) { status.textContent=e.message; }
    };
  }
  function edit(account) {
    editor.replaceChildren();
    const form=element('form','','ai-form');editor.append(form);
    form.append(element('h3',account?'Edit konfigurasi akun':'Tambah akun AI'));
    const name=aiInput(form,'Label akun',{type:'text',required:true,maxLength:80,value:account?.name||'',placeholder:'Contoh: akun kerja'});
    const choices=Object.fromEntries(Object.entries(aiLabels).filter(([k])=>k!=='chatgpt'));
    const connector=account?null:aiSelect(form,'Connector',choices);
    const dynamic=element('div','','ai-form');form.append(dynamic);
    let endpoint,credential,adapter;
    function draw() {
      dynamic.replaceChildren();endpoint=credential=adapter=null;
      const kind=account?.connector||connector.value;
      if(kind==='chatgpt') {
        dynamic.append(element('small','Kredensial akun dikelola melalui login ulang.'));
        return;
      }
      if(kind==='standard'||kind==='custom') {
        endpoint=aiInput(dynamic,'Base API endpoint',{type:'url',required:true,value:account?.endpoint||'',placeholder:'http://127.0.0.1:PORT/v1'});
      }
      credential=aiInput(dynamic,account?'API key baru (kosong = pertahankan jika endpoint tetap)':'API key (kosong untuk layanan tanpa autentikasi)',{type:'password',autocomplete:'off',maxLength:8192});
      if(kind==='custom') {
        const example={list_path:'/models',models:'/data',id:'/id',name:'/name',chat_path:'/ask',model_field:'model',prompt_field:'query',answer:'/answer'};
        adapter=element('textarea','');adapter.rows=10;adapter.value=JSON.stringify(account?.mapping||example,null,2);
        aiField(dynamic,'Custom adapter JSON (katalog wajib)',adapter);
      }
    }
    if(connector){connector.value='standard';connector.onchange=draw;}
    draw();
    const buttons=element('div','','row'), submit=element('button','Validasi & simpan','action');
    submit.type='submit';buttons.append(submit,aiButton('Batal',()=>editor.replaceChildren()));
    form.append(buttons);
    form.onsubmit=e=>{
      e.preventDefault();
      run(async()=>{
        const kind=account?.connector||connector.value;
        const payload=account?{id:account.id,revision:account.revision,name:name.value.trim()}:{connector:kind,name:name.value.trim()};
        if(endpoint)payload.endpoint=endpoint.value.trim();
        if(credential && (!account||credential.value||payload.endpoint!==undefined&&payload.endpoint!==account.endpoint))payload.credential=credential.value;
        if(adapter)payload.mapping=JSON.parse(adapter.value);
        await aiRequest(account?'/update':'/save',payload);
        if(credential)credential.value='';
        if(account)agent.forgetAccount(account.id);
        editor.replaceChildren();await refresh();
      },submit);
    };
  }
  async function refresh() {
    const {accounts,login_available}=await aiRequest();
    if(!root.isConnected)return;
    actions.replaceChildren();
    const add=aiButton('+ Tambah akun API',()=>edit(null),'action');
    const auth=aiButton('Continue with ChatGPT',login(null));
    auth.disabled=!login_available;
    actions.append(add,auth,aiButton('Muat ulang daftar',()=>run(refresh)));
    if(!login_available)actions.append(element('small','Login: instal requirements-ai-login.txt.'));
    list.replaceChildren();
    if(!accounts.length)list.append(element('p','Belum ada akun AI. Hubungkan provider terlebih dahulu.'));
    for(const a of accounts) {
      const card=element('div','','ai-card');
      card.append(element('h3',a.name), element('small',aiLabels[a.connector]+' · '+(a.connected?'Terdaftar':'Terputus')));
      if(a.email)card.append(element('small',a.email));
      if(a.connector==='standard'||a.connector==='custom')card.append(element('small',a.endpoint));
      if(a.connected) {
        if(a.models.length) {
          const models=element('select','');models.setAttribute('aria-label','Pilih model '+a.name);
          for(const m of a.models)models.add(new Option(m.name+(m.enabled?'':' · Disembunyikan'),m.key));
          const use=aiButton('Gunakan model',()=>{
            const m=a.models.find(m=>m.key===models.value);
            if(!m?.enabled)return;
            agent.select({kind:'ai',id:'ai:'+a.id+':'+m.key,accountId:a.id,modelKey:m.key,revision:a.revision,
              name:m.name,description:a.name+' · Chat langsung tanpa RAG; memory dan riwayat mengikuti izin workspace.'});
            dialog.close();switchRoom('agent');
          },'action');
          const visibility=aiButton('Sembunyikan model',()=>run(async()=>{
            const m=a.models.find(m=>m.key===models.value);
            if(!m)return;
            await aiRequest('/model',{id:a.id,revision:a.revision,model:m.key,enabled:!m.enabled});
            agent.forgetAccount(a.id);await refresh();
          },visibility));
          const selection=()=>{const m=a.models.find(m=>m.key===models.value);
            use.disabled=!m?.enabled;visibility.textContent=m?.enabled?'Sembunyikan model':'Tampilkan model';};
          models.onchange=selection;selection();
          card.append(models,use,visibility);
        } else card.append(element('small','Tidak ada model yang ditawarkan provider.'));
      }
      const row=element('div','','row');card.append(row);
      const update=aiButton('Edit',()=>edit(a));
      row.append(update);
      if(a.connected) {
        const reload=aiButton('Refresh katalog',()=>run(async()=>{
          await aiRequest('/refresh',{id:a.id,revision:a.revision});
          agent.forgetAccount(a.id);await refresh();
        },reload));row.append(reload);
      }
      if(a.auth==='oauth') {
        const reconnect=aiButton('Login ulang',login(a));reconnect.disabled=!login_available;row.append(reconnect);
        if(a.connected) {
          const out=aiButton('Logout',()=>run(async()=>{
            if(!confirm('Putuskan sesi akun ini?'))return;
            const result=await aiRequest('/disconnect',{id:a.id,revision:a.revision});
            agent.forgetAccount(a.id);await refresh();
            if(result.revocation_confirmed===false)error.textContent='Logout lokal selesai; pencabutan remote belum dikonfirmasi. Periksa pengaturan ChatGPT.';
          },out));row.append(out);
        }
      }
      const remove=aiButton('Hapus akun',()=>run(async()=>{
        if(!confirm('Hapus profil akun ini dari Quo Vadis?'))return;
        const result=await aiRequest('/delete',{id:a.id,revision:a.revision});
        agent.forgetAccount(a.id);await refresh();
        if(result.revocation_confirmed===false)error.textContent='Profil lokal dihapus; pencabutan remote belum dikonfirmasi.';
      },remove));row.append(remove);
      list.append(card);
    }
    list.append(element('small','Katalog berasal dari akun yang dipilih. Model mungkin memiliki kemampuan berbeda; validasi dengan prompt teks. Tidak ada fallback otomatis.'));
  }
  run(refresh);
}
panels.models=openModelPanel;
