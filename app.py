import os, sqlite3, hashlib, secrets, hmac, json, logging
from pathlib import Path
from datetime import datetime, timezone
import requests
from fastapi import FastAPI, Request, Form, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse
from starlette.middleware.sessions import SessionMiddleware
from starlette.staticfiles import StaticFiles

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("orls")
ROOT=Path(__file__).parent
STATIC=ROOT/"static"; UPLOADS=Path(os.getenv("UPLOAD_DIR",str(STATIC/"uploads")))
STATIC.mkdir(exist_ok=True); UPLOADS.mkdir(exist_ok=True)
DB=os.getenv("DB_PATH",str(ROOT/"orls.db"))
OWNER="Fenix_Rudcov"
ROLES=["Стажёр","Инструктор","Старший инструктор","Заместитель начальника","Начальник отдела","Владелец"]
TOKEN=os.getenv("VK_GROUP_TOKEN",""); PEER=os.getenv("VK_PEER_ID","")
VK_CONFIRM=os.getenv("VK_CONFIRMATION_CODE",""); VK_SECRET=os.getenv("VK_SECRET",""); VK_ADMIN_IDS={x.strip() for x in os.getenv("VK_ADMIN_IDS","").split(",") if x.strip()}
app=FastAPI(title="ОРЛС AMAZING ONLINE")
app.add_middleware(SessionMiddleware,secret_key=os.getenv("SESSION_SECRET",secrets.token_urlsafe(48)),https_only=os.getenv("COOKIE_SECURE","0")=="1",same_site="lax")
app.mount("/static",StaticFiles(directory=str(STATIC)),name="static")

def now(): return datetime.now(timezone.utc).isoformat()
def connect():
    c=sqlite3.connect(DB,timeout=20); c.row_factory=sqlite3.Row; return c
def password_hash(p):
    salt=secrets.token_bytes(16); h=hashlib.pbkdf2_hmac("sha256",p.encode(),salt,310000)
    return salt.hex()+"$"+h.hex()
def password_ok(p,s):
    try:
        a,b=s.split("$"); return hmac.compare_digest(hashlib.pbkdf2_hmac("sha256",p.encode(),bytes.fromhex(a),310000).hex(),b)
    except Exception: return False
def audit(actor,target,action,details=""):
    with connect() as c:
        c.execute("INSERT INTO audit(actor,target,action,details,created) VALUES(?,?,?,?,?)",(actor,target,action,details,now())); c.commit()
