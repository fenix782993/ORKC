"""HTTP integration tests for the sequential, all-sections internship wizard."""
import asyncio
import json
import os
import tempfile
from pathlib import Path
from urllib.parse import quote
import sys

TMP = Path(tempfile.mkdtemp(prefix="orls-internship-wizard-"))
os.environ["ENVIRONMENT"] = "test"
os.environ["SESSION_SECRET"] = "test-session-secret-that-is-long-enough-123456"
os.environ["OWNER_PASSWORD"] = "Owner-test-password-123!"
os.environ["DB_PATH"] = str(TMP / "orls-test.db")
os.environ["UPLOAD_DIR"] = str(TMP / "uploads")
os.environ.pop("DATABASE_URL", None)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx
import app

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


def create_trainee(nickname: str) -> int:
    with app.connect() as db:
        cursor = db.execute(
            "INSERT INTO users(nickname,password,game_mask,rank,role,requested_role,status,created,join_date) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (nickname, app.password_hash("Trainee-password-123!"), nickname,
             "Рядовой", "Стажёр", "Стажёр", "approved", app.now(), "2026-12-01"),
        )
        db.commit()
        return cursor.lastrowid if not app.DATABASE_URL else cursor.fetchone()["id"]


async def login(client, nickname, password):
    response = await client.post("/api/login", data={"nickname": nickname, "password": password})
    assert response.status_code == 200, response.text


def manifest_for(sections):
    return [{"name": x["name"], "count": x["count"], "screenshots": x["screenshots"], "title": x["title"]} for x in sections]


async def submit_bundle(client, sections, short_by=0):
    count = sum(x["count"] * x["screenshots"] for x in sections) - short_by
    files = [("photos", (f"proof-{i}.png", PNG, "image/png")) for i in range(count)]
    return await client.post(
        "/api/internship/submit-bundle",
        data={"manifest": json.dumps(manifest_for(sections), ensure_ascii=False)},
        files=files,
    )


async def main():
    sections = app.program_config()["sections"]
    assert len(sections) >= 3
    assert sections[0]["count"] == 5 and sections[0]["screenshots"] == 2

    # A trainee submits every criterion in one request, after progressing through the wizard.
    trainee_id = create_trainee("WizardCompleteTrainee")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app.app), base_url="http://orls.test") as trainee, \
               httpx.AsyncClient(transport=httpx.ASGITransport(app=app.app), base_url="http://orls.test") as owner:
        await login(trainee, "WizardCompleteTrainee", "Trainee-password-123!")
        await login(owner, "Fenix_Rudcov", "Owner-test-password-123!")
        too_few = await submit_bundle(trainee, sections, short_by=1)
        assert too_few.status_code == 400, too_few.text
        sent = await submit_bundle(trainee, sections)
        assert sent.status_code == 200, sent.text
        with app.connect() as db:
            rows = db.execute(
                "SELECT category,task_no,status,photo FROM internship_tasks WHERE user_id=? ORDER BY category,task_no",
                (trainee_id,),
            ).fetchall()
            assert len(rows) == sum(x["count"] for x in sections)
            for section in sections:
                section_rows = [x for x in rows if x["category"] == section["name"]]
                assert len(section_rows) == section["count"]
                assert all(x["status"] == "pending" for x in section_rows)
                assert all(len(app.task_photos(x["photo"])) == section["screenshots"] for x in section_rows)
        duplicate = await submit_bundle(trainee, sections)
        assert duplicate.status_code == 409, duplicate.text

        # Each criterion is reviewed as a whole; a failed criterion removes the trainee account.
        first = sections[0]
        approved = await owner.post(
            f"/api/internship/section/{trainee_id}/{quote(first['name'], safe='')}/approve",
            data={"note": ""},
        )
        assert approved.status_code == 200, approved.text
        second = sections[1]
        rejected = await owner.post(
            f"/api/internship/section/{trainee_id}/{quote(second['name'], safe='')}/reject",
            data={"note": "Не пройден базовый критерий."},
        )
        assert rejected.status_code == 200, rejected.text
        with app.connect() as db:
            account = db.execute("SELECT status FROM users WHERE id=?", (trainee_id,)).fetchone()
            assert account["status"] == "removed"
            pending = db.execute(
                "SELECT COUNT(*) AS n FROM internship_tasks WHERE user_id=? AND status='pending'",
                (trainee_id,),
            ).fetchone()
            assert pending["n"] == 0

    # A fully approved bundle can be promoted to instructor.
    second_id = create_trainee("WizardPromoteTrainee")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app.app), base_url="http://orls.test") as trainee, \
               httpx.AsyncClient(transport=httpx.ASGITransport(app=app.app), base_url="http://orls.test") as owner:
        await login(trainee, "WizardPromoteTrainee", "Trainee-password-123!")
        await login(owner, "Fenix_Rudcov", "Owner-test-password-123!")
        sent = await submit_bundle(trainee, sections)
        assert sent.status_code == 200, sent.text
        for section in sections:
            decision = await owner.post(
                f"/api/internship/section/{second_id}/{quote(section['name'], safe='')}/approve",
                data={"note": ""},
            )
            assert decision.status_code == 200, decision.text
        promoted = await owner.post(f"/api/internship/bundle/{second_id}/approve")
        assert promoted.status_code == 200, promoted.text
        with app.connect() as db:
            user = db.execute("SELECT role FROM users WHERE id=?", (second_id,)).fetchone()
            assert user["role"] == "Инструктор"

    # Only the owner can clear either journal.
    with app.connect() as db:
        db.execute(
            "INSERT INTO audit(actor,target,action,details,created) VALUES(?,?,?,?,?)",
            ("test", "test", "test event", "", app.now()),
        )
        db.execute(
            "INSERT INTO reprimand_requests(user_id,rank,details,photos,status,created) VALUES(?,?,?,?,?,?)",
            (second_id, "Рядовой", "Тестовая запись", "[]", "pending", app.now()),
        )
        db.commit()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app.app), base_url="http://orls.test") as trainee, \
               httpx.AsyncClient(transport=httpx.ASGITransport(app=app.app), base_url="http://orls.test") as owner:
        await login(trainee, "WizardPromoteTrainee", "Trainee-password-123!")
        await login(owner, "Fenix_Rudcov", "Owner-test-password-123!")
        assert (await trainee.delete("/api/admin/activity")).status_code == 403
        assert (await trainee.delete("/api/admin/reprimands")).status_code == 403
        assert (await owner.delete("/api/admin/activity")).status_code == 200
        assert (await owner.delete("/api/admin/reprimands")).status_code == 200
        with app.connect() as db:
            assert db.execute("SELECT COUNT(*) AS n FROM audit").fetchone()["n"] == 0
            assert db.execute("SELECT COUNT(*) AS n FROM reprimand_requests").fetchone()["n"] == 0

    print("ORLS sequential internship wizard integration tests OK")


if __name__ == "__main__":
    asyncio.run(main())
