/* chat.js — AI chat assistant */
document.addEventListener('DOMContentLoaded',()=>{
  const chatWindow=document.getElementById('chatWindow');
  const chatInput =document.getElementById('chatInput');
  const sendBtn   =document.getElementById('sendBtn');
  const clearBtn  =document.getElementById('clearChat');
  const projectId =new URLSearchParams(window.location.search).get('project_id');

  function appendBubble(role,content,typing=false){
    const isUser=role==='user';
    const div=document.createElement('div');
    div.className=`chat-bubble ${isUser?'user-bubble':'assistant-bubble'} animate-in`;
    if(typing) div.classList.add('typing-indicator');
    const icon=isUser?'<i class="bi bi-person-fill fs-5"></i>':'<i class="bi bi-robot fs-5"></i>';
    const name=isUser?'You':'BlueprintAI';
    if(typing){
      div.innerHTML=`<div class="bubble-avatar">${icon}</div>
        <div class="bubble-content"><div class="bubble-name">${name}</div>
        <span class="typing-dot"></span><span class="typing-dot"></span><span class="typing-dot"></span></div>`;
    }else{
      div.innerHTML=`<div class="bubble-avatar">${icon}</div>
        <div class="bubble-content"><div class="bubble-name">${name}</div>
        <div>${fmt(content)}</div></div>`;
    }
    chatWindow.appendChild(div);
    chatWindow.scrollTo({top:chatWindow.scrollHeight,behavior:'smooth'});
    return div;
  }

  function fmt(t){
    return t.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')
      .replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>')
      .replace(/^### (.+)$/gm,'<h6 class="fw-bold mt-2 mb-1">$1</h6>')
      .replace(/^## (.+)$/gm,'<h5 class="fw-bold mt-3 mb-2 text-primary">$1</h5>')
      .replace(/^[•\-\*] (.+)$/gm,'<p class="mb-1 ps-3">&#8226; $1</p>')
      .replace(/\n{2,}/g,'</p><p class="mb-1">').replace(/\n/g,'<br/>');
  }

  async function send(){
    const msg=chatInput.value.trim();
    if(!msg) return;
    chatInput.value='';chatInput.style.height='auto';sendBtn.disabled=true;
    appendBubble('user',msg);
    const typing=appendBubble('assistant','',true);
    try{
      const data=await API.post('/api/chat',{message:msg,project_id:projectId});
      typing.remove();
      if(data.setup_required){
        window.location.href=`/setup?error=${encodeURIComponent(data.error||'Not configured.')}`;
        return;
      }
      appendBubble('assistant',data.reply||data.error||'No response.');
    }catch(e){
      typing.remove();
      appendBubble('assistant','Connection error. Please check your network.');
    }finally{sendBtn.disabled=false;chatInput.focus();}
  }

  sendBtn?.addEventListener('click',send);
  chatInput?.addEventListener('keydown',e=>{if(e.ctrlKey&&e.key==='Enter') send();});
  chatInput?.addEventListener('input',()=>{
    chatInput.style.height='auto';
    chatInput.style.height=Math.min(chatInput.scrollHeight,160)+'px';
  });
  clearBtn?.addEventListener('click',()=>{
    chatWindow.querySelectorAll('.user-bubble,.assistant-bubble:not(:first-child)').forEach(b=>b.remove());
  });
  document.querySelectorAll('.suggestion-btn').forEach(btn=>{
    btn.addEventListener('click',()=>{chatInput.value=btn.textContent.trim();chatInput.focus();});
  });
});
