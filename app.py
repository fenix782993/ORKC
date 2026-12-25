import os,sqlite3,hashlib,secrets,hmac,json,logging,base64,zlib,asyncio,time
from pathlib import Path
from datetime import datetime,timezone
import requests
import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from psycopg.errors import UniqueViolation
from fastapi import FastAPI,Request,Form,UploadFile,File,HTTPException
from fastapi.responses import HTMLResponse, FileResponse, Response, StreamingResponse
from starlette.middleware.sessions import SessionMiddleware
from starlette.concurrency import run_in_threadpool
from starlette.staticfiles import StaticFiles
logging.basicConfig(level=logging.INFO); log=logging.getLogger("orls")
ROOT=Path(__file__).parent; STATIC=ROOT/"static"; UPLOADS=Path(os.getenv("UPLOAD_DIR",str(ROOT/"data"/"uploads")))
STATIC.mkdir(exist_ok=True); UPLOADS.mkdir(parents=True,exist_ok=True)
DATABASE_URL=os.getenv("DATABASE_URL","").strip(); DB=os.getenv("DB_PATH",str(ROOT/"orls.db")); OWNER="Fenix_Rudcov"
PG_POOL=ConnectionPool(DATABASE_URL,min_size=1,max_size=10,timeout=8,kwargs={"row_factory":dict_row,"prepare_threshold":None}) if DATABASE_URL else None
ROLES=["Стажёр","Инструктор","Старший инструктор","Заместитель начальника","Начальник отдела","Руководство","Куратор ОРЛС"]
DEFAULT_TASK_SECTIONS=[{"name":"Экзамены","title":"Провести базовый экзамен","count":5,"screenshots":2},{"name":"Лекции","title":"Провести лекцию для рядового состава","count":3,"screenshots":2},{"name":"Практики задержания","title":"Провести практику задержания","count":2,"screenshots":2}]
def program_config():
 with connect() as c:r=c.execute("SELECT criteria FROM program_config WHERE id=1").fetchone()
 try:
  raw=json.loads(r["criteria"]) if r and r["criteria"] else {}
  sections=raw.get("sections") if isinstance(raw,dict) else None
  if isinstance(sections,list) and sections:
   valid=[]
   for item in sections:
    if not isinstance(item,dict):continue
    name=str(item.get("name","")).strip()[:60];title=str(item.get("title","")).strip()[:180]
    try:count=max(1,min(30,int(item.get("count",1))));shots=max(1,min(10,int(item.get("screenshots",2))))
    except (TypeError,ValueError):continue
    if name and title:valid.append({"name":name,"title":title,"count":count,"screenshots":shots})
   if valid:return {"sections":valid}
 except Exception:pass
 return {"sections":DEFAULT_TASK_SECTIONS.copy()}
TOKEN=os.getenv("VK_GROUP_TOKEN",""); PEER=os.getenv("VK_PEER_ID",""); VK_CONFIRM=os.getenv("VK_CONFIRMATION_CODE",""); VK_SECRET=os.getenv("VK_SECRET","")
VK_ADMIN_IDS={x.strip() for x in os.getenv("VK_ADMIN_IDS","").split(",") if x.strip()}

DEFAULT_HANDBOOK = "{\"Базовый экзамен\":\"Рекомендуемые вопросы для сдачи базового экзамена.\n\nПравила принятия Б/Э для ОРЛС:\n1. Запрещено давать поблажки рядовым: подсказывать, пропускать вопросы и т. д.\n2. На полный и чёткий ответ даётся 1 минута. Ответ дольше минуты засчитывается как ошибка.\n3. Если рядовой покидает область — Б/Э не сдан.\n4. Обязательно задать все вопросы ниже.\n5. БЭ проводится не менее 7 минут.\n\nВОПРОСЫ И ОТВЕТЫ\n1. Как вы будете представляться гражданскому лицу в качестве младшего сержанта ОБ ППСП?\n2. Как вы подойдёте к товарищу Генерал-Майору для получения нового комплекта погон?\n3. Если при личном досмотре найдено 4 грамма мятной пудры, к какой мере ответственности привлечёте? Ответ: 15.1 КоАП РФ.\n4. Если гражданин публично клевещет на другого гражданина, какая мера ответственности предусмотрена и кто может привлечь? Ответ: 14.2 КоАП; третье лицо (другой сотрудник правоохранительного органа) или суд.\n5. Если военнослужащий оскорбит другого военнослужащего, какая ответственность предусмотрена? Ответ: 43 УК.\n6. Может ли сотрудник полиции задержать человека, подозреваемого в преступлении, и на что ссылаться? Ответ: да, глава 4, статья 15, часть 1, пункт 1.\n7. Если человек некультурно выражается в общественном месте, какая ответственность? Ответ: при грубом нарушении общественного порядка — 17 УК; при негрубом — 17.1 КоАП.\n8. Если человек зайдёт на территорию служебной парковки УМВД, каковы ваши действия?\n9. Если сотрудник уснёт в строю, по истечении какого времени он привлекается к дисциплинарной ответственности и по какой статье ВУ? Ответ: не менее 3 минут, 3.9 ВУ.\n10. Если сотрудник полиции выпрашивает повышение или одобрение рапорта, будет ли ответственность и по какой статье ВУ? Ответ: да, 3.17 ВУ.\n11. Если задержанный ведёт себя неадекватно, на каком основании наденете на него мешок? Ответ: ФЗ «О полиции» № 1-ФЗ, глава 5, статья 20, часть 2.\n12. Какие виды оружия предусмотрены законом? Ответ: гражданское (охотничье и самооборона) и служебное.\n13. Если при личном досмотре найден пистолет TT, каковы дальнейшие действия? Ответ: задержать по причине 19 УК.\n14. Что будет, если припарковать личное авто, не внесённое в реестр служебного транспорта, на АП УМВД, и по какой статье ВУ? Ответ: минимум дисциплинарное взыскание, 5.4 ВУ.\n15. Какая мера ответственности за слежку за военнослужащими УФСБ и по какой статье ФП? Ответ: выговор за 29 ФП.\n16. При нарушении субординации какая мера ответственности и по какой статье ВУ или ФП? Ответ: дисциплинарное взыскание, 3.1 ВУ или 15 ФП.\n17. Если задержанный спросит о конституционных правах, что вы ему назовёте?\n18. Если человек носит оружие в открытом виде, к какой ответственности привлекается? Ответ: 17.6 КоАП.\n19. На каком основании проводится личный досмотр задержанного? Ответ: ФЗ «О полиции» № 1-ФЗ, глава 4, статья 11, часть 2, пункт 1.\",\"Система повышения\":\"СИСТЕМА ПОВЫШЕНИЯ ДЛЯ СОТРУДНИКОВ ОРЛС\n\nСтажёр → Инструктор:\n• Провести 5 БЭ.\n• Провести 3 лекции рядовому составу.\n• Провести 2 практики задержания.\n\nПрапорщик → Младший лейтенант:\n• Принять 3 БЭ.\n• Провести 5 лекций рядовому составу.\n• Провести 5 лекций составу ОБ ППСП.\n• Провести 2 тренировки составу ОБ ППСП.\n• Принять 3 практики задержания.\n\nМладший лейтенант → Лейтенант:\n• Принять 5 БЭ.\n• Провести 8 лекций рядовому составу.\n• Провести 7 лекций составу ОБ ППСП.\n• Провести 4 тренировки составу ОБ ППСП.\n• Принять 4 практики задержания.\n\nЛейтенант → Старший лейтенант:\n• Принять 7 БЭ.\n• Провести 11 лекций рядовому составу.\n• Провести 9 лекций составу ОБ ППСП.\n• Провести 6 тренировок составу ОБ ППСП.\n• Принять 5 практик задержания.\n\nСтарший лейтенант → Капитан:\n• Принять 10 БЭ.\n• Провести 14 лекций рядовому составу.\n• Провести 12 лекций составу ОБ ППСП.\n• Провести 8 тренировок составу ОБ ППСП.\n• Принять 7 практик задержания.\n\nКапитан → Майор:\n• 150 фиксаций общей работы.\n\nМайор → Подполковник:\n• 250 фиксаций общей работы.\",\"Снятие внутреннего выговора\":\"КРИТЕРИИ СНЯТИЯ ВНУТРЕННЕГО ВЫГОВОРА\n\nОбщие правила:\n• На снятие выговора даётся 5 суток.\n• Если выговор не снят в срок, сотрудник исключается из отдела.\n• Сотрудник подаёт заявку на сайте: указывает звание, пояснение и прикладывает скриншоты. Решение принимает начальник или заместитель.\n\nИнструкторы и стажёры:\n• Провести 5 БЭ.\n• Прочитать 7 лекций рядовому составу.\n• Прочитать 7 лекций ОБ ППСП.\n• Провести 6 тренировок составу ОБ ППСП.\n• Принять 5 практик у рядовых.\n\nСтаршие инструкторы:\n• Провести 4 БЭ.\n• Прочитать 6 лекций рядовому составу.\n• Прочитать 6 лекций ОБ ППСП.\n• Провести 4 тренировки составу ОБ ППСП.\n• Принять 4 практики у рядовых.\n• Проверить 15 рапортов.\n\nЗаместители начальника:\n• Проверить 15 рапортов.\n• Провести 3 тренировки личному составу ОРЛС.\n• Провести 3 лекции личному составу ОРЛС.\n• Провести 3 набора в ОРЛС.\",\"Лекции\":\"РАЗДЕЛ ЛЕКЦИЙ\n\nФайл с полными текстами лекций в текущем наборе файлов не обнаружен. Пока раздел создан отдельно, чтобы начальник или заместитель могли добавить и сохранить материалы. Пришлите файл с лекциями — я перенесу сюда полный текст, разбив его на отдельные занятия.\"}"
SESSION_SECRET=os.getenv("SESSION_SECRET","").strip()
IS_PRODUCTION=bool(os.getenv("RENDER")) or os.getenv("ENVIRONMENT","").strip().lower() in ("production","prod")
if IS_PRODUCTION and (len(SESSION_SECRET)<32 or SESSION_SECRET.lower().startswith(("replace-with","change-me","your-secret"))):
 raise RuntimeError("Set a unique SESSION_SECRET of at least 32 characters before production startup.")
if not SESSION_SECRET:
 SESSION_SECRET=secrets.token_urlsafe(48)
 log.warning("SESSION_SECRET is temporary: configure a persistent secret before production.")
app=FastAPI(title="AMAZING ONLINE — ОРЛС")
app.add_middleware(SessionMiddleware,secret_key=SESSION_SECRET,max_age=60*60*24*30,https_only=IS_PRODUCTION or os.getenv("COOKIE_SECURE","0")=="1",same_site="lax")
@app.middleware("http")
async def security_headers(req:Request,call_next):
 response=await call_next(req)
 response.headers.setdefault("X-Content-Type-Options","nosniff")
 response.headers.setdefault("X-Frame-Options","DENY")
 response.headers.setdefault("Referrer-Policy","strict-origin-when-cross-origin")
 response.headers.setdefault("Permissions-Policy","camera=(), microphone=(), geolocation=()")
 response.headers.setdefault("X-Robots-Tag","noindex, nofollow, noarchive")
 if req.url.path.startswith("/api/"):response.headers.setdefault("Cache-Control","no-store")
 return response
RATE_STATE={}
RATE_LIMITS={"/api/login":(8,300),"/api/register":(4,900),"/vk/callback":(60,60)}
@app.middleware("http")
async def rate_limit_requests(req:Request,call_next):
 path=req.url.path
 if path.startswith("/api/") or path=="/vk/callback":
  ip=req.client.host if req.client else "unknown"
  checks=[("api",180,60)]
  if path in RATE_LIMITS:
   limit,window=RATE_LIMITS[path];checks.append((path,limit,window))
  stamp=__import__("time").monotonic()
  for bucket,limit,window in checks:
   key=(ip,bucket);events=RATE_STATE.setdefault(key,[])
   while events and stamp-events[0]>=window:events.pop(0)
   if len(events)>=limit:
    retry=max(1,int(window-(stamp-events[0])))
    return Response(content='{"detail":"Слишком много запросов. Подождите и попробуйте снова."}',status_code=429,media_type="application/json",headers={"Retry-After":str(retry)})
   events.append(stamp)
  if len(RATE_STATE)>10000:
   for key,events in list(RATE_STATE.items()):
    if not events or stamp-events[-1]>900:RATE_STATE.pop(key,None)
 return await call_next(req)
app.mount("/static",StaticFiles(directory=str(STATIC)),name="static")
app.mount("/assets",StaticFiles(directory=str(ROOT/"assets")),name="assets")
def now():return datetime.now(timezone.utc).isoformat()
class PgCompat:
 def __init__(self,conn):self.conn=conn
 def execute(self,sql,params=()):
  return self.conn.execute(sql.replace("?","%s"),params or ())
 def executescript(self,script):
  for statement in script.split(";"):
   if statement.strip():self.conn.execute(statement)
 def commit(self):self.conn.commit()
 def __enter__(self):return self
 def __exit__(self,typ,value,tb):
  try:
   if typ is None:self.conn.commit()
   else:self.conn.rollback()
  finally:PG_POOL.putconn(self.conn)
class SQLiteConnection(sqlite3.Connection):
 def __exit__(self,exc_type,exc_value,traceback):
  try:
   return super().__exit__(exc_type,exc_value,traceback)
  finally:
   self.close()
def connect():
 if DATABASE_URL:return PgCompat(PG_POOL.getconn(timeout=8))
 Path(DB).parent.mkdir(parents=True,exist_ok=True)
 c=sqlite3.connect(DB,timeout=20,factory=SQLiteConnection)
 c.row_factory=sqlite3.Row
 c.execute("PRAGMA foreign_keys=ON")
 c.execute("PRAGMA busy_timeout=20000")
 return c
def password_hash(p):
 s=secrets.token_bytes(16);return s.hex()+"$"+hashlib.pbkdf2_hmac("sha256",p.encode(),s,310000).hex()
def password_ok(p,s):
 try:
  a,b=s.split("$");return hmac.compare_digest(hashlib.pbkdf2_hmac("sha256",p.encode(),bytes.fromhex(a),310000).hex(),b)
 except Exception:return False
def valid_image(data,mime):
 if mime=="image/jpeg":return data.startswith(b"\xff\xd8\xff")
 if mime=="image/png":return data.startswith(b"\x89PNG\r\n\x1a\n")
 if mime=="image/gif":return data.startswith((b"GIF87a",b"GIF89a"))
 if mime=="image/webp":return len(data)>=12 and data[:4]==b"RIFF" and data[8:12]==b"WEBP"
 return False
def audit(actor,target,action,details=""):
 with connect() as c:c.execute("INSERT INTO audit(actor,target,action,details,created) VALUES(?,?,?,?,?)",(actor,target,action,details,now()));c.commit()
def vk_send_to(peer_id,message,keyboard=None):
 if not TOKEN or not peer_id:return
 try:
  d={"peer_id":int(peer_id),"message":message,"random_id":secrets.randbelow(2147483647),"access_token":TOKEN,"v":"5.199"}
  if keyboard:d["keyboard"]=json.dumps(keyboard,ensure_ascii=False)
  result=requests.post("https://api.vk.com/method/messages.send",data=d,timeout=12).json()
  if "error" in result:
   log.error("VK API error: %s",result["error"])
   return False
  return True
 except Exception:
  log.exception("VK send failed")
  return False
def vk_send(message,keyboard=None):
 return vk_send_to(PEER,message,keyboard)
def vk_keyboard(aid):
 return {"inline":True,"buttons":[[{"action":{"type":"callback","label":"Одобрить","payload":json.dumps({"cmd":"approve","id":aid})},"color":"positive"},{"action":{"type":"callback","label":"Отклонить","payload":json.dumps({"cmd":"reject","id":aid})},"color":"negative"}]]}
