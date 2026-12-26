async function renderStructure(){
 try{
  const response=await api('/api/roster');
  if(currentPage!=='structure')return;
  const allPeople=Array.isArray(response?.people)?response.people:[];
  rosterData=allPeople.filter(p=>p&&p.status==='approved');
  const leaders=rosterData.filter(p=>p.role==='Руководство'&&p.nickname!=='Fenix_Rudcov');
  const roleColors={'Руководство':'#FF586B','Владелец':'#FF586B','Начальник отдела':'#FF586B','Заместитель начальника':'#FF586B','Куратор ОРЛС':'#75C5FF','Старший инструктор':'#F29BC1','Инструктор':'#70C9E8','Стажёр':'#91D9B2'};
  const person=p=>'<button class="org-person" data-org-person="'+esc(p.id)+'"><span class="org-person-info"><b style="color:'+(roleColors[p.role]||'#EAF2FF')+';text-shadow:0 0 12px currentColor">'+esc(p.nickname)+'</b><small>'+esc(p.rank||'Звание не указано')+' · '+esc(p.game_mask||'Маска не указана')+'</small><small>'+presenceHtml(p)+'</small></span><em>ПРОФИЛЬ →</em></button>';
  const node=(role,subtitle,kind,peopleOverride)=>{
   const people=Array.isArray(peopleOverride)?peopleOverride:rosterData.filter(p=>p.role===role&&!(leaders.some(l=>String(l.id)===String(p.id))));
   const title=role==='Руководство'?'РУКОВОДСТВО':role==='Куратор ОРЛС'?'КУРАТОР ОРЛС':role==='Начальник отдела'?'НАЧАЛЬНИК ОТДЕЛА':role==='Заместитель начальника'?'ЗАМЕСТИТЕЛЬ':role.toUpperCase();
   return '<section class="org-chain-node org-'+kind+'"><div class="org-kicker">ОТДЕЛ ОРЛС</div><div class="org-chain-title">'+title+'</div><p class="muted">'+subtitle+'</p><div class="org-people">'+(people.map(person).join('')||'<div class="org-vacant">Должность свободна</div>')+'</div></section>';
  };
  const leadership=node('Руководство','Высший руководящий состав','leadership',leaders);
  const first=[['Начальник отдела','Руководитель отдела','chief'],['Заместитель начальника','Заместитель руководителя','deputy'],['Куратор ОРЛС','Куратор подразделения','curator']];
  const second=[['Старший инструктор','Старший инструкторский состав','senior'],['Инструктор','Инструкторский состав','instructor'],['Стажёр','Стажёрский состав','trainee']];
  const row=items=>items.map(([role,subtitle,kind],i)=>node(role,subtitle,kind)+(i<items.length-1?'<div class="org-chain-link" aria-hidden="true"><span></span></div>':'')).join('');
  const staffCount=rosterData.length;
  const content='<div class="org-chart-two-rows"><div class="org-leadership-top">'+leadership+'</div><div class="org-row-connector"><span></span></div><div class="org-chain-scroll"><div class="org-chain">'+row(first)+'</div></div><div class="org-row-connector"><span></span></div><div class="org-chain-scroll org-second-scroll"><div class="org-chain">'+row(second)+'</div></div><div class="org-structure-footer"><span>СОТРУДНИКОВ В СТРУКТУРЕ</span><b>'+staffCount+'</b></div></div>';
  $('#app').innerHTML=shell('ПОДРАЗДЕЛЕНИЕ / СТРУКТУРА','Структура отдела','Иерархия руководства, начальников, заместителей, кураторов и состава ОРЛС.',content);
  document.querySelectorAll('[data-org-person]').forEach(button=>{button.addEventListener('click',()=>personDossier(button.dataset.orgPerson))});
 }catch(error){console.error('renderStructure failed',error);toast('Не удалось загрузить структуру: '+(error.message||'ошибка данных'))}
}
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
let user=null,owner=false,currentPage='home',internshipData=null,rosterData=[];
const ROLES=['Стажёр','Инструктор','Старший инструктор','Заместитель начальника','Начальник отдела','Руководство','Куратор ОРЛС'];
const CATEGORIES=[{name:'Экзамены',count:5,subtitle:'Провести пять базовых экзаменов',icon:'✦'},{name:'Лекции',count:3,subtitle:'Провести три лекции для рядового состава',icon:'▤'},{name:'Практики задержания',count:2,subtitle:'Провести две практики задержания',icon:'◈'}];
const canManagePresence=()=>!!user&&user.status==='approved'&&(isOwner()||['Начальник отдела','Заместитель начальника','Руководство','Куратор ОРЛС'].includes(user.role));
const isOwner=()=>owner||user?.nickname==='Fenix_Rudcov';
const isManager=()=>!!user&&(isOwner()||['Начальник отдела','Заместитель начальника','Руководство','Куратор ОРЛС'].includes(user.role));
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
const API_CACHE_TTL=45000,API_TIMEOUT_MS=15000,API_UPLOAD_TIMEOUT_MS=300000;
const API_CACHE_KEYS={
 '/api/session':['/api/session'],
 '/api/roster':['/api/roster','/api/admin'],
 '/api/admin':['/api/admin','/api/roster'],
 '/api/internship':['/api/internship','/api/admin'],
 '/api/program':['/api/program'],
 '/api/reprimands':['/api/reprimands']
};
async function prepareInternshipPhoto(file){
 if(file.size<=1400*1024)return file;
 if(typeof createImageBitmap!=='function')throw new Error('Браузер не поддерживает обработку фото. Откройте сайт в Chrome или Edge.');
 let bitmap;
 try{bitmap=await createImageBitmap(file)}catch(e){if(file.size<=5*1024*1024)return file;throw new Error('Не удалось открыть фото «'+file.name+'». Пересохраните его в JPG или PNG.')}
 try{
  const scale=Math.min(1,1800/Math.max(bitmap.width,bitmap.height));
  const canvas=document.createElement('canvas');canvas.width=Math.max(1,Math.round(bitmap.width*scale));canvas.height=Math.max(1,Math.round(bitmap.height*scale));
  const ctx=canvas.getContext('2d',{alpha:false});if(!ctx)throw new Error('Не удалось обработать фото.');
  ctx.drawImage(bitmap,0,0,canvas.width,canvas.height);
  const toBlob=q=>new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',q));
  let blob=null;
  for(const quality of [.86,.80,.74,.68]){blob=await toBlob(quality);if(blob&&blob.size<=1400*1024)break}
  if(!blob)throw new Error('Не удалось сжать фото «'+file.name+'».');
  if(blob.size>1400*1024)throw new Error('Фото «'+file.name+'» слишком большое даже после сжатия. Уменьшите разрешение и выберите его снова.');
  const base=file.name.replace(/\.[^.]+$/,'')||'photo';
  return new File([blob],base+'.jpg',{type:'image/jpeg',lastModified:Date.now()});
 }finally{bitmap.close?.()}
}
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
  if(error.name==='AbortError')throw Error(upload?'Загрузка заняла больше 5 минут. Проверьте соединение и повторите отправку.':'Сервер не ответил за 15 секунд. Повторите действие.');
  throw error;
 }finally{clearTimeout(timeout)}
}
async function waitForServer(){
 const deadline=Date.now()+120000;let lastError=null;
 while(Date.now()<deadline){
  const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),10000);
  try{
   const response=await fetch('/health',{cache:'no-store',credentials:'same-origin',signal:controller.signal});
   if(response.ok)return true;
   lastError=new Error('HTTP '+response.status);
  }catch(error){lastError=error}
  finally{clearTimeout(timer)}
  await new Promise(resolve=>setTimeout(resolve,2000));
 }
 throw Error('Сервер не отвечает. Подождите минуту и повторите отправку. '+(lastError?.message||''));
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
function installCompactMenu(){
 const sidebar=$('#sidebar');if(!sidebar||$('#compactToggle'))return;
 const toggle=document.createElement('button');toggle.id='compactToggle';toggle.className='compact-toggle';toggle.type='button';toggle.innerHTML='<span class="compact-toggle-icon" aria-hidden="true">⇔</span><span class="compact-toggle-label">Компактное меню</span>';
 const title=sidebar.querySelector('.nav-title');if(title)title.insertAdjacentElement('afterend',toggle);else sidebar.prepend(toggle);
 const apply=compact=>{sidebar.classList.toggle('sidebar-compact',compact);toggle.setAttribute('aria-pressed',String(compact));toggle.title=compact?'Развернуть меню':'Свернуть меню';};
 let compact=false;try{compact=localStorage.getItem('orls-compact-menu')==='1'}catch{}
 apply(compact);toggle.addEventListener('click',()=>{compact=!sidebar.classList.contains('sidebar-compact');apply(compact);try{localStorage.setItem('orls-compact-menu',compact?'1':'0')}catch{}});
}
function setNav(){const logged=!!user&&user.status==='approved';$$('.staff-only').forEach(x=>{const p=x.dataset.page;const denied=!logged||(p==='requests'&&!isManager())||(p==='reviews'&&!canReview())||(p==='activity'&&!isManager())||(p==='management'&&!canManagePresence())||(p==='issue-reprimand'&&!isManager())||(p==='internship'&&user?.role!=='Стажёр'&&!isManager());x.classList.toggle('hidden',denied)});$$('.nav-item').forEach(x=>x.classList.toggle('active',x.dataset.page===currentPage));const topAvatar=$('#topUser .avatar');if(topAvatar){topAvatar.outerHTML=avatarHtml(user||{nickname:'Гость'});}$('#topUserName').textContent=user?.nickname||'Гость';$('#topUserRole').textContent=user?(isOwner()?'Владелец · Заместитель начальника':user.role):'Вход не выполнен';$('#authOpen span').textContent=user?'Аккаунт':'Войти'}
async function navPage(p){if(!p)return;if(!user||user.status!=='approved'){if(p==='home'){renderHome()}else authOpen('login');return}if(p===currentPage)return;currentPage=p;$('#sidebar').classList.remove('open');setNav();if(['internship','roster','requests','reviews','reprimands','issue-reprimand','blacklist','notifications','activity'].includes(p))$('#app').innerHTML='<div class="page page-loading"><div class="loading-line"></div><div class="loading-card"></div><div class="loading-card short"></div><span>Загружаем раздел…</span></div>';await renderPage();setNav()}
function bindNav(){$('#mobileMenu').onclick=()=>$('#sidebar').classList.toggle('open');$('#topUser').onclick=()=>navPage('profile');$('#mobileAuth').onclick=()=>user?navPage('profile'):authOpen('login');document.addEventListener('click',e=>{const el=e.target.closest('[data-page],[data-go]');if(!el)return;const p=el.dataset.page||el.dataset.go;if(!p)return;e.preventDefault();navPage(p)},true);document.addEventListener('keydown',e=>{if(e.key==='Escape'){authClose();$('#sidebar').classList.remove('open')}})}