def init():
    with connect() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,nickname TEXT UNIQUE,password TEXT,game_mask TEXT,role TEXT,requested_role TEXT,status TEXT,avatar TEXT,created TEXT);
        CREATE TABLE IF NOT EXISTS applications(id INTEGER PRIMARY KEY,user_id INTEGER,status TEXT,created TEXT,decided TEXT,decided_by TEXT);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,actor TEXT,target TEXT,action TEXT,details TEXT,created TEXT);
        """)
        pw=os.getenv("OWNER_PASSWORD","")
        if pw and not c.execute("SELECT id FROM users WHERE nickname=?",(OWNER,)).fetchone():
            c.execute("INSERT INTO users(nickname,password,game_mask,role,requested_role,status,created) VALUES(?,?,?,?,?,'approved',?)",(OWNER,password_hash(pw),OWNER,"Владелец","Владелец",now()))
            c.commit()
init()

def me(req):
    uid=req.session.get("uid")
    if not uid:return None
    with connect() as c:
        x=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
        return dict(x) if x else None
def manager(u): return bool(u and u["status"]=="approved" and u["role"] in ("Владелец","Начальник отдела","Заместитель начальника"))
def vk_send(message,keyboard=None):
    if not TOKEN or not PEER:return
    try:
        d={"peer_id":int(PEER),"message":message,"random_id":secrets.randbelow(2147483647),"access_token":TOKEN,"v":"5.199"}
        if keyboard:d["keyboard"]=json.dumps(keyboard,ensure_ascii=False)
        requests.post("https://api.vk.com/method/messages.send",data=d,timeout=12)
    except Exception: log.exception("VK send failed")
def vk_keyboard(aid):
    return {"inline":True,"buttons":[[
      {"action":{"type":"callback","label":"Одобрить","payload":json.dumps({"cmd":"approve","id":aid})},"color":"positive"},
      {"action":{"type":"callback","label":"Отклонить","payload":json.dumps({"cmd":"reject","id":aid})},"color":"negative"}]]}
def decide(aid,decision,actor):
    with connect() as c:
        a=c.execute("SELECT a.*,u.id uid,u.nickname,u.requested_role FROM applications a JOIN users u ON u.id=a.user_id WHERE a.id=?",(aid,)).fetchone()
        if not a or a["status"]!="pending": raise HTTPException(404,"Заявка уже обработана.")
        status="approved" if decision=="approve" else "rejected"
        c.execute("UPDATE applications SET status=?,decided=?,decided_by=? WHERE id=?",(status,now(),actor,aid))
        c.execute("UPDATE users SET status=?,role=? WHERE id=?",("approved" if decision=="approve" else "rejected",a["requested_role"] if decision=="approve" else "Стажёр",a["uid"]))
        c.commit()
    audit(actor,a["nickname"],"Заявка одобрена" if decision=="approve" else "Заявка отклонена","№"+str(aid))
    vk_send(("Одобрена" if decision=="approve" else "Отклонена")+" заявка: "+a["nickname"]+" · "+actor)

@app.get("/",response_class=HTMLResponse)
def index(req:Request):
    u=me(req); page="dashboard" if u and u["status"]=="approved" else "pending" if u and u["status"]=="pending" else "auth"
    return HTMLResponse(PAGE.replace("%%PAGE%%",page).replace("%%USER%%",json.dumps(u,ensure_ascii=False) if u else "null"))

@app.get("/health")
def health(): return {"ok":True,"service":"ORLS"}
@app.post("/api/register")
def register(req:Request,nickname:str=Form(...),password:str=Form(...),game_mask:str=Form(...),requested_role:str=Form("Стажёр")):
    nickname=nickname.strip(); game_mask=game_mask.strip()
    if len(nickname)<3 or len(nickname)>32 or len(password)<8 or len(game_mask)<2: raise HTTPException(400,"Проверь данные. Пароль — минимум 8 символов.")
    if nickname.casefold()==OWNER.casefold(): raise HTTPException(400,"Этот ник зарезервирован.")
    if requested_role not in ROLES[:3]: raise HTTPException(400,"Эту должность назначает руководство.")
    with connect() as c:
        try:
            cur=c.execute("INSERT INTO users(nickname,password,game_mask,role,requested_role,status,created) VALUES(?,?,?,?,?,'pending',?)",(nickname,password_hash(password),game_mask,"Стажёр",requested_role,now()))
            uid=cur.lastrowid; aid=c.execute("INSERT INTO applications(user_id,status,created) VALUES(?,'pending',?)",(uid,now())).lastrowid; c.commit()
        except sqlite3.IntegrityError: raise HTTPException(409,"Такой ник уже зарегистрирован.")
    req.session["uid"]=uid
    audit(nickname,nickname,"Подана заявка","Запрошена должность: "+requested_role)
    vk_send("Новая заявка ОРЛС\nНик: "+nickname+"\nМаска: "+game_mask+"\nДолжность: "+requested_role+"\nЗаявка №"+str(aid),vk_keyboard(aid))
    return {"ok":True}
@app.post("/api/login")
def login(req:Request,nickname:str=Form(...),password:str=Form(...)):
    with connect() as c:u=c.execute("SELECT * FROM users WHERE nickname=?",(nickname.strip(),)).fetchone()
    if not u or not password_ok(password,u["password"]):raise HTTPException(401,"Неверный ник или пароль.")
    req.session["uid"]=u["id"];return {"ok":True}
@app.post("/api/logout")
def logout(req:Request):req.session.clear();return {"ok":True}
@app.post("/api/avatar")
async def avatar(req:Request,image:UploadFile=File(...)):
    u=me(req)
    if not u or u["status"]!="approved":raise HTTPException(403,"Нет доступа.")
    ext={"image/png":".png","image/jpeg":".jpg","image/webp":".webp","image/gif":".gif"}.get(image.content_type)
    data=await image.read()
    if not ext or len(data)>3*1024*1024:raise HTTPException(400,"Нужен PNG/JPG/WEBP/GIF до 3 МБ.")
    name=secrets.token_hex(16)+ext;(UPLOADS/name).write_bytes(data)
    with connect() as c:c.execute("UPDATE users SET avatar=? WHERE id=?",("/static/uploads/"+name,u["id"]));c.commit()
    audit(u["nickname"],u["nickname"],"Изменена аватарка");return {"ok":True,"avatar":"/static/uploads/"+name}
@app.get("/api/admin")
def admin(req:Request):
    u=me(req)
    if not manager(u):raise HTTPException(403,"Недостаточно прав.")
    with connect() as c:
        users=[dict(x) for x in c.execute("SELECT id,nickname,game_mask,role,status,avatar FROM users ORDER BY id DESC")]
        apps=[dict(x) for x in c.execute("SELECT a.id,a.created,u.nickname,u.game_mask,u.requested_role FROM applications a JOIN users u ON u.id=a.user_id WHERE a.status='pending' ORDER BY a.id DESC")]
        logs=[dict(x) for x in c.execute("SELECT * FROM audit ORDER BY id DESC LIMIT 50")]
    return {"users":users,"apps":apps,"logs":logs,"roles":ROLES,"owner":u["role"]=="Владелец"}
@app.post("/api/admin/app/{aid}/{action}")
def app_action(aid:int,action:str,req:Request):
    u=me(req)
    if not manager(u):raise HTTPException(403,"Нет прав.")
    if action not in ("approve","reject"):raise HTTPException(400,"Неизвестное действие.")
    decide(aid,action,u["nickname"]);return {"ok":True}
@app.post("/api/admin/user/{uid}/role")
def role_action(uid:int,req:Request,role:str=Form(...)):
    actor=me(req)
    if not manager(actor):raise HTTPException(403,"Нет прав.")
    if role not in ROLES:raise HTTPException(400,"Неизвестная должность.")
    if role=="Владелец":raise HTTPException(403,"Владелец сайта только один.")
    with connect() as c:
        target=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
        if not target:raise HTTPException(404,"Сотрудник не найден.")
        if target["nickname"]==OWNER or target["role"]=="Владелец":raise HTTPException(403,"Владельца изменить нельзя.")
        if actor["role"]=="Заместитель начальника" and role in ("Начальник отдела","Заместитель начальника","Владелец"):raise HTTPException(403,"Недостаточно прав.")
        old=target["role"];c.execute("UPDATE users SET role=? WHERE id=?",(role,uid));c.commit()
    audit(actor["nickname"],target["nickname"],"Изменена должность",old+" → "+role)
    vk_send("Изменение должности\n"+target["nickname"]+": "+old+" → "+role+"\nИзменил: "+actor["nickname"]);return {"ok":True}
@app.post("/api/admin/user/{uid}/remove")
def remove(uid:int,req:Request):
    actor=me(req)
    if not manager(actor):raise HTTPException(403,"Нет прав.")
    with connect() as c:
        t=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
        if not t:raise HTTPException(404,"Не найден.")
        if t["nickname"]==OWNER or t["role"]=="Владелец":raise HTTPException(403,"Владельца снять нельзя.")
        if actor["role"]=="Заместитель начальника" and t["role"] in ("Начальник отдела","Заместитель начальника"):raise HTTPException(403,"Недостаточно прав.")
        c.execute("UPDATE users SET status='removed' WHERE id=?",(uid,));c.commit()
    audit(actor["nickname"],t["nickname"],"Сотрудник снят с отдела");vk_send("Снят с отдела: "+t["nickname"]+" · "+actor["nickname"]);return {"ok":True}
@app.post("/vk/callback")
async def vk_callback(req:Request):
    b=await req.json()
    if VK_SECRET and b.get("secret")!=VK_SECRET:raise HTTPException(403,"Bad secret")
    if b.get("type")=="confirmation":return VK_CONFIRM
    if b.get("type")=="message_event":
        o=b.get("object",{});p=o.get("payload",{})
        try:
            p=json.loads(p) if isinstance(p,str) else p
            if p.get("cmd") in ("approve","reject"):decide(int(p["id"]),p["cmd"],"VK:"+str(o.get("user_id","manager")))
        except Exception:log.exception("VK callback error")
    return "ok"

import os, sqlite3, hashlib, secrets, hmac, json, logging
from pathlib import Path
from datetime import datetime, timezone
import requests
from fastapi import FastAPI, Request, Form, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse
from starlette.middleware.sessions import SessionMiddleware
from starlette.staticfiles import StaticFiles

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("orls")
ROOT=Path(__file__).parent
STATIC=ROOT/"static"; UPLOADS=Path(os.getenv("UPLOAD_DIR",str(STATIC/"uploads")))
STATIC.mkdir(exist_ok=True); UPLOADS.mkdir(exist_ok=True)
DB=os.getenv("DB_PATH",str(ROOT/"orls.db"))
OWNER="Fenix_Rudcov"
ROLES=["Стажёр","Инструктор","Старший инструктор","Заместитель начальника","Начальник отдела","Владелец"]
TOKEN=os.getenv("VK_GROUP_TOKEN",""); PEER=os.getenv("VK_PEER_ID","")
VK_CONFIRM=os.getenv("VK_CONFIRMATION_CODE",""); VK_SECRET=os.getenv("VK_SECRET",""); VK_ADMIN_IDS={x.strip() for x in os.getenv("VK_ADMIN_IDS","").split(",") if x.strip()}
app=FastAPI(title="ОРЛС AMAZING ONLINE")
app.add_middleware(SessionMiddleware,secret_key=os.getenv("SESSION_SECRET",secrets.token_urlsafe(48)),https_only=os.getenv("COOKIE_SECURE","0")=="1",same_site="lax")
app.mount("/static",StaticFiles(directory=str(STATIC)),name="static")

def now(): return datetime.now(timezone.utc).isoformat()
def connect():
    c=sqlite3.connect(DB,timeout=20); c.row_factory=sqlite3.Row; return c
def password_hash(p):
    salt=secrets.token_bytes(16); h=hashlib.pbkdf2_hmac("sha256",p.encode(),salt,310000)
    return salt.hex()+"$"+h.hex()
def password_ok(p,s):
    try:
        a,b=s.split("$"); return hmac.compare_digest(hashlib.pbkdf2_hmac("sha256",p.encode(),bytes.fromhex(a),310000).hex(),b)
    except Exception: return False
def audit(actor,target,action,details=""):
    with connect() as c:
        c.execute("INSERT INTO audit(actor,target,action,details,created) VALUES(?,?,?,?,?)",(actor,target,action,details,now())); c.commit()
def init():
    with connect() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,nickname TEXT UNIQUE,password TEXT,game_mask TEXT,role TEXT,requested_role TEXT,status TEXT,avatar TEXT,created TEXT);
        CREATE TABLE IF NOT EXISTS applications(id INTEGER PRIMARY KEY,user_id INTEGER,status TEXT,created TEXT,decided TEXT,decided_by TEXT);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,actor TEXT,target TEXT,action TEXT,details TEXT,created TEXT);
        """)
        pw=os.getenv("OWNER_PASSWORD","")
        if pw and not c.execute("SELECT id FROM users WHERE nickname=?",(OWNER,)).fetchone():
            c.execute("INSERT INTO users(nickname,password,game_mask,role,requested_role,status,created) VALUES(?,?,?,?,?,'approved',?)",(OWNER,password_hash(pw),OWNER,"Владелец","Владелец",now()))
            c.commit()
