'use strict';

// Public URLs stay independent of the internal names of the camera scenes.
const rooms={
  office: {name:'Kantor',hash:'#kantor'},
  library: {name:apps.library,hash:'#atlas',target:[.15,.22]},
  computer: {name:apps.computer,hash:'#tools',target:[.91,.42]},
  agent: {name:apps.agent,hash:'#main-agent',target:[.496,.45]}
};
const backButton=$('#back');
let currentRoom='office';

function moveCamera() {
  if (currentRoom==='office') {
    scene.style.transform = '';
    return;
  }
  const [x,y] = rooms[currentRoom].target;
  const scale = 3;
  const dx = clamp(viewport.clientWidth/2 - w*x*scale, viewport.clientWidth-w*scale, 0);
  const dy = clamp(viewport.clientHeight/2 - h*y*scale, viewport.clientHeight-h*scale, 0);
  scene.style.transform = `translate(${dx-scene.offsetLeft}px,${dy-scene.offsetTop}px) scale(${scale})`;
}

function switchRoom(destination, fromURL=false) {
  const next=rooms[destination];
  if(!next)return;
  if(dialog.open)dialog.close();
  const previous=currentRoom;
  const inOffice=destination==='office';
  currentRoom=destination;
  if(!fromURL && previous!==destination) history.pushState(null,'',next.hash);
  viewport.inert=!inOffice;
  backButton.hidden=inOffice;
  $('main').classList.toggle('in-room',!inOffice);
  $('main').dataset.roomId=destination;
  document.title='Quo Vadis · '+(inOffice?'K41 HQ':next.name);
  $('#space span').textContent=inOffice?'K41 HQ':next.name;
  $('#space').setAttribute('aria-label',next.name+', pilih ruang');
  for(const room of document.querySelectorAll('.room')) {
    room.inert=room.id!==destination;
    room.classList.toggle('active',room.id===destination);
  }
  for(const btn of dock.querySelectorAll('[data-room]')) {
    btn.setAttribute('aria-pressed',String(btn.dataset.room===destination));
  }
  moveCamera();
  const focus=inOffice ? dock.querySelector('[data-room="'+previous+'"]')
    : destination==='agent' && matchMedia('(pointer:fine)').matches ? $('#prompt') : backButton;
  focus?.focus({preventScroll:true});
  if(destination==='library') $('#library').dispatchEvent(new Event('enter'));
  if(!fromURL)chime();
}

function restoreRoom() {
  const id=Object.keys(rooms).find(id=>rooms[id].hash===location.hash) || 'office';
  switchRoom(id,true);
}
new ResizeObserver(moveCamera).observe(scene);
document.addEventListener('click',e=>{
  const btn=e.target.closest('button[data-room]');
  if(btn)switchRoom(btn.dataset.room);
});
document.addEventListener('keydown',e=>{
  if(e.key==='Escape' && !e.repeat && !e.isComposing && !dialog.open && currentRoom!=='office') {
    e.preventDefault();
    switchRoom('office');
  }
});
window.addEventListener('hashchange',restoreRoom);
// A bookmark should reveal its destination immediately. Animate subsequent visits.
$('main').classList.add('arriving');
restoreRoom();
requestAnimationFrame(()=>$('main').classList.remove('arriving'));
