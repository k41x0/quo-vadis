'use strict';

// The server owns the catalogue. The browser keeps only profiles and per-tab conversations.
let ragList=[];
const ragLabels={builtin:'Bawaan',package:'Paket Atlas',documents:'Impor cepat',service:'Layanan lokal'};
const categoryLabels={'atlas-managed':'Atlas-managed RAG','external':'External RAG'};
const categoryOf=rag=>rag.category || (rag.kind==='service'?'external':'atlas-managed');
const localHelp='Jalankan python3 serve.py lalu buka http://127.0.0.1:4141 untuk mengelola RAG lokal.';

async function atlasRequest(path='',data) {
  if(!atlasServer)throw new Error(localHelp);
  const controller=new AbortController();
  const importing=path==='/inspect' || path==='/save';
  const timeout=importing?null:setTimeout(()=>controller.abort(),20000);
  const zip=data?.archive instanceof File;
  const headers={};
  if(data)headers['Content-Type']=zip?'application/zip':'application/json';
  try {
    const response=await fetch('/api/rags'+path,{
      method:data?'POST':'GET',headers,
      body:zip?data.archive:JSON.stringify(data),signal:controller.signal,cache:'no-store'
    });
    const value=await response.json();
    if(!response.ok)throw new Error(value.error || 'Permintaan Atlas gagal.');
    return value;
  } catch(error) {
    if(error instanceof TypeError || error instanceof SyntaxError || controller.signal.aborted) {
      throw new Error('Atlas tidak merespons. Periksa server lokal lalu coba lagi.');
    }
    throw error;
  } finally {
    clearTimeout(timeout);
  }
}

const volumes=$('#volumes'), addVolume=volumes.querySelector('.book-shadow');
const previousShelf=$('.shelf-arrow.previous'), nextShelf=$('.shelf-arrow.next');

function updateShelfArrows() {
  previousShelf.hidden=volumes.scrollLeft<=1;
  nextShelf.hidden=volumes.scrollLeft+volumes.clientWidth>=volumes.scrollWidth-1;
}
// Fit whole covers between the two posts, including after phone rotation.
function fitShelf() {
  volumes.style.removeProperty('--fit');
  const style=getComputedStyle(volumes);
  const width=volumes.clientWidth-2*parseFloat(style.paddingLeft);
  const gap=parseFloat(style.columnGap);
  const ideal=addVolume.offsetWidth;
  if(!ideal || !width)return;
  const capacity=Math.ceil((width+gap)/(ideal+gap));
  if(volumes.childElementCount>=capacity) {
    volumes.style.setProperty('--fit',Math.floor((width+gap)/capacity-gap)+'px');
  }
  updateShelfArrows();
}

function turnShelf(direction) {
  const step=volumes.firstElementChild.offsetWidth+parseFloat(getComputedStyle(volumes).columnGap);
  const count=Math.max(1,Math.floor(volumes.clientWidth/step));
  volumes.scrollBy({left:direction*step*count});
}
previousShelf.onclick=()=>turnShelf(-1);
nextShelf.onclick=()=>turnShelf(1);
volumes.addEventListener('scroll',updateShelfArrows);
new ResizeObserver(fitShelf).observe(volumes);
volumes.addEventListener('keydown',event=>{
  if(!['ArrowLeft','ArrowRight','Home','End'].includes(event.key))return;
  event.preventDefault();
  const target={
    ArrowLeft:event.target.previousElementSibling,ArrowRight:event.target.nextElementSibling,
    Home:volumes.firstElementChild,End:addVolume
  }[event.key];
  target?.focus();
});

function renderShelf(items,revealId) {
  const existing=new Map([...volumes.querySelectorAll('.rag-book')].map(book=>[book.dataset.id,book]));
  const firstLoad=existing.size===0;
  let cursor=volumes.firstElementChild, reveal;
  for(const rag of items) {
    const book=existing.get(rag.id) || element('button','','volume rag-book');
    existing.delete(rag.id);
    book.dataset.id=rag.id;
    book.title=rag.name;
    book.setAttribute('aria-label','Buka buku '+rag.name);
    book.setAttribute('aria-haspopup','dialog');
    book.onclick=()=>openPanel('collection',rag);
    // Keep the same cover colour across reordering.
    const colours=[68,116,158,208,255,308];
    const hash=Array.from(rag.id).reduce((n,c)=>(n*31+c.charCodeAt(0))>>>0,0);
    book.style.setProperty('--hue',(rag.kind==='builtin'?0:colours[hash%colours.length])+'deg');
    const label=element('span',rag.name);
    label.className=rag.name.length>26?'long':rag.name.length>14?'medium':'';
    book.replaceChildren(element('i','','binding'),label);
    if(book!==cursor)volumes.insertBefore(book,cursor);
    cursor=book.nextElementSibling;
    if(rag.id===revealId)reveal=book;
  }
  for(const book of existing.values())book.remove();
  fitShelf();
  if(reveal)reveal.scrollIntoView({block:'nearest',inline:'nearest'});
  else if(firstLoad)volumes.scrollTo({left:0,behavior:'instant'});
  updateShelfArrows();
}