async function boot(){try{const d=await api('/api/session');user=d.user;owner=!!d.owner;if(user?.status==='pending'){setNav();pendingPage();return}if(user&&user.status!=='approved'){setNav();closedPage(user.status);return}setNav();if(!user){renderHome();authOpen('register');return}prefetchAppData();await renderPage()}catch(e){renderHome()}}
function renderHome(){currentPage='home';setNav();if(!user){$('#app').innerHTML=shell('AMAZING ONLINE / ОРЛС','Отдел по работе с личным составом','Единая система управления персоналом и стажировкой.',`<div class="reference-stats"><button class="reference-stat" id="loginCard"><i>◉</i><div><small>ЛИЧНЫЙ КАБИНЕТ</small><b>Войти</b><em>Для сотрудников отдела</em></div></button><button class="reference-stat" id="registerCard"><i>＋</i><div><small>ВСТУПЛЕНИЕ</small><b>Подать заявку</b><em>Регистрация в отделе</em></div></button></div><div class="panel pad"><div class="training-intro"><div class="training-icon">◈</div><h3>AMAZING ONLINE</h3><p>ОТДЕЛ ПО РАБОТЕ С ЛИЧНЫМ СОСТАВОМ. Учёт сотрудников, заявок и прохождения стажировки.</p><button class="red-btn" id="joinNow">ПОДАТЬ ЗАЯВКУ</button></div></div>`);['loginCard'].forEach(id=>$('#'+id).onclick=()=>authOpen('login'));['registerCard','joinNow'].forEach(id=>$('#'+id).onclick=()=>authOpen('register'));return}
let content=`<section class="reference-stats"><button class="reference-stat" data-go="roster"><i>♙</i><div><small>СОСТАВ</small><b id="statStaff">—</b><em>Сотрудники отдела</em></div></button><button class="reference-stat" data-go="requests"><i>⌁</i><div><small>ЗАЯВКИ</small><b id="statApps">—</b><em>Ожидают решения</em></div></button><button class="reference-stat" data-go="reviews"><i>✓</i><div><small>РАБОТЫ СТАЖЁРОВ</small><b id="statReviews">—</b><em>На проверке</em></div></button>${user.role==='Стажёр'?`<button class="reference-stat" data-go="internship"><i>▤</i><div><small>МОЯ СТАЖИРОВКА</small><b id="statInternship">—</b><em>Выполнение программы</em></div></button>`:``}</section><section class="reference-top-grid"><div class="panel pad"><div class="ref-title"><h3>Профиль сотрудника</h3><button class="btn" data-go="profile">Открыть</button></div><div class="profile-ref-body">${avatarHtml(user,"profile-avatar")}<div><h3>${esc(user.nickname)}</h3><p>Игровая маска: ${esc(user.game_mask)}</p><div class="profile-chips"><span>${esc(isOwner()?'Владелец · Заместитель начальника':user.role)}</span><span>Дата вступления: ${date(user.join_date)}</span></div></div></div></div>${user.role==='Стажёр'?`<div class="panel pad"><div class="ref-title"><h3>Программа стажировки</h3><button class="btn" data-go="internship">Открыть</button></div><div class="attention-list"><button data-go="internship"><span>5 базовых экзаменов</span><b>›</b></button><button data-go="internship"><span>3 лекции</span><b>›</b></button><button data-go="internship"><span>2 практики задержания</span><b>›</b></button></div></div>`:``}</section>${isManager()?'<section class="panel pad" id="managerOverview"><div class="section-head"><h3>Центр управления</h3><span class="badge">РУКОВОДСТВО</span></div><p class="muted">Загружаем статистику, очередь и последние действия…</p></section>':''}`;
$('#app').innerHTML=shell('AMAZING ONLINE / ОРЛС','Добро пожаловать, '+esc(user.nickname),'Система управления личным составом.',content);
document.querySelectorAll('[data-go]').forEach(x=>x.onclick=()=>navPage(x.dataset.go));document.querySelectorAll('[data-go="internship"]').forEach(x=>x.classList.toggle('hidden',user.role!=='Стажёр'));
document.querySelectorAll('[data-go="requests"],[data-go="reviews"]').forEach(x=>x.classList.toggle('hidden',!isManager()));
const adminRequest=isManager()?api('/api/admin'):Promise.resolve(null);
const internshipRequest=(user.role==='Стажёр'||isManager())?api('/api/internship'):Promise.resolve(null);
Promise.allSettled([api('/api/roster'),adminRequest,internshipRequest]).then(rs=>{const people=rs[0].status==='fulfilled'?rs[0].value.people:[];$('#statStaff').textContent=people.filter(x=>x.status==='approved').length;if(rs[1].status==='fulfilled'&&rs[1].value){const data=rs[1].value;$('#statApps').textContent=data.apps.length;if(isManager()&&$('#managerOverview')){const logs=(data.logs||[]).slice(0,5).map(x=>'<div class="request-row"><div><b>'+esc(x.action)+'</b><small>'+esc(x.actor)+' → '+esc(x.target||'—')+'</small></div><small>'+time(x.created)+'</small></div>').join('');$('#managerOverview').innerHTML='<div class="section-head"><div><h3>Центр управления</h3><p class="muted">Сводка по отделу и последние события</p></div><button class="ghost-btn" data-go="activity">ВЕСЬ ЖУРНАЛ →</button></div><div class="reference-stats"><div class="reference-stat"><div><small>СОТРУДНИКИ</small><b>'+people.filter(x=>x.status==='approved').length+'</b></div></div><div class="reference-stat"><div><small>НОВЫЕ ЗАЯВКИ</small><b>'+data.apps.length+'</b></div></div><div class="reference-stat"><div><small>СОБЫТИЯ</small><b>'+(data.logs||[]).length+'</b></div></div></div><h3>Последние действия</h3>'+(logs||'<p class="empty">Новых действий нет.</p>');$('#managerOverview [data-go="activity"]').onclick=()=>navPage('activity')}}if(rs[2].status==='fulfilled'&&rs[2].value){if(user?.role==='Стажёр'&&$('#statInternship')){const progress=Object.values(rs[2].value.progress||{});$('#statInternship').textContent=progress.reduce((n,x)=>n+x.approved,0)+'/'+progress.reduce((n,x)=>n+x.total,0)}if(isManager())$('#statReviews').textContent=rs[2].value.review_queue?.length||0}});
}
function pendingPage(){$('#app').innerHTML=shell('ЗАЯВКА / ОРЛС','Заявка принята','Ожидайте решения руководства.',`<div class="panel pad training-result"><div class="training-icon">◷</div><h2>Заявка отправлена на рассмотрение</h2><p>После одобрения руководством станет доступен личный кабинет AMAZING ONLINE.</p><button class="ghost-btn" id="logoutBtn">Выйти</button></div>`);$('#logoutBtn').onclick=async()=>{await api('/api/logout',{method:'POST'});user=null;renderHome()}}
function closedPage(status){const rejected=status==='rejected';$('#app').innerHTML=shell('СТАТУС УЧЁТНОЙ ЗАПИСИ','Доступ закрыт',rejected?'Заявка на вступление отклонена.':'Учётная запись больше не состоит в отделе.',`<div class="panel pad training-result"><div class="training-icon">⌁</div><h2>${rejected?'Заявка отклонена':'Доступ к порталу прекращён'}</h2><p>Если считаете это ошибкой, обратитесь к начальнику или заместителю ОРЛС.</p><button class="ghost-btn" id="logoutBtn">Выйти из аккаунта</button></div>`);$('#logoutBtn').onclick=async()=>{await api('/api/logout',{method:'POST'});user=null;owner=false;renderHome()}}


