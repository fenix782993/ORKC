const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
let user=null,owner=false,currentPage='home',internshipData=null,rosterData=[];
const ROLES=['Стажёр','Инструктор','Старший инструктор','Заместитель начальника','Начальник отдела'];
const CATEGORIES=[{name:'Экзамены',count:5,subtitle:'Провести пять базовых экзаменов',icon:'✦'},{name:'Лекции',count:3,subtitle:'Провести три лекции для рядового состава',icon:'▤'},{name:'Практики задержания',count:2,subtitle:'Провести две практики задержания',icon:'◈'}];
const isOwner=()=>owner||user?.nickname==='Fenix_Rudcov';
const isManager=()=>!!user&&(isOwner()||['Начальник отдела','Заместитель начальника'].includes(user.role));
const canReview=()=>isManager();
const internshipSectionLabel=section=>{
 if(section.name==='Экзамены')return section.count+' БЭ';
 if(section.name==='Лекции')return section.count+' лекции';
 if(section.name==='Практики задержания')return section.count+' практики';
 return section.name;
};
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const date=s=>{if(!s)return '—';try{return new Date(s).toLocaleDateString('ru-RU')}catch{return s}};
const time=s=>{if(!s)return '—';try{return new Date(s).toLocaleString('ru-RU')}catch{return s}};
function toast(s){let n=$('#toast');if(!n){n=document.createElement('div');n.id='toast';document.body.append(n)}n.textContent=s;n.classList.add('show');setTimeout(()=>n.classList.remove('show'),3200)}
const apiCache=new Map(),apiPending=new Map(),apiEpoch=new Map();
const API_CACHE_TTL=45000,API_TIMEOUT_MS=15000,API_UPLOAD_TIMEOUT_MS=90000;
const API_CACHE_KEYS={
 '/api/session':['/api/session'],
 '/api/roster':['/api/roster','/api/admin'],
 '/api/admin':['/api/admin','/api/roster'],
 '/api/internship':['/api/internship','/api/admin'],
 '/api/program':['/api/program'],
 '/api/handbook':['/api/handbook'],
 '/api/reprimands':['/api/reprimands']
};
function invalidateApi(url){
 const keys=API_CACHE_KEYS[url]||[];
 for(const key of keys)apiCache.delete(key);
}
function invalidateKeys(keys){
 for(const key of keys){
  apiCache.delete(key);
  apiEpoch.set(key,(apiEpoch.get(key)||0)+1);
  apiPending.delete(key);
 }
}
function invalidateAfterMutation(url){
 const rules=[
  [/^\/api\/(?:login|logout|register|avatar)(?:\/|$)/,['/api/session','/api/me','/api/roster','/api/admin']],
  [/^\/api\/(?:admin|internship)(?:\/|$)/,['/api/admin','/api/roster','/api/internship','/api/me']],
  [/^\/api\/reprimands(?:\/|$)/,['/api/reprimands']],
  [/^\/api\/handbook(?:\/|$)/,['/api/handbook']],
  [/^\/api\/program(?:\/|$)/,['/api/program','/api/internship']]
 ];
 for(const [pattern,keys] of rules){
  if(pattern.test(url)){invalidateKeys(keys);return}
 }
 invalidateKeys([url]);
}
async function requestJson(url,opts={}){
 const controller=new AbortController();
 const upload=typeof FormData!=='undefined'&&opts.body instanceof FormData&&[...opts.body.values()].some(value=>typeof File!=='undefined'&&value instanceof File);
 const timeout=setTimeout(()=>controller.abort(),upload?API_UPLOAD_TIMEOUT_MS:API_TIMEOUT_MS);
 try{
  const response=await fetch(url,{...opts,signal:controller.signal});
  const data=await response.json().catch(()=>({}));
  if(!response.ok)throw Error(data.detail||'Ошибка запроса ('+response.status+')');
  return data;
 }catch(error){
  if(error.name==='AbortError')throw Error(upload?'Загрузка заняла больше 90 секунд. Проверьте соединение и повторите отправку.':'Сервер не ответил за 15 секунд. Повторите действие.');
  throw error;
 }finally{clearTimeout(timeout)}
}
async function api(url,opts={}){
 const method=(opts.method||'GET').toUpperCase();
 if(method==='GET'){
  const hit=apiCache.get(url);
  if(hit&&Date.now()-hit.time<API_CACHE_TTL)return hit.data;
  if(apiPending.has(url))return apiPending.get(url);
  return refreshApi(url);
 }
 const result=await requestJson(url,opts);
 invalidateAfterMutation(url);
 return result;
}
function refreshApi(url){
 if(apiPending.has(url))return apiPending.get(url);
 const version=apiEpoch.get(url)||0;
 let task;
 task=requestJson(url,{cache:'no-store'}).then(data=>{
  if((apiEpoch.get(url)||0)===version)apiCache.set(url,{time:Date.now(),data});
  return data;
 }).finally(()=>{if(apiPending.get(url)===task)apiPending.delete(url)});
 apiPending.set(url,task);
 return task;
}
function prefetchAppData(){
 if(!user||user.status!=='approved')return;
 const urls=['/api/roster'];
 if(isManager())urls.push('/api/admin');
 if(user.role==='Стажёр'||isManager())urls.push('/api/internship');
 urls.forEach(url=>refreshApi(url).catch(()=>{}));
}
function formData(o){const f=new FormData();Object.entries(o).forEach(([k,v])=>f.append(k,v));return f}
function authOpen(mode='login'){$('#authModal').classList.remove('hidden');document.body.classList.add('auth-lock');setAuthMode(mode)}
function authClose(){$('#authModal').classList.add('hidden');document.body.classList.remove('auth-lock')}
function setAuthMode(mode){$$('[data-tab]').forEach(x=>x.classList.toggle('active',x.dataset.tab===mode));$('#authTitle').textContent=mode==='login'?'ВХОД В СИСТЕМУ':'ЗАЯВКА В ОТДЕЛ';$('#authHint').textContent=mode==='login'?'Введите данные для входа в личный кабинет.':'Заполните данные для подачи заявки в ОРЛС.';$('#maskLabel').classList.toggle('hidden',mode!=='register');$('#rankLabel').classList.toggle('hidden',mode!=='register');$('#rank').required=mode==='register';$('#positionLabel').classList.toggle('hidden',mode!=='register');$('#joinDateLabel').classList.toggle('hidden',mode!=='register'||$('#position').value!=='Стажёр');$('#mask').required=mode==='register';$('#position').required=mode==='register';$('#joinDate').required=mode==='register'&&$('#position').value==='Стажёр';$('#authSubmit').textContent=mode==='login'?'ВОЙТИ':'ОТПРАВИТЬ ЗАЯВКУ';$('#authMsg').textContent='';$('#authForm').dataset.mode=mode}
function modalBind(){$('#authOpen').onclick=()=>user?navPage('profile'):authOpen('login');$('#mobileAuth').onclick=()=>user?navPage('profile'):authOpen('login');$('#authClose').onclick=authClose;$('#authModal').onclick=e=>{if(e.target.id==='authModal')authClose()};$$('[data-tab]').forEach(x=>x.onclick=()=>setAuthMode(x.dataset.tab));$('#position').onchange=()=>{const trainee=$('#position').value==='Стажёр';$('#joinDateLabel').classList.toggle('hidden',$('#authForm').dataset.mode!=='register'||!trainee);$('#joinDate').required=$('#authForm').dataset.mode==='register'&&trainee};$('#authForm').onsubmit=async e=>{e.preventDefault();const mode=e.target.dataset.mode;const msg=$('#authMsg');msg.textContent='';try{if(mode==='login'){await api('/api/login',{method:'POST',body:formData({nickname:$('#nickname').value,password:$('#password').value})})}else{await api('/api/register',{method:'POST',body:formData({nickname:$('#nickname').value,password:$('#password').value,game_mask:$('#mask').value,rank:$('#rank').value||'Не указано',requested_role:$('#position').value,join_date:$('#position').value==='Стажёр'?$('#joinDate').value:''})})}authClose();await boot()}catch(x){msg.textContent=x.message}}}
function avatarHtml(person,extra=''){const name=person?.nickname||'A';const src=person?.avatar;return `<span class="avatar ${extra}">${src?`<img src="${esc(src)}" alt="${esc(name)}" loading="lazy" decoding="async" onerror="this.remove()">`:esc(name[0].toUpperCase())}</span>`}
function shell(tag,title,desc,content){return `<div class="page"><section class="reference-head"><div><span class="section-tag">${tag}</span><h1>${title}</h1><p>${desc}</p></div><div class="reference-head-user">${avatarHtml(user||{nickname:'Гость'})}<div><b>${esc(user?.nickname||'Гость')}</b><small>${esc(user?.role||'Не авторизован')}</small></div></div></section>${content}</div>`}
function setNav(){const logged=!!user&&user.status==='approved';$$('.staff-only').forEach(x=>{const p=x.dataset.page;const denied=!logged||(p==='requests'&&!isManager())||(p==='reviews'&&!canReview())||(p==='activity'&&!isManager())||(p==='internship'&&user?.role!=='Стажёр'&&!isManager());x.classList.toggle('hidden',denied)});$$('.nav-item').forEach(x=>x.classList.toggle('active',x.dataset.page===currentPage));const topAvatar=$('#topUser .avatar');if(topAvatar){topAvatar.outerHTML=avatarHtml(user||{nickname:'Гость'});}$('#topUserName').textContent=user?.nickname||'Гость';$('#topUserRole').textContent=user?(isOwner()?'Владелец · Заместитель начальника':user.role):'Вход не выполнен';$('#authOpen span').textContent=user?'Аккаунт':'Войти'}
async function navPage(p){if(!p)return;if(!user||user.status!=='approved'){if(p==='home'){renderHome()}else authOpen('login');return}if(p===currentPage)return;currentPage=p;$('#sidebar').classList.remove('open');setNav();if(['internship','roster','requests','reviews','handbook','reprimands','activity'].includes(p))$('#app').innerHTML='<div class="page page-loading"><div class="loading-line"></div><div class="loading-card"></div><div class="loading-card short"></div><span>Загружаем раздел…</span></div>';await renderPage();setNav()}
function bindNav(){$('#mobileMenu').onclick=()=>$('#sidebar').classList.toggle('open');$('#topUser').onclick=()=>navPage('profile');$('#mobileAuth').onclick=()=>user?navPage('profile'):authOpen('login');document.addEventListener('click',e=>{const el=e.target.closest('[data-page],[data-go]');if(!el)return;const p=el.dataset.page||el.dataset.go;if(!p)return;e.preventDefault();navPage(p)},true);document.addEventListener('keydown',e=>{if(e.key==='Escape'){authClose();$('#sidebar').classList.remove('open')}})}
async function boot(){try{const d=await api('/api/session');user=d.user;owner=!!d.owner;if(user?.status==='pending'){setNav();pendingPage();return}if(user&&user.status!=='approved'){setNav();closedPage(user.status);return}setNav();if(!user){renderHome();authOpen('register');return}prefetchAppData();await renderPage()}catch(e){renderHome()}}
function renderHome(){currentPage='home';setNav();if(!user){$('#app').innerHTML=shell('AMAZING ONLINE / ОРЛС','Отдел по работе с личным составом','Единая система управления персоналом и стажировкой.',`<div class="reference-stats"><button class="reference-stat" id="loginCard"><i>◉</i><div><small>ЛИЧНЫЙ КАБИНЕТ</small><b>Войти</b><em>Для сотрудников отдела</em></div></button><button class="reference-stat" id="registerCard"><i>＋</i><div><small>ВСТУПЛЕНИЕ</small><b>Подать заявку</b><em>Регистрация в отделе</em></div></button></div><div class="panel pad"><div class="training-intro"><div class="training-icon">◈</div><h3>AMAZING ONLINE</h3><p>ОТДЕЛ ПО РАБОТЕ С ЛИЧНЫМ СОСТАВОМ. Учёт сотрудников, заявок и прохождения стажировки.</p><button class="red-btn" id="joinNow">ПОДАТЬ ЗАЯВКУ</button></div></div>`);['loginCard'].forEach(id=>$('#'+id).onclick=()=>authOpen('login'));['registerCard','joinNow'].forEach(id=>$('#'+id).onclick=()=>authOpen('register'));return}
let content=`<section class="reference-stats"><button class="reference-stat" data-go="roster"><i>♙</i><div><small>СОСТАВ</small><b id="statStaff">—</b><em>Сотрудники отдела</em></div></button><button class="reference-stat" data-go="requests"><i>⌁</i><div><small>ЗАЯВКИ</small><b id="statApps">—</b><em>Ожидают решения</em></div></button><button class="reference-stat" data-go="reviews"><i>✓</i><div><small>РАБОТЫ СТАЖЁРОВ</small><b id="statReviews">—</b><em>На проверке</em></div></button><button class="reference-stat" data-go="internship"><i>▤</i><div><small>МОЯ СТАЖИРОВКА</small><b id="statInternship">—</b><em>Выполнение программы</em></div></button></section><section class="reference-top-grid"><div class="panel pad"><div class="ref-title"><h3>Профиль сотрудника</h3><button class="btn" data-go="profile">Открыть</button></div><div class="profile-ref-body">${avatarHtml(user,"profile-avatar")}<div><h3>${esc(user.nickname)}</h3><p>Игровая маска: ${esc(user.game_mask)}</p><div class="profile-chips"><span>${esc(isOwner()?'Владелец · Заместитель начальника':user.role)}</span><span>Дата вступления: ${date(user.join_date)}</span></div></div></div></div><div class="panel pad"><div class="ref-title"><h3>Программа стажировки</h3><button class="btn" data-go="internship">Открыть</button></div><div class="attention-list"><button data-go="internship"><span>5 базовых экзаменов</span><b>›</b></button><button data-go="internship"><span>3 лекции</span><b>›</b></button><button data-go="internship"><span>2 практики задержания</span><b>›</b></button></div></div></section>${isManager()?'<section class="panel pad" id="managerOverview"><div class="section-head"><h3>Центр управления</h3><span class="badge">РУКОВОДСТВО</span></div><p class="muted">Загружаем статистику, очередь и последние действия…</p></section>':''}`;
$('#app').innerHTML=shell('AMAZING ONLINE / ОРЛС','Добро пожаловать, '+esc(user.nickname),'Система управления личным составом.',content);
document.querySelectorAll('[data-go]').forEach(x=>x.onclick=()=>navPage(x.dataset.go));document.querySelectorAll('[data-go="internship"]').forEach(x=>x.classList.toggle('hidden',user.role!=='Стажёр'));
document.querySelectorAll('[data-go="requests"],[data-go="reviews"]').forEach(x=>x.classList.toggle('hidden',!isManager()));
const adminRequest=isManager()?api('/api/admin'):Promise.resolve(null);
const internshipRequest=(user.role==='Стажёр'||isManager())?api('/api/internship'):Promise.resolve(null);
Promise.allSettled([api('/api/roster'),adminRequest,internshipRequest]).then(rs=>{const people=rs[0].status==='fulfilled'?rs[0].value.people:[];$('#statStaff').textContent=people.filter(x=>x.status==='approved').length;if(rs[1].status==='fulfilled'&&rs[1].value){const data=rs[1].value;$('#statApps').textContent=data.apps.length;if(isManager()&&$('#managerOverview')){const logs=(data.logs||[]).slice(0,5).map(x=>'<div class="request-row"><div><b>'+esc(x.action)+'</b><small>'+esc(x.actor)+' → '+esc(x.target||'—')+'</small></div><small>'+time(x.created)+'</small></div>').join('');$('#managerOverview').innerHTML='<div class="section-head"><div><h3>Центр управления</h3><p class="muted">Сводка по отделу и последние события</p></div><button class="ghost-btn" data-go="activity">ВЕСЬ ЖУРНАЛ →</button></div><div class="reference-stats"><div class="reference-stat"><div><small>СОТРУДНИКИ</small><b>'+people.filter(x=>x.status==='approved').length+'</b></div></div><div class="reference-stat"><div><small>НОВЫЕ ЗАЯВКИ</small><b>'+data.apps.length+'</b></div></div><div class="reference-stat"><div><small>СОБЫТИЯ</small><b>'+(data.logs||[]).length+'</b></div></div></div><h3>Последние действия</h3>'+(logs||'<p class="empty">Новых действий нет.</p>');$('#managerOverview [data-go="activity"]').onclick=()=>navPage('activity')}}if(rs[2].status==='fulfilled'&&rs[2].value){const progress=Object.values(rs[2].value.progress||{});$('#statInternship').textContent=progress.reduce((n,x)=>n+x.approved,0)+'/'+progress.reduce((n,x)=>n+x.total,0);$('#statReviews').textContent=rs[2].value.review_queue?.length||0}});
}
function pendingPage(){$('#app').innerHTML=shell('ЗАЯВКА / ОРЛС','Заявка принята','Ожидайте решения руководства.',`<div class="panel pad training-result"><div class="training-icon">◷</div><h2>Заявка отправлена на рассмотрение</h2><p>После одобрения руководством станет доступен личный кабинет AMAZING ONLINE.</p><button class="ghost-btn" id="logoutBtn">Выйти</button></div>`);$('#logoutBtn').onclick=async()=>{await api('/api/logout',{method:'POST'});user=null;renderHome()}}
function closedPage(status){const rejected=status==='rejected';$('#app').innerHTML=shell('СТАТУС УЧЁТНОЙ ЗАПИСИ','Доступ закрыт',rejected?'Заявка на вступление отклонена.':'Учётная запись больше не состоит в отделе.',`<div class="panel pad training-result"><div class="training-icon">⌁</div><h2>${rejected?'Заявка отклонена':'Доступ к порталу прекращён'}</h2><p>Если считаете это ошибкой, обратитесь к начальнику или заместителю ОРЛС.</p><button class="ghost-btn" id="logoutBtn">Выйти из аккаунта</button></div>`);$('#logoutBtn').onclick=async()=>{await api('/api/logout',{method:'POST'});user=null;owner=false;renderHome()}}

