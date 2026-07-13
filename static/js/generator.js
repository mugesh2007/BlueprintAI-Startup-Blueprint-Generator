/* generator.js — homepage blueprint generation */
document.addEventListener('DOMContentLoaded',()=>{
  const ideaInput   =document.getElementById('ideaInput');
  const genBtn      =document.getElementById('generateBtn');
  const btnText     =document.getElementById('generateBtnText');
  const spinner     =document.getElementById('generateSpinner');
  const progSec     =document.getElementById('progressSection');
  const progBar     =document.getElementById('progressBar');
  const progLbl     =document.getElementById('progressLabel');
  const stepsList   =document.getElementById('stepsList');
  const charCount   =document.getElementById('charCount');

  ideaInput?.addEventListener('input',()=>{
    charCount.textContent=`${ideaInput.value.length} / 2000`;
  });

  document.querySelectorAll('.starter-btn').forEach(btn=>{
    btn.addEventListener('click',()=>{
      ideaInput.value=btn.dataset.idea;
      charCount.textContent=`${ideaInput.value.length} / 2000`;
      ideaInput.focus();
    });
  });

  const STEPS=[
    'Analysing your startup idea…',
    'Retrieving knowledge (RAG)…',
    'Generating blueprint — Part 1 (Strategy & Market)…',
    'Generating blueprint — Part 2 (Finance & Operations)…',
    'Analysing market size (TAM/SAM/SOM)…',
    'Building competitor & SWOT analysis…',
    'Generating funding & government schemes…',
    'Building 30-day roadmap — Days 1–15…',
    'Building 30-day roadmap — Days 16–30…',
    'Saving to database…',
    'Finalising blueprint…',
  ];

  async function run(){
    const idea=ideaInput.value.trim();
    if(!idea){showToast('Please describe your startup idea first.','warning');ideaInput.focus();return;}
    if(idea.length<20){showToast('Please provide more detail (at least 20 characters).','warning');return;}

    genBtn.disabled=true;
    btnText.textContent='Generating Blueprint…';
    spinner.classList.remove('d-none');
    progSec.classList.remove('d-none');
    progBar.style.width='0%';
    stepsList.innerHTML='';

    let idx=0;
    const timer=setInterval(()=>{
      if(idx<STEPS.length){
        progBar.style.width=Math.round(((idx+1)/STEPS.length)*90)+'%';
        progLbl.textContent=STEPS[idx];
        const b=document.createElement('span');
        b.className='badge bg-success bg-opacity-15 text-success border border-success border-opacity-25 rounded-pill';
        b.textContent='✓ '+STEPS[idx];
        stepsList.appendChild(b);
        idx++;
      }
    },650);

    try{
      const data=await API.post('/api/generate-blueprint',{idea});
      clearInterval(timer);
      progBar.style.width='100%';
      progBar.classList.remove('progress-bar-animated');
      progBar.classList.add('bg-success');
      progLbl.textContent='✅ Blueprint generated!';

      if(data.setup_required){
        window.location.href=`/setup?error=${encodeURIComponent(data.error||'watsonx not configured.')}`;
        return;
      }
      if(data.error){showToast(data.error,'danger');reset();return;}

      setTimeout(()=>window.location.href=`/project/${data.project_id}`,700);
    }catch(e){
      clearInterval(timer);
      showToast('Network error — please try again.','danger');
      reset();
    }
  }

  function reset(){
    genBtn.disabled=false;
    btnText.textContent='Generate Complete Blueprint';
    spinner.classList.add('d-none');
  }

  genBtn?.addEventListener('click',run);
  ideaInput?.addEventListener('keydown',e=>{if(e.ctrlKey&&e.key==='Enter') run();});

  // Check watsonx config on load
  (async()=>{
    try{
      const d=await API.get('/api/watsonx-status');
      if(!d.configured){
        const w=document.getElementById('watsonxWarning');
        const m=document.getElementById('watsonxWarningMsg');
        if(w) w.classList.remove('d-none');
        if(m) m.textContent=d.message||'';
      }
    }catch(_){}
  })();
});
