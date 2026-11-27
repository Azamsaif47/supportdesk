'use strict';
const root=document.querySelector('#portal');
const E=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let csrf='';
const ticketMode=location.pathname.startsWith('/portal/ticket/');
const key=location.pathname.split('/').pop();
const endpoint=ticketMode?`/api/portal/ticket/${key}`:`/api/portal/${key}`;
async function load(){
  try {
    const response=await fetch(endpoint);const data=await response.json();if(!response.ok)throw new Error(data.error);csrf=data.csrf;
    root.innerHTML=`<a class="brand" href="/"><img src="/static/mark.svg" alt="">SupportDesk</a>${ticketMode?`<h1>${E(data.ticket.subject)}</h1><p class="muted">Ticket #${data.ticket.id} · ${E(data.ticket.status)}. Save this private link to return to your conversation.</p><div class="portal-messages">${data.messages.map(m=>`<article class="message ${m.kind}"><header><strong>${E(m.author)}</strong><time>${E(new Date(m.created_at).toLocaleString())}</time></header><p>${E(m.body)}</p></article>`).join('')}</div><form id="portal-form"><label>Your reply<textarea name="body" required maxlength="10000" rows="4"></textarea></label><p class="form-error" role="alert"></p><button class="primary">Post reply</button></form>`:`<h1>Contact ${E(data.workspace.name)}</h1><p class="muted">Tell us what’s happening. We’ll keep the conversation in one place.</p><form id="portal-form"><label>Your name<input name="name" required maxlength="100" autocomplete="name"></label><label>Email<input name="email" type="email" required autocomplete="email"></label><label>Company <span class="muted">(optional)</span><input name="company" maxlength="150"></label><label>Subject<input name="subject" required maxlength="160"></label><label>How can we help?<textarea name="message" required rows="5" maxlength="10000"></textarea></label><p class="form-error" role="alert"></p><button class="primary">Create support ticket</button></form>`}`;
    document.querySelector('#portal-form').onsubmit=async event=>{
      event.preventDefault();const form=event.currentTarget,button=form.querySelector('button');button.disabled=true;
      try{const result=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify(Object.fromEntries(new FormData(form)))});const saved=await result.json();if(!result.ok)throw new Error(saved.error);if(ticketMode)await load();else location.assign(`/portal/ticket/${saved.token}`);}catch(error){form.querySelector('.form-error').textContent=error.message;button.disabled=false;}
    };
  }catch(error){root.innerHTML=`<h1>Couldn’t open this page</h1><p>${E(error.message)}</p>`;}
}
load();