init()

def me(req):
    uid=req.session.get("uid")
    if not uid:return None
    with connect() as c:
        x=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
        return dict(x) if x else None
def manager(u): return bool(u and u["status"]=="approved" and u["role"] in ("Владелец","Начальник отдела","Заместитель начальника"))
def vk_send(message,keyboard=None):
    if not TOKEN or not PEER:return
    try:
        d={"peer_id":int(PEER),"message":message,"random_id":secrets.randbelow(2147483647),"access_token":TOKEN,"v":"5.199"}
        if keyboard:d["keyboard"]=json.dumps(keyboard,ensure_ascii=False)
        requests.post("https://api.vk.com/method/messages.send",data=d,timeout=12)
    except Exception: log.exception("VK send failed")
def vk_keyboard(aid):
    return {"inline":True,"buttons":[[
      {"action":{"type":"callback","label":"Одобрить","payload":json.dumps({"cmd":"approve","id":aid})},"color":"positive"},
      {"action":{"type":"callback","label":"Отклонить","payload":json.dumps({"cmd":"reject","id":aid})},"color":"negative"}]]}
def decide(aid,decision,actor):
    with connect() as c:
        a=c.execute("SELECT a.*,u.id uid,u.nickname,u.requested_role FROM applications a JOIN users u ON u.id=a.user_id WHERE a.id=?",(aid,)).fetchone()
        if not a or a["status"]!="pending": raise HTTPException(404,"Заявка уже обработана.")
        status="approved" if decision=="approve" else "rejected"
        c.execute("UPDATE applications SET status=?,decided=?,decided_by=? WHERE id=?",(status,now(),actor,aid))
        c.execute("UPDATE users SET status=?,role=? WHERE id=?",("approved" if decision=="approve" else "rejected",a["requested_role"] if decision=="approve" else "Стажёр",a["uid"]))
        c.commit()
    audit(actor,a["nickname"],"Заявка одобрена" if decision=="approve" else "Заявка отклонена","№"+str(aid))
    vk_send(("Одобрена" if decision=="approve" else "Отклонена")+" заявка: "+a["nickname"]+" · "+actor)