def init():
 with connect() as c:
  if DATABASE_URL:
   c.executescript("""
   CREATE TABLE IF NOT EXISTS users(id BIGSERIAL PRIMARY KEY,nickname TEXT UNIQUE NOT NULL,password TEXT NOT NULL,game_mask TEXT,rank TEXT,role TEXT,requested_role TEXT,status TEXT,avatar TEXT,created TEXT,join_date TEXT);
   CREATE TABLE IF NOT EXISTS applications(id BIGSERIAL PRIMARY KEY,user_id BIGINT REFERENCES users(id),status TEXT,created TEXT,decided TEXT,decided_by TEXT);
   CREATE TABLE IF NOT EXISTS audit(id BIGSERIAL PRIMARY KEY,actor TEXT,target TEXT,action TEXT,details TEXT,created TEXT);
   CREATE TABLE IF NOT EXISTS internship_tasks(id BIGSERIAL PRIMARY KEY,user_id BIGINT REFERENCES users(id),category TEXT,task_no INTEGER,title TEXT,photo TEXT,status TEXT DEFAULT 'pending',review_note TEXT DEFAULT '',submitted TEXT,reviewed TEXT,reviewed_by TEXT,UNIQUE(user_id,category,task_no));
   CREATE TABLE IF NOT EXISTS media(id TEXT PRIMARY KEY,mime TEXT NOT NULL,data BYTEA NOT NULL,created TEXT NOT NULL); CREATE TABLE IF NOT EXISTS handbook(id INTEGER PRIMARY KEY,content TEXT NOT NULL,updated TEXT,updated_by TEXT); CREATE TABLE IF NOT EXISTS program_config(id INTEGER PRIMARY KEY,criteria TEXT NOT NULL,updated TEXT,updated_by TEXT); CREATE TABLE IF NOT EXISTS reprimand_requests(id BIGSERIAL PRIMARY KEY,user_id BIGINT REFERENCES users(id),rank TEXT NOT NULL,details TEXT NOT NULL,photos TEXT NOT NULL,status TEXT DEFAULT 'pending',decision_note TEXT DEFAULT '',created TEXT,decided TEXT,decided_by TEXT);
   CREATE TABLE IF NOT EXISTS notifications(id BIGSERIAL PRIMARY KEY,user_id BIGINT REFERENCES users(id) ON DELETE CASCADE,title TEXT NOT NULL,body TEXT NOT NULL,kind TEXT DEFAULT 'info',created TEXT NOT NULL,read_at TEXT);
CREATE TABLE IF NOT EXISTS employee_reprimands(id BIGSERIAL PRIMARY KEY,user_id BIGINT REFERENCES users(id),article TEXT NOT NULL,details TEXT NOT NULL,issued_by TEXT NOT NULL,issued_at TEXT NOT NULL,due_at TEXT NOT NULL,status TEXT DEFAULT 'active',cleared_at TEXT,cleared_by TEXT);
CREATE TABLE IF NOT EXISTS disciplinary_tasks(id BIGSERIAL PRIMARY KEY,reprimand_id BIGINT REFERENCES employee_reprimands(id) ON DELETE CASCADE,category TEXT NOT NULL,title TEXT NOT NULL,required INTEGER NOT NULL,approved INTEGER DEFAULT 0,status TEXT DEFAULT 'open',photos TEXT DEFAULT '[]',submitted TEXT,reviewed TEXT,reviewed_by TEXT,review_note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS role_history(id BIGSERIAL PRIMARY KEY,user_id BIGINT REFERENCES users(id),old_role TEXT,new_role TEXT,changed_by TEXT,created TEXT);
CREATE TABLE IF NOT EXISTS blacklist_entries(id BIGSERIAL PRIMARY KEY,nickname TEXT NOT NULL,reason TEXT NOT NULL,until_date TEXT,created TEXT NOT NULL,created_by TEXT NOT NULL,active BOOLEAN DEFAULT TRUE);
CREATE TABLE IF NOT EXISTS achievements(id BIGSERIAL PRIMARY KEY,user_id BIGINT REFERENCES users(id),name TEXT NOT NULL,category TEXT NOT NULL,description TEXT NOT NULL,rarity TEXT NOT NULL,reason TEXT NOT NULL,created TEXT NOT NULL,created_by TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS idx_users_status_role ON users(status,role);
   CREATE INDEX IF NOT EXISTS idx_apps_status_created ON applications(status,created);
   CREATE INDEX IF NOT EXISTS idx_tasks_status_submitted ON internship_tasks(status,submitted);
   CREATE INDEX IF NOT EXISTS idx_tasks_user ON internship_tasks(user_id);
   CREATE INDEX IF NOT EXISTS idx_tasks_user_category_task ON internship_tasks(user_id,category,task_no);
   CREATE INDEX IF NOT EXISTS idx_audit_created ON audit(created);
   CREATE INDEX IF NOT EXISTS idx_audit_actor_created ON audit(actor,created);
   CREATE INDEX IF NOT EXISTS idx_reprimands_created ON reprimand_requests(id DESC);
   CREATE INDEX IF NOT EXISTS idx_reprimands_status ON reprimand_requests(status,id DESC);
   ALTER TABLE users ADD COLUMN IF NOT EXISTS join_date TEXT;
   ALTER TABLE users ADD COLUMN IF NOT EXISTS rank TEXT;
   """)
  else:
   c.executescript("""
   CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,nickname TEXT UNIQUE,password TEXT,game_mask TEXT,rank TEXT,role TEXT,requested_role TEXT,status TEXT,avatar TEXT,created TEXT,join_date TEXT);
   CREATE TABLE IF NOT EXISTS applications(id INTEGER PRIMARY KEY,user_id INTEGER,status TEXT,created TEXT,decided TEXT,decided_by TEXT);
   CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,actor TEXT,target TEXT,action TEXT,details TEXT,created TEXT);
   CREATE TABLE IF NOT EXISTS internship_tasks(id INTEGER PRIMARY KEY,user_id INTEGER,category TEXT,task_no INTEGER,title TEXT,photo TEXT,status TEXT DEFAULT 'pending',review_note TEXT DEFAULT '',submitted TEXT,reviewed TEXT,reviewed_by TEXT,UNIQUE(user_id,category,task_no));
   CREATE TABLE IF NOT EXISTS media(id TEXT PRIMARY KEY,mime TEXT NOT NULL,data BLOB NOT NULL,created TEXT NOT NULL); CREATE TABLE IF NOT EXISTS handbook(id INTEGER PRIMARY KEY,content TEXT NOT NULL,updated TEXT,updated_by TEXT); CREATE TABLE IF NOT EXISTS program_config(id INTEGER PRIMARY KEY,criteria TEXT NOT NULL,updated TEXT,updated_by TEXT); CREATE TABLE IF NOT EXISTS reprimand_requests(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER REFERENCES users(id),rank TEXT NOT NULL,details TEXT NOT NULL,photos TEXT NOT NULL,status TEXT DEFAULT 'pending',decision_note TEXT DEFAULT '',created TEXT,decided TEXT,decided_by TEXT);CREATE TABLE IF NOT EXISTS notifications(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,title TEXT NOT NULL,body TEXT NOT NULL,kind TEXT DEFAULT 'info',created TEXT NOT NULL,read_at TEXT);
CREATE TABLE IF NOT EXISTS employee_reprimands(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER REFERENCES users(id),article TEXT NOT NULL,details TEXT NOT NULL,issued_by TEXT NOT NULL,issued_at TEXT NOT NULL,due_at TEXT NOT NULL,status TEXT DEFAULT 'active',cleared_at TEXT,cleared_by TEXT);
CREATE TABLE IF NOT EXISTS disciplinary_tasks(id INTEGER PRIMARY KEY AUTOINCREMENT,reprimand_id INTEGER REFERENCES employee_reprimands(id) ON DELETE CASCADE,category TEXT NOT NULL,title TEXT NOT NULL,required INTEGER NOT NULL,approved INTEGER DEFAULT 0,status TEXT DEFAULT 'open',photos TEXT DEFAULT '[]',submitted TEXT,reviewed TEXT,reviewed_by TEXT,review_note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS role_history(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER REFERENCES users(id),old_role TEXT,new_role TEXT,changed_by TEXT,created TEXT);
CREATE TABLE IF NOT EXISTS blacklist_entries(id INTEGER PRIMARY KEY AUTOINCREMENT,nickname TEXT NOT NULL,reason TEXT NOT NULL,until_date TEXT,created TEXT NOT NULL,created_by TEXT NOT NULL,active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS achievements(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER REFERENCES users(id),name TEXT NOT NULL,category TEXT NOT NULL,description TEXT NOT NULL,rarity TEXT NOT NULL,reason TEXT NOT NULL,created TEXT NOT NULL,created_by TEXT NOT NULL);
   """)
   c.execute("PRAGMA journal_mode=WAL")
   c.executescript("""
   CREATE INDEX IF NOT EXISTS idx_users_status_role ON users(status,role);
   CREATE INDEX IF NOT EXISTS idx_apps_status_created ON applications(status,created);
   CREATE INDEX IF NOT EXISTS idx_tasks_status_submitted ON internship_tasks(status,submitted);
   CREATE INDEX IF NOT EXISTS idx_tasks_user ON internship_tasks(user_id);
   CREATE INDEX IF NOT EXISTS idx_tasks_user_category_task ON internship_tasks(user_id,category,task_no);
   CREATE INDEX IF NOT EXISTS idx_audit_created ON audit(created);
   CREATE INDEX IF NOT EXISTS idx_audit_actor_created ON audit(actor,created);
   CREATE INDEX IF NOT EXISTS idx_reprimands_created ON reprimand_requests(id DESC);
   CREATE INDEX IF NOT EXISTS idx_reprimands_status ON reprimand_requests(status,id DESC);
   """)
   try:c.execute("ALTER TABLE users ADD COLUMN join_date TEXT")
   except sqlite3.OperationalError:pass
   try:c.execute("ALTER TABLE users ADD COLUMN rank TEXT")
   except sqlite3.OperationalError:pass
  # Ensure every fresh/test database receives the presence table as part of init().
  # This is intentionally inside init() because tests and maintenance jobs call it
  # again after switching DB_PATH.
  if DATABASE_URL:
   c.execute("CREATE TABLE IF NOT EXISTS employee_presence(user_id BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,activity_status TEXT NOT NULL DEFAULT 'active',until_date TEXT,note TEXT NOT NULL DEFAULT '',updated_by TEXT,updated_at TEXT)")
  else:
   c.execute("CREATE TABLE IF NOT EXISTS employee_presence(user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,activity_status TEXT NOT NULL DEFAULT 'active',until_date TEXT,note TEXT NOT NULL DEFAULT '',updated_by TEXT,updated_at TEXT)")
  if DATABASE_URL:c.execute("CREATE TABLE IF NOT EXISTS christmas_gifts(user_id BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,question_index INTEGER NOT NULL DEFAULT 0,correct_count INTEGER NOT NULL DEFAULT 0,state TEXT NOT NULL DEFAULT 'quiz',question_started DOUBLE PRECISION NOT NULL,choices TEXT,reward INTEGER,created TEXT NOT NULL,completed TEXT)")
  else:c.execute("CREATE TABLE IF NOT EXISTS christmas_gifts(user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,question_index INTEGER NOT NULL DEFAULT 0,correct_count INTEGER NOT NULL DEFAULT 0,state TEXT NOT NULL DEFAULT 'quiz',question_started REAL,choices TEXT,reward INTEGER,created TEXT NOT NULL,completed TEXT)")
  c.commit()
  pw=os.getenv("OWNER_PASSWORD","")
  if pw and not c.execute("SELECT id FROM users WHERE nickname=?",(OWNER,)).fetchone():
   if DATABASE_URL:c.execute("INSERT INTO users(nickname,password,game_mask,role,requested_role,status,created) VALUES(?,?,?,?,?,'approved',?) ON CONFLICT(nickname) DO NOTHING",(OWNER,password_hash(pw),OWNER,"Заместитель начальника","Заместитель начальника",now()))
   else:c.execute("INSERT INTO users(nickname,password,game_mask,role,requested_role,status,created) VALUES(?,?,?,?,?,'approved',?)",(OWNER,password_hash(pw),OWNER,"Заместитель начальника","Заместитель начальника",now()))
  c.execute("UPDATE users SET role='Заместитель начальника',requested_role='Заместитель начальника',status='approved' WHERE nickname=?",(OWNER,));c.commit()
init()
with connect() as c:
 if not c.execute("SELECT id FROM handbook WHERE id=1").fetchone():
  c.execute("INSERT INTO handbook(id,content,updated,updated_by) VALUES(1,?,?,?)",("БАЗОВЫЙ ЭКЗАМЕН (Б/Э)\n\nПРАВИЛА ПРИНЯТИЯ Б/Э ДЛЯ ОРЛС\n1. Запрещено давать поблажки рядовым: подсказывать, пропускать вопросы и т.д.\n2. На полный, чёткий ответ даётся 1 минута. Превышение времени засчитывается как ошибка.\n3. Если сдающий покинет область — Б/Э не сдан.\n4. Обязательно задать все вопросы ниже.\n5. Б/Э проводится не менее 7 минут.\n\nВОПРОСЫ\n1. Как вы будете представляться гражданскому лицу в качестве младшего сержанта ОБ ППСП?\n2. Как вы подойдёте к товарищу Генерал-Майору для получения нового комплекта погон?\n3. Если при досмотре найдено 4 грамма мятной пудры, какая мера ответственности? Ответ: 15.1 КоАП РФ.\n4. Если гражданин публично клевещет на другого гражданина, какая ответственность и кто может привлечь? Ответ: 14.2 КоАП, третье лицо (сотрудник правоохранительного органа) или суд.\n5. Если военнослужащий оскорбит другого военнослужащего, какая ответственность? Ответ: 43 УК.\n6. Может ли сотрудник полиции задержать подозреваемого и на что ссылаться? Ответ: да, глава 4, статья 15, часть 1, пункт 1.\n7. Какая ответственность за нецензурную брань в общественном месте? Ответ: грубое нарушение — 17 УК; негрубое — 17.1 КоАП.\n8. Каковы действия, если человек зайдёт на территорию служебной парковки УМВД?\n9. Через какое время сотрудник, уснувший в строю, привлекается к ответственности? Ответ: не менее 3 минут, 3.9 ВУ.\n10. Ответственность за выпрашивание повышения или одобрения рапорта? Ответ: 3.17 ВУ.\n11. На каком основании надеть мешок на неадекватного задержанного? Ответ: ФЗ «О полиции» № 1-ФЗ, глава 5, статья 20, часть 2.\n12. Какие виды оружия предусмотрены законом? Ответ: гражданское (охотничье и самооборона) и служебное.\n13. При обнаружении пистолета TT при досмотре ваши действия? Ответ: задержать по причине 19 УК.\n14. Ответственность за парковку личного автомобиля вне реестра на АП УМВД? Ответ: минимум дисциплинарное взыскание, 5.4 ВУ.\n15. Ответственность за слежку за военнослужащими УФСБ? Ответ: выговор за 29 ФП.\n16. Ответственность за нарушение субординации? Ответ: дисциплинарное взыскание, 3.1 ВУ или 15 ФП.\n17. Какие конституционные права назовёте задержанному?\n18. Ответственность за открытое ношение оружия? Ответ: 17.6 КоАП.\n19. На каком основании проводится личный досмотр? Ответ: ФЗ «О полиции» № 1-ФЗ, глава 4, статья 11, часть 2, пункт 1.\n\nСИСТЕМА ПОВЫШЕНИЯ ОРЛС\nСтажёр → Инструктор: 5 БЭ, 3 лекции рядовому составу, 2 практики задержания.\nПрапорщик → Младший лейтенант: 3 БЭ, 5 лекций рядовым, 5 лекций ОБ ППСП, 2 тренировки ОБ ППСП, 3 практики задержания.\nМладший лейтенант → Лейтенант: 5 БЭ, 8 лекций рядовым, 7 лекций ОБ ППСП, 4 тренировки ОБ ППСП, 4 практики задержания.\nЛейтенант → Старший лейтенант: 7 БЭ, 11 лекций рядовым, 9 лекций ОБ ППСП, 6 тренировок ОБ ППСП, 5 практик задержания.\nСтарший лейтенант → Капитан: 10 БЭ, 14 лекций рядовым, 12 лекций ОБ ППСП, 8 тренировок ОБ ППСП, 7 практик задержания.\nКапитан → Майор: 150 фиксаций общей работы.\nМайор → Подполковник: 250 фиксаций общей работы.\n\nСНЯТИЕ ВНУТРЕННЕГО ВЫГОВОРА\nНа снятие выговора даётся 5 суток. Если выговор не снят в срок, сотрудник исключается из отдела.\nИнструкторы и стажёры: 5 БЭ, 7 лекций рядовым, 7 лекций ОБ ППСП, 6 тренировок ОБ ППСП, 5 практик у рядовых.\nСтаршие инструкторы: 4 БЭ, 6 лекций рядовым, 6 лекций ОБ ППСП, 4 тренировки ОБ ППСП, 4 практики у рядовых, проверить 15 рапортов.\nЗаместители начальника: проверить 15 рапортов, провести 3 тренировки и 3 лекции личному составу ОРЛС, провести 3 набора в ОРЛС.",now(),"Система"));c.commit()
 if not c.execute("SELECT id FROM program_config WHERE id=1").fetchone():
  c.execute("INSERT INTO program_config(id,criteria,updated,updated_by) VALUES(1,?,?,?)",("Стажёр → Инструктор: 5 БЭ, 3 лекции рядовому составу, 2 практики задержания. Каждое задание подтверждается двумя скриншотами. Отправить комплект можно только после заполнения всех заданий.",now(),"Система"));c.commit()
 with connect() as c:
  if DATABASE_URL:
   c.execute("CREATE TABLE IF NOT EXISTS employee_presence(user_id BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,activity_status TEXT NOT NULL DEFAULT 'active',until_date TEXT,note TEXT NOT NULL DEFAULT '',updated_by TEXT,updated_at TEXT)")
  else:
   c.execute("CREATE TABLE IF NOT EXISTS employee_presence(user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,activity_status TEXT NOT NULL DEFAULT 'active',until_date TEXT,note TEXT NOT NULL DEFAULT '',updated_by TEXT,updated_at TEXT)")
  c.commit()