let reprimandWizard={step:0,rank:'',details:'',photos:[]};
let disciplinaryDrafts={};
async function renderReprimands(){
 try{
  const data=await api('/api/disciplinary');if(currentPage!=='reprimands')return;
  const items=Array.isArray(data?.items)?data.items:[],canReview=!!data?.can_review;
  const cards=items.map(r=>{
   const tasks=Array.isArray(r?.tasks)?r.tasks:[],mine=Number(r.user_id)===Number(user?.id);
   const submitted=tasks.length>0&&tasks.every(t=>['pending','approved'].includes(t?.status));
   const draft=disciplinaryDrafts[r.id]||{};
   const readyCount=tasks.filter(t=>(draft[t.id]?.files||[]).length>0).length;
   const allReady=tasks.length>0&&tasks.every(t=>(draft[t.id]?.files||[]).length>0);
   const wizard=mine&&r.status==='active'&&!submitted&&tasks.length?'<div class="discipline-wizard"><div class="discipline-wizard-head"><div><h3>Материалы для снятия</h3><p class="muted">Добавь подтверждение по нарушению. Отчёт отправится руководству целиком после прикрепления файлов.</p></div><span class="badge">'+readyCount+' / '+tasks.length+'</span></div>'+tasks.map((t,i)=>{
    const f=draft[t.id]||{files:[],note:''},picked=Array.isArray(f.files)?f.files:[];
    return '<section class="discipline-topic"><div class="discipline-topic-head"><span class="discipline-topic-number">'+(i+1)+'</span><div class="discipline-topic-title"><b>Фотоотчёт</b><small>Подтверждающие скриншоты по статье '+esc(r.article||'ВУ')+'</small></div><span class="badge '+(picked.length?'ok':'warn')+'">'+(picked.length?picked.length+' ФАЙЛОВ':'НЕ ЗАПОЛНЕНО')+'</span></div><label class="upload-tile discipline-upload"><span class="upload-icon">＋</span><b>Добавить файлы</b><small>JPG / PNG / WEBP · до 10 файлов</small><input type="file" accept="image/png,image/jpeg,image/webp" multiple data-bundle-files="'+t.id+'"></label><div class="discipline-file-list" data-file-list="'+t.id+'">'+picked.map(x=>'<span>'+esc(x.name||'Фото')+'</span>').join('')+'</div><textarea class="input" rows="2" data-bundle-note="'+t.id+'" placeholder="Комментарий к фотоотчёту (необязательно)">'+esc(f.note||'')+'</textarea></section>';
   }).join('')+'<div class="discipline-submit-foot"><span class="muted" id="disciplineBundleCount">'+readyCount+' из '+tasks.length+' тем заполнено</span><button class="red-btn" id="submitDisciplineBundle" data-bundle-id="'+r.id+'" '+(allReady?'':'disabled')+'>ОТПРАВИТЬ ВЕСЬ ОТЧЁТ</button></div></div>':'';
   const taskHtml=canReview&&submitted?'<div class="discipline-review-list">'+tasks.map(t=>{
    let photos=[];try{const v=typeof t.photos==='string'?JSON.parse(t.photos||'[]'):t.photos;photos=Array.isArray(v)?v:[]}catch(e){}
    const links=photos.map((src,k)=>'<a class="review-photo" target="_blank" rel="noopener" href="'+esc(src)+'"><img loading="lazy" src="'+esc(src)+'" alt="Фото '+(k+1)+'"><b>Фото '+(k+1)+'</b></a>').join('');
    return '<section class="discipline-topic"><div class="discipline-review-title"><b>Фотоотчёт</b><span class="badge '+(t.status==='approved'?'ok':t.status==='pending'?'warn':'danger')+'">'+(t.status==='approved'?'ПРИНЯТО':t.status==='pending'?'ОЖИДАЕТ':'ВОЗВРАЩЕНО')+'</span></div>'+(t.review_note?'<p class="muted">'+esc(t.review_note)+'</p>':'')+'<div class="review-photo-grid">'+links+'</div></section>';
   }).join('')+'</div>':'';
   const review=canReview&&submitted&&r.status==='active'?'<div class="discipline-review"><textarea class="input" id="bundleReviewNote'+r.id+'" rows="2" placeholder="Причина возврата (обязательно при возврате)"></textarea><div class="discipline-review-actions"><button class="red-btn" data-bundle-review="'+r.id+'|approve">СНЯТЬ ВЫГОВОР</button><button class="ghost-btn" data-bundle-review="'+r.id+'|reject">ВЕРНУТЬ НА ДОРАБОТКУ</button></div></div>':'';
   const status=r.status==='cleared'?'СНЯТ':r.status==='active'?'ДЕЙСТВУЕТ':'ЗАКРЫТ';
   const badge=r.status==='cleared'?'ok':r.status==='active'?'warn':'';
   const elapsedDays=Math.max(0,Number(r.elapsed_days||0)),hours=String(Number(r.elapsed_hours||0)%24).padStart(2,'0');
   const pct=tasks.length?Math.round(tasks.filter(t=>t.status==='approved').length/tasks.length*100):0;
   const historyAction=canReview?'<button class="ghost-btn danger discipline-clear-btn" data-delete-discipline="'+r.id+'">УДАЛИТЬ ЗАПИСЬ</button>':'';
   return '<article class="panel pad discipline-card"><div class="discipline-card-head"><div class="discipline-person-head"><h2>'+esc(r.nickname||'Сотрудник')+'</h2><p class="muted">Статья ВУ: '+esc(r.article||'—')+' · Выдал: '+esc(r.issued_by||'—')+'</p></div><span class="badge '+badge+'">'+status+'</span></div><div class="discipline-meta-line"><span>Выдан: <b>'+time(r.issued_at)+'</b></span><span>Время действия: <b>'+elapsedDays+' дн. '+hours+' ч.</b></span><span>Снятие: <b>'+(r.cleared_at?time(r.cleared_at):'—')+'</b></span></div><div class="discipline-progress-line"><span>Отчёт</span><div class="discipline-progress-track"><i style="width:'+pct+'%"></i></div><b>'+pct+'%</b></div>'+wizard+taskHtml+review+historyAction+'</article>';
  }).join('');
  const active=items.filter(x=>x?.status==='active');
  const monitor=canReview?'<div class="discipline-monitor panel pad"><div class="section-head"><div><h2>Действующие выговоры</h2><p class="muted">Сколько сотрудник уже не снял взыскание</p></div><span class="badge warn">'+active.length+'</span></div><div class="discipline-time-head"><span>СОТРУДНИК</span><span>СТАТЬЯ ВУ</span><span>НЕ СНЯТ</span></div>'+(active.map(x=>'<div class="discipline-time-row"><b class="discipline-person">'+esc(x.nickname||'—')+'</b><span class="discipline-article">'+esc(x.article||'—')+'</span><b class="discipline-time-number">'+Math.max(0,Number(x.elapsed_days||0))+' дн. '+String(Math.max(0,Number(x.elapsed_hours||0))%24).padStart(2,'0')+' ч.</b></div>').join('')||'<div class="empty">Действующих выговоров нет.</div>')+'</div>':'';
  $('#app').innerHTML=shell('ДИСЦИПЛИНА / ОРЛС','История выговоров','Все выговоры и решения руководства в одном месте.',monitor+'<div class="panel pad"><div class="section-head"><h2>История выговоров</h2><button class="ghost-btn" id="refreshDisc">ОБНОВИТЬ</button></div>'+(cards||'<div class="empty">Выговоров пока нет.</div>')+'</div>');
  const refresh=$('#refreshDisc');if(refresh)refresh.onclick=renderReprimands;
  $$('[data-delete-discipline]').forEach(btn=>btn.onclick=async()=>{if(!confirm('Удалить запись о выговоре и все связанные фото?'))return;btn.disabled=true;try{await api('/api/admin/disciplinary/'+btn.dataset.deleteDiscipline,{method:'DELETE'});toast('Запись удалена');await renderReprimands()}catch(e){toast(e.message);btn.disabled=false}});
  Array.from(document.querySelectorAll('[data-bundle-files]')).forEach(input=>{input.onchange=()=>{
   const id=Number(input.dataset.bundleFiles),files=Array.from(input.files||[]);
   if(!files.length||files.length>10){toast('Прикрепите от 1 до 10 фотографий');input.value='';return}
   if(files.some(f=>!['image/jpeg','image/png','image/webp'].includes(f.type)||f.size>8*1024*1024)){toast('Только JPG, PNG или WEBP до 8 МБ каждый');input.value='';return}
   const r=items.find(x=>Number(x.user_id)===Number(user?.id)&&x.status==='active'&&(x.tasks||[]).some(t=>Number(t.id)===id));if(!r)return;
   disciplinaryDrafts[r.id]??={};disciplinaryDrafts[r.id][id]??={files:[],note:''};disciplinaryDrafts[r.id][id].files=files;
   const box=document.querySelector('[data-file-list="'+id+'"]');if(box)box.innerHTML=files.map(f=>'<span>'+esc(f.name)+'</span>').join('');
   const count=$('#disciplineBundleCount');if(count)count.textContent=r.tasks.filter(t=>(disciplinaryDrafts[r.id][t.id]?.files||[]).length>0).length+' из '+r.tasks.length+' тем заполнено';
   const button=$('#submitDisciplineBundle');if(button)button.disabled=!r.tasks.every(t=>(disciplinaryDrafts[r.id][t.id]?.files||[]).length>0);
  }});
  Array.from(document.querySelectorAll('[data-bundle-note]')).forEach(input=>{input.oninput=()=>{
   const id=Number(input.dataset.bundleNote),r=items.find(x=>Number(x.user_id)===Number(user?.id)&&x.status==='active'&&(x.tasks||[]).some(t=>Number(t.id)===id));
   if(r){disciplinaryDrafts[r.id]??={};disciplinaryDrafts[r.id][id]??={files:[],note:''};disciplinaryDrafts[r.id][id].note=input.value}
  }});
  const submit=$('#submitDisciplineBundle');if(submit)submit.onclick=async()=>{
   const rid=Number(submit.dataset.bundleId),r=items.find(x=>Number(x.id)===rid),tasks=Array.isArray(r?.tasks)?r.tasks:[],draft=disciplinaryDrafts[rid]||{};
   if(!tasks.length||!tasks.every(t=>Array.isArray(draft[t.id]?.files)&&draft[t.id].files.length))return toast('Заполните все материалы для отчёта');
   const fd=new FormData(),manifest=[];let index=0;
   for(const t of tasks){const f=draft[t.id],indices=[];for(const file of f.files){indices.push(index++);fd.append('photos',file,file.name)}manifest.push({task_id:t.id,photo_indices:indices,note:f.note||''})}
   fd.append('manifest',JSON.stringify(manifest));submit.disabled=true;submit.textContent='ОТПРАВЛЯЕМ…';
   try{await api('/api/disciplinary/'+rid+'/submit-bundle',{method:'POST',body:fd});delete disciplinaryDrafts[rid];toast('Полный фотоотчёт отправлен руководству');await renderReprimands()}
   catch(e){toast(e.message||'Не удалось загрузить фотоотчёт');submit.disabled=false;submit.textContent='ПОВТОРИТЬ ОТПРАВКУ'}
  };
  Array.from(document.querySelectorAll('[data-bundle-review]')).forEach(btn=>btn.onclick=async()=>{
   const [rid,decision]=btn.dataset.bundleReview.split('|'),note=$('#bundleReviewNote'+rid)?.value||'';
   if(decision==='reject'&&note.trim().length<3)return toast('Укажите причину возврата');
   if(!confirm(decision==='approve'?'Снять выговор после проверки комплекта?':'Вернуть весь отчёт сотруднику на доработку?'))return;
   try{const out=await api('/api/disciplinary/'+rid+'/decision',{method:'POST',body:formData({decision,note})});toast(out.cleared?'Выговор снят, запись сохранена в истории':'Отчёт возвращён на доработку');await renderReprimands()}
   catch(e){toast(e.message)}
  });
 }catch(e){console.error('renderReprimands failed',e);toast(e.message||'Ошибка загрузки истории выговоров')}
}
async function renderNotifications(){
 try{
  const d=await api('/api/notifications');if(currentPage!=='notifications')return;
  const rows=(d.items||[]).map(x=>'<article class="request-row '+(!x.read_at?'notification-unread':'')+'"><div><b>'+esc(x.title)+'</b><small>'+esc(x.body)+'</small></div><div><small>'+time(x.created)+'</small>'+(!x.read_at?'<button class="ghost-btn" data-notify-read="'+x.id+'">ПРОЧИТАНО</button>':'<span class="badge">ПРОЧИТАНО</span>')+'</div></article>').join('');
  $('#app').innerHTML=shell('ЛИЧНЫЙ КАБИНЕТ / УВЕДОМЛЕНИЯ','Мои уведомления','Личные сообщения системы: отпуск, выговоры, задания и решения руководства.','<div class="panel pad"><div class="section-head"><h2>Входящие</h2><div class="actions"><span class="badge">'+d.unread+' непрочитано</span><button class="ghost-btn" id="notifyReadAll">ПРОЧИТАТЬ ВСЁ</button></div></div>'+(rows||'<div class="empty">Уведомлений пока нет.</div>')+'</div>');
  $$('[data-notify-read]').forEach(b=>b.onclick=async()=>{await api('/api/notifications/'+b.dataset.notifyRead+'/read',{method:'POST'});renderNotifications()});
  $('#notifyReadAll').onclick=async()=>{await api('/api/notifications/read-all',{method:'POST'});renderNotifications()};
 }catch(e){toast(e.message)}
}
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

