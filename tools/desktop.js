'use strict';

const events=load('activity',[]);
function record(message) {
  events.unshift({at:Date.now(),message});
  events.splice(50);
  save('activity',events);
}
function showActivity() {
  if (!events.length) {
    content.innerHTML='<p>Belum ada aktivitas. Perubahan catatan dan status domain akan muncul di sini.</p>';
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
for(const [id,label] of Object.entries({monitor:'Monitoring',notes:'Catatan',activity:'Aktivitas'})) {
  const program=element('button','');
  program.dataset.open=id;
  program.append(sprite(id),label);
  $('#programs').append(program);
}

const statusNames={unknown:'Belum dicek', online:'Online', warning:'Peringatan', offline:'Offline'};
function domainName(input) {
  const text=input.trim();
  if(!text || /\s/.test(text))return null;
  try {
    const url=new URL(/^https?:\/\//i.test(text)?text:'https://'+text);
    const host=url.hostname.replace(/\.$/,'');
    if(url.username||url.password||url.port||host.length>253||!host.includes('.'))return null;
    if(/^\d+$/.test(host.split('.').pop()))return null;
    const label=/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/;
    return host.split('.').every(part=>label.test(part)) ? host : null;
  } catch { return null }
}
const domains=load('domains',[]);
function updateCat() {
  const count=domains.filter(d=>['warning','offline'].includes(d.state)).length;
  $('#cat').toggleAttribute('data-alert',count>0);
  $('#cat').title=count ? 'Monitoring · '+count+' domain perlu perhatian' : titles.monitor;
  $('#cat').setAttribute('aria-label',$('#cat').title);
}
updateCat();

function showMonitor() {
  content.innerHTML=`<p>Catat kondisi domain secara manual di browser ini. Pemeriksaan otomatis belum terhubung.</p>
    <div class="domain-counts" aria-live="polite"></div>
    <form class="row" id="domain-add">
      <input aria-label="Nama domain" autocomplete="off" spellcheck="false" autocapitalize="none" inputmode="url"
        placeholder="contoh.id" required maxlength="512" aria-describedby="domain-error">
      <button class="action">Tambah</button>
    </form>
    <div id="domain-error" role="status"></div>
    <div class="stack" id="domain-list"></div>`;
  const field=$('#domain-add input'), error=$('#domain-error');
  function commit(message) {
    const persisted=save('domains',domains);
    error.textContent=persisted?'':'Penyimpanan browser diblokir. Perubahan hanya berlaku di tab ini.';
    updateCat();
    record(message);
    render();
  }
  function render() {
    const summary=$('.domain-counts'),list=$('#domain-list');
    summary.replaceChildren();
    for(const [state,label] of Object.entries(statusNames)) {
      const tile=element('div','');
      tile.dataset.state=state;
      tile.append(element('b',domains.filter(d=>d.state===state).length),element('small',label));
      summary.append(tile);
    }
    list.replaceChildren();
    if(!domains.length) {
      list.append(element('p','Belum ada domain. Tambahkan domain pertama untuk mulai mencatat statusnya.','item'));
    }
    for(const d of domains) {
      const row=element('div','','domain item');
      const info=element('div','');
      const time=d.updated?new Date(d.updated).toLocaleString('id-ID',{dateStyle:'medium',timeStyle:'short'}):null;
      info.append(element('strong',d.name),element('small',time?'Diperbarui '+time:'Menunggu catatan pertama'));
      const select=document.createElement('select');
      select.setAttribute('aria-label','Status '+d.name);
      for(const [key,label] of Object.entries(statusNames)) select.add(new Option(label,key));
      select.value=d.state;
      select.dataset.state=d.state;
      select.onchange=()=>{
        const index=domains.indexOf(d);
        d.state=select.value;
        d.updated=d.state==='unknown'?null:Date.now();
        commit('Monitoring · Status domain diperbarui');
        list.querySelectorAll('select')[index].focus({preventScroll:true});
      };
      const remove=element('button','','plain');
      remove.title='Hapus '+d.name;
      remove.setAttribute('aria-label',remove.title);
      remove.innerHTML=icon('close');
      remove.onclick=()=>{
        if(!confirm('Hapus '+d.name+' dari monitoring lokal?'))return;
        domains.splice(domains.indexOf(d),1);
        commit('Monitoring · Domain dihapus');
        field.focus();
      };
      row.append(info,select,remove);
      list.append(row);
    }
  }
  $('#domain-add').onsubmit=e=>{
    e.preventDefault();
    const name=domainName(field.value);
    if(!name)error.textContent='Gunakan nama domain seperti contoh.id atau URL HTTPS.';
    else if(domains.some(d=>d.name===name))error.textContent='Domain ini sudah ada di daftar.';
    else {
      domains.unshift({name,state:'unknown',updated:null});
      field.value='';
      commit('Monitoring · Domain ditambahkan');
    }
    field.focus();
  };
  render();
}
panels.monitor=showMonitor;