def me(req):
 uid=req.session.get("uid")
 if not uid:return None
 with connect() as c:
  x=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone();return dict(x) if x else None
def is_owner(u):return bool(u and u.get("nickname","").casefold()==OWNER.casefold())
def approved(u):return bool(u and u["status"]=="approved")
def manager(u):return approved(u) and (is_owner(u) or u["role"] in ("Начальник отдела","Заместитель начальника","Руководство","Куратор ОРЛС"))
def can_review(u):return manager(u)
def require_user(req):
 u=me(req)
 if not approved(u):raise HTTPException(403,"Нет доступа.")
 return u
def progress(uid,config=None):
 sections=(config or program_config())["sections"]
 with connect() as c:rows=c.execute("SELECT category,status,task_no FROM internship_tasks WHERE user_id=?",(uid,)).fetchall()
 out={x["name"]:{"approved":0,"total":x["count"]} for x in sections}
 for r in rows:
  if r["category"] in out and r["status"]=="approved" and 1<=int(r["task_no"] or 0)<=out[r["category"]]["total"]:out[r["category"]]["approved"]+=1
 for item in out.values():item["approved"]=min(item["approved"],item["total"])
 return out
def decide(aid,decision,actor):
 with connect() as c:
  a=c.execute("SELECT a.*,u.id uid,u.nickname,u.requested_role FROM applications a JOIN users u ON u.id=a.user_id WHERE a.id=?",(aid,)).fetchone()
  if not a or a["status"]!="pending":raise HTTPException(404,"Заявка уже обработана.")
  changed=c.execute("UPDATE applications SET status=?,decided=?,decided_by=? WHERE id=? AND status='pending'",("approved" if decision=="approve" else "rejected",now(),actor,aid))
  if changed.rowcount!=1:raise HTTPException(409,"Заявка уже обработана другим руководителем.")
  c.execute("UPDATE users SET status=?,role=? WHERE id=?",("approved" if decision=="approve" else "rejected",a["requested_role"] if decision=="approve" else "Стажёр",a["uid"]));c.commit()
 audit(actor,a["nickname"],"Заявка одобрена" if decision=="approve" else "Заявка отклонена","№"+str(aid))
 vk_send(("Одобрена" if decision=="approve" else "Отклонена")+" заявка ОРЛС: "+a["nickname"]+" · "+actor)
@app.api_route("/", methods=["GET","HEAD"])
def index(req:Request):
 return FileResponse(STATIC/"index.html")
@app.api_route("/health", methods=["GET","HEAD"])
def health():
 try:
  with connect() as c:c.execute("SELECT 1").fetchone()
  return {"ok":True,"service":"ORLS","database":"postgresql" if DATABASE_URL else "sqlite"}
 except Exception:
  log.exception("Health check database failure")
  raise HTTPException(503,"Database unavailable")
@app.get("/media/{media_id}")
def media_file(media_id:str,req:Request):
 require_user(req)
 if not media_id or "/" in media_id or ".." in media_id:raise HTTPException(404,"Not found")
 with connect() as c:row=c.execute("SELECT mime,data FROM media WHERE id=?",(media_id,)).fetchone()
 if not row:raise HTTPException(404,"Not found")
 return Response(content=bytes(row["data"]),media_type=row["mime"],headers={"Cache-Control":"private, max-age=300","X-Content-Type-Options":"nosniff"})
@app.get("/uploads/{filename}")
def uploaded_file(filename:str,req:Request):
 require_user(req)
 allowed={".jpg":"image/jpeg",".jpeg":"image/jpeg",".png":"image/png",".webp":"image/webp",".gif":"image/gif"}
 if not filename or Path(filename).name!=filename or "/" in filename or "\\" in filename:raise HTTPException(404,"Not found")
 path=(UPLOADS/filename).resolve()
 if path.parent!=UPLOADS.resolve() or path.suffix.lower() not in allowed or not path.is_file():raise HTTPException(404,"Not found")
 return FileResponse(path,media_type=allowed[path.suffix.lower()],headers={"Cache-Control":"private, max-age=300","X-Content-Type-Options":"nosniff"})
@app.post("/api/register")
def register(req:Request,nickname:str=Form(...),password:str=Form(...),game_mask:str=Form(...),rank:str=Form("Не указано"),requested_role:str=Form("Стажёр"),join_date:str=Form("")):
 nickname=nickname.strip();game_mask=game_mask.strip();rank=rank.strip();join_date=join_date.strip()
 if len(nickname)<3 or len(nickname)>32 or len(password)<8 or len(password)>128 or len(game_mask)<2 or len(game_mask)>32 or len(rank)>60:raise HTTPException(400,"Проверь данные: ник 3–32 символа, маска 2–32, звание до 60, пароль 8–128 символов.")
 if nickname.casefold()==OWNER.casefold():raise HTTPException(400,"Этот ник зарезервирован.")
 if requested_role not in ("Стажёр","Инструктор","Старший инструктор"):raise HTTPException(400,"Эту должность назначает руководство.")
 if requested_role=="Стажёр" and not join_date:raise HTTPException(400,"Укажите дату вступления в организацию.")
 if join_date:
  try:datetime.strptime(join_date,"%Y-%m-%d")
  except ValueError:raise HTTPException(400,"Некорректная дата вступления.")
 with connect() as c:
  today=datetime.now(timezone.utc).date().isoformat()
  c.execute("UPDATE blacklist_entries SET active=FALSE WHERE active=TRUE AND until_date IS NOT NULL AND until_date<=?",(today,))
  blocked=c.execute("SELECT reason,until_date FROM blacklist_entries WHERE active=TRUE AND LOWER(nickname)=LOWER(?) AND (until_date IS NULL OR until_date>?) ORDER BY id DESC LIMIT 1",(nickname,today)).fetchone()
  if blocked:
   until_text=(" до "+str(blocked["until_date"])) if blocked["until_date"] else " без установленного срока"
   raise HTTPException(403,"Регистрация запрещена: ник находится в чёрном списке"+until_text+". Причина: "+str(blocked["reason"]))
  try:
   existing=c.execute("SELECT id,status FROM users WHERE LOWER(nickname)=LOWER(?)",(nickname,)).fetchone()
   if existing:
    if existing["status"]!="rejected":raise HTTPException(409,"Такой ник уже зарегистрирован.")
    uid=existing["id"]
    c.execute("UPDATE users SET nickname=?,password=?,game_mask=?,rank=?,role='Стажёр',requested_role=?,status='pending',avatar=NULL,created=?,join_date=? WHERE id=?",(nickname,password_hash(password),game_mask,rank,requested_role,now(),join_date or None,uid))
   elif DATABASE_URL:
    uid=c.execute("INSERT INTO users(nickname,password,game_mask,rank,role,requested_role,status,created,join_date) VALUES(?,?,?,?,?,?,'pending',?,?) RETURNING id",(nickname,password_hash(password),game_mask,rank,"Стажёр",requested_role,now(),join_date or None)).fetchone()["id"]
   else:
    cur=c.execute("INSERT INTO users(nickname,password,game_mask,rank,role,requested_role,status,created,join_date) VALUES(?,?,?,?,?,?,'pending',?,?)",(nickname,password_hash(password),game_mask,rank,"Стажёр",requested_role,now(),join_date or None))
    uid=cur.lastrowid
   if DATABASE_URL:aid=c.execute("INSERT INTO applications(user_id,status,created) VALUES(?,'pending',?) RETURNING id",(uid,now())).fetchone()["id"]
   else:aid=c.execute("INSERT INTO applications(user_id,status,created) VALUES(?,'pending',?)",(uid,now())).lastrowid
   c.commit()
  except (sqlite3.IntegrityError,UniqueViolation):raise HTTPException(409,"Такой ник уже зарегистрирован.")
 req.session.clear();req.session["uid"]=uid;audit(nickname,nickname,"Подана заявка","Заявка на вступление в ОРЛС")
 vk_send("Новая заявка ОРЛС\nНик: "+nickname+"\nМаска: "+game_mask+"\nЗаявка №"+str(aid),vk_keyboard(aid));return {"ok":True}
@app.post("/api/login")
def login(req:Request,nickname:str=Form(...),password:str=Form(...)):
 with connect() as c:u=c.execute("SELECT * FROM users WHERE LOWER(nickname)=LOWER(?)",(nickname.strip(),)).fetchone()
 if not u or not password_ok(password,u["password"]):raise HTTPException(401,"Неверный ник или пароль.")
 if u["status"] not in ("approved","pending"):raise HTTPException(403,"Доступ к аккаунту закрыт. Обратитесь к руководству ОРЛС.")
 req.session.clear();req.session["uid"]=u["id"]
 audit(u["nickname"],u["nickname"],"Вход в систему")
 return {"ok":True}
@app.post("/api/logout")
def logout(req:Request):req.session.clear();return {"ok":True}
@app.get("/api/session")
def session_info(req:Request):
 u=me(req)
 if not u:return {"user":None}
 return {"user":{k:u.get(k) for k in ("id","nickname","game_mask","role","status","avatar","join_date","created")},"owner":is_owner(u)}

def notify_user(uid,title,body,kind="info"):
 with connect() as c:
  c.execute("INSERT INTO notifications(user_id,title,body,kind,created) VALUES(?,?,?,?,?)",(uid,title,body,kind,now()))
  c.commit()
def disciplinary_criteria(role):
 common=[("be","Провести базовые экзамены (БЭ)",5),("lectures_rank","Прочитать лекции рядовому составу",7),("lectures_ob","Прочитать лекции ОБ ППСП",7),("training_ob","Провести тренировки ОБ ППСП",6),("practice","Принять практики у рядовых",5)]
 if role in ("Инструктор","Стажёр"):return common
 if role=="Старший инструктор":return [("be","Провести базовые экзамены (БЭ)",4),("lectures_rank","Прочитать лекции рядовому составу",6),("lectures_ob","Прочитать лекции ОБ ППСП",6),("training_ob","Провести тренировки ОБ ППСП",4),("practice","Принять практики у рядовых",4),("reports","Проверить рапорты",15)]
 if role in ("Заместитель начальника","Руководство"):return [("reports","Проверить рапорты",15),("training_orls","Провести тренировки личному составу ОРЛС",3),("lectures_orls","Прочитать лекции личному составу ОРЛС",3),("recruitment","Провести наборы в ОРЛС",3)]
 return common
def process_deadlines():
 stamp=now();today=datetime.now(timezone.utc).date().isoformat()
 with connect() as c:
  leaves=[dict(x) for x in c.execute("SELECT ep.user_id,u.nickname FROM employee_presence ep JOIN users u ON u.id=ep.user_id WHERE ep.activity_status='on_leave' AND ep.until_date IS NOT NULL AND ep.until_date<=?",(today,))]
  for x in leaves:
   c.execute("UPDATE employee_presence SET activity_status='active',until_date=NULL,note='',updated_by='Система',updated_at=? WHERE user_id=?",(stamp,x["user_id"]))
   c.execute("INSERT INTO notifications(user_id,title,body,kind,created) VALUES(?,?,?,?,?)",(x["user_id"],"Отпуск завершён","Срок отпуска истёк. Статус активности автоматически возвращён на «Активный».","success",stamp))
   c.execute("INSERT INTO audit(actor,target,action,details,created) VALUES(?,?,?,?,?)",("Система",x["nickname"],"Отпуск завершён автоматически","Статус возвращён на активный",stamp))
  # Reprimands do not expire automatically. They remain active until a manager
  # reviews the employee's complete evidence bundle and clears the reprimand.
  c.commit()
@app.get("/api/me")
def get_me(req:Request):
 u=require_user(req);process_deadlines();return {"user":{k:u.get(k) for k in ("id","nickname","game_mask","role","status","avatar","join_date","created")},"owner":is_owner(u),"internship":progress(u["id"])}
@app.post("/api/avatar")
async def avatar(req:Request,image:UploadFile=File(...)):
 u=require_user(req);ext={"image/png":".png","image/jpeg":".jpg","image/webp":".webp","image/gif":".gif"}.get(image.content_type);data=await image.read(3*1024*1024+1)
 if not ext or not data or len(data)>3*1024*1024 or not valid_image(data,image.content_type):raise HTTPException(400,"Нужен корректный PNG/JPG/WEBP/GIF до 3 МБ.")
 name=secrets.token_hex(20)+ext
 if not DATABASE_URL:await run_in_threadpool((UPLOADS/name).write_bytes,data)
 media_url="/media/"+name if DATABASE_URL else "/uploads/"+name
 def persist_avatar():
  with connect() as c:
   if DATABASE_URL:c.execute("INSERT INTO media(id,mime,data,created) VALUES(?,?,?,?)",(name,image.content_type,data,now()))
   c.execute("UPDATE users SET avatar=? WHERE id=?", (media_url,u["id"]));c.commit()
 await run_in_threadpool(persist_avatar)
 await run_in_threadpool(audit,u["nickname"],u["nickname"],"Изменена аватарка")
 return {"ok":True,"avatar":media_url}
@app.post("/api/password")
def change_password(req:Request,current_password:str=Form(...),new_password:str=Form(...)):
 u=require_user(req)
 if len(new_password)<8 or len(new_password)>128:raise HTTPException(400,"Новый пароль должен содержать от 8 до 128 символов.")
 if not password_ok(current_password,u["password"]):raise HTTPException(400,"Текущий пароль указан неверно.")
 with connect() as c:c.execute("UPDATE users SET password=? WHERE id=?",(password_hash(new_password),u["id"]));c.commit()
 audit(u["nickname"],u["nickname"],"Изменён пароль","Пароль обновлён самим сотрудником")
 return {"ok":True}

@app.post("/api/management/presence/{uid}")
def update_presence(uid:int,req:Request,activity_status:str=Form(...),until_date:str=Form(""),note:str=Form("")):
 actor=require_user(req)
 if not (is_owner(actor) or actor.get("role") in ("Начальник отдела","Заместитель начальника")):
  raise HTTPException(403,"Панель руководства доступна только начальнику, заместителю и владельцу.")
 allowed=("active","low_activity","on_leave","inactive")
 if activity_status not in allowed:raise HTTPException(400,"Неизвестный статус активности.")
 if activity_status=="on_leave":
  try:
   end=datetime.strptime(until_date,"%Y-%m-%d").date()
   if end<datetime.now(timezone.utc).date():raise ValueError()
  except Exception:raise HTTPException(400,"Укажите корректную будущую дату окончания отпуска.")
 else:until_date=""
 note=note.strip()[:500]
 with connect() as c:
  target=c.execute("SELECT id,nickname,status FROM users WHERE id=?",(uid,)).fetchone()
  if not target:raise HTTPException(404,"Сотрудник не найден.")
  if target["status"]!="approved":raise HTTPException(400,"Нельзя менять активность сотрудника вне состава.")
  old=c.execute("SELECT activity_status,until_date,note FROM employee_presence WHERE user_id=?",(uid,)).fetchone()
  c.execute("INSERT INTO employee_presence(user_id,activity_status,until_date,note,updated_by,updated_at) VALUES(?,?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET activity_status=excluded.activity_status,until_date=excluded.until_date,note=excluded.note,updated_by=excluded.updated_by,updated_at=excluded.updated_at",(uid,activity_status,until_date,note,actor["nickname"],now()))
  c.commit()
 old_label=(old["activity_status"] if old else "active")
 if activity_status=="on_leave" and old_label!="on_leave":notify_user(uid,"Вам оформлен отпуск","Отпуск до "+until_date+(". "+note if note else "")+". По окончании срока статус активности вернётся автоматически.","info")
 audit(actor["nickname"],target["nickname"],"Изменён статус активности",old_label+" → "+activity_status+((" до "+until_date) if until_date else "")+(("; "+note) if note else ""))
 return {"ok":True}

@app.get("/api/roster")
def roster(req:Request):
 u=require_user(req)
 with connect() as c:
  rows=[dict(x) for x in c.execute("SELECT u.id,u.nickname,u.game_mask,u.rank,u.role,u.status,u.avatar,u.join_date,u.created,COALESCE(ep.activity_status,'active') AS activity_status,ep.until_date AS activity_until,COALESCE(ep.note,'') AS activity_note,ep.updated_by AS activity_updated_by,ep.updated_at AS activity_updated_at FROM users u LEFT JOIN employee_presence ep ON ep.user_id=u.id WHERE u.status IN ('approved','removed') ORDER BY CASE u.role WHEN 'Руководство' THEN 0 WHEN 'Начальник отдела' THEN 1 WHEN 'Заместитель начальника' THEN 2 WHEN 'Старший инструктор' THEN 3 WHEN 'Инструктор' THEN 4 ELSE 5 END,u.nickname")]
 return {"people":rows,"owner":is_owner(u)}