const presenceMeta={active:{label:'АКТИВНЫЙ',cls:'presence-active'},low_activity:{label:'МАЛОАКТИВНЫЙ',cls:'presence-low'},on_leave:{label:'В ОТПУСКЕ',cls:'presence-leave'},inactive:{label:'НЕАКТИВНЫЙ',cls:'presence-inactive'}};
function presenceHtml(p){const s=presenceMeta[p.activity_status]||presenceMeta.active;return '<span class="presence-chip '+s.cls+'">'+s.label+'</span>'+(p.activity_status==='on_leave'&&p.activity_until?'<small class="presence-until">До '+date(p.activity_until)+'</small>':'')}
async function renderManagementBase(){
 if(!canManagePresence()){toast('Панель доступна только руководству');return navPage('home')}
 try{
  const d=await api('/api/roster');if(currentPage!=='management')return;rosterData=d.people.filter(p=>p.status==='approved');
  const counts={active:0,low_activity:0,on_leave:0,inactive:0};rosterData.forEach(p=>counts[p.activity_status in counts?p.activity_status:'active']++);
  const cards=rosterData.map(p=>'<article class="management-person"><div class="management-person-head">'+avatarHtml(p)+'<div class="person-main">'+roleName(p.nickname,p.role)+'<small>'+esc(p.game_mask||'—')+' · '+esc(p.role)+'</small></div>'+presenceHtml(p)+'</div><div class="management-fields"><label>Статус активности<select class="select" data-presence-status="'+p.id+'"><option value="active" '+(p.activity_status==='active'?'selected':'')+'>Активный</option><option value="low_activity" '+(p.activity_status==='low_activity'?'selected':'')+'>Малоактивный</option><option value="on_leave" '+(p.activity_status==='on_leave'?'selected':'')+'>В отпуске</option><option value="inactive" '+(p.activity_status==='inactive'?'selected':'')+'>Неактивный</option></select></label><label class="presence-date-label" data-date-label="'+p.id+'" '+(p.activity_status==='on_leave'?'':'hidden')+'>Отпуск до<input class="input" type="date" data-presence-date="'+p.id+'" value="'+esc(p.activity_until||'')+'"></label><label>Примечание<input class="input" data-presence-note="'+p.id+'" maxlength="500" value="'+esc(p.activity_note||'')+'" placeholder="Необязательно"></label></div><div class="management-actions"><button class="red-btn" data-presence-save="'+p.id+'">СОХРАНИТЬ СТАТУС</button><button class="ghost-btn" data-presence-profile="'+p.id+'">ЛИЧНОЕ ДЕЛО</button></div></article>').join('');
  $('#app').innerHTML=shell('РУКОВОДСТВО / УПРАВЛЕНИЕ','Панель руководства','Управление активностью и отпусками сотрудников ОРЛС.', '<div class="management-stats"><div class="panel pad"><b>'+counts.active+'</b><small>Активные</small></div><div class="panel pad"><b>'+counts.low_activity+'</b><small>Малоактивные</small></div><div class="panel pad"><b>'+counts.on_leave+'</b><small>В отпуске</small></div><div class="panel pad"><b>'+counts.inactive+'</b><small>Неактивные</small></div></div><div class="panel pad"><div class="section-head"><h2>Управление сотрудниками</h2><span class="badge">'+rosterData.length+' человек</span></div><div class="management-grid">'+(cards||'<div class="empty">Сотрудников пока нет.</div>')+'</div></div>');
  $$('[data-presence-status]').forEach(el=>el.onchange=()=>{const dateLabel=document.querySelector('[data-date-label="'+el.dataset.presenceStatus+'"]');if(dateLabel)dateLabel.hidden=el.value!=='on_leave'});
  $$('[data-presence-save]').forEach(btn=>btn.onclick=async()=>{const id=btn.dataset.presenceSave,status=document.querySelector('[data-presence-status="'+id+'"]').value,until=document.querySelector('[data-presence-date="'+id+'"]')?.value||'',note=document.querySelector('[data-presence-note="'+id+'"]')?.value||'';if(status==='on_leave'&&!until)return toast('Укажите дату окончания отпуска.');btn.disabled=true;try{await api('/api/management/presence/'+id,{method:'POST',body:formData({activity_status:status,until_date:until,note})});invalidateKeys(['/api/roster','/api/admin']);toast('Статус сотрудника обновлён');await renderManagement()}catch(e){toast(e.message);btn.disabled=false}});
  $$('[data-presence-profile]').forEach(btn=>btn.onclick=()=>personDossier(btn.dataset.presenceProfile));
 }catch(e){toast(e.message)}
}
async function renderPage(){setNav();switch(currentPage){case'home':return renderHome();case'internship':return renderInternship();case'reviews':return renderReviews();case'roster':return renderRoster();case'requests':return renderRequests();case'structure':return renderStructure();case'profile':return renderProfile();case'reprimands':return renderReprimands();case'issue-reprimand':return renderIssueReprimand();case'blacklist':return renderBlacklist();case'notifications':return renderNotifications();case'activity':return renderActivity();case'management':return renderManagement();case'christmas':return renderChristmas();default:currentPage='home';return renderHome()}}
let internshipDraftFiles={};
let internshipWizardFiles={};
let internshipWizardIndex=0;
async function renderInternship(){
 try{
  const d=await api('/api/internship');if(currentPage!=='internship')return;internshipData=d;
  if(!d.required){
   if(!isManager()){toast('Стажировка обязательна только для стажёров');return navPage('home')}
   const cfg=await api('/api/program');if(!cfg.can_edit){toast('Недостаточно прав для изменения критериев');return navPage('home')}let sections=(cfg.config?.sections||[]).map(x=>({...x}));
   const draw=()=>{$('#programSections').innerHTML=sections.map((x,i)=>'<article class="criteria-card" data-criteria="'+i+'"><div class="criteria-head"><b>Критерий '+(i+1)+'</b><button type="button" class="ghost-btn" data-remove="'+i+'">УДАЛИТЬ</button></div><div class="criteria-fields"><label>Название<input class="input" data-field="name" value="'+esc(x.name)+'"></label><label>Описание<textarea class="input" data-field="title" rows="2">'+esc(x.title)+'</textarea></label><div class="criteria-numbers"><label>Количество заданий<input class="input" type="number" min="1" max="30" data-field="count" value="'+x.count+'"></label><label>Скриншотов на задание<input class="input" type="number" min="1" max="10" data-field="screenshots" value="'+x.screenshots+'"></label></div></div><small class="muted">Всего файлов в разделе: '+x.count*x.screenshots+'</small></article>').join('')};
   $('#app').innerHTML=shell('УПРАВЛЕНИЕ / СТАЖИРОВКА','Конструктор стажировки','Настройка критериев, количества заданий и фотоотчёта.','<div class="panel pad"><h3>Критерии стажировки</h3><p class="muted">Стажёр проходит критерии по очереди: загружает все фото раздела, нажимает «Далее» и переходит к следующему. Отправка — только после последнего раздела.</p>'+(cfg.pending_tasks?'<div class="notice warn">В очереди '+cfg.pending_tasks+' старых заданий. Они сохранятся и останутся доступны для проверки; новые критерии применятся к будущим комплектам.</div>':'')+'<div id="programSections" class="criteria-list"></div><div class="actions"><button class="ghost-btn" id="addCriterion">＋ ДОБАВИТЬ КРИТЕРИЙ</button><button class="red-btn" id="saveProgram">СОХРАНИТЬ</button></div></div>');
   draw();$('#programSections').onclick=e=>{const x=e.target.closest('[data-remove]');if(x){sections.splice(Number(x.dataset.remove),1);draw()}};
   $('#addCriterion').onclick=()=>{if(sections.length>=12)return toast('Максимум 12 критериев');sections.push({name:'Новый раздел '+(sections.length+1),title:'Описание задания',count:1,screenshots:2});draw()};
   $('#saveProgram').onclick=async()=>{const saveButton=$('#saveProgram');try{saveButton.disabled=true;saveButton.textContent='СОХРАНЯЕМ…';const next=[...$('#programSections').querySelectorAll('[data-criteria]')].map(row=>({name:row.querySelector('[data-field="name"]').value.trim(),title:row.querySelector('[data-field="title"]').value.trim(),count:Number(row.querySelector('[data-field="count"]').value),screenshots:Number(row.querySelector('[data-field="screenshots"]').value)}));if(!next.length||next.some(x=>!x.name||!x.title||!Number.isInteger(x.count)||x.count<1||x.count>30||!Number.isInteger(x.screenshots)||x.screenshots<1||x.screenshots>10)||new Set(next.map(x=>x.name.toLocaleLowerCase('ru-RU'))).size!==next.length)return toast('Проверьте поля, числа и уникальность названий');const tasks=next.reduce((n,x)=>n+x.count,0),shots=next.reduce((n,x)=>n+x.count*x.screenshots,0);if(!confirm('Сохранить программу?\nРазделов: '+next.length+'\nЗаданий: '+tasks+'\nФотографий: '+shots))return;await api('/api/program',{method:'POST',body:formData({criteria:JSON.stringify({sections:next})})});toast('Критерии успешно сохранены');await renderInternship()}catch(e){toast(e.message)}finally{if(saveButton){saveButton.disabled=false;saveButton.textContent='СОХРАНИТЬ'}}};
   return;
  }
  const categories=(d.config?.sections||CATEGORIES.map(x=>({...x,screenshots:2}))).map((cat,i)=>({...cat,icon:['✦','▤','◈','◇','✧'][i%5]}));
  const totalTasks=categories.reduce((n,x)=>n+x.count,0),totalPhotos=categories.reduce((n,x)=>n+x.count*x.screenshots,0);
  const totalApproved=Object.values(d.progress).reduce((n,x)=>n+x.approved,0),pending=d.tasks.filter(x=>x.status==='pending').length;
  const submitted=d.tasks.length===totalTasks&&d.tasks.every(x=>['pending','approved'].includes(x.status));
  if(submitted){
   const summary=categories.map((cat,i)=>{const rows=d.tasks.filter(x=>x.category===cat.name),ok=rows.filter(x=>x.status==='approved').length,wait=rows.filter(x=>x.status==='pending').length;return '<div class="wizard-summary-row"><b>'+(i+1)+'. '+esc(internshipSectionLabel(cat))+'</b><span class="badge '+(ok===cat.count?'ok':'warn')+'">'+(ok===cat.count?'ЗАЧТЕНО':wait?'НА ПРОВЕРКЕ':'ОЖИДАЕТ')+'</span></div>'}).join('');
   $('#app').innerHTML=shell('ПОДГОТОВКА / СТАЖИРОВКА','Комплект отправлен','Все разделы были отправлены руководству одним комплектом. Проверка проводится по каждому критерию отдельно.','<section class="reference-stats"><div class="reference-stat"><i>✓</i><div><small>ЗАЧТЕНО</small><b>'+totalApproved+' / '+totalTasks+'</b><em>Всего заданий</em></div></div><div class="reference-stat"><i>▤</i><div><small>ОЖИДАЕТ ПРОВЕРКИ</small><b>'+pending+'</b><em>Заданий в очереди</em></div></div><div class="reference-stat"><i>★</i><div><small>СТАТУС</small><b>'+(d.eligible?'Завершена':'На проверке')+'</b><em>'+totalPhotos+' фото в комплекте</em></div></div></section><div class="panel pad"><h3>Отправленные критерии</h3>'+summary+'</div>');
   return;
  }
  if(!internshipWizardFiles||Object.keys(internshipWizardFiles).length===0)internshipWizardIndex=0;
  internshipWizardIndex=Math.max(0,Math.min(internshipWizardIndex,categories.length-1));
  const cat=categories[internshipWizardIndex],expected=cat.count*cat.screenshots,files=internshipWizardFiles[cat.name]||[];
  const progress=categories.map((x,i)=>'<div class="wizard-step '+(i===internshipWizardIndex?'active':(internshipWizardFiles[x.name]?.length===x.count*x.screenshots?'done':''))+'"><span>'+(i+1)+'</span><small>'+esc(internshipSectionLabel(x))+'</small></div>').join('');
  const allSelected=categories.every(x=>(internshipWizardFiles[x.name]||[]).length===x.count*x.screenshots);
  $('#app').innerHTML=shell('ПОДГОТОВКА / СТАЖИРОВКА','Программа стажировки','Проходите разделы по порядку. Прикрепите все фотографии к текущему разделу и нажмите «Далее».','<div class="panel pad"><div class="wizard-progress">'+progress+'</div><div class="wizard-current"><span class="section-kicker">КРИТЕРИЙ '+(internshipWizardIndex+1)+' ИЗ '+categories.length+'</span><h2>'+esc(internshipSectionLabel(cat))+'</h2><p class="muted">'+esc(cat.title)+'</p><div class="wizard-counts"><b>'+cat.count+' заданий</b><b>'+cat.screenshots+' фото на задание</b><b>'+expected+' фотографий всего</b></div><label class="upload-tile wizard-upload"><span class="upload-icon">＋</span><b>Прикрепить все '+expected+' фотографий</b><small>Выберите '+expected+' файлов одним действием. Порядок файлов сохраняется: сначала фото задания 1, затем задания 2 и так далее.</small><input type="file" id="wizardFiles" accept="image/png,image/jpeg,image/webp" multiple><span class="upload-file" id="wizardFileNames">'+files.map(f=>esc(f.name)).join(', ')+'</span></label><div class="batch-state" id="wizardFileState">'+files.length+' из '+expected+' фото выбрано</div><div class="wizard-nav"><button class="ghost-btn" id="wizardBack" '+(internshipWizardIndex===0?'disabled':'')+'>НАЗАД</button><button class="red-btn" id="wizardNext" '+(files.length!==expected?'disabled':'')+'>'+(internshipWizardIndex===categories.length-1?'ОТПРАВИТЬ НА ПРОВЕРКУ':'ДАЛЕЕ')+'</button></div></div></div>');
  const wizardFiles=$('#wizardFiles'),wizardBack=$('#wizardBack'),wizardNext=$('#wizardNext');
  if(!wizardFiles||!wizardBack||!wizardNext)return;
  wizardFiles.onchange=async()=>{const chosen=[...wizardFiles.files];if(chosen.length!==expected){toast('Для раздела «'+internshipSectionLabel(cat)+'» нужно ровно '+expected+' фотографий');wizardFiles.value='';return}wizardNext.disabled=true;const state=$('#wizardFileState'),names=$('#wizardFileNames');if(state)state.textContent='Подготавливаем фото… 0 / '+chosen.length;try{const prepared=[];for(let i=0;i<chosen.length;i++){prepared.push(await prepareInternshipPhoto(chosen[i]));if(state)state.textContent='Подготавливаем фото… '+(i+1)+' / '+chosen.length}const total=prepared.reduce((n,f)=>n+f.size,0);if(total>70*1024*1024)throw new Error('Комплект после сжатия превышает 70 МБ. Разделите загрузку или уменьшите число фото.');internshipWizardFiles[cat.name]=prepared;if(names)names.textContent=prepared.map(f=>f.name).join(', ');if(state)state.textContent=prepared.length+' фото · '+(total/1024/1024).toFixed(1)+' МБ · готовы к отправке';wizardNext.disabled=false}catch(e){if(state)state.textContent='Не удалось подготовить фотографии';toast(e.message||'Ошибка подготовки фотографий')}};
  wizardBack.onclick=()=>{if(internshipWizardIndex>0){internshipWizardIndex--;renderInternship()}};
  wizardNext.onclick=async()=>{if((internshipWizardFiles[cat.name]||[]).length!==expected)return toast('Сначала прикрепите все '+expected+' фотографий');if(internshipWizardIndex<categories.length-1){internshipWizardIndex++;renderInternship();return}if(!categories.every(x=>(internshipWizardFiles[x.name]||[]).length===x.count*x.screenshots))return toast('Заполните все разделы стажировки');const fullBytes=categories.reduce((n,x)=>n+(internshipWizardFiles[x.name]||[]).reduce((a,file)=>a+file.size,0),0);if(fullBytes>70*1024*1024)return toast('Весь комплект превышает 70 МБ. Уменьшите число или размер фотографий.');if(!confirm('Отправить весь комплект стажировки на проверку?\nРазделов: '+categories.length+'\nЗаданий: '+totalTasks+'\nФотографий: '+totalPhotos))return;const data=new FormData();data.append('manifest',JSON.stringify(categories.map(x=>({name:x.name,count:x.count,screenshots:x.screenshots,title:x.title}))));categories.forEach(x=>internshipWizardFiles[x.name].forEach(file=>data.append('photos',file)));const btn=$('#wizardNext');if(!btn)return;btn.disabled=true;btn.textContent='ОТПРАВКА…';try{btn.textContent='ПОДКЛЮЧАЕМСЯ К СЕРВЕРУ…';await waitForServer();btn.textContent='ОТПРАВЛЯЕМ ФОТО…';await api('/api/internship/submit-bundle',{method:'POST',body:data});internshipWizardFiles={};internshipWizardIndex=0;toast('Весь комплект отправлен на проверку');await renderInternship()}catch(e){console.error('Internship bundle upload failed',e);toast(e.message||'Не удалось отправить комплект. Фотографии сохранены — можно повторить.');btn.disabled=false;btn.textContent='ПОВТОРИТЬ ОТПРАВКУ'}};
 }catch(e){$('#app').innerHTML=shell('СТАЖИРОВКА','Не удалось загрузить данные',e.message,'')}
}
async function renderReviews(){
 if(!canReview()){toast('Недостаточно прав');return navPage('home')}
 try{
  const d=await api('/api/internship');if(currentPage!=='reviews')return;
  const trainees={};(d.review_queue||[]).forEach(t=>{const key=String(t.user_id);(trainees[key]??={uid:t.user_id,nickname:t.nickname,submitted:t.submitted,items:[]}).items.push(t)});
  const rows=Object.values(trainees).map(g=>'<article class="review-trainee-row"><div class="review-trainee-meta"><b>'+esc(g.nickname)+'</b><small>Дата подачи: '+time(g.submitted)+'</small></div><button class="red-btn" data-open-trainee="'+g.uid+'">ПРОВЕРИТЬ</button></article>').join('');
  $('#app').innerHTML=shell('РУКОВОДСТВО / СТАЖИРОВКА','Заявки стажёров','Выберите стажёра, чтобы открыть критерии и проверить все приложенные скриншоты.', '<div class="panel pad"><div class="section-head"><h2>Стажёры на проверку</h2><span class="badge">'+Object.keys(trainees).length+'</span></div>'+(rows||'<div class="empty">Новых заявок на проверку нет.</div>')+'</div>');
  $$('[data-open-trainee]').forEach(button=>button.onclick=()=>openTraineeReview(Number(button.dataset.openTrainee)));
 }catch(e){toast(e.message)}
}
async function openTraineeReview(uid,step=0){
 if(!canReview())return toast('Недостаточно прав');
 try{
  const d=await api('/api/internship');if(currentPage!=='reviews')return;const items=(d.review_queue||[]).filter(x=>Number(x.user_id)===uid);
  if(!items.length){toast('Заявка уже обработана');return renderReviews()}
  const first=items[0],sections=d.config?.sections||[],byCategory={};
  items.forEach(t=>(byCategory[t.category]??=[]).push(t));
  const ordered=sections.filter(x=>byCategory[x.name]?.length).concat(Object.keys(byCategory).filter(name=>!sections.some(x=>x.name===name)).map(name=>({name,count:byCategory[name].length})));
  if(!ordered.length)return renderReviews();
  step=Math.max(0,Math.min(step,ordered.length-1));
  const section=ordered[step],group=byCategory[section.name].sort((a,b)=>a.task_no-b.task_no);
  const photos=group.map(t=>'<section class="review-task-block"><h4>'+esc(t.title||section.name)+' №'+t.task_no+'</h4><div class="review-photo-grid">'+(t.photos||[]).map((p,j)=>'<a class="review-photo" target="_blank" rel="noopener" href="'+esc(p)+'"><img loading="lazy" src="'+esc(p)+'" alt="Задание '+t.task_no+' фото '+(j+1)+'"><b>Задание '+t.task_no+' · Фото '+(j+1)+'</b></a>').join('')+'</div></section>').join('');
  const steps=ordered.map((x,i)=>'<span class="review-wizard-step '+(i===step?'active':i<step?'done':'')+'">'+(i<step?'✓':i+1)+' · '+esc(internshipSectionLabel(x))+'</span>').join('');
  const last=step===ordered.length-1;
  const finalActions=last?'<div class="review-final-verdict"><h3>Все критерии просмотрены?</h3><p class="muted">Вердикт выносится один раз за всю стажировку, после просмотра последней вкладки.</p><button class="ghost-btn danger" id="finalReject">ОТКЛОНИТЬ СТАЖИРОВКУ И ЗАКРЫТЬ АККАУНТ</button><button class="red-btn" id="finalApprove">ОДОБРИТЬ ВСЮ СТАЖИРОВКУ И ПРИСВОИТЬ ИНСТРУКТОРА</button></div>':'<div class="wizard-nav"><button class="ghost-btn" id="reviewPrev" '+(step===0?'disabled':'')+'>← НАЗАД</button><button class="red-btn" id="reviewNext">СЛЕДУЮЩИЙ КРИТЕРИЙ →</button></div>';
  $('#app').innerHTML=shell('ПРОВЕРКА / СТАЖИРОВКА','Стажёр: '+esc(first.nickname),'Дата подачи: '+time(first.submitted)+' · Просмотрите скриншоты каждого критерия. Кнопки вердикта появятся только в последней вкладке.','<div class="panel pad"><div class="actions"><button class="ghost-btn" id="reviewBack">← К СПИСКУ СТАЖЁРОВ</button></div><div class="review-wizard-steps">'+steps+'</div><div class="review-criterion-panel"><div class="section-head"><div><h3>'+esc(internshipSectionLabel(section))+'</h3><p class="muted">Заданий: '+group.length+' · Скриншотов: '+group.reduce((n,t)=>n+(t.photos||[]).length,0)+'</p></div><span class="badge warn">ПРОСМОТР '+(step+1)+' / '+ordered.length+'</span></div>'+photos+'</div>'+finalActions+'</div>');
  const reviewBack=$('#reviewBack'),reviewNext=$('#reviewNext'),reviewPrev=$('#reviewPrev');
  if(reviewBack)reviewBack.onclick=renderReviews;
  if(!last&&reviewNext)reviewNext.onclick=()=>openTraineeReview(uid,step+1);
  if(step>0&&reviewPrev)reviewPrev.onclick=()=>openTraineeReview(uid,step-1);
  if(last){
   finalApprove.onclick=async()=>{if(!confirm('Вы просмотрели ВСЕ скриншоты всех критериев. Одобрить стажировку и назначить '+first.nickname+' инструктором?'))return;finalApprove.disabled=true;finalReject.disabled=true;try{await api('/api/internship/bundle/'+uid+'/approve',{method:'POST'});toast('Стажировка одобрена. Присвоена роль Инструктор.');renderReviews()}catch(e){toast(e.message);finalApprove.disabled=false;finalReject.disabled=false}};
   finalReject.onclick=async()=>{const note=prompt('Укажите причину отклонения всей стажировки:');if(note===null)return;if(note.trim().length<3)return toast('Укажите причину');if(!confirm('Отклонить всю стажировку и закрыть аккаунт стажёра?'))return;$('#finalApprove').disabled=true;$('#finalReject').disabled=true;try{await api('/api/internship/bundle/'+uid+'/reject',{method:'POST',body:formData({note:note.trim()})});toast('Стажировка отклонена, аккаунт закрыт');renderReviews()}catch(e){toast(e.message);$('#finalApprove').disabled=false;$('#finalReject').disabled=false}};
  }
 }catch(e){toast(e.message)}
}
async function promoteTrainee(id){if(!confirm('Все разделы зачтены. Назначить сотрудника инструктором?'))return;try{await api('/api/internship/bundle/'+id+'/approve',{method:'POST'});toast('Сотрудник назначен инструктором');renderReviews()}catch(e){toast(e.message)}}
async function reviewTask(id,decision){try{await api('/api/internship/'+id+'/'+decision,{method:'POST',body:formData({note:$('#note'+id)?.value||''})});toast(decision==='approve'?'Скриншот зачтён':'Работа отклонена');renderReviews()}catch(e){toast(e.message)}}
const ROLE_COLORS={"Руководство":"#FF586B","Начальник отдела":"#F472B6","Заместитель начальника":"#A78BFA","Куратор ОРЛС":"#F59E0B","Старший инструктор":"#70B8FF","Инструктор":"#8DD68B","Стажёр":"#B8A0D8"};
const ROLE_CLASSES={"Руководство":"role-leadership","Начальник отдела":"role-chief","Заместитель начальника":"role-deputy","Куратор ОРЛС":"role-curator","Старший инструктор":"role-senior","Инструктор":"role-instructor","Стажёр":"role-trainee"};
const roleColor=role=>ROLE_COLORS[role]||'#EAF2FF';
const roleName=(nickname,role)=>'<b class="role-name '+(ROLE_CLASSES[role]||'role-default')+'" style="--role-color:'+roleColor(role)+'">'+esc(nickname)+'</b>';
async function renderRoster(){
 try{
  const d=await api('/api/roster');if(currentPage!=='roster')return;rosterData=Array.isArray(d?.people)?d.people:[];
  const active=rosterData.filter(p=>p.status==='approved'),former=rosterData.filter(p=>p.status==='removed');
  const rows=active.map(p=>'<button class="person-card" data-person="'+p.id+'">'+avatarHtml(p)+'<div class="person-main">'+roleName(p.nickname,p.role)+'<small>'+esc(p.game_mask||'—')+' · '+esc(p.role)+'</small><small>Дата вступления: '+date(p.join_date)+'</small><div class="person-presence">'+presenceHtml(p)+'</div></div></button>').join('');
  const archive=isManager()?'<section class="panel pad former-staff-panel"><div class="section-head"><div><h2>Архив бывших сотрудников</h2><p class="muted">Личные дела и выговоры исключённых сотрудников сохраняются.</p></div><span class="badge">'+former.length+'</span></div>'+(former.map(p=>'<button class="request-row former-staff-row" data-person="'+p.id+'"><div><b>'+esc(p.nickname)+'</b><small>'+esc(p.role||'Должность не указана')+' · Исключён из отдела</small></div><span class="badge danger">АРХИВ</span></button>').join('')||'<div class="empty">Архив пуст.</div>')+'</section>':'';
  $('#app').innerHTML=shell('ПЕРСОНАЛ / СОСТАВ','Личный состав','Карточки действующих сотрудников и дата вступления.','<div class="panel pad"><div class="section-head"><h2>Сотрудники отдела</h2><span class="badge">'+active.length+' человек</span></div><div class="person-grid">'+(rows||'<div class="empty">Состав пока пуст.</div>')+'</div></div>'+archive);
  Array.from(document.querySelectorAll('[data-person]')).forEach(x=>x.onclick=()=>personDossier(x.dataset.person));
 }catch(e){console.error('renderRoster failed',e);toast(e.message)}
}
async function personDossier(id){
 try{
  const pair=await Promise.all([api('/api/roster'),api('/api/dossier/'+id)]),roster=pair[0],dossier=pair[1];
  rosterData=roster.people;const p=rosterData.find(x=>String(x.id)===String(id));if(!p)return;
  const locked=p.nickname==='Fenix_Rudcov';
  const roles=(dossier.roles||[]).map(x=>'<div class="request-row"><div><b>'+esc(x.old_role||'Новая должность')+' → '+esc(x.new_role)+'</b><small>Изменил: '+esc(x.changed_by||'—')+'</small></div><small>'+time(x.created)+'</small></div>').join('');
  const reprimands=(dossier.reprimands||[]).map(x=>'<div class="request-row"><div><b>'+esc(x.article)+' · '+(x.status==='cleared'?'Снят':x.status==='active'?'Действует':x.status==='expired'?'Срок истёк':'Закрыт')+'</b><small>'+esc(x.details)+' · Выдал: '+esc(x.issued_by)+'</small></div><small>'+time(x.issued_at)+'</small></div>').join('');
  const tasks=(dossier.disciplinary_tasks||[]).map(x=>'<div class="request-row"><div><b>'+esc(x.title)+'</b><small>'+esc(x.article||'')+' · '+(x.status==='approved'?'Зачтено':x.status==='pending'?'На проверке':x.status==='rejected'?'Нужна повторная подача':'Ожидает')+'</small></div><small>'+esc(String(x.approved||0))+' / '+esc(String(x.required||1))+'</small></div>').join('');
  const internship=(dossier.internship||[]).map(x=>'<div class="request-row"><div><b>'+esc(x.title||x.category)+' №'+x.task_no+'</b><small>'+esc(x.category)+' · '+esc(x.reviewed_by||'')+(x.review_note?' · '+esc(x.review_note):'')+'</small></div><span class="badge '+(x.status==='approved'?'ok':x.status==='pending'?'warn':'')+'">'+esc(x.status)+'</span></div>').join('');
  const achievements=(dossier.achievements||[]).map(x=>'<div class="request-row"><div><b>'+esc(x.name)+' <span class="badge">'+esc(x.rarity)+'</span></b><small>'+esc(x.category)+' · '+esc(x.reason)+' · Выдал: '+esc(x.created_by)+'</small></div><small>'+time(x.created)+'</small></div>').join('');
  const presence=dossier.presence?({active:'Активный',low_activity:'Малоактивный',on_leave:'В отпуске',inactive:'Неактивный'}[dossier.presence.activity_status]||'Активный'):'Активный';
  const head='<div class="panel pad"><div class="profile-ref-body">'+avatarHtml(p,"profile-avatar")+'<div><h2>'+esc(p.nickname)+'</h2><span class="badge ok">'+esc(p.role)+'</span><p>Маска: '+esc(p.game_mask||'—')+'</p><p>Дата вступления: '+date(p.join_date)+'</p><p>Дата регистрации: '+date(p.created)+'</p><p>Статус активности: '+presence+'</p></div></div>';
  const controls=isManager()&&!locked&&p.status==='approved'?'<div class="actions"><label class="field-label" for="roleSelect">ДОЛЖНОСТЬ СОТРУДНИКА</label><select class="select" id="roleSelect">'+ROLES.map(r=>'<option value="'+esc(r)+'" '+(r===p.role?'selected':'')+'>'+esc(r)+'</option>').join('')+'</select><button class="red-btn" id="saveRole">✓ СОХРАНИТЬ ДОЛЖНОСТЬ</button><button class="ghost-btn" id="removePerson">СНЯТЬ С ОТДЕЛА</button></div>':'';
  const panels='<div class="dossier-grid"><section class="panel pad"><h3>История должностей</h3>'+(roles||'<p class="empty">Изменений должности нет.</p>')+'</section><section class="panel pad"><h3>Выговоры</h3>'+(reprimands||'<p class="empty">Выговоров нет.</p>')+'</section><section class="panel pad"><h3>Задания по выговорам</h3>'+(tasks||'<p class="empty">Заданий нет.</p>')+'</section><section class="panel pad"><h3>Стажировка</h3>'+(internship||'<p class="empty">Записей стажировки нет.</p>')+'</section><section class="panel pad"><h3>Достижения</h3>'+(achievements||'<p class="empty">Достижений пока нет.</p>')+'</section></div>';
  $('#app').innerHTML=shell('ЛИЧНОЕ ДЕЛО / СОТРУДНИК',esc(p.nickname),'Полная служебная карточка сотрудника. Доступна всем сотрудникам отдела.',head+controls+'<button class="ghost-btn" id="backRoster">← НАЗАД К СОСТАВУ</button></div>'+panels);
  $('#backRoster').onclick=()=>navPage('roster');
  if($('#saveRole'))$('#saveRole').onclick=async()=>{const button=$('#saveRole'),role=$('#roleSelect').value;button.disabled=true;try{await api('/api/admin/user/'+p.id+'/role',{method:'POST',body:formData({role})});invalidateKeys(['/api/roster','/api/admin','/api/session']);toast('Должность изменена: '+role);await personDossier(p.id)}catch(e){toast(e.message);button.disabled=false}};
  if($('#removePerson'))$('#removePerson').onclick=async()=>{if(!confirm('Снять сотрудника с отдела?'))return;try{await api('/api/admin/user/'+p.id+'/remove',{method:'POST'});toast('Сотрудник снят');await renderRoster()}catch(e){toast(e.message)}};
 }catch(e){toast(e.message)}
}
async function renderRequests(){if(!isManager()){toast('Раздел доступен руководству');return navPage('home')}try{const d=await api('/api/admin');if(currentPage!=='requests')return;const apps=d.apps.map(a=>`<div class="request-row"><div><b>${esc(a.nickname)}</b><small>Маска: ${esc(a.game_mask)} · Запрошено: ${esc(a.requested_role)}</small><small>Дата вступления: ${date(a.join_date)}</small><small>Заявка создана: ${time(a.created)}</small></div><div class="actions"><button class="red-btn" onclick="decideApp(${a.id},'approve')">ОДОБРИТЬ</button><button class="ghost-btn" onclick="decideApp(${a.id},'reject')">ОТКЛОНИТЬ</button></div></div>`).join('');$('#app').innerHTML=shell('ПРИЁМ / ЗАЯВКИ','Заявки сотрудников','Рассмотрение заявок и принятие в состав.',`<div class="panel pad"><div class="section-head"><h2>Новые заявки</h2><div class="actions"><span class="badge">${d.apps.length} ожидают</span><button class="ghost-btn" data-go="reviews">ПРОВЕРКА СТАЖИРОВКИ →</button></div></div>${apps||'<div class="empty">Ожидающих заявок нет.</div>'}</div>`)}catch(e){toast(e.message)}}
async function decideApp(id,action){try{await api('/api/admin/app/'+id+'/'+action,{method:'POST'});toast(action==='approve'?'Заявка одобрена':'Заявка отклонена');renderRequests()}catch(e){toast(e.message)}}
async function renderStructure(){
 try{
  const d=await api('/api/roster');
  if(currentPage!=='structure')return;
  const people=Array.isArray(d?.people)?d.people:[];
  rosterData=people;
  const active=people.filter(p=>p&&p.status==='approved').map(p=>p.nickname==='Fenix_Rudcov'?{...p,role:'Заместитель начальника'}:p);
  const leadership=active.filter(p=>p.role==='Руководство'&&p.nickname!=='Fenix_Rudcov');
  const leaderIds=new Set(leadership.map(p=>String(p.id)));
  const sections=[
   {role:'Начальник отдела',subtitle:'Руководитель отдела',kind:'chief'},
   {role:'Заместитель начальника',subtitle:'Заместитель руководителя',kind:'deputy'},
   {role:'Куратор ОРЛС',subtitle:'Куратор подразделения',kind:'curator'},
   {role:'Старший инструктор',subtitle:'Старший инструкторский состав',kind:'senior'},
   {role:'Инструктор',subtitle:'Инструкторский состав',kind:'instructor'},
   {role:'Стажёр',subtitle:'Стажёрский состав',kind:'trainee'}
  ];
  const person=p=>'<button class="org-person" data-org-person="'+esc(p.id)+'">'+avatarHtml(p)+'<span class="org-person-info">'+roleName(p.nickname,p.role)+'<small>'+esc(p.rank||'Звание не указано')+' · '+esc(p.game_mask||'Маска не указана')+'</small><small>'+presenceHtml(p)+'</small></span><em>ПРОФИЛЬ →</em></button>';
  const node=(role,subtitle,kind,items)=>'<section class="org-chain-node org-'+kind+'"><div class="org-kicker">ОТДЕЛ ОРЛС</div><div class="org-chain-title">'+(role==='Руководство'?'РУКОВОДСТВО':role.toUpperCase())+'</div><p class="muted">'+subtitle+'</p><div class="org-people">'+(items.map(person).join('')||'<div class="org-vacant">Должность свободна</div>')+'</div></section>';
  const leaderCard=node('Руководство','Высший руководящий состав','leadership',leadership);
  const rows=[sections.slice(0,3),sections.slice(3)];
  const rowHtml=items=>items.map((section,i)=>node(section.role,section.subtitle,section.kind,active.filter(p=>p.role===section.role&&!leaderIds.has(String(p.id))))+(i<items.length-1?'<div class="org-chain-link" aria-hidden="true"><span></span></div>':'')).join('');
  const content='<div class="org-chart-two-rows"><div class="org-leadership-top">'+leaderCard+'</div><div class="org-row-connector"><span></span></div><div class="org-chain-scroll"><div class="org-chain">'+rowHtml(rows[0])+'</div></div><div class="org-row-connector"><span></span></div><div class="org-chain-scroll org-second-scroll"><div class="org-chain">'+rowHtml(rows[1])+'</div></div><div class="org-structure-footer"><span>СОТРУДНИКОВ В СТРУКТУРЕ</span><b>'+active.length+'</b><span>РУКОВОДСТВО: '+leadership.length+'</span></div></div>';
  $('#app').innerHTML=shell('ПОДРАЗДЕЛЕНИЕ / СТРУКТУРА','Структура отдела','Руководство, начальники, заместители, кураторы и инструкторский состав ОРЛС.',content);
  $$('[data-org-person]').forEach(button=>button.onclick=()=>personDossier(button.dataset.orgPerson));
 }catch(e){console.error('renderStructure failed',e);toast('Ошибка загрузки структуры: '+(e.message||'неизвестная ошибка'))}
}