let catalogueVersion=0;
function updateRags(items,revealId) {
  ++catalogueVersion;
  ragList=items;
  const builtin=items.find(rag=>rag.kind==='builtin');
  agent.setDefault(builtin);
  renderShelf(items,revealId);
}

async function refreshRags() {
  const version=++catalogueVersion;
  const {items}=await atlasRequest();
  if(version===catalogueVersion)updateRags(items);
}

function useRag(rag) {
  agent.select(rag);
  switchRoom('agent');
}

function ragButton(label,action,cls='outline') {
  const button=element('button',label,cls);
  button.type='button';
  button.onclick=action;
  return button;
}

function packageInfo(info) {
  const {resources,concepts,mappings}=info.counts;
  return resources+' sumber · '+concepts+' konsep · '+mappings+' relasi';
}

panels.collection=function showCollection(profile) {
  const pages=$('#atlas-pages').content.cloneNode(true);
  const rag=profile || ragList.find(item=>item.kind==='builtin');
  if(!rag && atlasServer)return openPanel('rags');
  const ask=pages.querySelector('.ask-compass');
  if(rag) {
    pages.querySelector('h2').textContent=rag.name;
    ask.textContent='Tanya '+rag.name+' →';
    if(rag.kind!=='builtin') {
      pages.querySelector('.running-head').textContent=categoryLabels[categoryOf(rag)]+' · '+ragLabels[rag.kind];
      const [description,info]=pages.querySelectorAll('.front p');
      description.textContent=rag.description || 'Koleksi pribadi di Atlas.';
      info.textContent=categoryOf(rag)==='external'
        ? 'External RAG · pengetahuan dan jawaban dikelola oleh layanan sendiri; hanya mendukung tanya jawab.'
        : 'Atlas-managed RAG · pencarian bukti dan jawaban diproses oleh Atlas.';
      pages.querySelector('h3').textContent='Sumber pengetahuan';
      const list=pages.querySelector('.guide-list');
      list.replaceChildren();
      if(rag.kind==='service') {
        list.append(element('dt','Layanan lokal'),element('dd',rag.endpoint));
      } else {
        if(rag.package) {
          const info=rag.package;
          list.append(element('dt',info.package_id),element('dd',info.provenance.source+' · '+info.provenance.revision),
            element('dd',packageInfo(info)),element('dd','SHA-256 · '+info.snapshot_sha256.slice(0,12)+'…'));
        }
        list.append(element('dt',rag.files.length+' dokumen'));
        for(const name of rag.files)list.append(element('dd',name));
      }
    }
    if(ragList.length>1) {
      const select=element('select','','book-collection');
      select.setAttribute('aria-label','Pilih koleksi di buku Atlas');
      for(const item of ragList)select.add(new Option(item.name,item.id));
      select.value=rag.id;
      select.onchange=()=>openPanel('collection',ragList.find(item=>item.id===select.value));
      pages.querySelector('.front .running-head').replaceWith(select);
    }
  }
  ask.onclick=()=>useRag(rag || ragList.find(item=>item.kind==='builtin') || agent.current);
  content.append(pages);
};

panels.rags=async function showRags() {
  const list=element('div','Memuat koleksi…','stack rag-list');
  content.append(list);
  if(!atlasServer) {
    list.replaceChildren(element('p',localHelp),ragButton('Baca Atlas Compass',()=>openPanel('collection')));
    return;
  }
  try {
    await refreshRags();
  } catch(error) {
    list.replaceChildren(element('p',error.message),ragButton('Coba lagi',()=>openPanel('rags')));
    return;
  }
  if(!list.isConnected)return;
  list.replaceChildren(element('p','Pilih satu sumber jawaban untuk Main Agent.'));
  for(const [category, label] of Object.entries(categoryLabels)) {
    const group=ragList.filter(rag=>categoryOf(rag)===category);
    if(!group.length)continue;
    list.append(element('h3',label,'rag-category'));
    for(const rag of group) {
      const card=element('article','','item rag-card');
      const current=agent.current.id===rag.id;
      card.dataset.id=rag.id;
      if(current)card.classList.add('selected');
      const label=ragLabels[rag.kind]+(current?' · Dipilih':'');
      const profile=ragButton(rag.name,()=>openPanel('collection',rag),'rag-name');
      profile.prepend(sprite('atlas'));
      profile.title='Baca profil '+rag.name;
      card.append(element('small',label),profile);
      if(rag.description)card.append(element('p',rag.description));
      card.append(element('small',rag.package?packageInfo(rag.package):rag.endpoint || rag.files.length+' dokumen'));
      const actions=element('div','','row');
      actions.append(ragButton('Tanya',()=>useRag(rag),'action'));
      if(rag.kind!=='builtin') {
        actions.append(ragButton('Hapus',()=>openPanel('ragDelete',rag),'outline danger'));
      }
      card.append(actions);
      list.append(card);
    }
  }
  list.append(ragButton('+ Tambah RAG',()=>openPanel('ragForm'),'outline add-rag'));
};