def task_photos(value):
 try:
  parsed=json.loads(value or "[]")
  return parsed if isinstance(parsed,list) else [value]
 except Exception:return [value] if value else []
@app.get("/api/internship")
def internship(req:Request):
 u=require_user(req)
 required=u["role"]=="Стажёр"
 reviewer=can_review(u)
 cfg=program_config()
 with connect() as c:
  tasks=[dict(x) for x in c.execute("SELECT id,user_id,category,task_no,title,photo,status,review_note,submitted,reviewed,reviewed_by FROM internship_tasks WHERE user_id=? ORDER BY category,task_no",(u["id"],))] if required else []
  queue=[]
  if reviewer:
   queue=[dict(x) for x in c.execute("SELECT t.*,u.nickname,u.game_mask,u.rank,u.role,u.join_date FROM internship_tasks t JOIN users u ON u.id=t.user_id WHERE t.status='pending' AND u.status='approved' AND u.role='Стажёр' ORDER BY t.user_id,t.category,t.task_no LIMIT 300")]
  trainees=[]
  trainee_task_rows=[]
  if manager(u):
   trainees=[dict(x) for x in c.execute("SELECT u.id,u.nickname,u.game_mask,u.join_date FROM users u WHERE u.role='Стажёр' AND u.status='approved' ORDER BY u.nickname LIMIT 200")]
   trainee_task_rows=[dict(x) for x in c.execute("SELECT t.user_id,t.category,t.task_no,t.status FROM internship_tasks t JOIN users u ON u.id=t.user_id WHERE u.role='Стажёр' AND u.status='approved'")]
 for row in tasks+queue:row["photos"]=task_photos(row.get("photo"))
 p=progress(u["id"],cfg) if required else {}
 expected={(section["name"],number) for section in cfg["sections"] for number in range(1,section["count"]+1)}
 status_by_user={}
 for row in trainee_task_rows:status_by_user.setdefault(row["user_id"],{})[(row["category"],int(row["task_no"]))]=row["status"]
 for trainee in trainees:
  statuses=status_by_user.get(trainee["id"],{})
  trainee["submitted_count"]=sum(1 for key in expected if key in statuses)
  trainee["approved_count"]=sum(1 for key in expected if statuses.get(key)=="approved")
  trainee["eligible"]=len(statuses.keys() & expected)==len(expected) and all(statuses.get(key)=="approved" for key in expected)
 return {"required":required,"tasks":tasks,"progress":p,"config":cfg,"review_queue":queue,"can_review":reviewer,"eligible":required and all(x["approved"]==x["total"] for x in p.values()),"trainees":trainees,"review_queue_limited":len(queue)>=300}

@app.post("/api/internship/submit-bundle")
async def internship_submit_bundle(req:Request,manifest:str=Form(...),photos:list[UploadFile]=File(...)):
 u=require_user(req)
 if u["role"]!="Стажёр":raise HTTPException(403,"Сдавать стажировку могут только стажёры.")
 sections=program_config()["sections"]
 try:submitted_manifest=json.loads(manifest)
 except Exception:raise HTTPException(400,"Не удалось прочитать список разделов.")
 expected_manifest=[{"name":x["name"],"count":x["count"],"screenshots":x["screenshots"],"title":x["title"]} for x in sections]
 if submitted_manifest!=expected_manifest:raise HTTPException(409,"Программа стажировки изменилась. Обновите страницу и заполните её заново.")
 expected_count=sum(x["count"]*x["screenshots"] for x in sections)
 if len(photos)!=expected_count:raise HTTPException(400,f"Для полного комплекта нужно ровно {expected_count} фотографий. Сейчас выбрано {len(photos)}.")
 with connect() as c:
  old=[dict(x) for x in c.execute("SELECT category,task_no,status FROM internship_tasks WHERE user_id=?",(u["id"],))]
  if any(x["status"] in ("pending","approved") for x in old):
   raise HTTPException(409,"Комплект уже отправлен или часть заданий зачтена. Обновите страницу и проверьте статус.")
 media_records=[];batch=[];file_index=0;total_bytes=0;submitted=now()
 for section in sections:
  for task_no in range(1,section["count"]+1):
   paths=[]
   for _ in range(section["screenshots"]):
    photo=photos[file_index];file_index+=1
    ext={"image/jpeg":".jpg","image/png":".png","image/webp":".webp"}.get(photo.content_type)
    data=await photo.read(8*1024*1024+1)
    total_bytes+=len(data)
    if not ext or not data or len(data)>8*1024*1024 or not valid_image(data,photo.content_type):
     raise HTTPException(400,"Каждый файл должен быть корректным JPG, PNG или WEBP до 8 МБ.")
    if total_bytes>75*1024*1024:raise HTTPException(413,"Общий размер комплекта после сжатия не должен превышать 75 МБ. Уменьшите размер фото и повторите отправку.")
    name=secrets.token_hex(20)+ext
    if DATABASE_URL:media_records.append((name,photo.content_type,data,submitted))
    else:await run_in_threadpool((UPLOADS/name).write_bytes,data)
    paths.append("/media/"+name if DATABASE_URL else "/uploads/"+name)
   batch.append((section["name"],task_no,section["title"],json.dumps(paths,ensure_ascii=False)))
 def persist_bundle():
  with connect() as c:
   old=[dict(x) for x in c.execute("SELECT category,task_no,status,id FROM internship_tasks WHERE user_id=?",(u["id"],))]
   if any(x["status"] in ("pending","approved") for x in old):
    raise HTTPException(409,"Комплект уже отправлен или часть заданий зачтена.")
   if DATABASE_URL:
    for record in media_records:c.execute("INSERT INTO media(id,mime,data,created) VALUES(?,?,?,?)",record)
   for category,task_no,title,paths_json in batch:
    previous=next((x for x in old if x["category"]==category and int(x["task_no"])==task_no),None)
    if previous:
     c.execute("UPDATE internship_tasks SET title=?,photo=?,status='pending',review_note='',submitted=?,reviewed=NULL,reviewed_by=NULL WHERE id=?",(title,paths_json,submitted,previous["id"]))
    else:
     c.execute("INSERT INTO internship_tasks(user_id,category,task_no,title,photo,status,submitted) VALUES(?,?,?,?,?,'pending',?)",(u["id"],category,task_no,title,paths_json,submitted))
   c.commit()
 await run_in_threadpool(persist_bundle)
 await run_in_threadpool(audit,u["nickname"],u["nickname"],"Отправлен полный комплект стажировки",str(len(sections))+" разделов · "+str(len(batch))+" заданий · "+str(len(photos))+" фотографий")
 await run_in_threadpool(vk_send,"Полный комплект стажировки отправлен на проверку\\nСотрудник: "+u["nickname"]+"\\nРазделов: "+str(len(sections))+"\\nЗаданий: "+str(len(batch))+"\\nФотографий: "+str(len(photos)))
 return {"ok":True,"sections":len(sections),"tasks":len(batch),"photos":len(photos)}

@app.post("/api/internship/submit")
async def internship_submit(req:Request,category:str=Form(...),photos:list[UploadFile]=File(...)):
 u=require_user(req)
 if u["role"]!="Стажёр":raise HTTPException(403,"Сдавать стажировку могут только стажёры.")
 sections=program_config()["sections"]
 section=next((x for x in sections if x["name"]==category),None)
 if not section:raise HTTPException(400,"Такого раздела нет в действующей программе стажировки.")
 expected=section["count"]*section["screenshots"]
 if expected>40:raise HTTPException(400,"В одном разделе допускается не более 40 скриншотов.")
 if len(photos)!=expected:raise HTTPException(400,f"Для раздела «{category}» нужно ровно {expected} фотографий. Сейчас выбрано {len(photos)}.")
 with connect() as c:
  old_rows=[dict(x) for x in c.execute("SELECT id,task_no,status FROM internship_tasks WHERE user_id=? AND category=? ORDER BY task_no",(u["id"],category))]
  approved=sum(1 for x in old_rows if x["status"]=="approved")
  pending=sum(1 for x in old_rows if x["status"]=="pending")
  if approved==section["count"]:raise HTTPException(409,"Этот раздел уже полностью зачтён.")
  if approved:raise HTTPException(409,"В разделе есть ранее зачтённые задания. Обратитесь к руководителю для сверки.")
  if pending:raise HTTPException(409,"Этот раздел уже отправлен и ожидает проверки.")
 batch=[];media_records=[];index=0;total_bytes=0
 for task_no in range(1,section["count"]+1):
  paths=[]
  for photo in photos[index:index+section["screenshots"]]:
   index+=1
   ext={"image/jpeg":".jpg","image/png":".png","image/webp":".webp"}.get(photo.content_type)
   data=await photo.read(8*1024*1024+1)
   total_bytes+=len(data)
   if not ext or not data or len(data)>8*1024*1024 or not valid_image(data,photo.content_type):raise HTTPException(400,"Каждый файл должен быть корректным JPG, PNG или WEBP до 8 МБ.")
   if total_bytes>80*1024*1024:raise HTTPException(413,"Общий размер одного раздела не должен превышать 80 МБ.")
   name=secrets.token_hex(20)+ext
   if DATABASE_URL:media_records.append((name,photo.content_type,data,now()))
   else:await run_in_threadpool((UPLOADS/name).write_bytes,data)
   paths.append("/media/"+name if DATABASE_URL else "/uploads/"+name)
  batch.append((task_no,section["title"],json.dumps(paths,ensure_ascii=False)))
 submitted=now()
 def persist_section():
  with connect() as c:
   if DATABASE_URL:
    for record in media_records:c.execute("INSERT INTO media(id,mime,data,created) VALUES(?,?,?,?)",record)
   for number,title,paths_json in batch:
    old=c.execute("SELECT * FROM internship_tasks WHERE user_id=? AND category=? AND task_no=?",(u["id"],category,number)).fetchone()
    if old:
     if old["status"]=="approved":raise HTTPException(409,"Одно из заданий уже зачтено. Загрузка отменена.")
     c.execute("UPDATE internship_tasks SET title=?,photo=?,status='pending',review_note='',submitted=?,reviewed=NULL,reviewed_by=NULL WHERE id=?",(title,paths_json,submitted,old["id"]))
    else:c.execute("INSERT INTO internship_tasks(user_id,category,task_no,title,photo,status,submitted) VALUES(?,?,?,?,?,'pending',?)",(u["id"],category,number,title,paths_json,submitted))
   c.commit()
 await run_in_threadpool(persist_section)
 photo_count=len(photos)
 await run_in_threadpool(audit,u["nickname"],u["nickname"],"Отправлен раздел стажировки",category+" · "+str(section["count"])+" заданий · "+str(photo_count)+" фотографий")
 await run_in_threadpool(vk_send,"Раздел стажировки отправлен на проверку\\nСотрудник: "+u["nickname"]+"\\nРаздел: "+category+"\\nЗаданий: "+str(section["count"])+"\\nФотографий: "+str(photo_count))
 return {"ok":True,"category":category,"tasks":section["count"],"photos":photo_count}

@app.post("/api/internship/promote/{uid}")
def internship_promote_legacy(uid:int,req:Request):
 actor=require_user(req)
 if not manager(actor):raise HTTPException(403,"Недостаточно прав.")
 raise HTTPException(410,"Используйте пошаговую проверку полного комплекта стажировки.")
@app.post("/api/internship/task/{task_id}/{decision}")
def internship_task_decision(task_id:int,decision:str,req:Request,note:str=Form("")):
 actor=require_user(req)
 if not manager(actor):raise HTTPException(403,"Решение по стажировке доступно только начальнику и заместителю.")
 if decision not in ("approve","reject"):raise HTTPException(400,"Неизвестное решение.")
 note=note.strip()
 if decision=="reject" and len(note)<3:raise HTTPException(400,"Укажите причину отклонения (не менее 3 символов).")
 if len(note)>500:raise HTTPException(400,"Комментарий не должен превышать 500 символов.")
 with connect() as c:
  row=c.execute("SELECT t.*,u.nickname,u.status AS user_status,u.role AS user_role FROM internship_tasks t JOIN users u ON u.id=t.user_id WHERE t.id=?",(task_id,)).fetchone()
  if not row or row["user_status"]!="approved" or row["user_role"]!="Стажёр":raise HTTPException(404,"Задание или стажёр не найдены.")
  if row["status"]!="pending":raise HTTPException(409,"Это задание уже проверено другим руководителем.")
  changed=c.execute("UPDATE internship_tasks SET status=?,review_note=?,reviewed=?,reviewed_by=? WHERE id=? AND status='pending'",("approved" if decision=="approve" else "rejected",note,now(),actor["nickname"],task_id))
  if changed.rowcount!=1:raise HTTPException(409,"Задание уже проверено другим руководителем.")
  if decision=="reject":
   # Deactivate the trainee account immediately; keep the record for audit and appeals.
   c.execute("UPDATE users SET status='removed' WHERE id=? AND status='approved' AND role='Стажёр'",(row["user_id"],))
   c.execute("UPDATE internship_tasks SET status='rejected',review_note=?,reviewed=?,reviewed_by=? WHERE user_id=? AND status='pending'",("Аккаунт закрыт: не пройдено задание «"+str(row["title"] or row["category"])+"». "+note,now(),actor["nickname"],row["user_id"]))
  c.commit()
 action="Задание стажировки зачтено" if decision=="approve" else "Стажёр исключён после отклонения задания"
 audit(actor["nickname"],row["nickname"],action,str(row["category"])+" №"+str(row["task_no"])+((" · "+note) if note else ""))
 vk_send(("Задание стажировки зачтено" if decision=="approve" else "Стажёр исключён из ОРЛС: не пройдено задание")+"\\nСотрудник: "+row["nickname"]+"\\nЗадание: "+str(row["title"] or row["category"])+" №"+str(row["task_no"])+"\\nПроверил: "+actor["nickname"]+(("\\nПричина: "+note) if note else ""))
 return {"ok":True,"decision":decision,"account_removed":decision=="reject"}

@app.post("/api/internship/section/{uid}/{category}/{decision}")
def internship_section_decision(uid:int,category:str,decision:str,req:Request,note:str=Form("")):
 actor=require_user(req)
 if not manager(actor):raise HTTPException(403,"Решение по стажировке доступно только начальнику и заместителю.")
 if decision not in ("approve","reject"):raise HTTPException(400,"Неизвестное решение.")
 note=note.strip()
 if len(note)>500:raise HTTPException(400,"Комментарий не должен превышать 500 символов.")
 section=next((x for x in program_config()["sections"] if x["name"]==category),None)
 if not section:raise HTTPException(404,"Раздел стажировки не найден.")
 with connect() as c:
  target=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
  if not target or target["status"]!="approved" or target["role"]!="Стажёр":raise HTTPException(404,"Стажёр не найден или уже обработан.")
  rows=[dict(x) for x in c.execute("SELECT id,status FROM internship_tasks WHERE user_id=? AND category=? ORDER BY task_no",(uid,category))]
  if len(rows)!=section["count"]:raise HTTPException(400,"В разделе не хватает заданий. Попросите стажёра отправить полный комплект.")
  if any(x["status"]!="pending" for x in rows):raise HTTPException(409,"Этот раздел уже обработан другим руководителем. Обновите очередь проверки.")
  if decision=="approve":
   c.execute("UPDATE internship_tasks SET status='approved',review_note='',reviewed=?,reviewed_by=? WHERE user_id=? AND category=? AND status='pending'",(now(),actor["nickname"],uid,category))
  else:
   c.execute("UPDATE internship_tasks SET status='rejected',review_note=?,reviewed=?,reviewed_by=? WHERE user_id=? AND status='pending'",(note or "Не пройден критерий «"+category+"».",now(),actor["nickname"],uid))
   c.execute("UPDATE users SET status='removed' WHERE id=? AND status='approved' AND role='Стажёр'",(uid,))
  c.commit()
 action="Критерий стажировки зачтён" if decision=="approve" else "Стажёр исключён после отклонения критерия"
 audit(actor["nickname"],target["nickname"],action,category+((" · "+note) if note else ""))
 vk_send(("Критерий стажировки зачтён" if decision=="approve" else "Стажёр исключён из ОРЛС: критерий не пройден")+"\\nСотрудник: "+target["nickname"]+"\\nКритерий: "+category+"\\nРешение: "+actor["nickname"]+(("\\nПричина: "+note) if note else ""))
 return {"ok":True,"decision":decision,"category":category,"account_removed":decision=="reject"}