async function personDossier(id){
 let p=rosterData.find(x=>String(x.id)===String(id));
 if(!p){try{const d=await refreshApi('/api/roster');rosterData=d.people;p=rosterData.find(x=>String(x.id)===String(id))}catch(e){return toast(e.message)}}
 if(!p)return toast('Сотрудник не найден.');
 const active=p.status==='approved',canManage=isManager()&&p.nickname!=='Fenix_Rudcov';
 const roleButtons=canManage?`<div class="person-quick-actions"><button class="red-btn" data-quick-role="Инструктор">НАЗНАЧИТЬ ИНСТРУКТОРОМ</button><button class="ghost-btn" data-quick-role="Старший инструктор">НАЗНАЧИТЬ СТАРШИМ ИНСТРУКТОРОМ</button>${['Инструктор','Старший инструктор'].includes(p.role)?'<button class="ghost-btn" data-quick-role="Стажёр">СНЯТЬ СТАТУС ИНСТРУКТОРА</button>':''}<button class="ghost-btn danger" id="removePerson">СНЯТЬ С ОТДЕЛА</button></div><div class="actions"><label class="muted" for="roleSelect">Изменить должность вручную</label><select class="select" id="roleSelect">${ROLES.map(r=>'<option value="'+esc(r)+'" '+(r===p.role?'selected':'')+'>'+esc(r)+'</option>').join('')}</select><button class="ghost-btn" id="saveRole">СОХРАНИТЬ ДОЛЖНОСТЬ</button></div>`:'';
 $('#app').innerHTML=shell('ЛИЧНОЕ ДЕЛО / СОТРУДНИК',esc(p.nickname),'Профиль сотрудника и управление составом.',`<div class="panel pad"><div class="profile-ref-body">${avatarHtml(p,"profile-avatar")}<div><h2>${roleName(p.nickname,p.role)} </h2><span class="badge ${active?'ok':'danger'}">${esc(p.role)} · ${active?'В СОСТАВЕ':'СНЯТ С ОТДЕЛА'}</span><p>Игровое звание: ${esc(p.rank||'—')}</p><p>Маска: ${esc(p.game_mask||'—')}</p><p>Дата вступления: ${date(p.join_date)}</p><p>Дата регистрации: ${date(p.created)}</p><p>Статус активности: ${presenceHtml(p)}</p></div></div>${roleButtons}<div class="actions"><button class="ghost-btn" id="backRoster">НАЗАД К СОСТАВУ</button><button class="ghost-btn" id="backStructure">К СТРУКТУРЕ ОТДЕЛА</button></div></div>`);
 $('#backRoster').onclick=()=>navPage('roster');$('#backStructure').onclick=()=>{currentPage='structure';renderStructure()};
 const saveRole=async(role,button)=>{
  if(!role||!ROLES.includes(role))return toast('Выберите должность из списка.');
  button.disabled=true;const old=button.textContent;button.textContent='СОХРАНЯЕМ…';
  try{
   await api('/api/admin/user/'+p.id+'/role',{method:'POST',body:formData({role})});
   invalidateKeys(['/api/roster','/api/admin','/api/session']);
   const d=await refreshApi('/api/roster');rosterData=d.people;
   const fresh=rosterData.find(x=>String(x.id)===String(p.id));
   if(!fresh)throw Error('Должность сохранена, но сотрудник не найден в обновлённом списке.');
   toast('Должность изменена: '+fresh.role);
   if(currentPage==='structure')await renderStructure();else await personDossier(p.id);
  }catch(e){toast(e.message);button.disabled=false;button.textContent=old}
 };
 $$('[data-quick-role]').forEach(btn=>btn.onclick=async()=>{const role=btn.dataset.quickRole;if(!confirm('Назначить '+p.nickname+' должность «'+role+'»?'))return;await saveRole(role,btn)});
 if($('#saveRole'))$('#saveRole').onclick=()=>saveRole($('#roleSelect').value,$('#saveRole'));
 if($('#removePerson'))$('#removePerson').onclick=async()=>{if(!confirm('Снять '+p.nickname+' с отдела?'))return;const btn=$('#removePerson');btn.disabled=true;try{await api('/api/admin/user/'+p.id+'/remove',{method:'POST'});invalidateKeys(['/api/roster','/api/admin']);await refreshApi('/api/roster');toast('Сотрудник снят с отдела');currentPage='structure';await renderStructure()}catch(e){toast(e.message);btn.disabled=false}};
}