@app.get("/",response_class=HTMLResponse)
def index(req:Request):
    u=me(req); page="dashboard" if u and u["status"]=="approved" else "pending" if u and u["status"]=="pending" else "auth"
    return HTMLResponse(PAGE.replace("%%PAGE%%",page).replace("%%USER%%",json.dumps(u,ensure_ascii=False) if u else "null"))

@app.get("/health")
def health(): return {"ok":True,"service":"ORLS"}
@app.post("/api/register")
def register(req:Request,nickname:str=Form(...),password:str=Form(...),game_mask:str=Form(...),requested_role:str=Form("Стажёр")):
    nickname=nickname.strip(); game_mask=game_mask.strip()
    if len(nickname)<3 or len(nickname)>32 or len(password)<8 or len(game_mask)<2: raise HTTPException(400,"Проверь данные. Пароль — минимум 8 символов.")
    if nickname.casefold()==OWNER.casefold(): raise HTTPException(400,"Этот ник зарезервирован.")
    if requested_role not in ROLES[:3]: raise HTTPException(400,"Эту должность назначает руководство.")
    with connect() as c:
        try:
            cur=c.execute("INSERT INTO users(nickname,password,game_mask,role,requested_role,status,created) VALUES(?,?,?,?,?,'pending',?)",(nickname,password_hash(password),game_mask,"Стажёр",requested_role,now()))
            uid=cur.lastrowid; aid=c.execute("INSERT INTO applications(user_id,status,created) VALUES(?,'pending',?)",(uid,now())).lastrowid; c.commit()
        except sqlite3.IntegrityError: raise HTTPException(409,"Такой ник уже зарегистрирован.")
    req.session["uid"]=uid
    audit(nickname,nickname,"Подана заявка","Запрошена должность: "+requested_role)
    vk_send("Новая заявка ОРЛС\nНик: "+nickname+"\nМаска: "+game_mask+"\nДолжность: "+requested_role+"\nЗаявка №"+str(aid),vk_keyboard(aid))
    return {"ok":True}
