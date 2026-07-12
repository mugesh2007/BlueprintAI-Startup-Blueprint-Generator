/* upload.js — drag-and-drop file upload */
document.addEventListener('DOMContentLoaded',()=>{
  const dropZone =document.getElementById('dropZone');
  const fileInput=document.getElementById('fileInput');
  const queue    =document.getElementById('uploadQueue');
  const fileList =document.getElementById('fileList');
  const uploadBtn=document.getElementById('uploadBtn');
  const spinner  =document.getElementById('uploadSpinner');
  const result   =document.getElementById('uploadResult');
  let files=[];

  dropZone.addEventListener('dragover',e=>{e.preventDefault();dropZone.classList.add('drag-over');});
  dropZone.addEventListener('dragleave',()=>dropZone.classList.remove('drag-over'));
  dropZone.addEventListener('drop',e=>{e.preventDefault();dropZone.classList.remove('drag-over');add(e.dataTransfer.files);});
  fileInput.addEventListener('change',()=>add(fileInput.files));

  function add(fl){
    for(const f of fl){
      const ext=f.name.split('.').pop().toLowerCase();
      if(!['pdf','txt'].includes(ext)){showToast(`Skipped "${f.name}" — PDF/TXT only.`,'warning');continue;}
      if(!files.find(x=>x.name===f.name)) files.push(f);
    }
    render();
  }
  function esc(s){return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');}
  function render(){
    if(!files.length){queue.classList.add('d-none');return;}
    queue.classList.remove('d-none');
    fileList.innerHTML=files.map((f,i)=>`
      <div class="d-flex align-items-center gap-3 p-2 mb-2 rounded-3 border">
        <i class="bi ${f.name.endsWith('.pdf')?'bi-file-earmark-pdf text-danger':'bi-file-earmark-text text-info'} fs-4"></i>
        <div class="flex-grow-1">
          <div class="fw-semibold small">${esc(f.name)}</div>
          <div class="text-muted" style="font-size:.75rem">${(f.size/1024).toFixed(1)} KB</div>
        </div>
        <button class="btn btn-outline-danger btn-sm" onclick="removeFile(${i})">
          <i class="bi bi-x-lg"></i>
        </button>
      </div>`).join('');
  }
  window.removeFile=i=>{files.splice(i,1);render();};

  uploadBtn.addEventListener('click',async()=>{
    if(!files.length) return;
    uploadBtn.disabled=true;spinner.classList.remove('d-none');result.innerHTML='';
    const res=[];
    for(const f of files){
      const fd=new FormData();fd.append('file',f);
      try{
        const r=await fetch('/api/upload-document',{method:'POST',body:fd});
        res.push({name:f.name,...await r.json()});
      }catch(e){res.push({name:f.name,error:'Network error'});}
    }
    result.innerHTML=res.map(r=>`
      <div class="alert ${r.error?'alert-danger':'alert-success'} py-2">
        <i class="bi ${r.error?'bi-x-circle':'bi-check-circle'} me-2"></i>
        <strong>${esc(r.name)}</strong> — ${r.error||r.message}
      </div>`).join('');
    files=[];render();uploadBtn.disabled=false;spinner.classList.add('d-none');
    showToast('Documents ingested into knowledge base!','success');
  });
});