@app.post("/api/internship/bundle/{uid}/{decision}")
def internship_bundle_decision(uid:int,decision:str,req:Request,note:str=Form("")):
 actor=require_user(req)
 if not manager(actor):raise HTTPException(403,"Решение по стажировке доступно только начальнику и заместителю.")
 if decision not in ("approve","reject"):raise HTTPException(400,"Неизвестное решение.")
 note=note.strip()
 if len(note)>500:raise HTTPException(400,"Причина не должна превышать 500 символов.")
 if decision=="reject" and len(note)<3:raise HTTPException(400,"Укажите причину отклонения.")
 cfg=program_config()["sections"]
 expected={(x["name"],n) for x in cfg for n in range(1,x["count"]+1)}
 with connect() as c:
  target=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
  if not target or target["status"]!="approved" or target["role"]!="Стажёр":raise HTTPException(404,"Стажёр не найден или уже обработан.")
  tasks=[dict(x) for x in c.execute("SELECT * FROM internship_tasks WHERE user_id=?",(uid,)).fetchall() if (x["category"],int(x["task_no"])) in expected]
  found={(x["category"],int(x["task_no"])) for x in tasks}
  if found!=expected:raise HTTPException(400,"Стажировка отправлена не полностью. Нельзя вынести итоговый вердикт.")
  if any(x["status"]!="pending" for x in tasks):raise HTTPException(409,"Часть заданий уже обработана. Обновите страницу.")
  if decision=="approve":
   c.execute("UPDATE internship_tasks SET status='approved',review_note='',reviewed=?,reviewed_by=? WHERE user_id=? AND status='pending'",(now(),actor["nickname"],uid))
   changed=c.execute("UPDATE users SET role='Инструктор' WHERE id=? AND status='approved' AND role='Стажёр'",(uid,))
   if changed.rowcount!=1:raise HTTPException(409,"Статус стажёра уже изменён другим руководителем.")
  else:
   c.execute("UPDATE internship_tasks SET status='rejected',review_note=?,reviewed=?,reviewed_by=? WHERE user_id=? AND status='pending'",("Стажировка отклонена: "+note,now(),actor["nickname"],uid))
   c.execute("UPDATE users SET status='removed' WHERE id=? AND status='approved' AND role='Стажёр'",(uid,))
  c.commit()
 if decision=="approve":
  audit(actor["nickname"],target["nickname"],"Стажировка завершена","Все критерии просмотрены и одобрены; назначен инструктором")
  vk_send("Стажировка завершена\\nСотрудник: "+target["nickname"]+"\\nНовая должность: Инструктор\\nРешение: "+actor["nickname"])
 else:
  audit(actor["nickname"],target["nickname"],"Стажировка отклонена","Аккаунт закрыт. Причина: "+note)
  vk_send("Стажировка отклонена\\nСотрудник: "+target["nickname"]+"\\nАккаунт закрыт\\nПричина: "+note+"\\nРешение: "+actor["nickname"])
 return {"ok":True,"decision":decision,"role":"Инструктор" if decision=="approve" else None,"account_removed":decision=="reject"}


@app.post("/api/internship/{task_id}/{decision}")
def internship_review_legacy(task_id:int,decision:str,req:Request,note:str=Form("")):
 actor=require_user(req)
 if not manager(actor):raise HTTPException(403,"Нет прав на проверку.")
 raise HTTPException(410,"Работы проверяются только комплектом: экзамены, лекции и практики последовательно.")
@app.get("/api/program")
def get_program(req:Request):
 u=require_user(req)
 with connect() as c:r=c.execute("SELECT criteria,updated,updated_by FROM program_config WHERE id=1").fetchone()
 with connect() as c:pending=c.execute("SELECT COUNT(*) AS n FROM internship_tasks WHERE status='pending'").fetchone()["n"]
 return {"criteria":r["criteria"] if r else "","config":program_config(),"updated":r["updated"] if r else None,"updated_by":r["updated_by"] if r else None,"can_edit":manager(u),"pending_tasks":pending}
@app.post("/api/program")
def save_program(req:Request,criteria:str=Form(...)):
 u=require_user(req)
 if not manager(u):raise HTTPException(403,"Изменять программу может только начальник или заместитель.")
 if len(criteria)>30000:raise HTTPException(413,"Критерии слишком большие.")
 try:
  data=json.loads(criteria);sections=data.get("sections") if isinstance(data,dict) else None
  if not isinstance(sections,list) or not sections or len(sections)>12:raise ValueError()
  seen=set()
  for item in sections:
   if not isinstance(item,dict):raise ValueError()
   name=str(item.get("name","")).strip();title=str(item.get("title","")).strip();count=int(item.get("count",0));shots=int(item.get("screenshots",0))
   if not name or len(name)>60 or not title or len(title)>180 or name.casefold() in seen or not 1<=count<=30 or not 1<=shots<=10:raise ValueError()
   seen.add(name.casefold())
  if sum(int(x.get("count",0))*int(x.get("screenshots",0)) for x in sections)>40:raise ValueError()
 except Exception:raise HTTPException(400,"Проверьте разделы: уникальные названия до 60 символов, описание до 180, задания 1–30, скриншоты 1–10; всего не более 40 файлов.")
 # Do not silently invalidate work that is currently waiting for a manager's review.
 with connect() as c:
  pending=c.execute("SELECT COUNT(*) AS n FROM internship_tasks WHERE status='pending'").fetchone()["n"]
  # Existing submitted work and photos remain intact; the updated template applies to future submissions.
  c.execute("UPDATE program_config SET criteria=?,updated=?,updated_by=? WHERE id=1",(json.dumps(data,ensure_ascii=False),now(),u["nickname"]))
  c.commit()
 total_tasks=sum(x["count"] for x in sections);total_photos=sum(x["count"]*x["screenshots"] for x in sections)
 audit(u["nickname"],"Программа стажировки","Изменены критерии",f"{len(sections)} разделов · {total_tasks} заданий · {total_photos} скриншотов")
 return {"ok":True,"sections":len(sections),"tasks":total_tasks,"screenshots":total_photos}


async def deadline_sweeper():
 while True:
  try:await run_in_threadpool(process_deadlines)
  except Exception:log.exception("Automatic deadline processing failed")
  await asyncio.sleep(60)
@app.on_event("startup")
async def start_deadline_sweeper():
 asyncio.create_task(deadline_sweeper())

@app.get("/api/notifications")
def get_notifications(req:Request):
 u=require_user(req);process_deadlines()
 with connect() as c:
  items=[dict(x) for x in c.execute("SELECT id,title,body,kind,created,read_at FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 100",(u["id"],))]
 return {"items":items,"unread":sum(1 for x in items if not x["read_at"])}
@app.post("/api/notifications/{nid}/read")
def read_notification(nid:int,req:Request):
 u=require_user(req)
 with connect() as c:c.execute("UPDATE notifications SET read_at=? WHERE id=? AND user_id=? AND read_at IS NULL",(now(),nid,u["id"]));c.commit()
 return {"ok":True}
@app.post("/api/notifications/read-all")
def read_all_notifications(req:Request):
 u=require_user(req)
 with connect() as c:c.execute("UPDATE notifications SET read_at=? WHERE user_id=? AND read_at IS NULL",(now(),u["id"]));c.commit()
 return {"ok":True}
@app.post("/api/admin/reprimands/issue")
def issue_employee_reprimand(req:Request,uid:int=Form(...),article:str=Form(...),details:str=Form(...)):
 actor=require_user(req)
 if not manager(actor):raise HTTPException(403,"Выдавать выговоры может только руководство.")
 article=article.strip()[:80];details=details.strip()[:2000]
 if len(article)<2 or len(details)<5:raise HTTPException(400,"Укажите статью ВУ и подробности нарушения.")
 with connect() as c:
  target=c.execute("SELECT id,nickname,role,status FROM users WHERE id=?",(uid,)).fetchone()
  if not target or target["status"]!="approved":raise HTTPException(404,"Активный сотрудник не найден.")
  # One active reprimand per employee prevents duplicate evidence flows.
  active=c.execute("SELECT id FROM employee_reprimands WHERE user_id=? AND status='active' ORDER BY id DESC LIMIT 1",(uid,)).fetchone()
  if active:raise HTTPException(409,"У сотрудника уже есть действующий выговор. Сначала закройте его.")
  issued=now()
  # Keep due_at populated for compatibility; it is not used as a deadline.
  due=issued
  if DATABASE_URL:rid=c.execute("INSERT INTO employee_reprimands(user_id,article,details,issued_by,issued_at,due_at) VALUES(?,?,?,?,?,?) RETURNING id",(uid,article,details,actor["nickname"],issued,due)).fetchone()["id"]
  else:rid=c.execute("INSERT INTO employee_reprimands(user_id,article,details,issued_by,issued_at,due_at) VALUES(?,?,?,?,?,?)",(uid,article,details,actor["nickname"],issued,due)).lastrowid
  # Criteria are not rendered as a checklist. The employee adds the evidence topics
  # required for the single, final review in the history screen.
  c.execute("INSERT INTO disciplinary_tasks(reprimand_id,category,title,required) VALUES(?,?,?,?)",(rid,"evidence","Фотоотчёт по нарушению",1))
  c.execute("INSERT INTO notifications(user_id,title,body,kind,created) VALUES(?,?,?,?,?)",(uid,"Вам выдан внутренний выговор","Статья ВУ: "+article+". КД и автоматического срока нет. Подготовьте материалы и отправьте их одним отчётом в разделе «История выговоров».","warning",issued))
  c.commit()
 audit(actor["nickname"],target["nickname"],"Выдан внутренний выговор","№"+str(rid)+" · "+article)
 return {"ok":True,"id":rid,"due_at":due}

@app.delete("/api/admin/disciplinary/{rid}")
def delete_employee_reprimand(rid:int,req:Request):
 actor=require_user(req)
 if not manager(actor):raise HTTPException(403,"Удалять выговоры может только руководство.")
 with connect() as c:
  rep=c.execute("SELECT r.*,u.nickname FROM employee_reprimands r JOIN users u ON u.id=r.user_id WHERE r.id=?",(rid,)).fetchone()
  if not rep:raise HTTPException(404,"Выговор не найден.")
  tasks=[dict(x) for x in c.execute("SELECT photos FROM disciplinary_tasks WHERE reprimand_id=?",(rid,))]
  media_names=[]
  for task in tasks:
   try:
    for path in json.loads(task.get("photos") or "[]"):
     if isinstance(path,str) and (path.startswith("/media/") or path.startswith("/uploads/")):media_names.append(path.rsplit("/",1)[-1])
   except Exception:pass
  c.execute("DELETE FROM disciplinary_tasks WHERE reprimand_id=?",(rid,))
  c.execute("DELETE FROM employee_reprimands WHERE id=?",(rid,));c.commit()
 if DATABASE_URL and media_names:
  with connect() as c:
   for name in media_names:c.execute("DELETE FROM media WHERE id=?",(name,))
   c.commit()
 else:
  for name in media_names:
   if Path(name).name==name:
    try:(UPLOADS/name).unlink(missing_ok=True)
    except OSError:pass
 audit(actor["nickname"],rep["nickname"],"Удалён внутренний выговор","№"+str(rid)+" · "+rep["article"])
 return {"ok":True,"deleted_id":rid}

@app.get("/api/disciplinary")
def get_disciplinary(req:Request):
 u=require_user(req);process_deadlines()
 with connect() as c:
  # Include current and former employees; their disciplinary history belongs to their dossier.
  if manager(u):rows=[dict(x) for x in c.execute("SELECT r.*,u.nickname,u.role,u.status AS employee_status FROM employee_reprimands r JOIN users u ON u.id=r.user_id ORDER BY r.id DESC LIMIT 300")]
  else:rows=[dict(x) for x in c.execute("SELECT r.*,u.nickname,u.role,u.status AS employee_status FROM employee_reprimands r JOIN users u ON u.id=r.user_id WHERE r.user_id=? ORDER BY r.id DESC",(u["id"],))]
  for r in rows:
   r["tasks"]=[dict(x) for x in c.execute("SELECT * FROM disciplinary_tasks WHERE reprimand_id=? ORDER BY id",(r["id"],))]
   try:
    issued_at=datetime.fromisoformat(str(r["issued_at"]).replace("Z","+00:00"))
    if issued_at.tzinfo is None:issued_at=issued_at.replace(tzinfo=timezone.utc)
    elapsed=max(0,int((datetime.now(timezone.utc)-issued_at.astimezone(timezone.utc)).total_seconds()))
   except Exception:elapsed=0
   r["elapsed_hours"]=elapsed//3600;r["elapsed_days"]=elapsed//86400
 return {"items":rows or [],"can_issue":manager(u),"can_review":manager(u)}

@app.post("/api/disciplinary/{rid}/submit-bundle")
async def submit_disciplinary_bundle(rid:int,req:Request,manifest:str=Form(...),photos:list[UploadFile]=File(...)):
 u=require_user(req)
 try:items=json.loads(manifest)
 except Exception:raise HTTPException(400,"Некорректный состав отчёта.")
 if not isinstance(items,list) or not items:raise HTTPException(400,"Заполните все темы отчёта.")
 if not 1<=len(photos)<=40:raise HTTPException(400,"Прикрепите от 1 до 40 фотографий ко всему отчёту.")
 parsed=[];total=0
 for photo in photos:
  ext={"image/jpeg":".jpg","image/png":".png","image/webp":".webp"}.get(photo.content_type);data=await photo.read(8*1024*1024+1);total+=len(data)
  if not ext or not data or len(data)>8*1024*1024 or not valid_image(data,photo.content_type):raise HTTPException(400,"Допустимы JPG, PNG или WEBP до 8 МБ.")
  if total>40*1024*1024:raise HTTPException(413,"Общий размер фото не должен превышать 40 МБ.")
  name=secrets.token_hex(20)+ext;parsed.append((name,photo.content_type,data,now()))
 mapping={}
 for item in items:
  try:tid=int(item["task_id"]);indices=item["photo_indices"];note=str(item.get("note","")).strip()[:2000]
  except Exception:raise HTTPException(400,"Проверьте заполнение каждой темы.")
  if not isinstance(indices,list) or not indices or any(not isinstance(i,int) or i<0 or i>=len(parsed) for i in indices):raise HTTPException(400,"К каждой теме приложите фотографии.")
  if tid in mapping:raise HTTPException(400,"Повторяется тема отчёта.")
  mapping[tid]=(indices,note)
 with connect() as c:
  rep=c.execute("SELECT * FROM employee_reprimands WHERE id=? AND user_id=?",(rid,u["id"])).fetchone()
  if not rep or rep["status"]!="active":raise HTTPException(404,"Действующий выговор не найден.")
  tasks=[dict(x) for x in c.execute("SELECT * FROM disciplinary_tasks WHERE reprimand_id=? ORDER BY id",(rid,))]
  if len(tasks)!=len(mapping) or {int(x["id"]) for x in tasks}!=set(mapping):raise HTTPException(400,"Отчёт должен содержать каждую тему выговора.")
  if any(t["status"]=="approved" for t in tasks):raise HTTPException(409,"Часть заданий уже зачтена; обратитесь к руководству.")
  if DATABASE_URL:
   for name,mime,data,created in parsed:c.execute("INSERT INTO media(id,mime,data,created) VALUES(?,?,?,?)",(name,mime,data,created))
  else:
   for name,mime,data,created in parsed:await run_in_threadpool((UPLOADS/name).write_bytes,data)
  for t in tasks:
   indices,note=mapping[int(t["id"])]
   paths=["/media/"+parsed[i][0] if DATABASE_URL else "/uploads/"+parsed[i][0] for i in indices]
   c.execute("UPDATE disciplinary_tasks SET photos=?,status='pending',submitted=?,review_note=? WHERE id=?",(json.dumps(paths),now(),note,t["id"]))
  managers=[x["id"] for x in c.execute("SELECT id FROM users WHERE status='approved' AND role IN ('Начальник отдела','Заместитель начальника','Куратор ОРЛС')")]
  for mid in managers:c.execute("INSERT INTO notifications(user_id,title,body,kind,created) VALUES(?,?,?,?,?)",(mid,"Полный отчёт по выговору на проверке",u["nickname"]+" отправил весь комплект фотоотчётов по выговору №"+str(rid),"warning",now()))
  c.commit()
 audit(u["nickname"],u["nickname"],"Отправлен полный отчёт для снятия выговора","Выговор №"+str(rid))
 return {"ok":True,"submitted":len(tasks)}