@app.post("/api/login")
def login(req:Request,nickname:str=Form(...),password:str=Form(...)):
    with connect() as c:u=c.execute("SELECT * FROM users WHERE nickname=?",(nickname.strip(),)).fetchone()
    if not u or not password_ok(password,u["password"]):raise HTTPException(401,"Неверный ник или пароль.")
    req.session["uid"]=u["id"];return {"ok":True}
@app.post("/api/logout")
def logout(req:Request):req.session.clear();return {"ok":True}
@app.post("/api/avatar")
async def avatar(req:Request,image:UploadFile=File(...)):
    u=me(req)
    if not u or u["status"]!="approved":raise HTTPException(403,"Нет доступа.")
    ext={"image/png":".png","image/jpeg":".jpg","image/webp":".webp","image/gif":".gif"}.get(image.content_type)
    data=await image.read()
    if not ext or len(data)>3*1024*1024:raise HTTPException(400,"Нужен PNG/JPG/WEBP/GIF до 3 МБ.")
    name=secrets.token_hex(16)+ext;(UPLOADS/name).write_bytes(data)
    with connect() as c:c.execute("UPDATE users SET avatar=? WHERE id=?",("/static/uploads/"+name,u["id"]));c.commit()
    audit(u["nickname"],u["nickname"],"Изменена аватарка");return {"ok":True,"avatar":"/static/uploads/"+name}
