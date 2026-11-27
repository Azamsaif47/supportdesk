'use strict';
const root = document.querySelector('#app');
const modal = document.querySelector('#modal');
const state = {session: null, data: null, view: 'inbox', filter: 'open', query: '', selected: null, detail: null};
const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const E = escapeHTML;
const icons = {
 inbox: '<path d="M4 4h16v16H4zM4 13h5l2 3h2l2-3h5"/>',
 customers: '<circle cx="9" cy="8" r="3"/><path d="M3 20v-3a6 6 0 0 1 12 0v3M16 5a3 3 0 0 1 0 6m2 3a5 5 0 0 1 3 5"/>',
 reports: '<path d="M4 20V11m8 9V4m8 16V8"/>',
 settings: '<path d="M4 7h16M4 17h16"/><circle cx="9" cy="7" r="2"/><circle cx="16" cy="17" r="2"/>',
 plus: '<path d="M12 5v14M5 12h14"/>',
 search: '<circle cx="10" cy="10" r="6"/><path d="m15 15 5 5"/>',
 menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
 check: '<path d="m5 12 4 4L19 6"/>',
 back: '<path d="m14 5-7 7 7 7"/>',
 close: '<path d="m6 6 12 12M18 6 6 18"/>'
};
const icon = name => `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${icons[name] || ''}</svg>`;
const initials = name => name.split(/\s+/).slice(0,2).map(x=>x[0]).join('').toUpperCase();
const avatar = (name, index=0) => `<span class="avatar tint-${index % 4}" aria-hidden="true">${E(initials(name))}</span>`;
function ago(date) {
  const minutes = Math.max(0, Math.floor((Date.now()-new Date(date).getTime())/60000));
  if(minutes<1) return 'Just now';
  if(minutes<60) return `${minutes}m ago`;
  if(minutes<1440) return `${Math.floor(minutes/60)}h ago`;
  return `${Math.floor(minutes/1440)}d ago`;
}
const formatDate = date => new Date(date).toLocaleString(undefined,{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'});
const statusLabel = value => ({open:'Open',pending:'Waiting on customer',resolved:'Resolved'})[value];
const status = value => `<span class="status ${E(value)}">${E(statusLabel(value))}</span>`;
async function api(path, options={}) {
  const response = await fetch(path,{...options,headers:{'Content-Type':'application/json','X-CSRF-Token':state.session?.csrf || '',...options.headers}});
  const result = await response.json();
  if(!response.ok) throw new Error(result.error || 'Something went wrong. Please try again.');
  return result;
}
function notify(message) {
  const toast=document.querySelector('#toast'); toast.textContent=message; toast.classList.add('visible');
  clearTimeout(notify.timer); notify.timer=setTimeout(()=>toast.classList.remove('visible'),4000);
}
async function refresh() { state.data=await api('/api/data'); }
function auth(mode='login') {
  const invite = new URLSearchParams(location.search).get('invite');
  if(invite) mode='register';
  const register=mode==='register';
  root.innerHTML=`<main class="auth-layout"><section class="auth-story"><a class="brand" href="/"><img src="/static/mark.svg" alt="">SupportDesk</a><div><h2>Every conversation.<br>A clear next step.</h2><p>A shared place for your team to help customers, keep context, and close the loop.</p><div class="story-flow"><span>Customer asks</span><span>Team takes ownership</span><span>Problem gets resolved</span></div></div><p class="muted">Built for teams who care about the reply.</p></section><section class="auth-form"><h1>${register ? (invite?'Join your team':'Create your workspace'):'Sign in to SupportDesk'}</h1><p class="muted">${register?'Start with a focused inbox and room for your team.':'Pick up the conversations that need you.'}</p><form id="auth-form">${register?'<label>Your name<input name="name" autocomplete="name" required maxlength="100"></label>':''}${register&&!invite?'<label>Workspace name<input name="workspace" placeholder="Your company or team" required maxlength="100"></label>':''}<label>Email<input type="email" name="email" autocomplete="email" required></label><label>Password<input type="password" name="password" autocomplete="${register?'new-password':'current-password'}" ${register?'minlength="12"':''} maxlength="128" required></label>${register?'<p class="field-help">Use at least 12 characters.</p>':''}<p class="form-error" role="alert"></p><button class="primary" type="submit">${register?'Create account':'Sign in'}</button></form>${invite?'':`<p class="auth-switch">${register?'Already have an account?':'New to SupportDesk?'} <button class="text-button" id="switch-auth">${register?'Sign in':'Create a workspace'}</button></p>`}</section></main>`;
  document.querySelector('#switch-auth')?.addEventListener('click',()=>auth(register?'login':'register'));
  document.querySelector('#auth-form').addEventListener('submit',async event=>{
    event.preventDefault(); const form=event.currentTarget; const button=form.querySelector('button'); button.disabled=true;
    try {
      const data=Object.fromEntries(new FormData(form)); if(invite)data.invite=invite;
      await api(`/api/${register?'register':'login'}`,{method:'POST',body:JSON.stringify(data)});
      history.replaceState(null,'','/'); await boot();
    } catch(error) {form.querySelector('.form-error').textContent=error.message; button.disabled=false;}
  });
}
function shell() {
  const {user,workspace}=state.session;
  const count=state.data.tickets.filter(t=>t.status==='open').length;
  root.innerHTML=`<div class="app-shell"><aside class="sidebar" aria-label="Main navigation"><a class="brand" href="#inbox"><img src="/static/mark.svg" alt="">SupportDesk</a><div class="workspace"><span class="workspace-letter">${E(workspace.name[0])}</span><div><strong>${E(workspace.name)}</strong><span>Support workspace</span></div></div><p class="nav-label">Workspace</p><nav>${[['inbox','Inbox'],['customers','Customers'],['reports','Reports']].map(([view,label])=>`<a href="#${view}" class="nav-item ${state.view===view?'active':''}" ${state.view===view?'aria-current="page"':''}>${icon(view)}${label}${view==='inbox'?`<span class="nav-count">${count}</span>`:''}</a>`).join('')}</nav><div class="sidebar-bottom"><a href="#settings" class="nav-item ${state.view==='settings'?'active':''}">${icon('settings')}Settings & team</a><a class="nav-item" href="/portal/${E(workspace.portal_key)}" target="_blank" rel="noopener">Customer portal <span aria-hidden="true">↗</span></a><div class="user-row">${avatar(user.name,1)}<div><strong>${E(user.name)}</strong><span>${user.role==='owner'?'Workspace owner':'Support agent'}</span></div><button class="text-button" id="logout">Sign out</button></div></div></aside><div class="work-area"><header class="topbar"><button id="menu" class="icon-button" aria-label="Toggle navigation">${icon('menu')}</button><span>${E(workspace.name)} <span class="breadcrumb-slash">/</span> Support</span><span class="topbar-note">A little clarity goes a long way.</span></header><main class="sheet" id="view"></main></div></div>`;
  document.querySelector('#menu').addEventListener('click',()=>document.querySelector('.sidebar').classList.toggle('expanded'));
  document.querySelector('#logout').addEventListener('click',async()=>{try{await api('/api/logout',{method:'POST',body:'{}'});await boot();}catch(error){notify(error.message);}});
  renderView();
}
function renderView() {
  const renderers={inbox:renderInbox,customers:renderCustomers,reports:renderReports,settings:renderSettings};
  (renderers[state.view] || renderInbox)();
}
function filteredTickets() {
  return state.data.tickets.filter(t=>{
    const matches=state.filter==='all'||(state.filter==='mine'?t.assignee_id===state.session.user.id&&t.status!=='resolved':state.filter==='unassigned'?!t.assignee_id&&t.status!=='resolved':t.status===state.filter);
    return matches&&`${t.subject} ${t.customer_name} ${t.customer_email} ${t.id}`.toLowerCase().includes(state.query.toLowerCase());
  });
}
function renderInbox() {
  const badge=document.querySelector(".nav-count");
  if(badge)badge.textContent=state.data.tickets.filter(t=>t.status==="open").length;
  const tickets=filteredTickets();
  const urgent=tickets.filter(t=>t.priority==='urgent'&&t.status!=='resolved').length;
  document.querySelector('#view').innerHTML=`<div class="page-heading"><div><h1>Inbox</h1><p>${urgent?`${urgent} urgent ${urgent===1?'conversation needs':'conversations need'} attention.`:'A clear view of the conversations that need your team.'}</p></div><button class="primary" id="new-ticket">${icon('plus')}New ticket</button></div><div class="inbox-grid ${state.selected?'has-detail':''}"><section class="queue" aria-label="Ticket queue"><div class="queue-controls"><div class="queue-tabs">${[['open','Open'],['pending','Waiting'],['resolved','Resolved']].map(([key,label])=>`<button data-filter="${key}" class="${state.filter===key?'selected':''}">${label}<span>${state.data.tickets.filter(t=>t.status===key).length}</span></button>`).join('')}</div><div class="search-wrap">${icon('search')}<input id="ticket-search" aria-label="Search tickets" placeholder="Search conversations" value="${E(state.query)}"></div><div class="queue-scope"><span>${tickets.length} ${tickets.length===1?'conversation':'conversations'}</span><select id="queue-scope" aria-label="Ticket view"><option value="status">By status</option><option value="all" ${state.filter==='all'?'selected':''}>All tickets</option><option value="mine" ${state.filter==='mine'?'selected':''}>Assigned to me</option><option value="unassigned" ${state.filter==='unassigned'?'selected':''}>Unassigned</option></select></div></div><div class="ticket-list">${tickets.length?tickets.map(t=>`<button class="ticket-row ${state.selected===t.id?'selected':''}" data-ticket="${t.id}"><div class="ticket-row-top">${avatar(t.customer_name,t.customer_id)}<strong>${E(t.customer_name)}</strong><time>${ago(t.updated_at)}</time></div><div class="ticket-subject">${E(t.subject)}</div><div class="ticket-row-meta"><span>#${t.id} · ${E(t.company||t.customer_email)}</span>${['urgent','high'].includes(t.priority)?`<span class="priority ${t.priority}">${t.priority}</span>`:`<span>${E(t.assignee?.split(' ')[0]||'Unassigned')}</span>`}</div></button>`).join(''):`<div class="empty"><h2>${state.query?'No matching conversations':'You’re all caught up'}</h2><p>${state.query?'Try another name, subject, or ticket number.':'New conversations will appear here. Create a ticket or share your customer portal.'}</p></div>`}</div></section><section class="conversation" aria-label="Conversation" id="conversation">${state.detail&&state.selected?conversationHTML():`<div class="conversation-empty"><img src="/static/mark.svg" alt=""><h2>A good reply starts here.</h2><p>Choose a conversation to see the full story,<br>leave a note, or help your customer.</p><div class="queue-summary"><strong>${state.data.tickets.filter(t=>t.status==='open').length}</strong><span>open conversations</span><strong>${state.data.tickets.filter(t=>!t.assignee_id&&t.status!=='resolved').length}</strong><span>waiting for an owner</span></div></div>`}</section></div>`;
  document.querySelector('#new-ticket').addEventListener('click',newTicket);
  document.querySelectorAll('[data-filter]').forEach(button=>button.addEventListener('click',()=>{state.filter=button.dataset.filter;state.selected=null;state.detail=null;renderInbox();}));
  document.querySelector('#queue-scope').addEventListener('change',event=>{state.filter=event.target.value==='status'?'open':event.target.value;state.selected=null;state.detail=null;renderInbox();});
  document.querySelector('#ticket-search').addEventListener('input',event=>{const cursor=event.target.selectionStart;state.query=event.target.value;renderInbox();const input=document.querySelector('#ticket-search');input.focus();input.setSelectionRange(cursor,cursor);});
  document.querySelectorAll('[data-ticket]').forEach(button=>button.addEventListener('click',()=>selectTicket(Number(button.dataset.ticket))));
  bindConversation();
}
async function selectTicket(id) {
  try{state.detail=await api(`/api/tickets/${id}`);state.selected=id;renderInbox();}catch(error){notify(error.message);}
}
function conversationHTML() {
  const {ticket:t,messages}=state.detail;
  return `<div class="conversation-header"><button class="icon-button back-list" id="back-list" aria-label="Back to inbox">${icon('back')}</button><span class="ticket-number">Ticket #${t.id}</span>${status(t.status)}<button class="secondary small resolve" id="resolve">${icon('check')}${t.status==='resolved'?'Reopen':'Resolve'}</button></div><div class="conversation-content"><div class="subject-heading"><h2>${E(t.subject)}</h2><p>${E(t.customer_name)} <span>· ${E(t.customer_email)}</span></p></div><div class="ticket-fields"><label>Assignee<select id="assignee"><option value="">Unassigned</option>${state.data.team.map(user=>`<option value="${user.id}" ${t.assignee_id===user.id?'selected':''}>${E(user.name)}</option>`).join('')}</select></label><label>Priority<select id="priority">${['low','normal','high','urgent'].map(value=>`<option ${t.priority===value?'selected':''}>${value}</option>`).join('')}</select></label><label>Status<select id="status">${['open','pending','resolved'].map(value=>`<option value="${value}" ${t.status===value?'selected':''}>${statusLabel(value)}</option>`).join('')}</select></label></div><div class="messages">${messages.map(m=>m.kind==='event'?`<p class="event-message">${E(m.author)} · ${E(m.body)} <time>${ago(m.created_at)}</time></p>`:`<article class="message ${m.kind}"><header>${avatar(m.author,m.kind==='customer'?t.customer_id:1)}<strong>${E(m.author)}</strong><span>${m.kind==='note'?'Internal note':m.kind==='customer'?'Customer':'Support'}</span><time title="${E(formatDate(m.created_at))}">${ago(m.created_at)}</time></header><p>${E(m.body)}</p></article>`).join('')}</div><form id="reply-form" class="composer"><div class="composer-header"><label class="sr-only" for="reply-kind">Message type</label><select id="reply-kind" name="kind"><option value="reply">Reply to customer</option><option value="note">Internal note</option></select><span id="reply-visibility">Visible in the customer portal</span></div><label class="sr-only" for="reply-body">Message</label><textarea id="reply-body" name="body" placeholder="Write a thoughtful reply…" required maxlength="10000" rows="4"></textarea><footer><span>Plain text · saved to this conversation</span><button class="primary" type="submit">Post reply</button></footer></form><div class="portal-link"><span>Customer conversation link</span><button class="text-button" id="copy-ticket-link">Copy link</button></div></div>`;
}
function bindConversation() {
  if(!state.detail||!state.selected)return;
  document.querySelector('#back-list')?.addEventListener('click',()=>{state.selected=null;state.detail=null;renderInbox();});
  const update=async patch=>{try{await api(`/api/tickets/${state.selected}`,{method:'PATCH',body:JSON.stringify(patch)});await refresh();await selectTicket(state.selected);notify('Ticket updated');}catch(error){notify(error.message);}};
  document.querySelector('#resolve').addEventListener('click',()=>update({status:state.detail.ticket.status==='resolved'?'open':'resolved'}));
  document.querySelector('#assignee').addEventListener('change',event=>update({assignee_id:event.target.value?Number(event.target.value):null}));
  for(const field of ['priority','status'])document.querySelector(`#${field}`).addEventListener('change',event=>update({[field]:event.target.value}));
  document.querySelector('#reply-kind').addEventListener('change',event=>{const note=event.target.value==='note';document.querySelector('#reply-visibility').textContent=note?'Only your team can see this':'Visible in the customer portal';document.querySelector('#reply-form button').textContent=note?'Save note':'Post reply';});
  document.querySelector('#reply-form').addEventListener('submit',async event=>{
    event.preventDefault();const button=event.currentTarget.querySelector('button');button.disabled=true;
    try{await api(`/api/tickets/${state.selected}/messages`,{method:'POST',body:JSON.stringify(Object.fromEntries(new FormData(event.currentTarget)))});await refresh();await selectTicket(state.selected);notify('Message saved');}catch(error){notify(error.message);button.disabled=false;}
  });
  document.querySelector('#copy-ticket-link').addEventListener('click',()=>copy(`${location.origin}/portal/ticket/${state.detail.ticket.portal_token}`));
}
async function copy(value){try{await navigator.clipboard.writeText(value);notify('Link copied');}catch{showModal('Copy this link',`<label>Link<input value="${E(value)}" readonly></label>`);}}
function showModal(title,content,onSubmit) {
  modal.innerHTML=`<div class="modal-heading"><h2>${E(title)}</h2><button class="icon-button" id="close-modal" aria-label="Close dialog">${icon('close')}</button></div><form id="modal-form">${content}<p class="form-error" role="alert"></p>${onSubmit?'<div class="modal-actions"><button type="button" class="secondary" id="cancel-modal">Cancel</button><button class="primary" type="submit">Save</button></div>':''}</form>`;
  document.querySelector('#close-modal').onclick=()=>modal.close();
  document.querySelector('#cancel-modal')?.addEventListener('click',()=>modal.close());
  if(onSubmit)document.querySelector('#modal-form').addEventListener('submit',async event=>{
    event.preventDefault();const button=event.currentTarget.querySelector('[type=submit]');button.disabled=true;
    try{await onSubmit(Object.fromEntries(new FormData(event.currentTarget)));modal.close();}catch(error){document.querySelector('#modal-form .form-error').textContent=error.message;button.disabled=false;}
  });
  modal.showModal();
}
function newTicket() {
  if(!state.data.customers.length){notify('Add your first customer, then create their ticket.');newCustomer();return;}
  showModal('New support ticket',`<label>Customer<select name="customer_id">${state.data.customers.map(c=>`<option value="${c.id}">${E(c.name)} · ${E(c.email)}</option>`).join('')}</select></label><label>Subject<input name="subject" required maxlength="160" placeholder="What does your customer need?"></label><label>Priority<select name="priority"><option value="normal">Normal</option><option value="high">High</option><option value="urgent">Urgent</option><option value="low">Low</option></select></label><label>Customer’s message<textarea name="message" required maxlength="10000" rows="5"></textarea></label>`,async data=>{data.customer_id=Number(data.customer_id);const result=await api('/api/tickets',{method:'POST',body:JSON.stringify(data)});await refresh();state.filter='open';state.query='';state.view='inbox';location.hash='inbox';shell();await selectTicket(result.id);notify('Ticket created');});
}
function newCustomer() {
  showModal('Add a customer','<label>Full name<input name="name" required maxlength="100" autocomplete="name"></label><label>Email<input name="email" type="email" required autocomplete="email"></label><label>Company<input name="company" maxlength="150" autocomplete="organization"></label>',async data=>{await api('/api/customers',{method:'POST',body:JSON.stringify(data)});await refresh();renderView();notify('Customer saved');});
}
function renderCustomers() {
  document.querySelector('#view').innerHTML=`<div class="page-heading"><div><h1>Customers</h1><p>The people behind your conversations.</p></div><button class="primary" id="new-customer">${icon('plus')}Add customer</button></div><div class="customer-toolbar"><div class="search-wrap">${icon('search')}<input id="customer-search" placeholder="Find a customer" aria-label="Search customers"></div><span id="customer-count">${state.data.customers.length} customers</span></div><div id="customer-list"></div>`;
  const list=query=>{
    const customers=state.data.customers.filter(c=>`${c.name} ${c.email} ${c.company}`.toLowerCase().includes(query.toLowerCase()));
    document.querySelector('#customer-count').textContent=`${customers.length} customers`;
    document.querySelector('#customer-list').innerHTML=customers.length?`<div class="customer-table"><div class="customer-table-header"><span>Customer</span><span>Company</span><span class="num">Conversations</span><span></span></div>${customers.map(c=>`<div class="customer-table-row"><div class="customer-identity">${avatar(c.name,c.id)}<div><strong>${E(c.name)}</strong><span>${E(c.email)}</span></div></div><span class="customer-company">${E(c.company||'—')}</span><span class="num">${c.ticket_count}</span><button class="text-button" data-customer="${c.id}">View tickets</button></div>`).join('')}</div>`:'<div class="empty"><h2>No customers found</h2><p>Add your first customer or try another search.</p></div>';
    document.querySelectorAll('[data-customer]').forEach(button=>button.onclick=()=>{const customer=state.data.customers.find(c=>c.id===Number(button.dataset.customer));state.query=customer.email;state.filter='all';state.selected=null;state.detail=null;location.hash='inbox';});
  };
  list('');document.querySelector('#customer-search').oninput=event=>list(event.target.value);document.querySelector('#new-customer').onclick=newCustomer;
}
function renderReports() {
  const tickets=state.data.tickets;
  const resolved=tickets.filter(t=>t.status==='resolved');
  const active=tickets.filter(t=>t.status!=='resolved');
  const unassigned=active.filter(t=>!t.assignee_id).length;
  const average=resolved.length?resolved.reduce((sum,t)=>sum+(new Date(t.resolved_at)-new Date(t.created_at))/3600000,0)/resolved.length:null;
  const days=Array.from({length:7},(_,i)=>{const date=new Date();date.setUTCDate(date.getUTCDate()-6+i);return date.toISOString().slice(0,10);});
  const counts=days.map(day=>tickets.filter(t=>t.created_at.startsWith(day)).length);
  const max=Math.max(1,...counts);
  document.querySelector('#view').innerHTML=`<div class="page-heading"><div><h1>Reports</h1><p>${unassigned?`${unassigned} active ${unassigned===1?'ticket still needs':'tickets still need'} an owner.`:'Every active conversation has an owner.'}</p></div><button class="secondary" id="refresh-report">Refresh</button></div><div class="metrics"><div><span>Active conversations</span><strong>${active.length}</strong><p>Open and waiting on customers</p></div><div><span>Resolved tickets</span><strong>${resolved.length}</strong><p>Across the workspace’s history</p></div><div><span>Average resolution</span><strong>${average===null?'—':`${average.toFixed(1)} <small>hours</small>`}</strong><p>Creation to latest resolution</p></div></div><div class="report-grid"><section class="report-panel"><header><h2>Incoming conversations</h2><span>Last 7 days · UTC</span></header><div class="bar-chart" role="img" aria-label="${E(days.map((d,i)=>`${d}: ${counts[i]} tickets`).join('; '))}">${days.map((day,i)=>`<div class="bar-column"><strong>${counts[i]}</strong><div class="bar-track"><progress value="${counts[i]}" max="${max}" aria-label="${day}: ${counts[i]} tickets"></progress></div><span>${new Date(day+'T12:00:00Z').toLocaleDateString(undefined,{weekday:'short',timeZone:'UTC'})}</span></div>`).join('')}</div></section><section class="report-panel"><header><h2>Team workload</h2><span>Active tickets</span></header><div class="workload">${[...state.data.team.map(user=>({name:user.name,count:active.filter(t=>t.assignee_id===user.id).length,id:user.id})),{name:'Unassigned',count:unassigned,id:0}].map(member=>`<div class="workload-row"><div>${avatar(member.name,member.id)}<span>${E(member.name)}</span></div><strong>${member.count}</strong></div>`).join('')}</div></section></div><section class="report-panel priority-report"><header><h2>Where attention is needed</h2><span>Active tickets by priority</span></header><div class="priority-counts">${['urgent','high','normal','low'].map(priority=>`<div><span>${priority[0].toUpperCase()+priority.slice(1)}</span><strong>${active.filter(t=>t.priority===priority).length}</strong></div>`).join('')}</div></section>`;
  document.querySelector('#refresh-report').onclick=async()=>{try{await refresh();renderReports();notify('Report refreshed');}catch(error){notify(error.message);}};
}
function renderSettings() {
  const {workspace,user}=state.session;
  document.querySelector('#view').innerHTML=`<div class="page-heading"><div><h1>Settings & team</h1><p>Make this workspace yours.</p></div></div><section class="settings-row"><div><h2>Workspace</h2><p>Your team and customers see this name.</p></div><form id="workspace-form"><label>Workspace name<input name="name" value="${E(workspace.name)}" required maxlength="100" ${user.role!=='owner'?'disabled':''}></label>${user.role==='owner'?'<button class="primary" type="submit">Save changes</button>':'<p>Only the owner can change the workspace name.</p>'}</form></section><section class="settings-row"><div><h2>Customer portal</h2><p>Share this page so customers can open a ticket. Each ticket receives its own private conversation link.</p></div><div class="settings-content"><label>Support page<input id="portal-url" readonly value="${E(location.origin)}/portal/${E(workspace.portal_key)}"></label><div class="button-row"><button class="secondary" id="copy-portal">Copy link</button><a class="secondary" href="/portal/${E(workspace.portal_key)}" target="_blank" rel="noopener">Open portal</a></div><p class="field-help">Conversation links grant access to that ticket. Share them only with the intended customer.</p></div></section><section class="settings-row"><div><h2>Your team</h2><p>Agents can manage tickets and customers. Only owners can change settings and create invitations.</p></div><div class="settings-content">${state.data.team.map(member=>`<div class="team-row">${avatar(member.name,member.id)}<div><strong>${E(member.name)}</strong><span>${E(member.email)}</span></div><span>${E(member.role)}</span></div>`).join('')}${user.role==='owner'?'<button class="secondary" id="invite-agent">Create invitation link</button><p class="field-help">Single use. Expires in 48 hours. Share it with the intended teammate.</p>':''}</div></section>`;
  document.querySelector('#workspace-form').onsubmit=async event=>{event.preventDefault();try{await api('/api/workspace',{method:'PATCH',body:JSON.stringify(Object.fromEntries(new FormData(event.currentTarget)))});state.session=await api('/api/session');shell();notify('Workspace updated');}catch(error){notify(error.message);}};
  document.querySelector('#copy-portal').onclick=()=>copy(document.querySelector('#portal-url').value);
  document.querySelector('#invite-agent')?.addEventListener('click',async()=>{try{const result=await api('/api/invites',{method:'POST',body:'{}'});showModal('Invite a teammate',`<p>Share this single-use invitation with your teammate. It expires in 48 hours.</p><label>Invitation link<input readonly value="${E(location.origin)}/?invite=${E(result.token)}"></label>`);}catch(error){notify(error.message);}});
}
async function boot() {
  try {
    state.session=await api('/api/session');
    if(!state.session.user){auth();return;}
    await refresh();
    state.view=location.hash.slice(1)||'inbox';
    state.selected=null;state.detail=null;
    if(state.view==='inbox'&&matchMedia('(min-width: 701px)').matches){
      const first=filteredTickets()[0];
      if(first){state.selected=first.id;state.detail=await api(`/api/tickets/${first.id}`);}
    }
    shell();
  } catch(error) {root.innerHTML=`<main class="loading"><h1>Couldn’t open SupportDesk</h1><p>${E(error.message)}</p><button id="retry" class="primary">Try again</button></main>`;document.querySelector('#retry').onclick=boot;}
}
window.addEventListener('hashchange',()=>{if(state.session?.user){state.view=location.hash.slice(1)||'inbox';shell();}});
boot();
