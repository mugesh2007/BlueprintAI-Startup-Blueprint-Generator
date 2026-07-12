/* main.js — dark mode + shared utilities */

// Dark mode
(function(){
  const STORAGE_KEY='bp-theme';
  const html=document.documentElement;
  const btn=document.getElementById('themeToggle');
  const icon=document.getElementById('themeIcon');
  function apply(theme){
    html.setAttribute('data-bs-theme',theme);
    if(icon) icon.className=theme==='dark'?'bi bi-sun-fill':'bi bi-moon-fill';
    localStorage.setItem(STORAGE_KEY,theme);
  }
  const saved=localStorage.getItem(STORAGE_KEY)||
    (window.matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light');
  apply(saved);
  btn?.addEventListener('click',()=>{
    apply(html.getAttribute('data-bs-theme')==='dark'?'light':'dark');
  });
})();

// Shared API helper
window.API={
  async post(url,body){
    const r=await fetch(url,{method:'POST',
      headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    return r.json();
  },
  async get(url){return (await fetch(url)).json();}
};

// Toast notifications
window.showToast=function(msg,type='success'){
  let c=document.getElementById('toastContainer');
  if(!c){
    c=document.createElement('div');
    c.id='toastContainer';
    c.style.cssText='position:fixed;bottom:24px;right:24px;z-index:9999;display:flex;flex-direction:column;gap:8px';
    document.body.appendChild(c);
  }
  const t=document.createElement('div');
  t.className=`alert alert-${type} alert-dismissible shadow mb-0`;
  t.style.cssText='min-width:260px;max-width:380px;font-size:.875rem';
  t.innerHTML=`${msg}<button type="button" class="btn-close ms-2" onclick="this.parentElement.remove()"></button>`;
  c.appendChild(t);
  setTimeout(()=>t.remove(),4500);
};

// Smooth anchor scroll
document.addEventListener('click',e=>{
  const a=e.target.closest('a[href^="#"]');
  if(!a) return;
  const t=document.querySelector(a.getAttribute('href'));
  if(t){e.preventDefault();t.scrollIntoView({behavior:'smooth',block:'start'});}
});