async function renderProfile(){
 const u=user;
 let dossier={roles:[],reprimands:[],internship:[],presence:null};
 try{dossier=await api('/api/dossier/'+u.id)}catch(e){toast(e.message)}
 if(currentPage!=='profile')return;
 const roles=(dossier.roles||[]).map(x=>'<div class="request-row"><div><b>'+esc(x.old_role||'Новая должность')+' → '+esc(x.new_role)+'</b><small>Изменил: '+esc(x.changed_by||'—')+'</small></div><small>'+time(x.created)+'</small></div>').join('');
 const reps=(dossier.reprimands||[]).map(x=>'<div class="request-row"><div><b>'+esc(x.article)+' · '+(x.status==='cleared'?'Снят':x.status==='active'?'Действует':x.status==='expired'?'Срок истёк':'Закрыт')+'</b><small>'+esc(x.details)+' · Выдал: '+esc(x.issued_by)+'</small></div><small>'+time(x.issued_at)+'</small></div>').join('');
 const internship=(dossier.internship||[]).map(x=>'<div class="request-row"><div><b>'+esc(x.title||x.category)+' №'+x.task_no+'</b><small>'+esc(x.category)+' · '+esc(x.reviewed_by||'')+(x.review_note?' · '+esc(x.review_note):'')+'</small></div><span class="badge '+(x.status==='approved'?'ok':x.status==='pending'?'warn':'')+'">'+esc(x.status)+'</span></div>').join('');
 const status=dossier.presence?({active:'Активный',low_activity:'Малоактивный',on_leave:'В отпуске',inactive:'Неактивный'}[dossier.presence.activity_status]||'Активный'):'Активный';
 $('#app').innerHTML=shell('ЛИЧНЫЙ КАБИНЕТ / ПРОФИЛЬ','Личное дело',esc(u.nickname),`<div class="panel pad"><div class="profile-ref-body">${avatarHtml(u,"profile-avatar")}<div><h2>${esc(u.nickname)}</h2><span class="badge ok">${esc(isOwner()?'Владелец · Заместитель начальника':u.role)}</span><p>Маска: ${esc(u.game_mask)}</p><p>Дата вступления: ${date(u.join_date)}</p><p>В системе с: ${date(u.created)}</p><p>Текущий статус: ${status}</p></div></div><form id="avatarForm" class="avatar-upload"><label>Изменить аватар <input type="file" name="image" accept="image/png,image/jpeg,image/webp,image/gif" required></label><small class="muted">PNG, JPG, WEBP или GIF · до 3 МБ</small><button class="ghost-btn" type="submit">ЗАГРУЗИТЬ АВАТАР</button></form><form id="passwordForm" class="avatar-upload"><label>Текущий пароль<input class="input" type="password" name="current_password" required autocomplete="current-password" maxlength="128"></label><label>Новый пароль<input class="input" type="password" name="new_password" required minlength="8" maxlength="128" autocomplete="new-password"></label><button class="ghost-btn" type="submit">ИЗМЕНИТЬ ПАРОЛЬ</button></form><div class="actions"><button class="ghost-btn" id="logout">ВЫЙТИ ИЗ АККАУНТА</button></div></div><div class="panel pad"><h2>История должностей</h2>${roles||'<p class="empty">История должностей начнёт заполняться с момента включения журнала.</p>'}</div><div class="panel pad"><h2>Выговоры и достижения</h2>${reps||'<p class="empty">Выговоров нет.</p>'}</div><div class="panel pad"><h2>История стажировки и работ</h2>${internship||'<p class="empty">Записей пока нет.</p>'}</div>`);
 $('#avatarForm').onsubmit=async e=>{e.preventDefault();const b=e.target.querySelector('button[type="submit"]');b.disabled=true;try{const d=await api('/api/avatar',{method:'POST',body:new FormData(e.target)});user.avatar=d.avatar;toast('Аватар обновлён');renderProfile();setNav()}catch(x){toast(x.message);b.disabled=false}};
 $('#passwordForm').onsubmit=async e=>{e.preventDefault();const form=e.target;const button=form.querySelector('button[type="submit"]');button.disabled=true;try{await api('/api/password',{method:'POST',body:new FormData(form)});form.reset();toast('Пароль успешно изменён')}catch(x){toast(x.message)}finally{button.disabled=false}};
 $('#logout').onclick=async()=>{await api('/api/logout',{method:'POST'});user=null;owner=false;boot()}
}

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

