from pathlib import Path
from tempfile import TemporaryDirectory
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app


def main():
    assert app.valid_image(b"\xff\xd8\xffpayload", "image/jpeg")
    assert app.valid_image(b"\x89PNG\r\n\x1a\npayload", "image/png")
    assert app.valid_image(b"GIF89apayload", "image/gif")
    assert app.valid_image(b"RIFF0000WEBPpayload", "image/webp")
    assert not app.valid_image(b"<html>not an image</html>", "image/png")

    paths = {route.path for route in app.app.routes}
    required = {
        "/api/admin/app/{aid}/{action}",
        "/api/admin/user/{uid}/role",
        "/api/internship/bundle/{uid}/{decision}",
        "/api/password",
        "/vk/callback",
        "/uploads/{filename}",
        "/media/{media_id}",
    }
    missing = required - paths
    assert not missing, f"Missing routes: {missing}"

    with TemporaryDirectory() as tmp:
        app.DB = str(Path(tmp) / "orls-test.db")
        app.DATABASE_URL = ""
        app.init()
        with app.connect() as conn:
            uid = conn.execute(
                "INSERT INTO users(nickname,password,game_mask,rank,role,requested_role,status,created) "
                "VALUES(?,?,?,?,?,?,?,?)",
                ("Smoke_Test", "unused", "test-mask", "Сержант", "Стажёр", "Стажёр", "approved", app.now()),
            ).lastrowid
            conn.execute(
                "INSERT INTO internship_tasks(user_id,category,task_no,title,photo,status,submitted) "
                "VALUES(?,?,?,?,?,?,?)",
                (uid, "Экзамены", 1, "Проверка", "[]", "approved", app.now()),
            )
            conn.execute(
                "INSERT INTO internship_tasks(user_id,category,task_no,title,photo,status,submitted) "
                "VALUES(?,?,?,?,?,?,?)",
                (uid, "Экзамены", -1, "Некорректный номер", "[]", "approved", app.now()),
            )
            conn.execute(
                "INSERT INTO internship_tasks(user_id,category,task_no,title,photo,status,submitted) "
                "VALUES(?,?,?,?,?,?,?)",
                (uid, "Старый раздел", 1, "Устаревший критерий", "[]", "approved", app.now()),
            )
            conn.commit()
        result = app.progress(uid)
        assert result["Экзамены"] == {"approved": 1, "total": 5}, result
    print("ORLS smoke tests OK")


if __name__ == "__main__":
    main()