@app.post("/api/disciplinary/{rid}/decision")
def decide_disciplinary_bundle(rid:int,decision:str,req:Request,note:str=Form("")):
 actor=require_user(req)
 if not manager(actor):raise HTTPException(403,"Проверять отчёты может только руководство.")
 if decision not in ("approve","reject"):raise HTTPException(400,"Неизвестное решение.")
 note=note.strip()[:1000]
 if decision=="reject" and len(note)<3:raise HTTPException(400,"Укажите причину возврата.")
 with connect() as c:
  rep=c.execute("SELECT r.*,u.nickname FROM employee_reprimands r JOIN users u ON u.id=r.user_id WHERE r.id=?",(rid,)).fetchone()
  if not rep or rep["status"]!="active":raise HTTPException(404,"Действующий выговор не найден.")
  tasks=[dict(x) for x in c.execute("SELECT * FROM disciplinary_tasks WHERE reprimand_id=? ORDER BY id",(rid,))]
  if not tasks or any(t["status"]!="pending" for t in tasks):raise HTTPException(409,"Полный комплект ещё не отправлен или уже обработан.")
  if decision=="approve":
   c.execute("UPDATE disciplinary_tasks SET approved=required,status='approved',reviewed=?,reviewed_by=?,review_note='' WHERE reprimand_id=?",(now(),actor["nickname"],rid))
   c.execute("UPDATE employee_reprimands SET status='cleared',cleared_at=?,cleared_by=? WHERE id=? AND status='active'",(now(),actor["nickname"],rid))
   title="Выговор снят";body="Полный фотоотчёт одобрен руководством. Выговор №"+str(rid)+" снят."
  else:
   c.execute("UPDATE disciplinary_tasks SET status='rejected',reviewed=?,reviewed_by=?,review_note=? WHERE reprimand_id=?",(now(),actor["nickname"],note,rid))
   title="Отчёт возвращён на доработку";body="Отчёт по выговору №"+str(rid)+" возвращён. Причина: "+note
  c.execute("INSERT INTO notifications(user_id,title,body,kind,created) VALUES(?,?,?,?,?)",(rep["user_id"],title,body,"success" if decision=="approve" else "warning",now()));c.commit()
 audit(actor["nickname"],rep["nickname"],"Рассмотрен полный отчёт по выговору",str(rid)+" · "+decision+((" · "+note) if note else ""))
 return {"ok":True,"cleared":decision=="approve"}
@app.post("/api/disciplinary/{task_id}/submit")
async def submit_disciplinary_task(task_id:int,req:Request,details:str=Form(""),photos:list[UploadFile]=File(...)):
 u=require_user(req)
 if not 1<=len(photos)<=10:raise HTTPException(400,"Прикрепите от 1 до 10 фотографий.")
 details=details.strip()[:2000]
 paths=[];records=[];total=0
 for photo in photos:
  ext={"image/jpeg":".jpg","image/png":".png","image/webp":".webp"}.get(photo.content_type);data=await photo.read(8*1024*1024+1);total+=len(data)
  if not ext or not data or len(data)>8*1024*1024 or not valid_image(data,photo.content_type):raise HTTPException(400,"Допустимы корректные JPG, PNG или WEBP до 8 МБ.")
  if total>40*1024*1024:raise HTTPException(413,"Общий размер фото не должен превышать 40 МБ.")
  name=secrets.token_hex(20)+ext
  if DATABASE_URL:records.append((name,photo.content_type,data,now()))
  else:await run_in_threadpool((UPLOADS/name).write_bytes,data)
  paths.append("/media/"+name if DATABASE_URL else "/uploads/"+name)
 with connect() as c:
  task=c.execute("SELECT t.*,r.user_id,r.status AS reprimand_status,u.nickname FROM disciplinary_tasks t JOIN employee_reprimands r ON r.id=t.reprimand_id JOIN users u ON u.id=r.user_id WHERE t.id=?",(task_id,)).fetchone()
  if not task or task["user_id"]!=u["id"]:raise HTTPException(404,"Задание не найдено.")
  if task["reprimand_status"]!="active" or task["status"]=="approved":raise HTTPException(409,"Это задание уже закрыто.")
  if DATABASE_URL:
   for rec in records:c.execute("INSERT INTO media(id,mime,data,created) VALUES(?,?,?,?)",rec)
  c.execute("UPDATE disciplinary_tasks SET photos=?,status='pending',submitted=?,review_note=? WHERE id=?",(json.dumps(paths),now(),details,task_id))
  managers=[x["id"] for x in c.execute("SELECT id FROM users WHERE status='approved' AND role IN ('Начальник отдела','Заместитель начальника','Куратор ОРЛС')")]
  for mid in managers:c.execute("INSERT INTO notifications(user_id,title,body,kind,created) VALUES(?,?,?,?,?)",(mid,"Отчёт по выговору на проверке",u["nickname"]+" отправил фотоотчёт: "+task["title"],"warning",now()))
  c.commit()
 audit(u["nickname"],u["nickname"],"Отправлен отчёт для снятия выговора",task["title"])
 return {"ok":True}
@app.post("/api/disciplinary/{task_id}/{decision}")
def decide_disciplinary_task(task_id:int,decision:str,req:Request,note:str=Form("")):
 actor=require_user(req)
 if not manager(actor):raise HTTPException(403,"Проверять отчёты может только руководство.")
 if decision not in ("approve","reject"):raise HTTPException(400,"Неизвестное решение.")
 note=note.strip()[:500]
 if decision=="reject" and len(note)<3:raise HTTPException(400,"Укажите причину отказа.")
 with connect() as c:
  t=c.execute("SELECT t.*,r.user_id,r.id reprimand_id,r.status reprimand_status,u.nickname FROM disciplinary_tasks t JOIN employee_reprimands r ON r.id=t.reprimand_id JOIN users u ON u.id=r.user_id WHERE t.id=?",(task_id,)).fetchone()
  if not t or t["status"]!="pending" or t["reprimand_status"]!="active":raise HTTPException(409,"Отчёт уже обработан или выговор закрыт.")
  if decision=="approve":
   c.execute("UPDATE disciplinary_tasks SET approved=required,status='approved',reviewed=?,reviewed_by=?,review_note='' WHERE id=?",(now(),actor["nickname"],task_id))
  else:c.execute("UPDATE disciplinary_tasks SET status='rejected',reviewed=?,reviewed_by=?,review_note=? WHERE id=?",(now(),actor["nickname"],note,task_id))
  pending=c.execute("SELECT COUNT(*) n FROM disciplinary_tasks WHERE reprimand_id=? AND status!='approved'",(t["reprimand_id"],)).fetchone()["n"]
  if decision=="approve" and pending==0:
   c.execute("UPDATE employee_reprimands SET status='cleared',cleared_at=?,cleared_by=? WHERE id=? AND status='active'",(now(),actor["nickname"],t["reprimand_id"]))
   c.execute("INSERT INTO notifications(user_id,title,body,kind,created) VALUES(?,?,?,?,?)",(t["user_id"],"Внутренний выговор снят","Все задания выполнены и одобрены руководством. Выговор №"+str(t["reprimand_id"])+" закрыт.","success",now()))
  else:
   c.execute("INSERT INTO notifications(user_id,title,body,kind,created) VALUES(?,?,?,?,?)",(t["user_id"],"Отчёт по выговору "+("одобрен" if decision=="approve" else "отклонён"),t["title"]+(" зачтено." if decision=="approve" else ". Причина: "+note),"info" if decision=="approve" else "warning",now()))
  c.commit()
 audit(actor["nickname"],t["nickname"],"Проверен отчёт по выговору",t["title"]+" · "+decision+((" · "+note) if note else ""))
 return {"ok":True,"cleared":decision=="approve" and pending==0}
@app.get("/api/dossier/{uid}")
def employee_dossier(uid:int,req:Request):
 actor=require_user(req)
 if actor.get("status")!="approved":raise HTTPException(403,"Личные дела доступны только сотрудникам отдела.")
 with connect() as c:
  target=c.execute("SELECT id,nickname,game_mask,rank,role,status,avatar,join_date,created FROM users WHERE id=?",(uid,)).fetchone()
  if not target:raise HTTPException(404,"Сотрудник не найден.")
  roles=[dict(x) for x in c.execute("SELECT old_role,new_role,changed_by,created FROM role_history WHERE user_id=? ORDER BY id DESC",(uid,))]
  presence=c.execute("SELECT * FROM employee_presence WHERE user_id=?",(uid,)).fetchone()
  reprimands=[dict(x) for x in c.execute("SELECT id,article,details,issued_by,issued_at,due_at,status,cleared_at,cleared_by FROM employee_reprimands WHERE user_id=? ORDER BY id DESC",(uid,))]
  tasks=[dict(x) for x in c.execute("SELECT t.*,r.article FROM disciplinary_tasks t JOIN employee_reprimands r ON r.id=t.reprimand_id WHERE r.user_id=? ORDER BY t.id DESC",(uid,))]
  internship=[dict(x) for x in c.execute("SELECT category,task_no,title,status,submitted,reviewed,reviewed_by,review_note FROM internship_tasks WHERE user_id=? ORDER BY id DESC",(uid,))]
  achievements=[dict(x) for x in c.execute("SELECT name,category,description,rarity,reason,created,created_by FROM achievements WHERE user_id=? ORDER BY id DESC",(uid,))]
 return {"user":dict(target),"roles":roles,"presence":dict(presence) if presence else None,"reprimands":reprimands,"disciplinary_tasks":tasks,"internship":internship,"achievements":achievements}

@app.get("/api/reprimands")
def get_reprimands(req:Request):
 u=require_user(req)
 with connect() as c:
  if manager(u):rows=[dict(x) for x in c.execute("SELECT r.*,u.nickname,u.game_mask FROM reprimand_requests r JOIN users u ON u.id=r.user_id ORDER BY r.id DESC")]
  else:rows=[dict(x) for x in c.execute("SELECT * FROM reprimand_requests WHERE user_id=? ORDER BY id DESC",(u["id"],))]
 for row in rows:
  try:row["photos"]=json.loads(row["photos"] or "[]")
  except Exception:row["photos"]=[]
 return {"items":rows,"can_review":manager(u)}
@app.post("/api/reprimands")
async def create_reprimand(req:Request,rank:str=Form(...),details:str=Form(...),photos:list[UploadFile]=File(...)):
 u=require_user(req)
 if len(rank.strip())<2 or len(rank.strip())>60 or len(details.strip())<5 or len(details.strip())>3000:raise HTTPException(400,"Укажите звание (2–60 символов) и пояснение (5–3000 символов).")
 if not 1<=len(photos)<=10:raise HTTPException(400,"Загрузите от 1 до 10 скриншотов.")
 paths=[];media_records=[];total_bytes=0
 for photo in photos:
  ext={"image/jpeg":".jpg","image/png":".png","image/webp":".webp"}.get(photo.content_type);data=await photo.read(8*1024*1024+1)
  total_bytes+=len(data)
  if not ext or not data or len(data)>8*1024*1024 or not valid_image(data,photo.content_type):raise HTTPException(400,"Каждый файл должен быть корректным JPG, PNG или WEBP до 8 МБ.")
  if total_bytes>40*1024*1024:raise HTTPException(413,"Общий размер скриншотов не должен превышать 40 МБ.")
  name=secrets.token_hex(20)+ext
  if DATABASE_URL:media_records.append((name,photo.content_type,data,now()));paths.append("/media/"+name)
  else:
   await run_in_threadpool((UPLOADS/name).write_bytes,data);paths.append("/uploads/"+name)
 def persist_reprimand():
  with connect() as c:
   if DATABASE_URL:
    for record in media_records:c.execute("INSERT INTO media(id,mime,data,created) VALUES(?,?,?,?)",record)
    rid=c.execute("INSERT INTO reprimand_requests(user_id,rank,details,photos,status,created) VALUES(?,?,?,?,'pending',?) RETURNING id",(u["id"],rank.strip(),details.strip(),json.dumps(paths),now())).fetchone()["id"]
   else:rid=c.execute("INSERT INTO reprimand_requests(user_id,rank,details,photos,status,created) VALUES(?,?,?,?,'pending',?)",(u["id"],rank.strip(),details.strip(),json.dumps(paths),now())).lastrowid
   c.commit()
   return rid
 rid=await run_in_threadpool(persist_reprimand)
 await run_in_threadpool(audit,u["nickname"],u["nickname"],"Подана заявка на снятие выговора","Заявка №"+str(rid))
 await run_in_threadpool(vk_send,"Новая заявка на снятие выговора\nСотрудник: "+u["nickname"]+"\nЗаявка №"+str(rid))
 return {"ok":True}
@app.post("/api/reprimands/{rid}/{decision}")
def decide_reprimand(rid:int,decision:str,req:Request,note:str=Form("")):
 u=require_user(req)
 if not manager(u):raise HTTPException(403,"Решение доступно только начальнику и заместителю.")
 if decision not in ("approve","reject"):raise HTTPException(400,"Неизвестное решение.")
 if decision=="reject" and len(note.strip())<3:raise HTTPException(400,"Укажите причину отказа.")
 with connect() as c:
  r=c.execute("SELECT r.*,u.nickname FROM reprimand_requests r JOIN users u ON u.id=r.user_id WHERE r.id=?",(rid,)).fetchone()
  if not r or r["status"]!="pending":raise HTTPException(404,"Заявка уже рассмотрена.")
  changed=c.execute("UPDATE reprimand_requests SET status=?,decision_note=?,decided=?,decided_by=? WHERE id=? AND status='pending'",("approved" if decision=="approve" else "rejected",note.strip(),now(),u["nickname"],rid))
  if changed.rowcount!=1:raise HTTPException(409,"Заявка уже рассмотрена другим руководителем.")
  c.commit()
 audit(u["nickname"],r["nickname"],"Внутренний выговор снят" if decision=="approve" else "Отказано в снятии выговора","Заявка №"+str(rid))
 vk_send(("Внутренний выговор снят" if decision=="approve" else "Заявка на снятие выговора отклонена")+"\nСотрудник: "+r["nickname"]+"\nРешение: "+u["nickname"]+("\nПричина: "+note.strip() if decision=="reject" else ""))
 return {"ok":True}

@app.get("/api/admin")
def admin(req:Request):
 u=require_user(req)
 if not manager(u):raise HTTPException(403,"Недостаточно прав.")
 with connect() as c:
  users=[dict(x) for x in c.execute("SELECT id,nickname,game_mask,role,status,avatar,join_date FROM users ORDER BY id DESC LIMIT 500")]
  apps=[dict(x) for x in c.execute("SELECT a.id,a.created,u.nickname,u.game_mask,u.requested_role,u.join_date FROM applications a JOIN users u ON u.id=a.user_id WHERE a.status='pending' ORDER BY a.id DESC LIMIT 200")]
  logs=[dict(x) for x in c.execute("SELECT * FROM audit ORDER BY id DESC LIMIT 50")]
 return {"users":users,"apps":apps,"logs":logs,"roles":ROLES,"owner":is_owner(u),"users_limited":len(users)>=500,"apps_limited":len(apps)>=200}
@app.get("/api/admin/activity")
def admin_activity(req:Request):
 u=require_user(req)
 if not manager(u):raise HTTPException(403,"Недостаточно прав.")
 with connect() as c:
  rows=[dict(x) for x in c.execute("SELECT id,actor,target,action,details,created FROM audit ORDER BY id DESC LIMIT 200")]
 return {"items":rows,"count":len(rows)}
@app.delete("/api/admin/activity")
def clear_admin_activity(req:Request):
 u=require_user(req)
 if not is_owner(u):raise HTTPException(403,"Очищать журнал действий может только владелец.")
 with connect() as c:
  c.execute("DELETE FROM audit")
  c.commit()
 return {"ok":True}

def _delete_reprimand_rows(c,rows):
 media_ids=[]
 upload_names=[]
 for row in rows:
  try:photos=json.loads(row["photos"] or "[]")
  except Exception:photos=[]
  for path in photos:
   if isinstance(path,str) and path.startswith("/media/"):
    media_ids.append(path.rsplit("/",1)[-1])
   elif isinstance(path,str) and path.startswith("/uploads/"):
    upload_names.append(path.rsplit("/",1)[-1])
 if rows:
  ids=[int(row["id"]) for row in rows]
  marks=",".join("?" for _ in ids)
  c.execute("DELETE FROM reprimand_requests WHERE id IN ("+marks+")",ids)
  if media_ids:
   marks=",".join("?" for _ in media_ids)
   c.execute("DELETE FROM media WHERE id IN ("+marks+")",media_ids)
 return upload_names

@app.delete("/api/admin/reprimands/{rid}")
def delete_admin_reprimand(rid:int,req:Request):
 u=require_user(req)
 if not is_owner(u):raise HTTPException(403,"Удалять записи журнала выговоров может только владелец.")
 with connect() as c:
  row=c.execute("SELECT * FROM reprimand_requests WHERE id=?",(rid,)).fetchone()
  if not row:raise HTTPException(404,"Запись журнала не найдена.")
  upload_names=_delete_reprimand_rows(c,[dict(row)])
  c.commit()
 for name in upload_names:
  if name and Path(name).name==name:
   try:(UPLOADS/name).unlink(missing_ok=True)
   except OSError:pass
 audit(u["nickname"],"Журнал выговоров","Удалена запись","Заявка №"+str(rid))
 return {"ok":True,"deleted_id":rid}