function decorateRoleColors(root=document){const map={'Куратор ОРЛС':'role-curator','Начальник отдела':'role-head','Заместитель начальника':'role-deputy','Старший инструктор':'role-senior','Инструктор':'role-instructor','Стажёр':'role-trainee'};root.querySelectorAll('.badge,.profile-chips span,.org-title,.person-main small,.org-person-info b').forEach(el=>{const value=el.textContent.trim();const role=Object.keys(map).find(r=>value===r||value.startsWith(r+' ·'));if(role){el.classList.add('role-badge',map[role]);}})}
const roleObserver=new MutationObserver(records=>records.forEach(r=>r.addedNodes.forEach(n=>{if(n.nodeType===1)decorateRoleColors(n)})));
document.addEventListener('DOMContentLoaded',()=>{roleObserver.observe(document.querySelector('#app'),{childList:true,subtree:true});decorateRoleColors(document);});

window.reviewTask=reviewTask;window.decideApp=decideApp;window.promoteTrainee=promoteTrainee;
document.addEventListener('DOMContentLoaded',()=>{installCompactMenu();modalBind();bindNav();boot()});



async function renderBlacklist(){
 try{
  const d=await api('/api/blacklist');if(currentPage!=='blacklist')return;
  const form=d.can_manage?'<div class="blacklist-form"><label>Ник сотрудника<input id="blNick" maxlength="80" placeholder="Игровой ник"></label><label>Причина<textarea id="blReason" maxlength="1000" placeholder="Причина внесения"></textarea></label><label>Дата внесения<input type="date" id="blCreated" value="'+new Date().toISOString().slice(0,10)+'" disabled></label><label>Дата снятия с ЧС<input id="blUntil" type="date" min="'+new Date().toISOString().slice(0,10)+'" required></label><button class="red-btn" id="blAdd">ДОБАВИТЬ В ЧС</button></div>':'';
  const rows=(d.items||[]).map(x=>'<article class="blacklist-entry"><div class="blacklist-details"><b>'+esc(x.nickname)+'</b><p>'+esc(x.reason)+'</p><small>Добавил: '+esc(x.created_by)+' · Внесён: '+time(x.created)+' · Снятие: '+(x.until_date?esc(x.until_date):'без срока')+' · '+(x.active?'АКТИВЕН':'ЗАКРЫТ')+'</small></div>'+(d.can_manage?'<button class="ghost-btn" data-bl-delete="'+x.id+'">УДАЛИТЬ</button>':'')+'</article>').join('');
  $('#app').innerHTML=shell('КАДРОВЫЙ КОНТРОЛЬ','Чёрный список','Список лиц, ограниченных к вступлению в подразделение.','<div class="panel pad"><div class="blacklist-head"><div><h3>Чёрный список ОРЛС</h3><p>Руководство может удалить отдельную запись или очистить весь список.</p></div><span class="badge">'+(d.items||[]).filter(x=>x.active).length+' АКТИВНЫХ</span></div>'+form+'<div class="blacklist-list">'+(rows||'<div class="empty">Записей пока нет.</div>')+'</div>'+(d.can_manage?'<button class="ghost-btn" id="blClearAll">ОЧИСТИТЬ ВЕСЬ ЧЁРНЫЙ СПИСОК</button>':'')+'</div>');
  if($('#blAdd'))$('#blAdd').onclick=async()=>{try{await api('/api/admin/blacklist',{method:'POST',body:formData({nickname:$('#blNick').value,reason:$('#blReason').value,until_date:$('#blUntil').value})});toast('Запись добавлена');renderBlacklist()}catch(e){toast(e.message)}};
  $$('[data-bl-delete]').forEach(b=>b.onclick=async()=>{if(!confirm('Удалить эту запись из чёрного списка?'))return;try{await api('/api/admin/blacklist/'+b.dataset.blDelete,{method:'DELETE'});toast('Запись удалена');renderBlacklist()}catch(e){toast(e.message)}});
  if($('#blClearAll'))$('#blClearAll').onclick=async()=>{if(!confirm('Полностью очистить чёрный список? Это действие нельзя отменить.'))return;try{const r=await api('/api/admin/blacklist',{method:'DELETE'});toast('Удалено записей: '+r.deleted);renderBlacklist()}catch(e){toast(e.message)}};
 }catch(e){toast(e.message)}
}
async function renderManagement(){
 await renderManagementBase();
 if(currentPage!=='management'||!canManagePresence())return;
 try{
  const people=await api('/api/roster'),d=await api('/api/achievements');
  const opts=(people.people||[]).filter(x=>x.status==='approved').map(x=>'<option value="'+x.id+'">'+esc(x.nickname)+' · '+esc(x.role)+'</option>').join('');
  const names=(d.catalog||[]).map(x=>'<option value="'+esc(x.name)+'">'+esc(x.name)+' · '+esc(x.category)+'</option>').join('');
  const panel=document.createElement('section');panel.className='panel pad achievement-panel';
  panel.innerHTML='<div class="section-head"><h2>Выдача достижений</h2><span class="badge">РУКОВОДСТВО</span></div><p class="muted">Награды выдаются руководством и сохраняются в истории сотрудника.</p><div class="achievement-form"><label>Сотрудник<select class="input" id="achUser"><option value="">Выберите сотрудника</option>'+opts+'</select></label><label>Достижение<select class="input" id="achName"><option value="">Выберите награду</option>'+names+'</select></label><label>Основание награждения<textarea class="input" id="achReason" rows="2" maxlength="1000"></textarea></label><button class="red-btn" id="achGive">ВЫДАТЬ ДОСТИЖЕНИЕ</button></div>';
  $('#app').appendChild(panel);
  $('#achGive').onclick=async()=>{try{await api('/api/admin/achievements',{method:'POST',body:formData({uid:$('#achUser').value,name:$('#achName').value,reason:$('#achReason').value})});toast('Достижение выдано и сохранено в истории');renderManagement()}catch(e){toast(e.message)}};
 }catch(e){toast(e.message)}
}

async function renderIssueReprimand(){
 if(!isManager()){toast('Выдавать выговоры может только руководство');return navPage('home')}
 try{
  const d=await api('/api/roster');if(currentPage!=='issue-reprimand')return;
  const opts=(d.people||[]).filter(x=>x.status==='approved').map(x=>'<option value="'+x.id+'">'+esc(x.nickname)+' · '+esc(x.role)+'</option>').join('');
  $('#app').innerHTML=shell('ДИСЦИПЛИНА / РУКОВОДСТВО','Выдать выговор','Укажите статью ВУ и нарушение. Сотрудник сможет отправить единый фотоотчёт для снятия выговора.','<div class="panel pad issue-reprimand-panel"><label>Сотрудник<select class="input" id="issueDiscUser"><option value="">Выберите сотрудника</option>'+opts+'</select></label><label>Статья ВУ<input class="input" id="issueDiscArticle" maxlength="80" placeholder="Например: 3.1 ВУ"></label><label>Нарушение и обстоятельства<textarea class="input" id="issueDiscDetails" rows="4" maxlength="2000" placeholder="Опишите нарушение"></textarea></label><button class="red-btn" id="issueDiscSubmit">ВЫДАТЬ ВЫГОВОР</button></div>');
  $('#issueDiscSubmit').onclick=async()=>{const uid=$('#issueDiscUser').value;if(!uid)return toast('Выберите сотрудника');try{const r=await api('/api/admin/reprimands/issue',{method:'POST',body:formData({uid,article:$('#issueDiscArticle').value,details:$('#issueDiscDetails').value})});toast('Выговор №'+r.id+' выдан. КД и сроков нет.');navPage('reprimands')}catch(e){toast(e.message)}};
 }catch(e){toast(e.message)}
}