@app.get("/api/admin")
def admin(req:Request):
    u=me(req)
    if not manager(u):raise HTTPException(403,"Недостаточно прав.")
    with connect() as c:
        users=[dict(x) for x in c.execute("SELECT id,nickname,game_mask,role,status,avatar FROM users ORDER BY id DESC")]
        apps=[dict(x) for x in c.execute("SELECT a.id,a.created,u.nickname,u.game_mask,u.requested_role FROM applications a JOIN users u ON u.id=a.user_id WHERE a.status='pending' ORDER BY a.id DESC")]
        logs=[dict(x) for x in c.execute("SELECT * FROM audit ORDER BY id DESC LIMIT 50")]
    return {"users":users,"apps":apps,"logs":logs,"roles":ROLES,"owner":u["role"]=="Владелец"}
@app.post("/api/admin/app/{aid}/{action}")
def app_action(aid:int,action:str,req:Request):
    u=me(req)
    if not manager(u):raise HTTPException(403,"Нет прав.")
    if action not in ("approve","reject"):raise HTTPException(400,"Неизвестное действие.")
    decide(aid,action,u["nickname"]);return {"ok":True}
@app.post("/api/admin/user/{uid}/role")
def role_action(uid:int,req:Request,role:str=Form(...)):
    actor=me(req)
    if not manager(actor):raise HTTPException(403,"Нет прав.")
    if role not in ROLES:raise HTTPException(400,"Неизвестная должность.")
    if role=="Владелец":raise HTTPException(403,"Владелец сайта только один.")
    with connect() as c:
        target=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
        if not target:raise HTTPException(404,"Сотрудник не найден.")
        if target["nickname"]==OWNER or target["role"]=="Владелец":raise HTTPException(403,"Владельца изменить нельзя.")
        if actor["role"]=="Заместитель начальника" and role in ("Начальник отдела","Заместитель начальника","Владелец"):raise HTTPException(403,"Недостаточно прав.")
        old=target["role"];c.execute("UPDATE users SET role=? WHERE id=?",(role,uid));c.commit()
    audit(actor["nickname"],target["nickname"],"Изменена должность",old+" → "+role)
    vk_send("Изменение должности\n"+target["nickname"]+": "+old+" → "+role+"\nИзменил: "+actor["nickname"]);return {"ok":True}
@app.post("/api/admin/user/{uid}/remove")
def remove(uid:int,req:Request):
    actor=me(req)
    if not manager(actor):raise HTTPException(403,"Нет прав.")
    with connect() as c:
        t=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
        if not t:raise HTTPException(404,"Не найден.")
        if t["nickname"]==OWNER or t["role"]=="Владелец":raise HTTPException(403,"Владельца снять нельзя.")
        if actor["role"]=="Заместитель начальника" and t["role"] in ("Начальник отдела","Заместитель начальника"):raise HTTPException(403,"Недостаточно прав.")
        c.execute("UPDATE users SET status='removed' WHERE id=?",(uid,));c.commit()
    audit(actor["nickname"],t["nickname"],"Сотрудник снят с отдела");vk_send("Снят с отдела: "+t["nickname"]+" · "+actor["nickname"]);return {"ok":True}