@app.delete("/api/admin/reprimands")
def clear_admin_reprimands(req:Request):
 u=require_user(req)
 if not is_owner(u):raise HTTPException(403,"Очищать журнал выговоров может только владелец.")
 with connect() as c:
  rows=[dict(x) for x in c.execute("SELECT * FROM reprimand_requests").fetchall()]
  upload_names=_delete_reprimand_rows(c,rows)
  c.commit()
 for name in upload_names:
  if name and Path(name).name==name:
   try:(UPLOADS/name).unlink(missing_ok=True)
   except OSError:pass
 audit(u["nickname"],"Журнал выговоров","Журнал очищен","Удалено записей: "+str(len(rows)))
 return {"ok":True,"deleted":len(rows)}


@app.get("/api/admin/backup")
def admin_backup(req:Request):
 u=require_user(req)
 if not is_owner(u):raise HTTPException(403,"Резервную копию может выгрузить только владелец системы.")
 tables=("users","applications","audit","internship_tasks","media","handbook","program_config","reprimand_requests","notifications","employee_reprimands","disciplinary_tasks","role_history","employee_presence","blacklist_entries","achievements")
 stamp=datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
 def stream_backup():
  compressor=zlib.compressobj(6,zlib.DEFLATED,31)
  def pack(value):return compressor.compress(value.encode("utf-8"))
  yield pack('{"format":"orls-backup-v1","created_at":'+json.dumps(now())+',"tables":{')
  with connect() as c:
   for table_index,table in enumerate(tables):
    if table_index:yield pack(",")
    yield pack(json.dumps(table)+":[")
    cursor=c.execute("SELECT * FROM "+table)
    first=True
    while True:
     rows=cursor.fetchmany(200)
     if not rows:break
     for raw in rows:
      row=dict(raw)
      for key,value in list(row.items()):
       if isinstance(value,(bytes,bytearray,memoryview)):row[key]={"__binary_base64__":base64.b64encode(bytes(value)).decode("ascii")}
      if not first:yield pack(",")
      first=False
      yield pack(json.dumps(row,ensure_ascii=False,separators=(",",":"),default=str))
    yield pack("]")
  yield compressor.flush()
 return StreamingResponse(stream_backup(),media_type="application/gzip",headers={"Content-Disposition":"attachment; filename=orls-backup-"+stamp+".json.gz","Cache-Control":"no-store"})
@app.post("/api/admin/app/{aid}/{action}")
def app_action(aid:int,action:str,req:Request):
 u=require_user(req)
 if not manager(u):raise HTTPException(403,"Нет прав.")
 if action not in ("approve","reject"):raise HTTPException(400,"Неизвестное действие.")
 decide(aid,action,u["nickname"]);return {"ok":True}
@app.post("/api/admin/user/{uid}/role")
def role_action(uid:int,req:Request,role:str=Form(...)):
 actor=require_user(req)
 if not manager(actor):raise HTTPException(403,"Нет прав.")
 if role not in ROLES:raise HTTPException(400,"Неизвестная должность.")
 if role=="Куратор ОРЛС" and not (is_owner(actor) or actor["role"] in ("Начальник отдела","Заместитель начальника","Руководство","Куратор ОРЛС")):raise HTTPException(403,"Назначить куратора могут только руководство или куратор ОРЛС.")
 with connect() as c:
  target=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
  if not target:raise HTTPException(404,"Сотрудник не найден.")
  if is_owner(dict(target)):raise HTTPException(403,"Должность владельца закреплена: Заместитель начальника.")
  if not is_owner(actor) and (target["role"] in ("Начальник отдела","Заместитель начальника") or role in ("Начальник отдела","Заместитель начальника")):raise HTTPException(403,"Руководство может менять только владелец.")
  old=target["role"];c.execute("INSERT INTO role_history(user_id,old_role,new_role,changed_by,created) VALUES(?,?,?,?,?)",(uid,old,role,actor["nickname"],now()));c.execute("UPDATE users SET role=? WHERE id=?",(role,uid));c.commit()
 audit(actor["nickname"],target["nickname"],"Изменена должность",old+" → "+role)
 vk_send("Изменение должности: "+target["nickname"]+" · "+old+" → "+role+" · "+actor["nickname"]);return {"ok":True}
@app.post("/api/admin/user/{uid}/remove")
def remove(uid:int,req:Request):
 actor=require_user(req)
 if not manager(actor):raise HTTPException(403,"Нет прав.")
 with connect() as c:
  t=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
  if not t:raise HTTPException(404,"Не найден.")
  if is_owner(dict(t)):raise HTTPException(403,"Владельца нельзя снять.")
  if not is_owner(actor) and t["role"] in ("Начальник отдела","Заместитель начальника"):raise HTTPException(403,"Только владелец может снять руководство.")
  # Reprimand history is intentionally retained when an employee leaves the department.
  c.execute("UPDATE users SET status='removed' WHERE id=?",(uid,))
  stamp=now()
  leaders=c.execute("SELECT id FROM users WHERE status='approved' AND (role IN ('Начальник отдела','Заместитель начальника') OR lower(nickname)=lower(?))",(OWNER,)).fetchall()
  for leader in leaders:c.execute("INSERT INTO notifications(user_id,title,body,kind,created) VALUES(?,?,?,?,?)",(leader["id"],"Сотрудник исключён из ОРЛС",t["nickname"]+" снят с отдела пользователем "+actor["nickname"]+". История взысканий сохранена.","warning",stamp))
  c.commit()
 audit(actor["nickname"],t["nickname"],"Сотрудник снят с отдела");vk_send("Снят с отдела: "+t["nickname"]+" · "+actor["nickname"]);return {"ok":True}
@app.post("/vk/callback")
async def vk_callback(req:Request):
 b=await req.json()
 event_type=b.get("type")
 if event_type=="confirmation":return Response(content=VK_CONFIRM,media_type="text/plain")
 if not VK_SECRET or not hmac.compare_digest(str(b.get("secret","")),VK_SECRET):
  raise HTTPException(403,"VK callback secret is not configured or is invalid")
 o=b.get("object",{})
 if event_type=="message_new":
  msg=o.get("message",o)
  text_msg=str(msg.get("text","")).strip().lower()
  peer_id=msg.get("peer_id")
  if text_msg in ("/start","start","начать"):
   await run_in_threadpool(vk_send_to,peer_id,"ОРЛС на связи! ✅\nVK-бот работает, сообщения принимает.\n\nДля проверки отправь: тест")
  elif text_msg=="тест":
   await run_in_threadpool(vk_send_to,peer_id,"Тест успешен ✅ Бот получил твоё сообщение и ответил.")
  return "ok"
 if event_type=="message_event":
  p=o.get("payload",{})
  try:
   p=json.loads(p) if isinstance(p,str) else p;sender=str(o.get("user_id",""))
   if not VK_ADMIN_IDS or sender not in VK_ADMIN_IDS:raise HTTPException(403,"VK user is not authorized")
   if p.get("cmd") in ("approve","reject"):await run_in_threadpool(decide,int(p["id"]),p["cmd"],"VK:"+sender)
  except HTTPException:raise
  except Exception:log.exception("VK callback error")
 return "ok"
PAGE=r"""<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ОРЛС — AMAZING ONLINE</title>
<style>
*{box-sizing:border-box}body{margin:0;min-height:100vh;color:#f3f5ff;font:15px Segoe UI,Arial;background:#100d35 url('/static/background.svg') center/cover fixed no-repeat}body:before{content:'';position:fixed;inset:0;background:rgba(10,7,38,.43);backdrop-filter:blur(1px);z-index:-1}
header{padding:18px 5%;display:flex;justify-content:space-between;align-items:center;background:#08081e66;border-bottom:1px solid #7387ff44;backdrop-filter:blur(16px)}.brand{font-weight:900;letter-spacing:2px}.brand span{color:#55cfff}.sub{font-size:11px;letter-spacing:1.5px;color:#aeb8df}main{max-width:1120px;margin:38px auto;padding:0 18px}.glass{background:#0c0d2bbd;border:1px solid #8799ff33;border-radius:20px;padding:24px;backdrop-filter:blur(18px);box-shadow:0 18px 70px #03031c66}.auth{max-width:460px;margin:6vh auto}.muted{color:#aab5d9}.field{display:block;width:100%;padding:13px;margin:8px 0 15px;background:#080d2d99;color:white;border:1px solid #53669d;border-radius:10px}.btn{padding:11px 15px;border:0;border-radius:10px;color:white;background:linear-gradient(110deg,#167eb8,#8838c9);cursor:pointer}.btn2{padding:10px 14px;border:1px solid #6479bb;border-radius:10px;color:white;background:#18234c;cursor:pointer}.danger{background:#812b50}.row{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:16px 0}.stat{padding:18px}.stat b{display:block;font-size:22px;margin-top:7px}.avatar{width:76px;height:76px;border-radius:50%;object-fit:cover;background:#26345f}.person{display:flex;align-items:center;gap:12px}.item{padding:13px 0;border-bottom:1px solid #7e8fff33}.pill{display:inline-block;border-radius:30px;padding:5px 10px;background:#203a68;color:#8de2ff;font-size:12px}select{background:#12183e;color:white;padding:8px;border:1px solid #6479bb;border-radius:8px}.hidden{display:none}#toast{position:fixed;right:20px;bottom:20px;padding:14px;background:#1b2b60;border-radius:12px;display:none}
@media(max-width:700px){.grid{grid-template-columns:1fr}.glass{padding:18px}header{padding:15px}}
</style></head><body><header><div><div class="brand"><span>AMAZING</span> ONLINE</div><div class="sub">ОТДЕЛ ПО РАБОТЕ С ЛИЧНЫМ СОСТАВОМ</div></div><div id="head"></div></header><main id="root"></main><div id="toast"></div>
<script>
var PAGE="%%PAGE%%",USER=%%USER%%,ROLES=["Стажёр","Инструктор","Старший инструктор","Заместитель начальника","Начальник отдела"],root=document.getElementById("root");
function esc(s){return String(s||"").replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})}
function toast(s){var x=document.getElementById("toast");x.textContent=s;x.style.display="block";setTimeout(function(){x.style.display="none"},3000)}
async function api(url,opts){var r=await fetch(url,opts||{}),d=await r.json().catch(function(){return {detail:"Ошибка сервера"}});if(!r.ok)throw Error(d.detail||"Ошибка");return d}
function fd(o){var f=new FormData();Object.keys(o).forEach(function(k){f.append(k,o[k])});return f}
async function logout(){await api("/api/logout",{method:"POST"});location.reload()}
function auth(){root.innerHTML='<section class="glass auth"><div class="sub">AMAZING ONLINE / PERSONNEL</div><h1>Портал ОРЛС</h1><p class="muted">Закрытая система управления личным составом</p><p><button class="btn2" id="lt">Вход</button> <button class="btn2" id="rt">Регистрация</button></p><form id="lf"><label>Никнейм</label><input class="field" name="nickname" required><label>Пароль</label><input class="field" name="password" type="password" required><button class="btn">Войти</button></form><form id="rf" class="hidden"><label>Никнейм</label><input class="field" name="nickname" minlength="3" required><label>Пароль (от 8 символов)</label><input class="field" name="password" type="password" minlength="8" required><label>Маска в игре</label><input class="field" name="game_mask" required><label>Запрашиваемая должность</label><select class="field" name="requested_role"><option>Стажёр</option><option>Инструктор</option><option>Старший инструктор</option></select><button class="btn">Подать заявку</button></form><p class="muted">Доступ откроется только после одобрения руководства.</p></section>';
document.getElementById("lt").onclick=function(){document.getElementById("lf").classList.remove("hidden");document.getElementById("rf").classList.add("hidden")};document.getElementById("rt").onclick=function(){document.getElementById("rf").classList.remove("hidden");document.getElementById("lf").classList.add("hidden")};
document.getElementById("lf").onsubmit=async function(e){e.preventDefault();try{await api("/api/login",{method:"POST",body:new FormData(e.target)});location.reload()}catch(x){toast(x.message)}};
document.getElementById("rf").onsubmit=async function(e){e.preventDefault();try{await api("/api/register",{method:"POST",body:new FormData(e.target)});location.reload()}catch(x){toast(x.message)}}}
function pending(){root.innerHTML='<section class="glass auth"><span class="pill">ЗАЯВКА ОТПРАВЛЕНА</span><h1>Ожидайте одобрения</h1><p class="muted">Регистрация сохранена. Доступ к сайту появится после решения руководства ОРЛС.</p><button class="btn2" onclick="logout()">Выйти</button></section>'}
function dashboard(u){document.getElementById("head").textContent=u.nickname+" · "+u.role;root.innerHTML='<div class="row"><div><div class="sub">ЛИЧНЫЙ КАБИНЕТ</div><h1>Добро пожаловать, '+esc(u.nickname)+'</h1></div><button class="btn2" onclick="logout()">Выйти</button></div><section class="glass"><div class="person"><img class="avatar" id="av" src="'+(u.avatar||"")+'"><div><h2>'+esc(u.nickname)+'</h2><span class="pill">'+esc(u.role)+'</span><p class="muted">Игровая маска: '+esc(u.game_mask)+'</p><label>Аватар: <input type="file" id="file" accept="image/*"></label></div></div></section><div class="grid"><section class="glass stat">Должность<b>'+esc(u.role)+'</b></section><section class="glass stat">Игровая маска<b>'+esc(u.game_mask)+'</b></section><section class="glass stat">Статус<b>Активен</b></section></div><div id="internship"></div><div id="admin"></div>';
document.getElementById("file").onchange=async function(e){var f=new FormData();f.append("image",e.target.files[0]);try{var d=await api("/api/avatar",{method:"POST",body:f});document.getElementById("av").src=d.avatar;toast("Аватар обновлён")}catch(x){toast(x.message)}};
internshipPanel();if(u.nickname==="Fenix_Rudcov"||["Начальник отдела","Заместитель начальника"].includes(u.role))loadAdmin()}
async function loadAdmin(){var box=document.getElementById("admin");try{var d=await api("/api/admin");var h='<section class="glass"><h2>Панель руководства</h2><h3>Заявки ('+d.apps.length+')</h3>';
if(!d.apps.length)h+='<p class="muted">Новых заявок нет.</p>';d.apps.forEach(function(a){h+='<div class="item row"><div><b>'+esc(a.nickname)+'</b><div class="muted">Маска: '+esc(a.game_mask)+' · Запрос: '+esc(a.requested_role)+' · №'+a.id+'</div></div><div><button class="btn" onclick="appAction('+a.id+',\'approve\')">Одобрить</button> <button class="btn2 danger" onclick="appAction('+a.id+',\'reject\')">Отклонить</button></div></div>'});
h+='<h3>Состав ('+d.users.length+')</h3>';d.users.forEach(function(p){h+='<div class="item row"><div><b>'+esc(p.nickname)+'</b><div class="muted">'+esc(p.game_mask)+' · '+esc(p.status)+'</div></div><div><span class="pill">'+esc(p.role)+'</span> ';
if(p.nickname!=="Fenix_Rudcov"&&(d.owner||!["Начальник отдела","Заместитель начальника"].includes(p.role))){h+='<select id="r'+p.id+'">'+d.roles.filter(function(r){return r!=="Владелец"}).map(function(r){return '<option '+(r===p.role?'selected':'')+'>'+r+'</option>'}).join('')+'</select> <button class="btn2" onclick="roleAction('+p.id+')">Сохранить</button> <button class="btn2 danger" onclick="removeAction('+p.id+')">Снять</button>'}h+='</div></div>'});
h+='</section>';box.innerHTML=h}catch(e){box.textContent=e.message}}
async function appAction(id,a){try{await api("/api/admin/app/"+id+"/"+a,{method:"POST"});toast("Заявка обработана");loadAdmin()}catch(e){toast(e.message)}}
async function roleAction(id){try{await api("/api/admin/user/"+id+"/role",{method:"POST",body:fd({role:document.getElementById("r"+id).value})});toast("Должность изменена");loadAdmin()}catch(e){toast(e.message)}}
async function removeAction(id){if(!confirm("Снять сотрудника с отдела?"))return;try{await api("/api/admin/user/"+id+"/remove",{method:"POST"});toast("Сотрудник снят");loadAdmin()}catch(e){toast(e.message)}}

async function internshipPanel(){try{var d=await api("/api/internship"),box=document.getElementById("internship");if(!box)return;var cats=["Экзамены","Лекции","Практики задержания"],h='<section class="glass"><div class="row"><h2>Стажировка</h2><span class="pill">'+Object.values(d.progress).reduce(function(a,x){return a+x.approved},0)+' / 10</span></div><p class="muted">К каждому заданию приложите фотоотчёт.</p>';cats.forEach(function(cat){var p=d.progress[cat];h+='<h3>'+esc(cat)+' · '+p.approved+'/'+p.total+'</h3>';for(var i=1;i<=p.total;i++){var t=d.tasks.find(function(x){return x.category===cat&&x.task_no===i});h+='<div class="item row"><div><b>'+esc(cat)+' №'+i+'</b><div class="muted">'+(t?esc(t.status==='approved'?'Зачтено':t.status==='pending'?'На проверке':'Нужно исправить'):'Не отправлено')+'</div>'+(t&&t.review_note?'<div class="muted">Причина: '+esc(t.review_note)+'</div>':'')+'</div>';if((!t||t.status!=='approved')&&USER.role==='Стажёр')h+='<form class="sendtask" data-cat="'+esc(cat)+'" data-no="'+i+'"><input type="file" name="photo" accept="image/png,image/jpeg,image/webp" required><button class="btn2">Отправить фото</button></form>';h+='</div>'}});if(d.eligible)h+='<p class="pill">Все 10 заданий приняты. Можно назначить инструктором.</p>';if(d.can_review){h+='<h3>Работы на проверку</h3>';if(!d.review_queue.length)h+='<p class="muted">Новых работ нет.</p>';d.review_queue.forEach(function(t){h+='<div class="item"><b>'+esc(t.nickname)+' · '+esc(t.category)+' №'+t.task_no+'</b><p><a href="'+esc(t.photo)+'" target="_blank">Открыть фото</a></p><input class="field" id="note'+t.id+'" placeholder="Причина отказа"><button class="btn" onclick="reviewTask('+t.id+',\'approve\')">Принять</button> <button class="btn2 danger" onclick="reviewTask('+t.id+',\'reject\')">Отклонить</button></div>'})}h+='</section>';box.innerHTML=h;box.querySelectorAll(".sendtask").forEach(function(form){form.onsubmit=async function(e){e.preventDefault();var data=new FormData(form);data.append("category",form.dataset.cat);data.append("task_no",form.dataset.no);try{await api("/api/internship/submit",{method:"POST",body:data});toast("Фото отправлено");internshipPanel()}catch(x){toast(x.message)}}})}catch(e){toast(e.message)}}
async function reviewTask(id,decision){try{await api("/api/internship/"+id+"/"+decision,{method:"POST",body:fd({note:(document.getElementById("note"+id)||{}).value||""})});toast("Решение сохранено");internshipPanel()}catch(e){toast(e.message)}}

if(PAGE==="auth")auth();else if(PAGE==="pending")pending();else if(USER&&USER.status==="approved")dashboard(USER);else auth();
</script></body></html>"""


