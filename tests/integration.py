import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import httpx
import app


async def run_checks(tmp):
    app.DB = str(Path(tmp) / "orls-integration.db")
    app.DATABASE_URL = ""
    app.UPLOADS = Path(tmp) / "uploads"
    app.UPLOADS.mkdir(parents=True, exist_ok=True)
    app.VK_SECRET = ""
    app.VK_ADMIN_IDS = set()
    app.init()

    transport = httpx.ASGITransport(app=app.app)
    async with (
        httpx.AsyncClient(transport=transport, base_url="http://test") as staff,
        httpx.AsyncClient(transport=transport, base_url="http://test") as owner,
        httpx.AsyncClient(transport=transport, base_url="http://test") as rejected,
        httpx.AsyncClient(transport=transport, base_url="http://test") as anonymous,
    ):
        health = await anonymous.get("/health")
        assert health.status_code == 200
        assert health.headers.get("x-robots-tag") == "noindex, nofollow, noarchive"

        owner_password = "OwnerStrongPass123"
        with app.connect() as conn:
            conn.execute(
                "INSERT INTO users(nickname,password,game_mask,rank,role,requested_role,status,created) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (app.OWNER, app.password_hash(owner_password), app.OWNER, "Владелец",
                 "Заместитель начальника", "Заместитель начальника", "approved", app.now()),
            )
            conn.commit()

        registered = await staff.post("/api/register", data={
            "nickname": "Smoke_Staff",
            "password": "StaffStrong123",
            "game_mask": "SmokeMask",
            "rank": "Сержант",
            "requested_role": "Стажёр",
            "join_date": "2026-01-01",
        })
        assert registered.status_code == 200, registered.text
        session = await staff.get("/api/session")
        assert session.json()["user"]["status"] == "pending"
        assert session.headers.get("cache-control") == "no-store"
        assert (await staff.get("/api/me")).status_code == 403

        with app.connect() as conn:
            user_row = conn.execute("SELECT id,rank FROM users WHERE nickname='Smoke_Staff'").fetchone()
            application = conn.execute(
                "SELECT id FROM applications WHERE user_id=? ORDER BY id DESC LIMIT 1",
                (user_row["id"],),
            ).fetchone()
        assert user_row["rank"] == "Сержант"

        owner_login = await owner.post("/api/login", data={
            "nickname": app.OWNER, "password": owner_password
        })
        assert owner_login.status_code == 200, owner_login.text
        approved = await owner.post(f"/api/admin/app/{application['id']}/approve")
        assert approved.status_code == 200, approved.text

        me = await staff.get("/api/me")
        assert me.status_code == 200, me.text
        assert me.json()["internship"]["Экзамены"] == {"approved": 0, "total": 5}

        sections = app.program_config()["sections"]
        for section in sections:
            screenshots = [
                ("photos", (f"{section['name']}-{i}.png", bytes((137,80,78,71,13,10,26,10)) + b"smoke", "image/png"))
                for i in range(section["count"] * section["screenshots"])
            ]
            submitted = await staff.post(
                "/api/internship/submit",
                data={"category": section["name"]},
                files=screenshots,
            )
            assert submitted.status_code == 200, submitted.text
        own_tasks = await staff.get("/api/internship")
        assert own_tasks.status_code == 200
        assert len(own_tasks.json()["tasks"]) == 10
        assert all(len(task["photos"]) == 2 for task in own_tasks.json()["tasks"])
        review_queue = await owner.get("/api/internship")
        assert review_queue.status_code == 200
        assert len(review_queue.json()["review_queue"]) == 10
        for section in sections:
            decision = await owner.post(
                f"/api/internship/section/{user_row['id']}/{section['name']}/approve",
                data={"note": ""},
            )
            assert decision.status_code == 200, decision.text
        promoted = await owner.post(f"/api/internship/bundle/{user_row['id']}/approve")
        assert promoted.status_code == 200, promoted.text
        after_promotion = await staff.get("/api/me")
        assert after_promotion.json()["user"]["role"] == "Инструктор"
        assert after_promotion.json()["internship"]["Экзамены"] == {"approved": 5, "total": 5}

        avatar = await staff.post(
            "/api/avatar",
            files={"image": ("avatar.png", b"\x89PNG\r\n\x1a\nsmoke", "image/png")},
        )
        assert avatar.status_code == 200, avatar.text
        avatar_url = avatar.json()["avatar"]
        private_image = await staff.get(avatar_url)
        assert private_image.status_code == 200
        assert private_image.headers.get("cache-control", "").startswith("private")
        assert (await anonymous.get(avatar_url)).status_code == 403

        changed_password = await staff.post("/api/password", data={
            "current_password": "StaffStrong123",
            "new_password": "StaffNewStrong123",
        })
        assert changed_password.status_code == 200, changed_password.text
        await staff.post("/api/logout")
        relogin = await staff.post("/api/login", data={
            "nickname": "smoke_staff", "password": "StaffNewStrong123"
        })
        assert relogin.status_code == 200, relogin.text

        rejected_registration = await rejected.post("/api/register", data={
            "nickname": "Reject_Me",
            "password": "RejectStrong123",
            "game_mask": "RejectMask",
            "rank": "Капрал",
            "requested_role": "Инструктор",
        })
        assert rejected_registration.status_code == 200, rejected_registration.text
        with app.connect() as conn:
            rejected_user = conn.execute("SELECT id FROM users WHERE nickname='Reject_Me'").fetchone()
            rejected_app = conn.execute(
                "SELECT id FROM applications WHERE user_id=? ORDER BY id DESC LIMIT 1",
                (rejected_user["id"],),
            ).fetchone()
        denied = await owner.post(f"/api/admin/app/{rejected_app['id']}/reject")
        assert denied.status_code == 200, denied.text
        assert (await rejected.get("/api/session")).json()["user"]["status"] == "rejected"
        assert (await rejected.post("/api/login", data={
            "nickname": "Reject_Me", "password": "RejectStrong123"
        })).status_code == 403

        reapply = await rejected.post("/api/register", data={
            "nickname": "reject_me",
            "password": "ReapplyStrong123",
            "game_mask": "NewMask",
            "rank": "Капрал",
            "requested_role": "Инструктор",
        })
        assert reapply.status_code == 200, reapply.text
        assert (await rejected.get("/api/session")).json()["user"]["status"] == "pending"

        callback = await anonymous.post("/vk/callback", json={
            "type": "message_event",
            "object": {"user_id": 123, "payload": {"cmd": "approve", "id": 1}},
        })
        assert callback.status_code == 403

    print("ORLS HTTP integration tests OK")


def main():
    with TemporaryDirectory() as tmp:
        asyncio.run(run_checks(tmp))


if __name__ == "__main__":
    main()
