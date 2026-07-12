/* roadmap.js — 30-day roadmap progress tracking */
document.addEventListener('DOMContentLoaded',()=>{
  const KEY=`bp-rm-${location.pathname.split('/').pop()}`;
  let done=new Set(JSON.parse(localStorage.getItem(KEY)||'[]'));
  const bar=document.getElementById('completionBar');
  const pct=document.getElementById('completionPct');
  const doneEl=document.getElementById('daysCompleted');
  const pendEl=document.getElementById('daysPending');
  const TOTAL=30;
  let chart=null;

  function updateUI(){
    const n=done.size;
    const p=Math.round((n/TOTAL)*100);
    if(bar){bar.style.width=p+'%';}
    if(pct) pct.textContent=p+'%';
    if(doneEl) doneEl.textContent=n;
    if(pendEl) pendEl.textContent=TOTAL-n;
    localStorage.setItem(KEY,JSON.stringify([...done]));
    buildChart(n,TOTAL-n);
  }

  function buildChart(n,r){
    const ctx=document.getElementById('progressChart')?.getContext('2d');
    if(!ctx) return;
    if(chart) chart.destroy();
    chart=new Chart(ctx,{
      type:'doughnut',
      data:{labels:['Completed','Pending'],
        datasets:[{data:[n,r],backgroundColor:['#198754','#e9ecef'],borderWidth:0}]},
      options:{cutout:'65%',plugins:{legend:{position:'bottom',labels:{boxWidth:12}},
        tooltip:{callbacks:{label:c=>` ${c.label}: ${c.raw} days`}}},
        animation:{duration:500}}
    });
  }

  // Restore saved
  document.querySelectorAll('.day-check').forEach(chk=>{
    const d=parseInt(chk.dataset.day);
    if(done.has(d)){chk.checked=true;chk.closest('.day-card')?.classList.add('completed');}
    chk.addEventListener('change',()=>{
      if(chk.checked){
        done.add(d);chk.closest('.day-card')?.classList.add('completed');
        showToast(`Day ${d} complete! 🎉`,'success');
      }else{
        done.delete(d);chk.closest('.day-card')?.classList.remove('completed');
      }
      updateUI();
    });
  });
  updateUI();

  // Week filters
  document.querySelectorAll('.week-filter-btn').forEach(btn=>{
    btn.addEventListener('click',()=>{
      document.querySelectorAll('.week-filter-btn').forEach(b=>{
        b.classList.remove('btn-primary');b.classList.add('btn-outline-secondary');
      });
      btn.classList.add('btn-primary');btn.classList.remove('btn-outline-secondary');
      const w=btn.dataset.week;
      document.querySelectorAll('.day-item').forEach(c=>{
        c.style.display=(w==='all'||c.dataset.week===w)?'':'none';
      });
    });
  });

  // Collapse icon
  document.querySelectorAll('.day-toggle').forEach(btn=>{
    const t=document.querySelector(btn.dataset.bsTarget);
    if(!t) return;
    t.addEventListener('shown.bs.collapse',()=>btn.querySelector('i')?.classList.replace('bi-chevron-down','bi-chevron-up'));
    t.addEventListener('hidden.bs.collapse',()=>btn.querySelector('i')?.classList.replace('bi-chevron-up','bi-chevron-down'));
  });
});