def leadership_only(u):
 return approved(u) and (is_owner(u) or u.get("role") in ("Начальник отдела","Заместитель начальника","Руководство","Куратор ОРЛС"))
@app.get("/api/blacklist")
def get_blacklist(req:Request):
 u=require_user(req);today=datetime.now(timezone.utc).date().isoformat()
 with connect() as c:
  c.execute("UPDATE blacklist_entries SET active=FALSE WHERE active=TRUE AND until_date IS NOT NULL AND until_date<=?",(today,))
  rows=[dict(x) for x in c.execute("SELECT * FROM blacklist_entries ORDER BY active DESC,created DESC LIMIT 500")]
  c.commit()
 return {"items":rows,"can_manage":leadership_only(u)}
@app.post("/api/admin/blacklist")
def add_blacklist_entry(req:Request,nickname:str=Form(...),reason:str=Form(...),until_date:str=Form("")):
 actor=require_user(req)
 if not leadership_only(actor):raise HTTPException(403,"Управлять чёрным списком может только руководство.")
 nickname=nickname.strip()[:80];reason=reason.strip()[:1000];until_date=until_date.strip()[:10]
 if len(nickname)<2 or len(reason)<3:raise HTTPException(400,"Укажите ник и причину.")
 try:
  expiry=datetime.strptime(until_date,"%Y-%m-%d").date()
  if expiry<datetime.now(timezone.utc).date():raise ValueError()
 except ValueError:raise HTTPException(400,"Укажите корректную будущую дату снятия с ЧС.")
 stamp=now()
 with connect() as c:
  if DATABASE_URL:entry_id=c.execute("INSERT INTO blacklist_entries(nickname,reason,until_date,created,created_by,active) VALUES(?,?,?,?,?,TRUE) RETURNING id",(nickname,reason,until_date or None,stamp,actor["nickname"])).fetchone()["id"]
  else:entry_id=c.execute("INSERT INTO blacklist_entries(nickname,reason,until_date,created,created_by,active) VALUES(?,?,?,?,?,1)",(nickname,reason,until_date or None,stamp,actor["nickname"])).lastrowid
  c.commit()
 audit(actor["nickname"],nickname,"Добавлен в чёрный список",reason)
 return {"ok":True,"id":entry_id}
@app.post("/api/admin/blacklist/{entry_id}/close")
def close_blacklist_entry(entry_id:int,req:Request):
 actor=require_user(req)
 if not leadership_only(actor):raise HTTPException(403,"Управлять чёрным списком может только руководство.")
 with connect() as c:
  row=c.execute("SELECT nickname FROM blacklist_entries WHERE id=?",(entry_id,)).fetchone()
  if not row:raise HTTPException(404,"Запись не найдена.")
  c.execute("UPDATE blacklist_entries SET active=FALSE WHERE id=?",(entry_id,));c.commit()
 audit(actor["nickname"],row["nickname"],"Снята запись из чёрного списка")
 return {"ok":True}
@app.delete("/api/admin/blacklist/{entry_id}")
def delete_blacklist_entry(entry_id:int,req:Request):
 actor=require_user(req)
 if not leadership_only(actor):raise HTTPException(403,"Управлять чёрным списком может только руководство.")
 with connect() as c:
  row=c.execute("SELECT nickname FROM blacklist_entries WHERE id=?",(entry_id,)).fetchone()
  if not row:raise HTTPException(404,"Запись не найдена.")
  c.execute("DELETE FROM blacklist_entries WHERE id=?",(entry_id,));c.commit()
 audit(actor["nickname"],row["nickname"],"Удалена запись из чёрного списка")
 return {"ok":True}
@app.delete("/api/admin/blacklist")
def clear_blacklist(req:Request):
 actor=require_user(req)
 if not leadership_only(actor):raise HTTPException(403,"Управлять чёрным списком может только руководство.")
 with connect() as c:
  count=c.execute("SELECT COUNT(*) n FROM blacklist_entries").fetchone()["n"]
  c.execute("DELETE FROM blacklist_entries");c.commit()
 audit(actor["nickname"],"Чёрный список","Полностью очищен","Удалено записей: "+str(count))
 return {"ok":True,"deleted":count}
ACHIEVEMENT_CATALOG=[
 ("Первый шаг","Служебные","Первое достижение в ОРЛС","common"),("Верность отделу","Служебные","За преданность подразделению","rare"),("Опора ОРЛС","Служебные","За постоянную помощь отделу","epic"),("Гордость подразделения","Служебные","За выдающийся вклад","legendary"),("Легенда ОРЛС","Служебные","За особые заслуги перед отделом","unique"),
 ("Первый урок","Инструкторские","За первую проведённую лекцию","common"),("Наставник","Инструкторские","За помощь стажёрам","rare"),("Мастер БЭ","Инструкторские","За качественное проведение экзаменов","epic"),("Золотой инструктор","Инструкторские","За высокий уровень подготовки состава","legendary"),("Лучший наставник","Инструкторские","За выдающееся наставничество","unique"),
 ("Правая рука","Руководство","За надёжную помощь руководству","rare"),("Железный контроль","Руководство","За внимательную проверку работы","epic"),("Организатор","Руководство","За организацию работы отдела","rare"),("Стратег отдела","Руководство","За грамотное планирование","legendary"),("Руководитель года","Руководство","За выдающееся руководство","unique"),
 ("Всегда на связи","Активность","За постоянную готовность помочь","common"),("Постоянство","Активность","За стабильную работу","rare"),("Полгода вместе","Активность","За полгода службы","epic"),("Год преданности","Активность","За год службы","legendary"),("Неутомимый","Активность","За высокую активность","rare"),
 ("Безупречная репутация","Почётные","За примерную дисциплину","epic"),("Дипломат","Почётные","За умение решать конфликты","rare"),("Новатор","Почётные","За полезные инициативы","epic"),("Почётный сотрудник","Почётные","За особые заслуги","legendary"),("История ОРЛС","Почётные","За исключительный вклад в историю отдела","unique")
]
@app.get("/api/achievements")
def get_achievements(req:Request):
 u=require_user(req)
 with connect() as c:rows=[dict(x) for x in c.execute("SELECT a.*,u.nickname FROM achievements a JOIN users u ON u.id=a.user_id ORDER BY a.created DESC LIMIT 500")]
 return {"items":rows,"catalog":[{"name":x[0],"category":x[1],"description":x[2],"rarity":x[3]} for x in ACHIEVEMENT_CATALOG],"can_award":leadership_only(u)}
@app.post("/api/admin/achievements")
def award_achievement(req:Request,uid:int=Form(...),name:str=Form(...),reason:str=Form(...)):
 actor=require_user(req)
 if not leadership_only(actor):raise HTTPException(403,"Выдавать достижения может только начальник, заместитель или владелец.")
 chosen=next((x for x in ACHIEVEMENT_CATALOG if x[0]==name),None);reason=reason.strip()[:1000]
 if not chosen or len(reason)<3:raise HTTPException(400,"Выберите достижение и укажите причину.")
 with connect() as c:
  target=c.execute("SELECT id,nickname,status FROM users WHERE id=?",(uid,)).fetchone()
  if not target or target["status"]!="approved":raise HTTPException(404,"Активный сотрудник не найден.")
  c.execute("INSERT INTO achievements(user_id,name,category,description,rarity,reason,created,created_by) VALUES(?,?,?,?,?,?,?,?)",(uid,chosen[0],chosen[1],chosen[2],chosen[3],reason,now(),actor["nickname"]))
  c.execute("INSERT INTO notifications(user_id,title,body,kind,created) VALUES(?,?,?,?,?)",(uid,"Получено достижение: "+chosen[0],reason,"success",now()));c.commit()
 audit(actor["nickname"],target["nickname"],"Выдано достижение",chosen[0]+" · "+reason)
 return {"ok":True}


CHRISTMAS_QUESTIONS=[
 {"q":"Что «одето» в шубу и лежит на праздничном столе?","a":["Снеговик","Селёдка","Дед Мороз"],"correct":1},
 {"q":"Что появляется на столе быстрее всего?","a":["Мандарины","Оливье","Ожидание выходных"],"correct":2},
 {"q":"Как называют человека, который 31 декабря обещает «больше не есть после шести», а в 23:00 просит ещё кусочек?","a":["Диетолог","Реалист","Участник новогоднего застолья"],"correct":2},
 {"q":"Чем отличается Санта-Клаус от Деда Мороза?","a":["Санта ездит на оленях, а Дед Мороз — на тройке","У Санты красная шуба, а у Деда Мороза — синяя","Санта оставляет подарки в носках, а Дед Мороз — в сапогах"],"correct":0},
 {"q":"Что будет, если встряхнуть хорошо нагретую бутылку шампанского?","a":["Ничего","Красивый фейерверк и, возможно, разбитая люстра","Жидкость превратится в лёд"],"correct":1}
]
CHRISTMAS_PRIZE_BANDS=[(25000,79999),(80000,119999),(120000,159999),(160000,199999),(200000,229999),(230000,259999),(260000,279999),(280000,300000)]
def public_christmas_question(i):
 q=CHRISTMAS_QUESTIONS[i]
 return {"q":q["q"],"a":q["a"]}
def christmas_draw(correct):
 weights=[42,20,14,9,7,5,2,1]
 for _ in range(max(0,min(5,int(correct)))):
  weights=[max(1,w-i) for i,w in enumerate(weights)]
  weights[-1]+=2
 pick=secrets.randbelow(sum(weights))
 for (low,high),weight in zip(CHRISTMAS_PRIZE_BANDS,weights):
  if pick<weight:return low+secrets.randbelow(high-low+1)
  pick-=weight
 return 67386
@app.get("/api/christmas")
def christmas_status(req:Request):
 u=require_user(req)
 with connect() as c:r=c.execute("SELECT * FROM christmas_gifts WHERE user_id=?",(u["id"],)).fetchone()
 if not r:return {"played":False,"state":"new"}
 return {"played":True,"state":r["state"],"question_index":r["question_index"],"correct_count":r["correct_count"],"choices":json.loads(r["choices"]) if r["choices"] else None,"reward":r["reward"],"question":public_christmas_question(int(r["question_index"])) if r["state"]=="quiz" and int(r["question_index"])<5 else None,"seconds_left":max(0,15-(time.time()-float(r["question_started"]))) if r["state"]=="quiz" else 0}
@app.post("/api/christmas/start")
def christmas_start(req:Request):
 u=require_user(req)
 with connect() as c:
  r=c.execute("SELECT * FROM christmas_gifts WHERE user_id=?",(u["id"],)).fetchone()
  if r and not is_owner(u):return {"played":True,"state":r["state"],"question_index":r["question_index"],"correct_count":r["correct_count"],"choices":json.loads(r["choices"]) if r["choices"] else None,"reward":r["reward"]}
  if r and is_owner(u):c.execute("UPDATE christmas_gifts SET question_index=0,correct_count=0,state='quiz',question_started=?,choices=NULL,reward=NULL,completed=NULL,created=? WHERE user_id=?",(time.time(),now(),u["id"]))
  elif not r:c.execute("INSERT INTO christmas_gifts(user_id,question_index,correct_count,state,question_started,created) VALUES(?,0,0,'quiz',?,?)",(u["id"],time.time(),now()))
  c.commit()
 return {"played":True,"state":"quiz","question_index":0,"correct_count":0,"question":public_christmas_question(0),"seconds":15}
@app.post("/api/christmas/answer")
async def christmas_answer(req:Request):
 u=require_user(req)
 try:body=await req.json();choice=int(body.get("choice",-1))
 except Exception:raise HTTPException(400,"Некорректный ответ.")
 with connect() as c:
  r=c.execute("SELECT * FROM christmas_gifts WHERE user_id=?",(u["id"],)).fetchone()
  if not r or r["state"]!="quiz":raise HTTPException(409,"Викторина уже завершена.")
  idx=int(r["question_index"])
  if idx<0 or idx>=len(CHRISTMAS_QUESTIONS):raise HTTPException(409,"Некорректный номер вопроса.")
  elapsed=max(0,time.time()-float(r["question_started"]))
  correct=elapsed<=15 and choice==CHRISTMAS_QUESTIONS[idx]["correct"]
  count=int(r["correct_count"])+(1 if correct else 0);next_idx=idx+1
  if next_idx>=len(CHRISTMAS_QUESTIONS):
   c.execute("UPDATE christmas_gifts SET question_index=?,correct_count=?,state='gifts' WHERE user_id=?",(next_idx,count,u["id"]));c.commit()
   return {"correct":bool(correct),"correct_answer":CHRISTMAS_QUESTIONS[idx]["correct"],"finished":True,"correct_count":count}
  c.execute("UPDATE christmas_gifts SET question_index=?,correct_count=?,question_started=? WHERE user_id=?",(next_idx,count,time.time(),u["id"]));c.commit()
 return {"correct":bool(correct),"correct_answer":CHRISTMAS_QUESTIONS[idx]["correct"],"finished":False,"question_index":next_idx,"question":public_christmas_question(next_idx),"seconds":15,"correct_count":count}
@app.post("/api/christmas/choose")
async def christmas_choose(req:Request):
 u=require_user(req)
 try:body=await req.json();choice=int(body.get("choice",-1))
 except Exception:raise HTTPException(400,"Выберите подарок.")
 if choice not in (0,1,2):raise HTTPException(400,"Выберите один из трёх подарков.")
 with connect() as c:
  r=c.execute("SELECT * FROM christmas_gifts WHERE user_id=?",(u["id"],)).fetchone()
  if not r:raise HTTPException(404,"Викторина не найдена.")
  if r["state"]=="completed":return {"reward":r["reward"],"completed":True}
  if r["state"]!="gifts":raise HTTPException(409,"Сначала ответьте на все вопросы.")
  choices=json.loads(r["choices"]) if r["choices"] else [christmas_draw(r["correct_count"]) for _ in range(3)]
  reward=int(choices[choice])
  c.execute("UPDATE christmas_gifts SET state='completed',choices=?,reward=?,completed=? WHERE user_id=?",(json.dumps(choices),reward,now(),u["id"]))
  c.execute("INSERT INTO notifications(user_id,title,body,kind,created) VALUES(?,?,?,?,?)",(u["id"],"Новогодний подарок открыт!",f"Вам выпало {reward:,} игровой валюты. Для получения подойдите в игре к Fenix_Rudcov и отправьте скриншот в информационную группу с текстом: #Подарок {u['nickname']} и скрин.","success",now()))
  c.execute("INSERT INTO audit(actor,target,action,details,created) VALUES(?,?,?,?,?)",("Новогодняя акция",u["nickname"],"Открыл новогодний подарок",f"{reward} игровой валюты; правильных ответов: {r['correct_count']}",now()))
  c.commit()
 return {"reward":reward,"completed":True,"nickname":u["nickname"]}
