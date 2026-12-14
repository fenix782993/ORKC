"""HTTP integration tests for bulk section-based internship submissions."""
import asyncio
import os
import tempfile
from pathlib import Path
from urllib.parse import quote
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

TMP = Path(tempfile.mkdtemp(prefix="orls-internship-test-"))
os.environ["ENVIRONMENT"] = "test"
os.environ["SESSION_SECRET"] = "test-session-secret-that-is-long-enough-123456"
os.environ["OWNER_PASSWORD"] = "Owner-test-password-123!"
os.environ["DB_PATH"] = str(TMP / "orls-test.db")
os.environ["UPLOAD_DIR"] = str(TMP / "uploads")
os.environ.pop("DATABASE_URL", None)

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


async def login(client: httpx.AsyncClient, nickname: str, password: str) -> None:
    response = await client.post("/api/login", data={"nickname": nickname, "password": password})
    assert response.status_code == 200, response.text


async def upload_section(client: httpx.AsyncClient, section: dict, count_override=None):
    count = section["count"] * section["screenshots"] if count_override is None else count_override
    files = [("photos", (f"proof-{i}.png", PNG, "image/png")) for i in range(count)]
    return await client.post(
        "/api/internship/submit",
        data={"category": section["name"]},
        files=files,
    )


async def main():
    config = app.program_config()["sections"]
    assert config and config[0]["count"] == 5 and config[0]["screenshots"] == 2
    exam = config[0]
    trainee_id = create_trainee("SectionTestTrainee")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app.app), base_url="http://orls.test") as trainee, \
               httpx.AsyncClient(transport=httpx.ASGITransport(app=app.app), base_url="http://orls.test") as owner:
        await login(trainee, "SectionTestTrainee", "Trainee-password-123!")
        await login(owner, "Fenix_Rudcov", "Owner-test-password-123!")

        too_few = await upload_section(trainee, exam, 9)
        assert too_few.status_code == 400, too_few.text

        sent = await upload_section(trainee, exam)
        assert sent.status_code == 200, sent.text
        with app.connect() as db:
            rows = db.execute(
                "SELECT category,task_no,status,photo FROM internship_tasks WHERE user_id=? AND category=? ORDER BY task_no",
                (trainee_id, exam["name"]),
            ).fetchall()
            assert len(rows) == 5
            assert all(row["status"] == "pending" for row in rows)
            assert all(len(app.task_photos(row["photo"])) == 2 for row in rows)

        duplicate = await upload_section(trainee, exam)
        assert duplicate.status_code == 409, duplicate.text

        approved = await owner.post(
            f"/api/internship/section/{trainee_id}/{quote(exam['name'], safe='')}/approve",
            data={"note": ""},
        )
        assert approved.status_code == 200, approved.text

        for section in config[1:]:
            sent = await upload_section(trainee, section)
            assert sent.status_code == 200, sent.text
            decision = await owner.post(
                f"/api/internship/section/{trainee_id}/{quote(section['name'], safe='')}/approve",
                data={"note": ""},
            )
            assert decision.status_code == 200, decision.text

        promoted = await owner.post(f"/api/internship/bundle/{trainee_id}/approve")
        assert promoted.status_code == 200, promoted.text
        with app.connect() as db:
            user = db.execute("SELECT role FROM users WHERE id=?", (trainee_id,)).fetchone()
            assert user["role"] == "Инструктор"

    # Rejection must preserve the account and allow resubmitting only that section.
    second_id = create_trainee("SectionRetryTrainee")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app.app), base_url="http://orls.test") as trainee, \
               httpx.AsyncClient(transport=httpx.ASGITransport(app=app.app), base_url="http://orls.test") as owner:
        await login(trainee, "SectionRetryTrainee", "Trainee-password-123!")
        await login(owner, "Fenix_Rudcov", "Owner-test-password-123!")
        sent = await upload_section(trainee, exam)
        assert sent.status_code == 200, sent.text
        rejected = await owner.post(
            f"/api/internship/section/{second_id}/{quote(exam['name'], safe='')}/reject",
            data={"note": "Нужны более чёткие скриншоты."},
        )
        assert rejected.status_code == 200, rejected.text
        with app.connect() as db:
            user = db.execute("SELECT status FROM users WHERE id=?", (second_id,)).fetchone()
            rows = db.execute(
                "SELECT status,review_note FROM internship_tasks WHERE user_id=? AND category=?",
                (second_id, exam["name"]),
            ).fetchall()
            assert user["status"] == "approved"
            assert len(rows) == exam["count"]
            assert all(row["status"] == "rejected" for row in rows)
            assert all("чёткие" in row["review_note"] for row in rows)
        resent = await upload_section(trainee, exam)
        assert resent.status_code == 200, resent.text
        with app.connect() as db:
            rows = db.execute(
                "SELECT status,review_note FROM internship_tasks WHERE user_id=? AND category=?",
                (second_id, exam["name"]),
            ).fetchall()
            assert all(row["status"] == "pending" and row["review_note"] == "" for row in rows)

    # Individual task review: a failed task closes the trainee account.
    third_id = create_trainee("SingleTaskRejectTrainee")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app.app), base_url="http://orls.test") as trainee, \
               httpx.AsyncClient(transport=httpx.ASGITransport(app=app.app), base_url="http://orls.test") as owner:
        await login(trainee, "SingleTaskRejectTrainee", "Trainee-password-123!")
        await login(owner, "Fenix_Rudcov", "Owner-test-password-123!")
        sent = await upload_section(trainee, exam)
        assert sent.status_code == 200, sent.text
        with app.connect() as db:
            task = db.execute(
                "SELECT id FROM internship_tasks WHERE user_id=? AND category=? ORDER BY task_no LIMIT 1",
                (third_id, exam["name"]),
            ).fetchone()
        rejected_task = await owner.post(
            f"/api/internship/task/{task['id']}/reject",
            data={"note": "Фото не подтверждает проведение экзамена."},
        )
        assert rejected_task.status_code == 200, rejected_task.text
        with app.connect() as db:
            account = db.execute("SELECT status FROM users WHERE id=?", (third_id,)).fetchone()
            assert account["status"] == "removed"
            pending_rows = db.execute(
                "SELECT COUNT(*) AS n FROM internship_tasks WHERE user_id=? AND status='pending'",
                (third_id,),
            ).fetchone()
            assert pending_rows["n"] == 0

    # Only the owner can clear either journal.
    with app.connect() as db:
        db.execute(
            "INSERT INTO audit(actor,target,action,details,created) VALUES(?,?,?,?,?)",
            ("test", "test", "test event", "", app.now()),
        )
        db.commit()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app.app), base_url="http://orls.test") as trainee, \
               httpx.AsyncClient(transport=httpx.ASGITransport(app=app.app), base_url="http://orls.test") as owner:
        await login(trainee, "SectionRetryTrainee", "Trainee-password-123!")
        await login(owner, "Fenix_Rudcov", "Owner-test-password-123!")
        forbidden = await trainee.delete("/api/admin/activity")
        assert forbidden.status_code == 403, forbidden.text
        cleared = await owner.delete("/api/admin/activity")
        assert cleared.status_code == 200, cleared.text
        with app.connect() as db:
            assert db.execute("SELECT COUNT(*) AS n FROM audit").fetchone()["n"] == 0

    print("ORLS section-based internship integration tests OK")


if __name__ == "__main__":
    asyncio.run(main())