function handbookHtml(raw){
 const lines=String(raw||'').split(/\r?\n/);let html='',list='';
 const close=()=>{if(list){html+='</'+list+'>';list=''}};
 const inline=s=>esc(s).replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>').replace(/\*(.+?)\*/g,'<em>$1</em>');
 for(const line of lines){
  const t=line.trim();
  if(!t){close();continue}
  const h=t.match(/^(#{1,4})\s+(.+)$/);
  if(h){close();const n=Math.min(4,h[1].length);html+='<h'+n+'>'+inline(h[2])+'</h'+n+'>';continue}
  const ul=t.match(/^[-*]\s+(.+)$/),ol=t.match(/^\d+[.)]\s+(.+)$/);
  if(ul||ol){const kind=ul?'ul':'ol';if(list!==kind){close();list=kind;html+='<'+kind+'>'}html+='<li>'+inline(ul?ul[1]:ol[1])+'</li>';continue}
  close();html+='<p>'+inline(t)+'</p>';
 }
 close();return html;
}
async function renderHandbook(){try{
 const d=await api('/api/handbook');if(currentPage!=='handbook')return;
 const sections={...d.sections};
 const lectureRaw=sections['Лекции']||'Материалы лекций пока не добавлены.';
 const chunks=lectureRaw.split(/(?=^### ЛЕКЦИЯ \d+:|^## ЧАСТЬ 3\.)/m).filter(x=>x.trim());
 const lecturePages=chunks.map((content,i)=>{const first=content.trim().split(/\r?\n/)[0].replace(/^#+\s*/,'').trim();return {key:first.startsWith('ЛЕКЦИЯ')?first:(first.startsWith('ЧАСТЬ 3')?'Проведение тренировок':'Правила проведения лекций'),content}});
 const pages=[{key:'Базовый экзамен',content:sections['Базовый экзамен']||''},{key:'Система повышения',content:sections['Система повышения']||''},{key:'Снятие внутреннего выговора',content:sections['Снятие внутреннего выговора']||''},...lecturePages];
 let active=pages[0].key;
 const tabHtml=()=>pages.map((p,i)=>'<button class="tab '+(p.key===active?'active':'')+'" data-hb-tab="'+i+'">'+esc(p.key)+'</button>').join('');
 const current=()=>pages.find(p=>p.key===active)||pages[0];
 const pane=()=>d.can_edit?'<textarea class="input handbook-editor" id="handbookText" rows="26"></textarea><div class="actions"><button class="red-btn" id="saveHandbook">СОХРАНИТЬ РАЗДЕЛ</button></div>':'<article class="handbook-content">'+handbookHtml(current().content)+'</article>';
 $('#app').innerHTML=shell('ДОКУМЕНТЫ / ОРЛС','Методичка','База знаний, экзаменационные вопросы, система повышения, дисциплинарные критерии и лекционные материалы. Доступна всем сотрудникам с одобренной учётной записью.','<div class="panel pad"><div class="ref-title"><div><h3>База знаний ОРЛС</h3><p class="muted">Изменено: '+time(d.updated)+' · '+esc(d.updated_by||'')+'</p></div><span class="badge">'+(d.can_edit?'РУКОВОДСТВО · РЕДАКТИРОВАНИЕ':'ПРОСМОТР')+'</span></div><div class="tabs handbook-tabs">'+tabHtml()+'</div><div id="handbookPane">'+pane()+'</div></div>');
 const draw=()=>{$$('.handbook-tabs [data-hb-tab]').forEach((b,i)=>b.classList.toggle('active',pages[i].key===active));$('#handbookPane').innerHTML=pane();if(d.can_edit){$('#handbookText').value=current().content||'';$('#saveHandbook').onclick=async()=>{current().content=$('#handbookText').value;sections['Лекции']=pages.slice(3).map(p=>p.content).join('\n\n');if(pages.slice(0,3).some(p=>p.key===active))sections[active]=current().content;try{await api('/api/handbook',{method:'POST',body:formData({content:JSON.stringify(sections)})});toast('Раздел «'+active+'» сохранён');renderHandbook()}catch(e){toast(e.message)}}}};
 $$('[data-hb-tab]').forEach((b,i)=>b.onclick=()=>{active=pages[i].key;draw()});
 if(d.can_edit)draw();
 }catch(e){toast(e.message)}}
async function renderReprimands(){
 try{
  const d=await api('/api/reprimands');if(currentPage!=='reprimands')return;
  const cards=d.items.map(x=>'<article class="panel pad"><div class="ref-title"><div><h3>'+esc(x.nickname||user.nickname)+'</h3><p class="muted">Звание: '+esc(x.rank)+' · '+time(x.created)+'</p></div><span class="badge '+(x.status==='approved'?'ok':x.status==='pending'?'warn':'')+'">'+(x.status==='approved'?'ВЫГОВОР СНЯТ':x.status==='pending'?'НА РАССМОТРЕНИИ':'ОТКЛОНЕНО')+'</span></div><p>'+esc(x.details)+'</p><div class="review-photo-grid">'+(x.photos||[]).map((p,i)=>'<a target="_blank" href="'+esc(p)+'"><img style="width:100%;max-height:190px;object-fit:cover;border-radius:10px" src="'+esc(p)+'" alt="Фиксация '+(i+1)+'"></a>').join('')+'</div>'+(d.can_review&&x.status==='pending'?'<input class="input" id="rnote'+x.id+'" placeholder="Причина отказа (при отклонении)"><div class="actions"><button class="red-btn" data-reprimand-decision="'+x.id+'|approve">СНЯТЬ ВЫГОВОР</button><button class="ghost-btn" data-reprimand-decision="'+x.id+'|reject">ОТКЛОНИТЬ</button></div>':'')+'</article>').join('');
  const form=d.can_review?'':'<div class="panel pad"><h3>Подать на снятие внутреннего выговора</h3><p class="muted">Срок на снятие — 5 суток. Приложите фиксации выполненных критериев.</p><form id="reprimandForm" class="form-grid"><label>Ваше звание<input class="input" name="rank" required></label><label>Описание выполненных критериев<textarea class="input" name="details" required></textarea></label><label>Скриншоты<input class="input" type="file" name="photos" accept="image/png,image/jpeg,image/webp" multiple required></label><button class="red-btn" type="submit">ОТПРАВИТЬ НА ПРОВЕРКУ</button></form></div>';
  const ownerTools=isOwner()?'<div class="actions"><button class="ghost-btn danger" id="clearReprimands">ОЧИСТИТЬ ЖУРНАЛ ВЫГОВОРОВ</button></div>':'';
  $('#app').innerHTML=shell('ДИСЦИПЛИНА / ОРЛС','Снятие внутреннего выговора','Заявки проверяет только начальник или заместитель.',form+'<div class="panel pad"><div class="section-head"><h2>История выговоров</h2>'+ownerTools+'</div>'+(cards||'<div class="empty">Записей пока нет.</div>')+'</div>');
  $('[data-reprimand-decision]').forEach(button=>button.onclick=()=>{const [id,decision]=button.dataset.reprimandDecision.split('|');decideReprimand(Number(id),decision)});
  if($('#reprimandForm'))$('#reprimandForm').onsubmit=async e=>{e.preventDefault();try{await api('/api/reprimands',{method:'POST',body:new FormData(e.target)});toast('Заявка отправлена');renderReprimands()}catch(x){toast(x.message)}};
  if($('#clearReprimands'))$('#clearReprimands').onclick=async()=>{if(!confirm('Полностью очистить журнал заявок на снятие выговоров? Это действие нельзя отменить.'))return;try{await api('/api/admin/reprimands',{method:'DELETE'});toast('Журнал выговоров очищен');renderReprimands()}catch(e){toast(e.message)}};
 }catch(e){toast(e.message)}
}
async function decideReprimand(id,decision){try{await api('/api/reprimands/'+id+'/'+decision,{method:'POST',body:formData({note:$('#rnote'+id)?.value||''})});toast(decision==='approve'?'Выговор снят':'Заявка отклонена');renderReprimands()}catch(e){toast(e.message)}}

async function renderActivity(){
 if(!isManager()){toast('Раздел доступен руководству');return navPage('home')}
 try{
  const d=await api('/api/admin/activity');if(currentPage!=='activity')return;
  const rows=(d.items||[]).map(x=>'<article class="request-row"><div><b>'+esc(x.action)+'</b><small>Кто: '+esc(x.actor||'—')+' · Кому/объект: '+esc(x.target||'—')+'</small><small>'+esc(x.details||'Без дополнительных сведений')+'</small></div><time>'+time(x.created)+'</time></article>').join('');
  const tools='<div class="actions"><button class="ghost-btn" id="refreshActivity">ОБНОВИТЬ</button>'+(isOwner()?'<button class="ghost-btn danger" id="clearActivity">ОЧИСТИТЬ ЖУРНАЛ</button><a class="ghost-btn" href="/api/admin/backup">СКАЧАТЬ РЕЗЕРВНУЮ КОПИЮ</a>':'')+'</div>';
  $('#app').innerHTML=shell('БЕЗОПАСНОСТЬ / АУДИТ','История действий','Кто, когда и какие изменения выполнял в системе. Очистка доступна только владельцу.', '<div class="panel pad"><div class="section-head"><h2>Журнал событий</h2><span class="badge">'+d.count+' записей</span>'+tools+'</div>'+(rows||'<div class="empty">Записей пока нет.</div>')+'</div>');
  $('#refreshActivity').onclick=renderActivity;
  if($('#clearActivity'))$('#clearActivity').onclick=async()=>{if(!confirm('Полностью очистить журнал действий? Это действие нельзя отменить.'))return;try{await api('/api/admin/activity',{method:'DELETE'});toast('Журнал действий очищен');renderActivity()}catch(e){toast(e.message)}};
 }catch(e){toast(e.message)}
}
async function renderPage(){setNav();switch(currentPage){case'home':return renderHome();case'internship':return renderInternship();case'reviews':return renderReviews();case'roster':return renderRoster();case'requests':return renderRequests();case'structure':return renderStructure();case'profile':return renderProfile();case'handbook':return renderHandbook();case'reprimands':return renderReprimands();case'activity':return renderActivity();default:currentPage='home';return renderHome()}}
let internshipDraftFiles={};
async function renderInternship(){
 try{
  const d=await api('/api/internship');if(currentPage!=='internship')return;internshipData=d;
  if(!d.required){
   if(!isManager()){toast('Стажировка обязательна только для стажёров');return navPage('home')}
   const cfg=await api('/api/program');let sections=(cfg.config?.sections||[]).map(x=>({...x}));
   const draw=()=>{$('#programSections').innerHTML=sections.map((x,i)=>'<article class="criteria-card" data-criteria="'+i+'"><div class="criteria-head"><b>Критерий '+(i+1)+'</b><button type="button" class="ghost-btn" data-remove="'+i+'">УДАЛИТЬ</button></div><div class="criteria-fields"><label>Название<input class="input" data-field="name" value="'+esc(x.name)+'"></label><label>Описание<textarea class="input" data-field="title" rows="2">'+esc(x.title)+'</textarea></label><div class="criteria-numbers"><label>Количество заданий<input class="input" type="number" min="1" max="30" data-field="count" value="'+x.count+'"></label><label>Скриншотов на задание<input class="input" type="number" min="1" max="10" data-field="screenshots" value="'+x.screenshots+'"></label></div></div><small class="muted">Всего файлов в разделе: '+x.count*x.screenshots+'</small></article>').join('')};
   $('#app').innerHTML=shell('УПРАВЛЕНИЕ / СТАЖИРОВКА','Конструктор стажировки','Настройка критериев, количества заданий и фотоотчёта.','<div class="panel pad"><h3>Критерии стажировки</h3><p class="muted">Каждое задание открывается отдельной вкладкой. Стажёр прикрепляет фотографии к каждому заданию, а отправка появляется на последней вкладке.</p>'+(cfg.pending_tasks?'<div class="notice warn">На проверке сейчас '+cfg.pending_tasks+' заданий. Сначала разберите очередь — затем можно менять критерии.</div>':'')+'<div id="programSections" class="criteria-list"></div><div class="actions"><button class="ghost-btn" id="addCriterion">＋ ДОБАВИТЬ КРИТЕРИЙ</button><button class="red-btn" id="saveProgram">СОХРАНИТЬ</button><button class="ghost-btn" data-go="handbook">МЕТОДИЧКА</button></div></div>');
   draw();$('#programSections').onclick=e=>{const x=e.target.closest('[data-remove]');if(x){sections.splice(Number(x.dataset.remove),1);draw()}};
   $('#addCriterion').onclick=()=>{if(sections.length>=12)return toast('Максимум 12 критериев');sections.push({name:'Новый раздел '+(sections.length+1),title:'Описание задания',count:1,screenshots:2});draw()};
   $('#saveProgram').onclick=async()=>{try{const next=[...$('#programSections').querySelectorAll('[data-criteria]')].map(row=>({name:row.querySelector('[data-field="name"]').value.trim(),title:row.querySelector('[data-field="title"]').value.trim(),count:Number(row.querySelector('[data-field="count"]').value),screenshots:Number(row.querySelector('[data-field="screenshots"]').value)}));if(!next.length||next.some(x=>!x.name||!x.title||!Number.isInteger(x.count)||x.count<1||x.count>30||!Number.isInteger(x.screenshots)||x.screenshots<1||x.screenshots>10)||new Set(next.map(x=>x.name.toLocaleLowerCase('ru-RU'))).size!==next.length)return toast('Проверьте поля, числа и уникальность названий');const tasks=next.reduce((n,x)=>n+x.count,0),shots=next.reduce((n,x)=>n+x.count*x.screenshots,0);if(!confirm('Сохранить программу?\nРазделов: '+next.length+'\nЗаданий: '+tasks+'\nФотографий: '+shots))return;await api('/api/program',{method:'POST',body:formData({criteria:JSON.stringify({sections:next})})});toast('Программа сохранена');renderInternship()}catch(e){toast(e.message)}};
   return;
  }
  const categories=(d.config?.sections||CATEGORIES.map(x=>({...x,screenshots:2}))).map((cat,i)=>({...cat,icon:['✦','▤','◈','◇','✧'][i%5]}));
  const totalTasks=categories.reduce((n,x)=>n+x.count,0),totalPhotos=categories.reduce((n,x)=>n+x.count*x.screenshots,0);
  const totalApproved=Object.values(d.progress).reduce((n,x)=>n+x.approved,0),pending=d.tasks.filter(x=>x.status==='pending').length;
  const tabs=categories.map((cat,i)=>'<button type="button" class="tab '+(i===0?'active':'')+'" data-cat="'+esc(cat.name)+'">'+cat.icon+' '+esc(internshipSectionLabel(cat))+' <span>'+(d.progress[cat.name]?.approved||0)+'/'+cat.count+'</span></button>').join('');
  const panes=categories.map((cat,i)=>{
   const tasks=d.tasks.filter(x=>x.category===cat.name),approved=tasks.filter(x=>x.status==='approved').length,waiting=tasks.filter(x=>x.status==='pending').length,rejected=tasks.filter(x=>x.status==='rejected').length;
   const done=approved===cat.count,status=done?'ЗАЧТЕНО':waiting?'НА ПРОВЕРКЕ':rejected?'ОТКЛОНЕНО':'НЕ ОТПРАВЛЕНО';
   const locked=done||waiting>0,taskTabs=Array.from({length:cat.count},(_,n)=>'<button type="button" class="tab '+(n===0?'active':'')+'" data-task-tab="'+cat.name+'|'+(n+1)+'">Задание '+(n+1)+'</button>').join('');
   const taskPanes=Array.from({length:cat.count},(_,n)=>{
    const no=n+1,t=tasks.find(x=>x.task_no===no),approvedTask=t?.status==='approved',pendingTask=t?.status==='pending',photos=internshipDraftFiles[cat.name]?.[no]||[];
    return '<section class="task-upload-pane '+(n===0?'active':'')+'" data-task-pane="'+cat.name+'|'+no+'"><div class="task-upload-head"><div><span class="section-kicker">ЗАДАНИЕ '+String(no).padStart(2,'0')+'</span><h3>'+esc(t?.title||cat.title||internshipSectionLabel(cat)+' №'+no)+'</h3></div><span class="badge '+(approvedTask?'ok':pendingTask?'warn':t?.status==='rejected'?'danger':'')+'">'+(approvedTask?'ЗАЧТЕНО':pendingTask?'НА ПРОВЕРКЕ':t?.status==='rejected'?'ОТКЛОНЕНО':'НЕ ОТПРАВЛЕНО')+'</span></div>'+(approvedTask||pendingTask?'<p class="muted">'+(approvedTask?'Это задание уже принято.':'Фотографии отправлены, ожидайте проверки.')+'</p>':'<label class="upload-tile task-upload-tile"><span class="upload-icon">＋</span><b>Прикрепить '+cat.screenshots+' фотографии</b><small>Только для задания №'+no+'. JPG, PNG или WEBP.</small><input type="file" data-task-files="'+cat.name+'|'+no+'" accept="image/png,image/jpeg,image/webp" multiple><span class="upload-file" data-file-names>'+photos.map(f=>esc(f.name)).join(', ')+'</span></label><div class="batch-state" data-task-state>'+photos.length+' из '+cat.screenshots+' фото выбрано</div>')+(n===cat.count-1?'<div class="task-final-send"><p class="muted">Последнее задание. Когда все вкладки заполнены, можно отправить весь раздел на проверку.</p><button class="red-btn" data-submit-section="'+esc(cat.name)+'" '+(locked?'disabled':'')+'>ОТПРАВИТЬ РАЗДЕЛ НА ПРОВЕРКУ</button></div>':'')+'</section>';
   }).join('');
   return '<section class="internship-pane '+(i===0?'active':'')+'" data-pane="'+esc(cat.name)+'"><div class="section-submit-card"><div class="section-submit-head"><div><span class="section-kicker">РАЗДЕЛ '+String(i+1).padStart(2,'0')+'</span><h3>'+esc(internshipSectionLabel(cat))+'</h3><p>'+esc(cat.title)+'</p></div><span class="badge '+(done?'ok':waiting?'warn':rejected?'danger':'')+'">'+status+'</span></div><div class="section-submit-meta"><span>'+cat.count+' заданий</span><span>'+cat.screenshots+' фото на задание</span><b>Всего '+cat.count*cat.screenshots+' фото</b></div><div class="task-tabs">'+taskTabs+'</div>'+taskPanes+'</div></section>';
  }).join('');
  $('#app').innerHTML=shell('ПОДГОТОВКА / СТАЖИРОВКА','Программа стажировки','Откройте каждое задание, прикрепите к нему фотографии. Отправка всего раздела — на последней вкладке.', '<section class="reference-stats"><div class="reference-stat"><i>✓</i><div><small>ЗАЧТЕНО</small><b>'+totalApproved+' / '+totalTasks+'</b><em>Всего заданий</em></div></div><div class="reference-stat"><i>▤</i><div><small>ОЖИДАЕТ ПРОВЕРКИ</small><b>'+pending+'</b><em>Заданий в очереди</em></div></div><div class="reference-stat"><i>★</i><div><small>СТАТУС</small><b>'+(d.eligible?'Завершена':'В процессе')+'</b><em>'+totalPhotos+' фото в программе</em></div></div></section><div class="panel pad"><div class="tabs internship-tabs">'+tabs+'</div>'+panes+(d.eligible?'<div class="readonly-note">Все задания зачтены. Ожидайте назначения инструктором руководством.</div>':'')+'</div>');
  $$('[data-cat]').forEach(btn=>btn.onclick=()=>{$$('.internship-tabs .tab').forEach(x=>x.classList.toggle('active',x===btn));$$('[data-pane]').forEach(x=>x.classList.toggle('active',x.dataset.pane===btn.dataset.cat))});
  $$('[data-task-tab]').forEach(btn=>btn.onclick=()=>{const key=btn.dataset.taskTab;const pane=btn.closest('.internship-pane');pane.querySelectorAll('[data-task-tab]').forEach(x=>x.classList.toggle('active',x===btn));pane.querySelectorAll('[data-task-pane]').forEach(x=>x.classList.toggle('active',x.dataset.taskPane===key))});
  $$('[data-task-files]').forEach(input=>input.onchange=()=>{const [cat,no]=input.dataset.taskFiles.split('|'),files=[...input.files],expected=Number(categories.find(x=>x.name===cat)?.screenshots||2);if(files.length>expected){toast('Для этого задания выберите ровно '+expected+' фотографии');input.value='';return}internshipDraftFiles[cat]??={};internshipDraftFiles[cat][no]=files;const pane=input.closest('[data-task-pane]');pane.querySelector('[data-file-names]').textContent=files.map(f=>f.name).join(', ')||'Файлы не выбраны';pane.querySelector('[data-task-state]').textContent=files.length+' из '+expected+' фото выбрано';});
  $$('[data-submit-section]').forEach(button=>button.onclick=async()=>{const cat=categories.find(x=>x.name===button.dataset.submitSection);if(!cat)return;const draft=internshipDraftFiles[cat.name]||{};for(let n=1;n<=cat.count;n++){if((draft[n]||[]).length!==cat.screenshots){toast('Заполните вкладку «Задание '+n+'»: нужно '+cat.screenshots+' фото');const tab=$('[data-task-tab="'+cat.name+'|'+n+'"]');tab?.click();return}}if(!confirm('Отправить все '+cat.count+' заданий раздела «'+internshipSectionLabel(cat)+'» на проверку?'))return;const data=new FormData();data.append('category',cat.name);for(let n=1;n<=cat.count;n++)draft[n].forEach(file=>data.append('photos',file));button.disabled=true;button.textContent='ОТПРАВКА…';try{await api('/api/internship/submit',{method:'POST',body:data});delete internshipDraftFiles[cat.name];toast('Раздел отправлен на проверку');await renderInternship()}catch(e){toast(e.message);button.disabled=false;button.textContent='ПОВТОРИТЬ ОТПРАВКУ'}});
 }catch(e){$('#app').innerHTML=shell('СТАЖИРОВКА','Не удалось загрузить данные',e.message,'')}
}
async function renderReviews(){
 if(!canReview()){toast('Недостаточно прав');return navPage('home')}
 try{
  const d=await api('/api/internship');if(currentPage!=='reviews')return;
  const groups={};(d.review_queue||[]).forEach(t=>{const key=String(t.user_id)+'|'+t.category;(groups[key]??={id:t.user_id,nickname:t.nickname,mask:t.game_mask,rank:t.rank,join_date:t.join_date,category:t.category,items:[]}).items.push(t)});
  const cards=Object.values(groups).map(g=>'<article class="review-bundle"><div class="review-bundle-head"><div><b>'+esc(g.nickname)+' · '+esc(internshipSectionLabel((d.config?.sections||[]).find(s=>s.name===g.category)||{name:g.category,count:g.items.length}))+'</b><small>Отправлено: '+time(g.items[0]?.submitted)+' · '+g.items.length+' заданий</small></div><span class="badge warn">ПРОВЕРЯЕТСЯ ОТДЕЛЬНО</span></div><div class="review-task-buttons">'+g.items.sort((a,b)=>a.task_no-b.task_no).map(t=>'<button class="ghost-btn" data-open-task="'+t.id+'">'+esc(t.title||g.category)+' №'+t.task_no+' · ПРОВЕРИТЬ</button>').join('')+'</div></article>').join('');
  const expected=(d.config?.sections||[]).reduce((n,x)=>n+x.count,0);
  const ready=(d.trainees||[]).filter(t=>t.eligible).map(t=>'<article class="request-row"><div><b>'+esc(t.nickname)+'</b><small>Все '+expected+' заданий зачтены. Можно завершить стажировку.</small></div><button class="red-btn" data-promote="'+t.id+'">НАЗНАЧИТЬ ИНСТРУКТОРОМ</button></article>').join('');
  $('#app').innerHTML=shell('РУКОВОДСТВО / СТАЖИРОВКА','Проверка стажировки','Нажмите «Проверить» у каждого экзамена или занятия. В карточке будут фотографии и отдельные кнопки решения.', '<div class="panel pad"><div class="section-head"><h2>Работы на проверку</h2><span class="badge">'+Object.keys(groups).length+' разделов</span></div>'+(cards||'<div class="empty">Новых работ на проверку нет.</div>')+'</div>'+(ready?'<div class="panel pad"><div class="section-head"><h2>Готовы к назначению</h2><span class="badge ok">'+(d.trainees||[]).filter(t=>t.eligible).length+'</span></div>'+ready+'</div>':''));
  $$('[data-open-task]').forEach(button=>button.onclick=()=>openInternshipTaskReview(Number(button.dataset.openTask)));
  $$('[data-promote]').forEach(button=>button.onclick=()=>promoteTrainee(Number(button.dataset.promote)));
 }catch(e){toast(e.message)}
}
async function openInternshipTaskReview(taskId){
 if(!canReview())return toast('Недостаточно прав');
 try{
  const d=await api('/api/internship'),task=(d.review_queue||[]).find(x=>Number(x.id)===Number(taskId));
  if(!task){toast('Задание уже проверено или не найдено');return renderReviews()}
  const photos=task.photos||[];
  const gallery=photos.map((p,i)=>'<a class="review-photo" target="_blank" rel="noopener" href="'+esc(p)+'"><img src="'+esc(p)+'" alt="Фото '+(i+1)+'"><b>Фотография '+(i+1)+'</b></a>').join('');
  $('#app').innerHTML=shell('ПРОВЕРКА / '+esc(task.category),'Проверка задания · №'+task.task_no,'От кого: '+esc(task.nickname)+' · Отправлено: '+time(task.submitted)+' · Маска: '+esc(task.game_mask||'—')+' · Звание: '+esc(task.rank||'Не указано'),'<div class="panel pad"><div class="section-head"><div><h2>'+esc(task.title||task.category)+' №'+task.task_no+'</h2><p class="muted">Проверьте каждую прикреплённую фотографию.</p></div><span class="badge warn">ОЖИДАЕТ ПРОВЕРКИ</span></div><div class="review-photo-grid">'+gallery+'</div><label class="field-label">Причина отклонения (обязательно)<textarea class="input" id="taskReviewNote" maxlength="500" rows="3" placeholder="Что не соответствует требованиям?"></textarea></label><div class="actions"><button class="ghost-btn" id="taskReviewBack">НАЗАД</button><button class="ghost-btn danger" id="taskReject">ОТКЛОНИТЬ И ЗАКРЫТЬ АККАУНТ</button><button class="red-btn" id="taskApprove">ОДОБРИТЬ ЗАДАНИЕ</button></div></div>');
  $('#taskReviewBack').onclick=renderReviews;
  $('#taskReject').onclick=async()=>{const note=$('#taskReviewNote').value.trim();if(note.length<3)return toast('Укажите причину отклонения');if(!confirm('Отклонить задание? Аккаунт стажёра будет закрыт и он потеряет доступ к порталу.'))return;try{await api('/api/internship/task/'+task.id+'/reject',{method:'POST',body:formData({note})});toast('Задание отклонено. Аккаунт стажёра закрыт.');renderReviews()}catch(e){toast(e.message)}};
  $('#taskApprove').onclick=async()=>{if(!confirm('Одобрить задание №'+task.task_no+'?'))return;try{await api('/api/internship/task/'+task.id+'/approve',{method:'POST',body:formData({note:''})});toast('Задание одобрено');renderReviews()}catch(e){toast(e.message)}};
 }catch(e){toast(e.message)}
}
async function promoteTrainee(id){if(!confirm('Все разделы зачтены. Назначить сотрудника инструктором?'))return;try{await api('/api/internship/bundle/'+id+'/approve',{method:'POST'});toast('Сотрудник назначен инструктором');renderReviews()}catch(e){toast(e.message)}}
async function reviewTask(id,decision){try{await api('/api/internship/'+id+'/'+decision,{method:'POST',body:formData({note:$('#note'+id)?.value||''})});toast(decision==='approve'?'Скриншот зачтён':'Работа отклонена');renderReviews()}catch(e){toast(e.message)}}
async function renderRoster(){try{const d=await api('/api/roster');if(currentPage!=='roster')return;rosterData=d.people;const rows=rosterData.filter(p=>p.status==='approved').map(p=>`<button class="person-card" data-person="${p.id}">${avatarHtml(p)}<div class="person-main"><b>${esc(p.nickname)}</b><small>${esc(p.game_mask||'—')} · ${esc(p.role)}</small><small>Дата вступления: ${date(p.join_date)}</small></div><span class="badge ok">АКТИВЕН</span></button>`).join('');$('#app').innerHTML=shell('ПЕРСОНАЛ / СОСТАВ','Личный состав','Карточки сотрудников отдела и дата вступления.',`<div class="panel pad"><div class="section-head"><h2>Сотрудники отдела</h2><span class="badge">${rosterData.filter(p=>p.status==='approved').length} человек</span></div><div class="person-grid">${rows||'<div class="empty">Состав пока пуст.</div>'}</div></div>`);$$('[data-person]').forEach(x=>x.onclick=()=>personDossier(x.dataset.person))}catch(e){toast(e.message)}}
async function personDossier(id){const p=rosterData.find(x=>String(x.id)===String(id));if(!p)return;$('#app').innerHTML=shell('ЛИЧНОЕ ДЕЛО / СОТРУДНИК',esc(p.nickname),'Карточка сотрудника отдела.',`<div class="panel pad"><div class="profile-ref-body">${avatarHtml(p,"profile-avatar")}<div><h2>${esc(p.nickname)}</h2><span class="badge ok">${esc(p.role)}</span><p>Маска: ${esc(p.game_mask)}</p><p>Дата вступления: ${date(p.join_date)}</p><p>Дата регистрации: ${date(p.created)}</p></div></div>${isManager()&&p.nickname!=='Fenix_Rudcov'?'<div class="actions"><select class="select" id="roleSelect">'+ROLES.map(r=>'<option '+(r===p.role?'selected':'')+'>'+r+'</option>').join('')+'</select><button class="red-btn" id="saveRole">ИЗМЕНИТЬ ДОЛЖНОСТЬ</button><button class="ghost-btn" id="removePerson">СНЯТЬ С ОТДЕЛА</button></div>':''}<button class="ghost-btn" id="backRoster">НАЗАД К СОСТАВУ</button></div>`);$('#backRoster').onclick=()=>navPage('roster');if($('#saveRole'))$('#saveRole').onclick=async()=>{try{await api('/api/admin/user/'+p.id+'/role',{method:'POST',body:formData({role:$('#roleSelect').value})});toast('Должность изменена');renderRoster()}catch(e){toast(e.message)}};if($('#removePerson'))$('#removePerson').onclick=async()=>{if(!confirm('Снять сотрудника с отдела?'))return;try{await api('/api/admin/user/'+p.id+'/remove',{method:'POST'});toast('Сотрудник снят');renderRoster()}catch(e){toast(e.message)}}}
async function renderRequests(){if(!isManager()){toast('Раздел доступен руководству');return navPage('home')}try{const d=await api('/api/admin');if(currentPage!=='requests')return;const apps=d.apps.map(a=>`<div class="request-row"><div><b>${esc(a.nickname)}</b><small>Маска: ${esc(a.game_mask)} · Запрошено: ${esc(a.requested_role)}</small><small>Дата вступления: ${date(a.join_date)}</small><small>Заявка создана: ${time(a.created)}</small></div><div class="actions"><button class="red-btn" onclick="decideApp(${a.id},'approve')">ОДОБРИТЬ</button><button class="ghost-btn" onclick="decideApp(${a.id},'reject')">ОТКЛОНИТЬ</button></div></div>`).join('');$('#app').innerHTML=shell('ПРИЁМ / ЗАЯВКИ','Заявки сотрудников','Рассмотрение заявок и принятие в состав.',`<div class="panel pad"><div class="section-head"><h2>Новые заявки</h2><div class="actions"><span class="badge">${d.apps.length} ожидают</span><button class="ghost-btn" data-go="reviews">ПРОВЕРКА СТАЖИРОВКИ →</button></div></div>${apps||'<div class="empty">Ожидающих заявок нет.</div>'}</div>`)}catch(e){toast(e.message)}}
async function decideApp(id,action){try{await api('/api/admin/app/'+id+'/'+action,{method:'POST'});toast(action==='approve'?'Заявка одобрена':'Заявка отклонена');renderRequests()}catch(e){toast(e.message)}}
function renderStructure(){const roles=[['Начальник отдела','Руководство отдела'],['Заместитель начальника','Заместитель руководителя'],['Старший инструктор','Старший инструкторский состав'],['Инструктор','Инструкторский состав'],['Стажёр','Проходит программу подготовки']];$('#app').innerHTML=shell('ПОДРАЗДЕЛЕНИЕ / СТРУКТУРА','Структура отдела','Распределение должностей и функциональных направлений.',`<div class="org-tree"><div class="org-root"><div class="org-node"><span>◈</span><b>НАЧАЛЬНИК ОТДЕЛА</b><small>Руководство AMAZING ONLINE</small></div></div><div class="org-branches">${roles.slice(1).map((r,i)=>`<div class="org-group"><div class="org-title">${r[0]}</div><p class="muted">${r[1]}</p></div>`).join('')}</div></div>`)}
function renderProfile(){const u=user;$('#app').innerHTML=shell('ЛИЧНЫЙ КАБИНЕТ / ПРОФИЛЬ','Личное дело',esc(u.nickname),`<div class="panel pad"><div class="profile-ref-body">${avatarHtml(u,"profile-avatar")}<div><h2>${esc(u.nickname)}</h2><span class="badge ok">${esc(isOwner()?'Владелец · Заместитель начальника':u.role)}</span><p>Маска: ${esc(u.game_mask)}</p><p>Дата вступления: ${date(u.join_date)}</p><p>В системе с: ${date(u.created)}</p></div></div><form id="avatarForm" class="avatar-upload"><label>Изменить аватар <input type="file" name="image" accept="image/png,image/jpeg,image/webp,image/gif" required></label><small class="muted">PNG, JPG, WEBP или GIF · до 3 МБ</small><button class="ghost-btn" type="submit">ЗАГРУЗИТЬ АВАТАР</button></form><form id="passwordForm" class="avatar-upload"><label>Текущий пароль<input class="input" type="password" name="current_password" required autocomplete="current-password" maxlength="128"></label><label>Новый пароль<input class="input" type="password" name="new_password" required minlength="8" maxlength="128" autocomplete="new-password"></label><button class="ghost-btn" type="submit">ИЗМЕНИТЬ ПАРОЛЬ</button></form><div class="actions"><button class="ghost-btn" id="logout">ВЫЙТИ ИЗ АККАУНТА</button></div></div>`);$('#avatarForm').onsubmit=async e=>{e.preventDefault();const b=e.target.querySelector('button[type="submit"]');b.disabled=true;try{const d=await api('/api/avatar',{method:'POST',body:new FormData(e.target)});user.avatar=d.avatar;toast('Аватар обновлён');renderProfile();setNav()}catch(x){toast(x.message);b.disabled=false}};$('#passwordForm').onsubmit=async e=>{e.preventDefault();const form=e.target;const button=form.querySelector('button[type="submit"]');button.disabled=true;try{await api('/api/password',{method:'POST',body:new FormData(form)});form.reset();toast('Пароль успешно изменён')}catch(x){toast(x.message)}finally{button.disabled=false}};$('#logout').onclick=async()=>{await api('/api/logout',{method:'POST'});user=null;owner=false;boot()}}


/* Apply a clear, consistent icon to every dynamically rendered action. */
const ACTION_ICON_RULES=[
 [/одобр|зачесть|сохранить|принять|отправить|подтвердить|назначить|войти|открыть/i,'icons8-рыцарский-щит-64.png'],
 [/отклон|снять|удалить|выйти|отмена|закрыть/i,'icons8-щит-64.png'],
 [/загруз|файл|фото|скрин|аватар/i,'icons8-чип-64.png'],
 [/экзамен|стажиров|лекци|практик|провер/i,'icons8-бронированный-нагрудник-64.png'],
 [/состав|сотрудник|профил|личное дело|маска/i,'icons8-рыцарский-шлем-64.png'],
 [/заявк|регистрац|вступ|анкета/i,'icons8-червы-64.png'],
 [/структур|отдел|руковод|должност|роль/i,'icons8-король-64.png'],
 [/назад|вернут/i,'icons8-меню-xbox-64.png'],
 [/обнов|повтор|перезагруз/i,'icons8-магнит-64.png'],
 [/поиск|найти|фильтр/i,'icons8-судоку-64.png']
];
function decorateActionButtons(root=document){
 root.querySelectorAll('button').forEach(btn=>{
  if(btn.dataset.page||btn.dataset.go||btn.classList.contains('nav-item')||btn.classList.contains('mobile-nav')||btn.classList.contains('icon-decorated')||btn.querySelector('.button-icon')||btn.closest('.mobile-nav'))return;
  const label=(btn.innerText||btn.getAttribute('aria-label')||'').trim();if(!label)return;
  const match=ACTION_ICON_RULES.find(([re])=>re.test(label));
  const icon=document.createElement('img');icon.className='button-icon';icon.alt='';icon.setAttribute('aria-hidden','true');icon.src='/assets/'+(match?match[1]:'icons8-рыцарский-щит-64.png');
  btn.prepend(icon);btn.classList.add('icon-decorated');
 });
}
const actionIconObserver=new MutationObserver(records=>records.forEach(r=>r.addedNodes.forEach(n=>{if(n.nodeType===1)decorateActionButtons(n)})));
document.addEventListener('DOMContentLoaded',()=>{decorateActionButtons(document);actionIconObserver.observe(document.querySelector('#app'),{childList:true,subtree:true});});

function decorateRoleColors(root=document){const map={'Начальник отдела':'role-head','Заместитель начальника':'role-deputy','Старший инструктор':'role-senior','Инструктор':'role-instructor','Стажёр':'role-trainee'};root.querySelectorAll('.badge,.profile-chips span,.org-title,.person-main small').forEach(el=>{const value=el.textContent.trim();const role=Object.keys(map).find(r=>value===r||value.startsWith(r+' ·'));if(role){el.classList.add('role-badge',map[role]);}})}
const roleObserver=new MutationObserver(records=>records.forEach(r=>r.addedNodes.forEach(n=>{if(n.nodeType===1)decorateRoleColors(n)})));
document.addEventListener('DOMContentLoaded',()=>{roleObserver.observe(document.querySelector('#app'),{childList:true,subtree:true});decorateRoleColors(document);});

window.reviewTask=reviewTask;window.decideApp=decideApp;window.promoteTrainee=promoteTrainee;
document.addEventListener('DOMContentLoaded',()=>{modalBind();bindNav();boot()});