async function upload(files) {
  if(!files.length || files.length>20)throw new Error('Pilih 1–20 dokumen.');
  return Promise.all(files.map(async file=>{
    const bytes=await file.arrayBuffer();
    try {
      return {name:file.name,text:new TextDecoder('utf-8',{fatal:true}).decode(bytes)};
    } catch {
      throw new Error(file.name+' harus berisi teks UTF-8.');
    }
  }));
}

panels.ragForm=function showRagForm() {
  if(!atlasServer)return content.append(element('p',localHelp));
  const form=element('form','','rag-form');
  form.innerHTML=`
    <fieldset class="category">
      <legend>Kategori RAG</legend>
      <label><input type="radio" name="category" value="atlas-managed" checked>Atlas-managed RAG</label>
      <label><input type="radio" name="category" value="external">External RAG</label>
    </fieldset>
    <fieldset class="managed-source">
      <legend>Sumber yang dikelola Atlas</legend>
      <label><input type="radio" name="managedKind" value="package" checked>Paket Atlas</label>
      <label><input type="radio" name="managedKind" value="documents">Impor cepat</label>
    </fieldset>
    <div class="package">
      <div class="row"><strong>Paket Atlas v1</strong><a href="/api/rags/template.zip" download="atlas-toko.zip">Unduh contoh ZIP</a></div>
      <p>Sertakan tiga JSON untuk manifest, konsep dan relasi, serta 1–20 dokumen Markdown.
        <a href="/api/rags/format.md" target="_blank" rel="noopener">Baca aturan lengkap ↗</a></p>
      <label>Pilih berkas ZIP<input type="file" name="archive" accept=".zip,application/zip"></label>
      <div class="package-preview" role="status"></div>
    </div>
    <label>Nama RAG<input name="name" required maxlength="48" placeholder="Misalnya, Katalog Produk" autocomplete="off"></label>
    <label>Deskripsi (opsional)<textarea name="description" rows="2" maxlength="280" placeholder="Apa yang bisa ditanyakan?"></textarea></label>
    <label class="upload">Dokumen
      <input type="file" name="files" accept=".md,.txt" multiple>
      <small>Atlas membuat satu konsep per berkas Markdown atau teks UTF-8. Pilih 1–20 berkas. Salinan disimpan di server Quo Vadis lokal.</small>
    </label>
    <label class="service">Alamat layanan RAG
      <input name="endpoint" type="url" maxlength="240" placeholder="http://127.0.0.1:9000/ask" autocomplete="off">
      <small>RAG dikelola oleh layanan sendiri. Saat ini hanya HTTP ke 127.0.0.1 atau localhost: layanan menerima query dan mengembalikan answer serta sources. API remote belum didukung.</small>
    </label>
    <p class="rag-error" role="alert"></p>
    <div class="row"><button type="button" class="outline" data-open="rags">Batal</button><button class="action" type="submit">Simpan RAG</button></div>`;
  if(currentRoom==='library') {
    const cancel=form.querySelector('[data-open=rags]');
    delete cancel.dataset.open;
    cancel.onclick=()=>dialog.close();
  }
  content.append(form);
  const fields=form.elements;
  const fileInput=fields.namedItem('files'), zip=fields.archive;
  const submit=form.querySelector('[type=submit]'), error=form.querySelector('.rag-error');
  const preview=form.querySelector('.package-preview');
  const name=fields.namedItem('name');
  const categoryFieldset=form.querySelector('.category'), managedFieldset=form.querySelector('.managed-source');
  const selectedKind=()=>fields.category.value==='external'?'service':fields.managedKind.value;
  let archive='', attempt=0;
  zip.onchange=async()=>{
    const current=++attempt;
    archive='';
    submit.disabled=true;
    error.textContent='';
    const file=zip.files[0];
    preview.replaceChildren();
    if(!file)return;
    preview.textContent='Memeriksa paket…';
    try {
      const info=await atlasRequest('/inspect',{archive:file});
      if(current!==attempt)return;
      preview.replaceChildren(element('strong',info.name),element('span',info.package_id+' · '+info.provenance.revision),
        element('span',packageInfo(info)),element('small','SHA-256 · '+info.snapshot_sha256.slice(0,12)+'…'));
      archive=file;
      submit.disabled=false;
    } catch(err) {
      if(current!==attempt)return;
      preview.replaceChildren();
      error.textContent=err.message;
    }
  };
  function showType() {
    const kind=selectedKind();
    const service=kind==='service', pack=kind==='package';
    managedFieldset.hidden=managedFieldset.disabled=service;
    form.querySelector('.upload').hidden=kind!=='documents';
    form.querySelector('.service').hidden=!service;
    form.querySelector('.package').hidden=!pack;
    for(const input of [name,fields.description])input.disabled=input.parentElement.hidden=pack;
    fields.endpoint.disabled=!service;
    fields.endpoint.required=service;
    fileInput.disabled=kind!=='documents';
    fileInput.required=kind==='documents';
    zip.disabled=!pack;
    zip.required=pack;
    if(!pack) {
      ++attempt;
      archive=zip.value='';
      preview.replaceChildren();
    }
    error.textContent='';
    submit.disabled=pack && !archive;
  }
  categoryFieldset.onchange=managedFieldset.onchange=showType;
  showType();
  form.querySelector('[name=category]:checked').focus();
  form.onsubmit=async event=>{
    event.preventDefault();
    if(submit.disabled)return;
    const data={kind:selectedKind(),category:fields.category.value};
    submit.disabled=categoryFieldset.disabled=managedFieldset.disabled=zip.disabled=true;
    submit.textContent='Menyimpan…';
    error.textContent='';
    try {
      if(data.kind==='package')data.archive=archive;
      else {
        data.name=name.value;
        data.description=fields.description.value;
        if(data.kind==='service')data.endpoint=fields.endpoint.value.trim();
        else if(fileInput.files.length)data.files=await upload([...fileInput.files]);
      }
      const result=await atlasRequest('/save',data);
      updateRags(result.items,result.id);
      const saved=result.items.find(item=>item.id===result.id);
      if(dialog.open && form.isConnected)openPanel('collection',saved);
      notify('RAG tersimpan');
    } catch(err) {
      error.textContent=err.message;
      error.scrollIntoView({block:'nearest'});
    } finally {
      categoryFieldset.disabled=false;
      managedFieldset.disabled=fields.category.value==='external';
      zip.disabled=selectedKind()!=='package';
      submit.disabled=selectedKind()==='package' && !archive;
      submit.textContent='Simpan RAG';
    }
  };
};