@app.post("/vk/callback")
async def vk_callback(req:Request):
    b=await req.json()
    if VK_SECRET and b.get("secret")!=VK_SECRET:raise HTTPException(403,"Bad secret")
    if b.get("type")=="confirmation":return VK_CONFIRM
    if b.get("type")=="message_event":
        o=b.get("object",{});p=o.get("payload",{})
        try:
            p=json.loads(p) if isinstance(p,str) else p
            if p.get("cmd") in ("approve","reject"):decide(int(p["id"]),p["cmd"],"VK:"+str(o.get("user_id","manager")))
        except Exception:log.exception("VK callback error")
    return "ok"

PAGE=r"""<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ОРЛС — AMAZING ONLINE</title>
<style>
*{box-sizing:border-box}body{margin:0;min-height:100vh;color:#f3f5ff;font:15px Segoe UI,Arial;background:#100d35 url('/static/background.svg') center/cover fixed no-repeat}body:before{content:'';position:fixed;inset:0;background:rgba(10,7,38,.43);backdrop-filter:blur(1px);z-index:-1}
header{padding:18px 5%;display:flex;justify-content:space-between;align-items:center;background:#08081e66;border-bottom:1px solid #7387ff44;backdrop-filter:blur(16px)}.brand{font-weight:900;letter-spacing:2px}.brand span{color:#55cfff}.sub{font-size:11px;letter-spacing:1.5px;color:#aeb8df}main{max-width:1120px;margin:38px auto;padding:0 18px}.glass{background:#0c0d2bbd;border:1px solid #8799ff33;border-radius:20px;padding:24px;backdrop-filter:blur(18px);box-shadow:0 18px 70px #03031c66}.auth{max-width:460px;margin:6vh auto}.muted{color:#aab5d9}.field{display:block;width:100%;padding:13px;margin:8px 0 15px;background:#080d2d99;color:white;border:1px solid #53669d;border-radius:10px}.btn{padding:11px 15px;border:0;border-radius:10px;color:white;background:linear-gradient(110deg,#167eb8,#8838c9);cursor:pointer}.btn2{padding:10px 14px;border:1px solid #6479bb;border-radius:10px;color:white;background:#18234c;cursor:pointer}.danger{background:#812b50}.row{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:16px 0}.stat{padding:18px}.stat b{display:block;font-size:22px;margin-top:7px}.avatar{width:76px;height:76px;border-radius:50%;object-fit:cover;background:#26345f}.person{display:flex;align-items:center;gap:12px}.item{padding:13px 0;border-bottom:1px solid #7e8fff33}.pill{display:inline-block;border-radius:30px;padding:5px 10px;background:#203a68;color:#8de2ff;font-size:12px}select{background:#12183e;color:white;padding:8px;border:1px solid #6479bb;border-radius:8px}.hidden{display:none}#toast{position:fixed;right:20px;bottom:20px;padding:14px;background:#1b2b60;border-radius:12px;display:none}
@media(max-width:700px){.grid{grid-template-columns:1fr}.glass{padding:18px}header{padding:15px}}
</style></head><body><header><div><div class="brand"><span>AMAZING</span> ONLINE</div><div class="sub">ОТДЕЛ ПО РАБОТЕ С ЛИЧНЫМ СОСТАВОМ</div></div><div id="head"></div></header><main id="root"></main><div id="toast"></div>
<script>
var PAGE="%%PAGE%%",USER=%%USER%%,ROLES=["Стажёр","Инструктор","Старший инструктор","Заместитель начальника","Начальник отдела","Владелец"],root=document.getElementById("root");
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
function dashboard(u){document.getElementById("head").textContent=u.nickname+" · "+u.role;root.innerHTML='<div class="row"><div><div class="sub">ЛИЧНЫЙ КАБИНЕТ</div><h1>Добро пожаловать, '+esc(u.nickname)+'</h1></div><button class="btn2" onclick="logout()">Выйти</button></div><section class="glass"><div class="person"><img class="avatar" id="av" src="'+(u.avatar||"")+'"><div><h2>'+esc(u.nickname)+'</h2><span class="pill">'+esc(u.role)+'</span><p class="muted">Игровая маска: '+esc(u.game_mask)+'</p><label>Аватар: <input type="file" id="file" accept="image/*"></label></div></div></section><div class="grid"><section class="glass stat">Должность<b>'+esc(u.role)+'</b></section><section class="glass stat">Игровая маска<b>'+esc(u.game_mask)+'</b></section><section class="glass stat">Статус<b>Активен</b></section></div><div id="admin"></div>';
document.getElementById("file").onchange=async function(e){var f=new FormData();f.append("image",e.target.files[0]);try{var d=await api("/api/avatar",{method:"POST",body:f});document.getElementById("av").src=d.avatar;toast("Аватар обновлён")}catch(x){toast(x.message)}};
if(["Владелец","Начальник отдела","Заместитель начальника"].includes(u.role))loadAdmin()}
async function loadAdmin(){var box=document.getElementById("admin");try{var d=await api("/api/admin");var h='<section class="glass"><h2>Панель руководства</h2><h3>Заявки ('+d.apps.length+')</h3>';
if(!d.apps.length)h+='<p class="muted">Новых заявок нет.</p>';d.apps.forEach(function(a){h+='<div class="item row"><div><b>'+esc(a.nickname)+'</b><div class="muted">Маска: '+esc(a.game_mask)+' · Запрос: '+esc(a.requested_role)+' · №'+a.id+'</div></div><div><button class="btn" onclick="appAction('+a.id+',\'approve\')">Одобрить</button> <button class="btn2 danger" onclick="appAction('+a.id+',\'reject\')">Отклонить</button></div></div>'});
h+='<h3>Состав ('+d.users.length+')</h3>';d.users.forEach(function(p){h+='<div class="item row"><div><b>'+esc(p.nickname)+'</b><div class="muted">'+esc(p.game_mask)+' · '+esc(p.status)+'</div></div><div><span class="pill">'+esc(p.role)+'</span> ';
if(p.nickname!=="Fenix_Rudcov"){h+='<select id="r'+p.id+'">'+d.roles.filter(function(r){return r!=="Владелец"}).map(function(r){return '<option '+(r===p.role?'selected':'')+'>'+r+'</option>'}).join('')+'</select> <button class="btn2" onclick="roleAction('+p.id+')">Сохранить</button> <button class="btn2 danger" onclick="removeAction('+p.id+')">Снять</button>'}h+='</div></div>'});
h+='<h3>Журнал действий</h3>';d.logs.forEach(function(l){h+='<div class="item muted">'+esc(l.action)+' · '+esc(l.actor)+' → '+esc(l.target)+'<br>'+esc(l.details)+' · '+esc(l.created)+'</div>'});h+='</section>';box.innerHTML=h}catch(e){box.textContent=e.message}}
async function appAction(id,a){try{await api("/api/admin/app/"+id+"/"+a,{method:"POST"});toast("Заявка обработана");loadAdmin()}catch(e){toast(e.message)}}
async function roleAction(id){try{await api("/api/admin/user/"+id+"/role",{method:"POST",body:fd({role:document.getElementById("r"+id).value})});toast("Должность изменена");loadAdmin()}catch(e){toast(e.message)}}
async function removeAction(id){if(!confirm("Снять сотрудника с отдела?"))return;try{await api("/api/admin/user/"+id+"/remove",{method:"POST"});toast("Сотрудник снят");loadAdmin()}catch(e){toast(e.message)}}
if(PAGE==="auth")auth();else if(PAGE==="pending")pending();else if(USER&&USER.status==="approved")dashboard(USER);else auth();
</script></body></html>"""