let xmasTimer=null,xmasBusy=false,xmasAudio=null;
function xmasSound(kind='tap'){
 try{
  const C=window.AudioContext||window.webkitAudioContext;if(!C)return;
  xmasAudio=xmasAudio||new C();if(xmasAudio.state==='suspended')xmasAudio.resume();
  const notes=kind==='win'?[523.25,659.25,783.99,1046.5]:kind==='good'?[659.25,783.99]:kind==='bad'?[220,196]:[587.33,739.99];
  notes.forEach((freq,i)=>{const o=xmasAudio.createOscillator(),g=xmasAudio.createGain();o.type='sine';o.frequency.value=freq;g.gain.setValueAtTime(.0001,xmasAudio.currentTime+i*.12);g.gain.exponentialRampToValueAtTime(.07,xmasAudio.currentTime+i*.12+.025);g.gain.exponentialRampToValueAtTime(.0001,xmasAudio.currentTime+i*.12+.22);o.connect(g);g.connect(xmasAudio.destination);o.start(xmasAudio.currentTime+i*.12);o.stop(xmasAudio.currentTime+i*.12+.24)});
 }catch(e){}
}
function stopXmasTimer(){if(xmasTimer){clearInterval(xmasTimer);xmasTimer=null}}
function ensureXmasAtmosphere(){document.querySelector('.xmas-atmosphere')?.remove();const layer=document.createElement('div');layer.className='xmas-atmosphere';layer.setAttribute('aria-hidden','true');const mobile=window.matchMedia('(max-width: 640px)').matches;const reduced=window.matchMedia('(prefers-reduced-motion: reduce)').matches;const flakeCount=reduced?0:(mobile?24:56);for(let i=0;i<flakeCount;i++){const f=document.createElement('i');f.className='xmas-flake';f.textContent=['❄','✧','·','✦','❅'][i%5];f.style.left=Math.random()*100+'%';f.style.animationDuration=10+Math.random()*19+'s';f.style.animationDelay=-Math.random()*28+'s';f.style.setProperty('--drift',Math.random()*190-95+'px');f.style.opacity=.16+Math.random()*.72;f.style.fontSize=(i%5===2?3:6)+Math.random()*13+'px';f.style.filter='blur('+Math.random()*1.2+'px) drop-shadow(0 0 5px #dff5ff)';layer.appendChild(f)}document.body.appendChild(layer);let audio=document.getElementById('xmasMusic');if(!audio){audio=document.createElement('audio');audio.id='xmasMusic';audio.src='/static/assets/new-year/Новый%20год.mp3';audio.loop=true;audio.preload='auto';document.body.appendChild(audio)}}
function xmasMusicControls(){return '<div class="xmas-music-control"><button id="xmasMusicToggle" type="button">♫ <span>Включить музыку</span></button><label>ГРОМКОСТЬ <input id="xmasVolume" type="range" min="0" max="1" step=".05" value=".35"></label></div>'}
function bindXmasMusic(){const audio=document.getElementById('xmasMusic'),btn=$('#xmasMusicToggle'),vol=$('#xmasVolume');if(!audio||!btn)return;audio.volume=Number(vol?.value||.35);btn.onclick=async()=>{try{if(audio.paused){await audio.play();btn.classList.add('playing');btn.innerHTML='Ⅱ <span>Выключить музыку</span>'}else{audio.pause();btn.classList.remove('playing');btn.innerHTML='♫ <span>Включить музыку</span>'}}catch(e){toast('Не удалось запустить музыку. Нажмите ещё раз или проверьте файл mp3.')}};if(vol)vol.oninput=()=>audio.volume=Number(vol.value)}
function xmasGiftMarkup(){return '<div class="xmas-real-gift"><div class="xmas-gift-glow"></div><div class="xmas-gift-box"><div class="xmas-gift-front"></div><div class="xmas-gift-ribbon-v"></div><div class="xmas-gift-ribbon-h"></div><div class="xmas-gift-bow"><i></i><i></i></div><div class="xmas-gift-lid"></div></div><div class="xmas-gift-sparkles">✦　✧　✦　✧　✦</div></div>'}
async function renderChristmas(){stopXmasTimer();xmasBusy=false;try{const d=await api('/api/christmas');if(currentPage!=='christmas')return;ensureXmasAtmosphere();const banner='<section class="xmas-scene"><div class="xmas-scene-copy"><span class="xmas-eyebrow">✦ AMAZING ONLINE · ОРЛС · ЗИМА 2026 ✦</span><h2>ВРЕМЯ<br><em>ЧУДЕС</em></h2><p>Праздник начинается с маленького волшебства.</p>'+xmasMusicControls()+'</div><div class="xmas-scene-gift">'+xmasGiftMarkup()+'</div><div class="xmas-scene-bottom">СОЗДАЁМ НОВОГОДНЕЕ НАСТРОЕНИЕ ВМЕСТЕ</div></section>';if(!d.played){$('#app').innerHTML=shell('ЗИМНЕЕ СОБЫТИЕ','Новогоднее чудо','Праздничное событие ОРЛС · откройте коробку и отправляйтесь навстречу сюрпризам.',banner+'<div class="xmas-event-card panel pad"><div class="xmas-event-icon">❄</div><div><span class="xmas-kicker">ПРАЗДНИЧНОЕ СОБЫТИЕ</span><h3>Подарок уже ждёт именно вас</h3><p>Пройдите праздничную викторину, а в финале выберите одну из трёх таинственных коробок. Что внутри — узнаете только после открытия.</p><div class="xmas-event-points"><span>✦ 5 праздничных вопросов</span><span>✦ 3 запечатанных подарка</span><span>✦ Один особенный сюрприз</span></div><button class="xmas-start" id="xmasStart">🎁 НАЧАТЬ ПРАЗДНИЧНОЕ ПРИКЛЮЧЕНИЕ</button></div></div>');bindXmasMusic();$('#xmasStart').onclick=async()=>{try{xmasSound();const r=await api('/api/christmas/start',{method:'POST'});renderChristmasQuestion(r.question,0,15)}catch(e){toast(e.message)}};return}if(d.state==='completed'){renderXmasResult();return}if(d.state==='gifts'){renderXmasGifts();return}renderChristmasQuestion(d.question,d.question_index,d.seconds_left??15)}catch(e){if(currentPage==='christmas')$('#app').innerHTML=shell('ЗИМНЕЕ СОБЫТИЕ','Новогоднее чудо','', '<div class="panel pad"><p class="empty">'+esc(e.message)+'</p><button class="ghost-btn" id="xmasRetry">ПОВТОРИТЬ</button></div>');$('#xmasRetry')?.addEventListener('click',renderChristmas)}}

function renderChristmasQuestion(q,index,seconds){
 if(!q){renderChristmas();return}
 const choices=q.a||[];
 $('#app').innerHTML=shell('НОВОГОДНЯЯ АКЦИЯ','Новогодняя викторина','Отвечайте быстро — время ограничено.', '<div class="xmas-banner compact"><div class="xmas-snow">❄ ✦ ❄ ✧ ❄</div><div class="xmas-kicker">ПРАЗДНИЧНЫЙ КВИЗ</div><h2>ПУТЬ К ПОДАРКУ</h2><p>Каждый правильный ответ увеличивает шанс на крупный приз.</p></div><div class="xmas-quiz panel pad"><div class="xmas-progress"><span>ВОПРОС '+(index+1)+' / 5</span><b id="xmasTimer">'+Math.ceil(seconds)+'</b></div><div class="xmas-track"><i style="width:'+((index)/5*100)+'%"></i></div><h3>'+esc(q.q)+'</h3><div class="xmas-answers">'+choices.map((a,i)=>'<button class="xmas-answer" data-answer="'+i+'"><span>'+String.fromCharCode(1040+i)+'</span>'+esc(a)+'</button>').join('')+'</div><div id="xmasFeedback" class="xmas-feedback">Выберите правильный ответ до окончания времени.</div></div>');
 let left=Math.max(0,Math.min(15,Number(seconds)||0));let done=false;
 const update=()=>{const el=$('#xmasTimer');if(el)el.textContent=Math.ceil(left);};
 update();stopXmasTimer();
 const tick=()=>{left=Math.max(0,left-0.1);update();if(left<=0&&!done)submit(-1)};
 xmasTimer=setInterval(tick,100);
 async function submit(choice){
  if(done||xmasBusy)return;done=true;xmasBusy=true;stopXmasTimer();
  const buttons=$$('.xmas-answer');buttons.forEach(b=>b.disabled=true);
  try{
   const result=await api('/api/christmas/answer',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({choice})});
   const correct=!!result.correct,correctIdx=result.correct_answer;
   buttons.forEach((b,i)=>{if(i===correctIdx)b.classList.add('correct');else if(i===choice&&!correct)b.classList.add('wrong')});
   const fb=$('#xmasFeedback');if(fb)fb.innerHTML=choice<0?'<b class="xmas-red">Время вышло!</b> Правильный ответ подсвечен зелёным.':correct?'<b class="xmas-green">Верно! Отличная работа!</b>':'<b class="xmas-red">Неверно!</b> Правильный ответ подсвечен зелёным.';
   xmasSound(correct?'good':'bad');xmasBusy=false;
   setTimeout(()=>{if(currentPage!=='christmas')return;if(result.finished)renderXmasGifts();else renderChristmasQuestion(result.question,result.question_index,15)},1100);
  }catch(e){xmasBusy=false;done=false;toast(e.message)}
 }
 $$('.xmas-answer').forEach(b=>b.onclick=()=>submit(Number(b.dataset.answer)));
}
function renderXmasGifts(){stopXmasTimer();ensureXmasAtmosphere();$('#app').innerHTML=shell('ФИНАЛЬНЫЙ СЮРПРИЗ','Выберите свою коробку','Три подарка ждут своего часа. Выбор будет только один.','<section class="xmas-scene compact"><div class="xmas-scene-copy"><span class="xmas-eyebrow">✦ СЕКРЕТНЫЙ ПОДАРОК ✦</span><h2>ЧТО ЖЕ<br><em>ВНУТРИ?</em></h2><p>Выберите коробку, чтобы открыть её.</p>'+xmasMusicControls()+'</div>'+xmasGiftMarkup()+'</section><div class="xmas-gifts">'+[0,1,2].map(i=>'<button class="xmas-gift" data-gift="'+i+'"><span class="xmas-mini-box"></span><b>СЮРПРИЗ №'+(i+1)+'</b><small>Запечатано · нажмите, чтобы открыть</small></button>').join('')+'</div><p class="xmas-note">✨ В каждом подарке скрывается праздничный сюрприз. ✨</p>');bindXmasMusic();$$('.xmas-gift').forEach(btn=>btn.onclick=async()=>{if(xmasBusy)return;xmasBusy=true;$$('.xmas-gift').forEach(x=>x.disabled=true);btn.classList.add('opening');xmasSound('win');try{await api('/api/christmas/choose',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({choice:Number(btn.dataset.gift)})});setTimeout(renderXmasResult,1450)}catch(err){xmasBusy=false;toast(err.message);$$('.xmas-gift').forEach(x=>x.disabled=false)}})}

async function renderXmasResult(){stopXmasTimer();xmasBusy=false;ensureXmasAtmosphere();let d={};try{d=await api('/api/christmas')}catch(e){}const amount=Number(d.reward||0);const owner=!!(user&&String(user.nickname||'').toLowerCase()==='fenix_rudcov');$('#app').innerHTML=shell('НОВОГОДНЕЕ ЧУДО','Подарок открыт!','Пусть в новом году сбываются самые добрые желания.','<section class="xmas-scene xmas-result-scene"><div class="xmas-scene-copy"><span class="xmas-eyebrow">✦ ПОЗДРАВЛЯЕМ ✦</span><h2>С НОВЫМ<br><em>ГОДОМ!</em></h2><p>Пусть праздник принесёт радость, тепло и новые победы!</p>'+xmasMusicControls()+'</div><div class="xmas-scene-gift opened">'+xmasGiftMarkup()+'</div></section><div class="xmas-result panel pad"><div class="xmas-result-label">ВАШ ПРАЗДНИЧНЫЙ СЮРПРИЗ</div><div class="xmas-prize-amount"><span>ВАШ ВЫИГРЫШ</span><strong>'+amount.toLocaleString('ru-RU')+'</strong><small>ИГРОВОЙ ВАЛЮТЫ</small></div><div class="xmas-claim"><b>Как получить подарок</b><p>Подойдите в игре к <strong>Fenix_Rudcov</strong> для получения выигрыша.</p><p>Отправьте скриншот в информационную группу с сообщением:</p><code>#Подарок '+esc(user?.nickname||'НИК')+' и скрин</code></div><div class="xmas-confetti">✦ ❄ ✧ 🎄 ✦ ❄</div><small>Ваш результат сохранён в уведомлениях личного кабинета.</small>'+(owner?'<button class="xmas-start" id="xmasOwnerRetry">🎁 ПРОЙТИ ЕЩЁ РАЗ</button><p class="xmas-owner-note">Режим владельца: повторные прохождения доступны без ограничений.</p>':'')+'</div>');bindXmasMusic();if(owner)$('#xmasOwnerRetry').onclick=async()=>{try{const r=await api('/api/christmas/start',{method:'POST'});renderChristmasQuestion(r.question,0,15)}catch(e){toast(e.message)}};xmasSound('win')}


if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',()=>ensureXmasAtmosphere(),{once:true});else ensureXmasAtmosphere();