titles.ragDelete='Hapus RAG?';
panels.ragDelete=function confirmRemoval(rag) {
  const details=element('p',categoryOf(rag)==='external'
    ? 'Putuskan koneksi “'+rag.name+'” dan hapus percakapan di tab ini? Layanan serta pengetahuan aslinya tetap ada.'
    : 'Hapus “'+rag.name+'” beserta salinan lokal dan percakapan di tab ini? Berkas asli tetap ada.');
  const error=element('p','','rag-error');
  error.setAttribute('role','alert');
  const actions=element('div','','row');
  const remove=ragButton('Hapus koleksi',async()=>{
    remove.disabled=true;
    try {
      const result=await atlasRequest('/delete',{id:rag.id,revision:rag.revision});
      agent.forget(rag.id);
      updateRags(result.items);
      if(dialog.open && actions.isConnected)openPanel('rags');
      notify('Koleksi dihapus');
    } catch(err) {
      error.textContent=err.message;
      remove.disabled=false;
    }
  },'action danger');
  if(categoryOf(rag)==='external')remove.textContent='Putuskan koneksi';
  actions.append(ragButton('Batal',()=>openPanel('rags')),remove);
  content.append(details,error,actions);
};

if(atlasServer) {
  const loadShelf=()=>refreshRags().catch(()=>notify('Rak belum bisa dimuat. Coba buka Atlas lagi.'));
  $('#library').addEventListener('enter',loadShelf);
  document.addEventListener('visibilitychange',()=>{
    if(!document.hidden && currentRoom==='library')loadShelf();
  });
  loadShelf();
} else {
  // In the static UI only the bundled offline guide is available.
  renderShelf([{...agent.current,id:'guide'}]);
}
