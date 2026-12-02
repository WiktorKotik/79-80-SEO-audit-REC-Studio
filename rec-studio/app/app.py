# -*- coding: utf-8 -*-
"""REC/Studio — студия звукозаписи (учебный проект). Flask SSR + SQLite."""
import os, sqlite3
from datetime import date, datetime
from flask import (Flask, g, jsonify, redirect, render_template, request, session, url_for, flash, get_flashed_messages)
from werkzeug.security import check_password_hash, generate_password_hash

DB_PATH = os.environ.get("DB_PATH", "/data/studio.db")
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "rec-studio-local-secret")

GENRES = ["Электроника", "Рок", "Поп", "Хип-хоп", "Джаз"]
SERVICES = ["Запись", "Сведение", "Мастеринг", "Аранжировка"]
STUDIOS = ["Студия A", "Студия B"]
STATUSES = ["запланирована", "запись", "мастеринг", "завершена", "отменена"]
PLATFORMS = ["Яндекс Музыка", "Spotify", "Apple Music", "VK Музыка", "YouTube Music"]
DOC_TYPES = ["Договор", "Акт", "Счёт", "Тираж"]
DOC_STATUSES = ["подготовлен", "на подписи", "подписан"]
DIST_STATUSES = ["в обработке", "отправлено", "одобрено", "опубликовано"]
PRICES = [("Запись в студии A", "1 500 ₽/час"), ("Запись в студии B (вокальная)", "1 800 ₽/час"),
          ("Сведение трека", "3 000 ₽/трек"), ("Мастеринг альбома", "2 500 ₽/трек"),
          ("Аранжировка", "от 5 000 ₽")]
# часовые ставки для калькулятора заявки: услуга -> руб/час
SERVICE_PRICES = {"Запись": 1500, "Сведение": 3000, "Мастеринг": 2500, "Аранжировка": 5000}
STUDIO_B_EXTRA = 300  # надбавка за вокальную студию B
WORK_START, WORK_END = "10:00", "22:00"  # студии работают с 10 до 22

SCHEMA = """
CREATE TABLE IF NOT EXISTS albums (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
 artist TEXT NOT NULL, genre TEXT NOT NULL, year INTEGER NOT NULL, cover TEXT NOT NULL,
 duration INTEGER NOT NULL, plays INTEGER NOT NULL DEFAULT 0, description TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS tracks (id INTEGER PRIMARY KEY AUTOINCREMENT, album_id INTEGER NOT NULL,
 title TEXT NOT NULL, file TEXT NOT NULL, seconds REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (id INTEGER PRIMARY KEY AUTOINCREMENT, studio TEXT NOT NULL,
 client TEXT NOT NULL, date TEXT NOT NULL, time TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'запланирована', album_id INTEGER);
CREATE TABLE IF NOT EXISTS bookings (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
 name TEXT NOT NULL, contact TEXT NOT NULL, service TEXT NOT NULL, studio TEXT NOT NULL,
 date TEXT NOT NULL, time TEXT NOT NULL, comment TEXT NOT NULL DEFAULT '',
 status TEXT NOT NULL DEFAULT 'новая', created_at TEXT NOT NULL,
 duration INTEGER NOT NULL DEFAULT 2, price INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS reviews (id INTEGER PRIMARY KEY AUTOINCREMENT, album_id INTEGER NOT NULL,
 author TEXT NOT NULL, rating INTEGER NOT NULL, text TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS favorites (user_id INTEGER NOT NULL, album_id INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS plays_log (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
 album_id INTEGER NOT NULL, ts TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
 password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'client', created_at TEXT NOT NULL,
 display_name TEXT NOT NULL DEFAULT '', phone TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS user_notifications (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
 text TEXT NOT NULL, ts TEXT NOT NULL, read INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS notifications (id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL,
 ts TEXT NOT NULL, read INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS documents (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
 type TEXT NOT NULL, client TEXT NOT NULL, date TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'подготовлен');
CREATE TABLE IF NOT EXISTS finance (id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT NOT NULL,
 client TEXT NOT NULL, service TEXT NOT NULL, amount INTEGER NOT NULL, method TEXT NOT NULL DEFAULT 'перевод');
CREATE TABLE IF NOT EXISTS distribution (id INTEGER PRIMARY KEY AUTOINCREMENT, album_id INTEGER NOT NULL,
 platform TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'в обработке', date TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS support_tickets (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
 contact TEXT NOT NULL, subject TEXT NOT NULL, text TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'новый',
 created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""

ALBUMS = [
    ("Ночной Город", "Vector Rain", "Электроника", 2025, "cover-1.webp", 42, 128400,
     "Дебютный альбом Vector Rain: восемь ночных треков с синтезаторами и городскими атмосферами."),
    ("Первый Свет", "Аврора", "Поп", 2024, "cover-2.webp", 38, 96700,
     "Лёгкий поп-альбом Авроры: рассветные мелодии и воздушный вокал."),
    ("Стеклянный Дом", "Пепел и Лёд", "Рок", 2024, "cover-3.webp", 51, 74300,
     "Рок-альбом с живыми гитарами, записан в студии B за две смены."),
    ("Осенний Мотив", "Листопад", "Джаз", 2023, "cover-4.webp", 47, 38200,
     "Камерный джаз-сет: контрабас, саксофон и осеннее настроение."),
    ("Тихий Кадр", "Мира Ветрова", "Поп", 2025, "cover-5.webp", 36, 65100,
     "Тихая поп-музыка для вечеров: пианино, струнные и мягкий вокал."),
    ("Полночный Кадр", "Ноктюрн Сет", "Хип-хоп", 2024, "cover-6.webp", 44, 112800,
     "Хип-хоп с живыми барабанами и сэмплированным джазом."),
    ("Зимний Дрейф", "Vector Rain", "Электроника", 2023, "cover-7.webp", 39, 52900,
     "Зимняя серия Vector Rain: медленные текстуры и дрейфующие пэды."),
    ("Бумажный Ливень", "Сова и Река", "Хип-хоп", 2025, "cover-8.webp", 41, 61700,
     "Дебют дуэта «Сова и Река»: бумажные тексты и речная атмосфера."),
]
TRACKS = [
    (1, "Ночной Город (main theme)", "track-1.wav", 7.9), (1, "Ночной Город (night drive)", "track-2.wav", 7.4),
    (2, "Первый Свет", "track-3.wav", 9.4), (2, "Первый Свет (radio edit)", "track-4.wav", 8.3),
    (3, "Стеклянный Дом", "track-5.wav", 9.0), (3, "Осколки", "track-6.wav", 7.7),
    (4, "Осенний Мотив", "track-7.wav", 7.8), (4, "Дождь по крышам", "track-8.wav", 8.3),
    (5, "Тихий Кадр", "track-9.wav", 7.5), (6, "Полночный Кадр", "track-10.wav", 8.0),
    (6, "Овертайм", "track-11.wav", 8.6), (7, "Зимний Дрейф", "track-12.wav", 9.1),
    (7, "Метель", "track-13.wav", 8.6), (8, "Бумажный Ливень", "track-14.wav", 11.3),
    (8, "Крапинки", "track-15.wav", 8.3), (5, "Свет из окна", "track-16.wav", 10.0),
]
ARTIST_BIO = {
    "Vector Rain": "Электронный проект из Новосибирска: синтезаторные сеты и городские атмосферы, запись в студии A.",
    "Аврора": "Поп-исполнительница, работает со студийной командой REC/Studio над вторым альбомом.",
    "Пепел и Лёд": "Рок-группа, живые гитары и ударные записывают в студии B.",
    "Листопад": "Джаз-квартет: контрабас, саксофон, фортепиано и ударные.",
    "Мира Ветрова": "Певица и автор песен, записывается в студии A в вечерние смены.",
    "Ноктюрн Сет": "Хип-хоп-исполнитель с сэмплами из джазовых пластинок.",
    "Сова и Река": "Дуэт: тексты и акустическая гитара.",
}
ARTIST_PHOTOS = {name: i + 1 for i, name in enumerate(ARTIST_BIO)}

REVIEWS_SEED = [
    (1, "Дима", 5, "Ночная атмосфера — как будто едешь по пустому городу.", "2026-11-20"),
    (2, "Аня", 4, "«Первый Свет» звучит по-весеннему, спасибо за релиз!", "2026-11-22"),
    (3, "Макс", 5, "Живые гитары слышно сразу, сведение чистое.", "2026-11-24"),
]
SESSIONS = [
    ("Студия A", "Группа «Север»", "2026-11-28", "12:00", "завершена"),
    ("Студия B", "Аврора", "2026-11-29", "15:00", "завершена"),
    ("Студия A", "Группа «Север»", "2026-12-03", "10:00", "запланирована"),
    ("Студия B", "Мира Ветрова", "2026-12-04", "14:00", "запланирована"),
    ("Студия A", "Ноктюрн Сет", "2026-12-05", "12:00", "мастеринг"),
    ("Студия B", "Группа «Восход»", "2026-12-08", "16:00", "запланирована"),
    ("Студия A", "Пепел и Лёд", "2026-12-10", "11:00", "запланирована"),
]
DOCS = [
    ("Договор с группой «Север»", "Договор", "Группа «Север»", "2026-11-25", "подписан"),
    ("Акт выполненных работ № 41", "Акт", "Аврора", "2026-11-30", "подписан"),
    ("Счёт на сведение альбома", "Счёт", "Ноктюрн Сет", "2026-12-01", "на подписи"),
    ("Договор на мастеринг", "Договор", "Пепел и Лёд", "2026-12-09", "подготовлен"),
]
FIN = [("2026-11-20", "Группа «Север»", "Запись", 18000, "перевод"),
       ("2026-11-29", "Аврора", "Сведение", 12000, "карта"),
       ("2026-12-01", "Мира Ветрова", "Запись", 9000, "наличные")]
DIST = [(1, "Яндекс Музыка", "опубликовано", "2026-10-15"), (1, "Spotify", "опубликовано", "2026-10-15"),
        (2, "Яндекс Музыка", "опубликовано", "2026-09-01"), (6, "VK Музыка", "одобрено", "2026-11-30"),
        (8, "Spotify", "отправлено", "2026-12-01")]
SETTINGS_DEFAULT = {"studio_name": "REC/Studio — студия звукозаписи",
                    "address": "г. Новосибирск, ул. Станционная, 18, офис 312",
                    "phone": "+7 (383) 210-45-67", "email": "hello@recstudio.ru",
                    "hours": "пн–сб: 10:00–22:00"}

def now_str(): return datetime.now().isoformat(timespec="seconds")


def _migrate(db):
    """Автоматическое обновление структуры БД предыдущих версий проекта."""
    def columns(table):
        try:
            return {r[1] for r in db.execute(f"PRAGMA table_info({table})")}
        except sqlite3.Error:
            return set()

    if "albums" in {t[0] for t in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}:
        cols = columns("albums")
        if cols and "cover" not in cols:
            db.execute("ALTER TABLE albums ADD COLUMN cover TEXT NOT NULL DEFAULT 'cover-1.webp'")
        if cols and "duration" not in cols:
            db.execute("ALTER TABLE albums ADD COLUMN duration INTEGER NOT NULL DEFAULT 40")
        if cols and "plays" not in cols:
            db.execute("ALTER TABLE albums ADD COLUMN plays INTEGER NOT NULL DEFAULT 0")
        if cols and "description" not in cols:
            db.execute("ALTER TABLE albums ADD COLUMN description TEXT NOT NULL DEFAULT ''")

    tracks_cols = columns("tracks")
    if tracks_cols and "file" not in tracks_cols and "audio" in tracks_cols:
        db.execute("ALTER TABLE tracks RENAME COLUMN audio TO file")

    sessions_cols = columns("sessions")
    if sessions_cols and "album_id" not in sessions_cols:
        db.execute("ALTER TABLE sessions ADD COLUMN album_id INTEGER")

    bookings_cols = columns("bookings")
    if bookings_cols and "user_id" not in bookings_cols:
        db.execute("ALTER TABLE bookings ADD COLUMN user_id INTEGER")

    bookings_cols = columns("bookings")
    if bookings_cols and "duration" not in bookings_cols:
        db.execute("ALTER TABLE bookings ADD COLUMN duration INTEGER NOT NULL DEFAULT 2")
    if bookings_cols and "price" not in bookings_cols:
        db.execute("ALTER TABLE bookings ADD COLUMN price INTEGER NOT NULL DEFAULT 0")

    users_cols = columns("users")
    if users_cols and "display_name" not in users_cols:
        db.execute("ALTER TABLE users ADD COLUMN display_name TEXT NOT NULL DEFAULT ''")
    if users_cols and "phone" not in users_cols:
        db.execute("ALTER TABLE users ADD COLUMN phone TEXT NOT NULL DEFAULT ''")

    db.commit()

def get_db():
    db = getattr(g, "_db", None)
    if db is None:
        os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
        db = g._db = sqlite3.connect(DB_PATH)
        db.row_factory = sqlite3.Row
        db.executescript(SCHEMA)
        _migrate(db)
        if db.execute("SELECT COUNT(*) FROM albums").fetchone()[0] == 0:
            db.executemany("INSERT INTO albums (title, artist, genre, year, cover, duration, plays, description) VALUES (?,?,?,?,?,?,?,?)", ALBUMS)
        if db.execute("SELECT COUNT(*) FROM tracks").fetchone()[0] == 0:
            db.executemany("INSERT INTO tracks (album_id, title, file, seconds) VALUES (?,?,?,?)", TRACKS)
        if db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0:
            db.executemany("INSERT INTO sessions (studio, client, date, time, status) VALUES (?,?,?,?,?)", SESSIONS)
        if db.execute("SELECT COUNT(*) FROM documents").fetchone()[0] == 0:
            db.executemany("INSERT INTO documents (name, type, client, date, status) VALUES (?,?,?,?,?)", DOCS)
        if db.execute("SELECT COUNT(*) FROM finance").fetchone()[0] == 0:
            db.executemany("INSERT INTO finance (date, client, service, amount, method) VALUES (?,?,?,?,?)", FIN)
        if db.execute("SELECT COUNT(*) FROM distribution").fetchone()[0] == 0:
            db.executemany("INSERT INTO distribution (album_id, platform, status, date) VALUES (?,?,?,?)", DIST)
        if db.execute("SELECT COUNT(*) FROM reviews").fetchone()[0] == 0:
            db.executemany("INSERT INTO reviews (album_id, author, rating, text, created_at) VALUES (?,?,?,?,?)", REVIEWS_SEED)
        if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            db.execute("INSERT INTO users (username, password_hash, role, created_at) VALUES (?,?, 'admin', ?)",
                       ("admin", generate_password_hash("rec-studio-2026"), now_str()))
        for k, v in SETTINGS_DEFAULT.items():
            db.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?,?)", (k, v))
        db.commit()
    return db

def get_setting(key, default=""):
    row = get_db().execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row[0] if row else default

def notify(text):
    db = get_db()
    db.execute("INSERT INTO notifications (text, ts) VALUES (?,?)", (text, now_str()))
    db.commit()

def _to_min(t):
    try:
        h, m = t.split(":")[:2]
        return int(h) * 60 + int(m)
    except (ValueError, AttributeError):
        return None

def _ranges_overlap(s1, e1, s2, e2):
    return max(s1, s2) < min(e1, e2)

def slot_taken(db, studio, bdate, btime, duration=2, exclude_bid=None):
    """Проверяет, занят ли интервал [btime, btime+duration): пересечение с запланированными
    сессиями и активными заявками этой же студии. exclude_bid — заявка, которую не считаем
    (нужна при подтверждении, чтобы заявка не блокировала сама себя)."""
    start = _to_min(btime)
    if start is None:
        return True
    end = start + int(duration) * 60
    # у таблицы sessions длительность не хранится — сессия по умолчанию занимает 2 часа
    rows = [(r[0], 2) for r in db.execute("SELECT time FROM sessions WHERE studio = ? AND date = ? AND status != 'завершена'", (studio, bdate)).fetchall()]
    rows += [(r[0], r[1] or 2) for r in db.execute(
        "SELECT time, duration FROM bookings WHERE studio = ? AND date = ? AND status IN ('новая', 'подтверждена') AND id != ?",
        (studio, bdate, exclude_bid if exclude_bid else -1)).fetchall()]
    for t, d in rows:
        s2 = _to_min(t)
        if s2 is None:
            continue
        if _ranges_overlap(start, end, s2, s2 + int(d or 2) * 60):
            return True
    return False

def get_current_user():
    """Возвращает запись пользователя из сессии; если аккаунт исчез из БД
    (например, после пересоздания тома) — тихо разлогинивает и возвращает None."""
    uname = session.get("user")
    if not uname:
        return None
    u = get_db().execute("SELECT * FROM users WHERE username = ?", (uname,)).fetchone()
    if u is None:
        session.pop("user", None)
    return u

def require_admin():
    u = get_current_user()
    if u is None:
        return redirect(url_for("login"))
    if u["role"] != "admin":
        return redirect(url_for("index"))
    return None

@app.teardown_appcontext
def close_db(exc):
    db = getattr(g, "_db", None)
    if db is not None:
        db.close()

@app.context_processor
def inject_globals():
    fav_ids = set()
    if session.get("user"):
        u = get_db().execute("SELECT id FROM users WHERE username = ?", (session["user"],)).fetchone()
        if u:
            fav_ids = {r[0] for r in get_db().execute("SELECT album_id FROM favorites WHERE user_id = ?", (u["id"],)).fetchall()}
    return {"genres": GENRES, "services": SERVICES, "studios": STUDIOS, "price": PRICES,
            "current_user": session.get("user"), "fav_ids": fav_ids,
            "today": date.today().isoformat(),
            "st_name": get_setting("studio_name"), "st_address": get_setting("address"),
            "st_phone": get_setting("phone"), "st_email": get_setting("email"),
            "st_hours": get_setting("hours")}

@app.errorhandler(404)
def page_not_found(e):
    if request.path.startswith("/api/"):
        return jsonify({"error": "not found"}), 404
    return render_template("error.html", title="404 | REC/Studio", code=404,
        headline="Плёнка не найдена",
        subtext="Такой страницы нет — возможно, её перемотали в архив.",
        description=""), 404

@app.errorhandler(500)
def server_error(e):
    db = getattr(g, "_db", None)
    if db is not None:
        db.rollback()
    if request.path.startswith("/api/"):
        return jsonify({"error": "internal error"}), 500
    return render_template("error.html", title="Ошибка | REC/Studio", code=500,
        headline="Кассета заела",
        subtext="Сервер сорвался на высокой ноте. Мы уже смотрим, что случилось. Попробуйте обновить страницу.",
        description=""), 500

# ---------- публичные страницы ----------
@app.route("/")
def index():
    db = get_db()
    albums = db.execute("SELECT * FROM albums ORDER BY id DESC LIMIT 3").fetchall()
    popular = db.execute("SELECT * FROM albums ORDER BY plays DESC LIMIT 3").fetchall()
    release_day = None
    total = db.execute("SELECT COUNT(*) FROM albums").fetchone()[0]
    if total:
        pick = (date.today().toordinal()) % total
        release_day = db.execute("SELECT * FROM albums LIMIT 1 OFFSET ?", (pick,)).fetchone()
    fav_counts = dict(db.execute("SELECT album_id, COUNT(*) FROM favorites GROUP BY album_id").fetchall())
    return render_template("index.html", title="Студия звукозаписи REC/Studio",
        description="Студия звукозаписи REC/Studio в Новосибирске: запись, сведение и мастеринг альбомов. Каталог релизов с прослушиванием, расписание сессий и онлайн-запись.",
        albums=albums, popular=popular, release_day=release_day, fav_counts=fav_counts)

@app.route("/albums")
def albums():
    genre = request.args.get("genre", "")
    q = request.args.get("q", "").strip()
    sort = request.args.get("sort", "new")
    db = get_db()
    sql = "SELECT * FROM albums"
    cond, args = [], []
    if genre in GENRES:
        cond.append("genre = ?"); args.append(genre)
    if cond:
        sql += " WHERE " + " AND ".join(cond)
    order = {"new": "id DESC", "old": "id", "year": "year DESC", "popular": "plays DESC", "title": "title"}.get(sort, "id DESC")
    sql += " ORDER BY " + order
    rows = db.execute(sql, args).fetchall()
    if q:
        ql = q.lower()
        rows = [r for r in rows if ql in r["title"].lower() or ql in r["artist"].lower()]
    fav_counts = dict(db.execute("SELECT album_id, COUNT(*) FROM favorites GROUP BY album_id").fetchall())
    per_page = 6
    total = len(rows)
    pages = max(1, (total + per_page - 1) // per_page)
    try:
        page = max(1, min(pages, int(request.args.get("page", "1"))))
    except ValueError:
        page = 1
    rows = rows[(page - 1) * per_page: page * per_page]
    return render_template("albums.html", title="Каталог альбомов | REC/Studio",
        description="Каталог альбомов студии REC/Studio: электроника, рок, поп, хип-хоп и джаз. Слушайте треки онлайн, добавляйте в избранное и записывайтесь на сессию.",
        albums=rows, selected_genre=genre, q=q, sort=sort, page=page, pages=pages, total=total,
        fav_counts=fav_counts)

@app.route("/albums/<int:aid>", methods=["GET", "POST"])
def album_page(aid):
    db = get_db()
    a = db.execute("SELECT * FROM albums WHERE id = ?", (aid,)).fetchone()
    if a is None:
        return render_template("error.html", title="404 | REC/Studio", code=404, headline="Плёнка не найдена", subtext="Такой страницы нет — возможно, её перемотали в архив.", description=""), 404
    rev_error = None
    if request.method == "POST":
        author = request.form.get("author", "").strip()
        try:
            rating = int(request.form.get("rating", "5"))
        except ValueError:
            rating = 5
        text = request.form.get("text", "").strip()
        if not author or not text:
            rev_error = "Укажите имя и текст отзыва"
        elif not 1 <= rating <= 5:
            rev_error = "Оценка должна быть от 1 до 5"
        else:
            db.execute("INSERT INTO reviews (album_id, author, rating, text, created_at) VALUES (?,?,?,?,?)",
                       (aid, author, rating, text[:500], now_str()))
            db.commit()
            return redirect(url_for("album_page", aid=aid) + "#reviews")
    tracks = db.execute("SELECT * FROM tracks WHERE album_id = ? ORDER BY id", (aid,)).fetchall()
    reviews = db.execute("SELECT * FROM reviews WHERE album_id = ? ORDER BY id DESC", (aid,)).fetchall()
    avg = round(sum(r["rating"] for r in reviews) / len(reviews), 1) if reviews else None
    rev_order = "rating DESC" if request.args.get("reviews") == "rating" else "id DESC"
    reviews = db.execute(f"SELECT * FROM reviews WHERE album_id = ? ORDER BY {rev_order}", (aid,)).fetchall()
    more = db.execute("SELECT * FROM albums WHERE artist = ? AND id != ? LIMIT 2", (a["artist"], aid)).fetchall()
    similar = db.execute("SELECT * FROM albums WHERE genre = ? AND id != ? ORDER BY plays DESC LIMIT 3", (a["genre"], aid)).fetchall()
    fav_counts = dict(db.execute("SELECT album_id, COUNT(*) FROM favorites GROUP BY album_id").fetchall())
    return render_template("album.html", title=f"{a['title']} — {a['artist']} | REC/Studio",
        description=a["description"], album=a, tracks=tracks, reviews=reviews, avg=avg,
        rev_error=rev_error, more=more, similar=similar, fav_counts=fav_counts,
        crumbs=[("Главная", "/"), ("Каталог", "/albums"), (a["title"], f"/albums/{aid}")])

@app.route("/artists")
def artists():
    rows = get_db().execute("SELECT artist, COUNT(*) AS cnt, SUM(plays) AS total FROM albums GROUP BY artist ORDER BY total DESC").fetchall()
    return render_template("artists.html", title="Исполнители студии | REC/Studio",
        description="Исполнители, записывающиеся в студии звукозаписи REC/Studio: Vector Rain, Аврора, Пепел и Лёд и другие.", artists=rows, photos=ARTIST_PHOTOS)

@app.route("/artist/<name>")
def artist_page(name):
    db = get_db()
    rows = db.execute("SELECT * FROM albums WHERE artist = ? ORDER BY year DESC", (name,)).fetchall()
    if not rows:
        return render_template("error.html", title="404 | REC/Studio", code=404, headline="Плёнка не найдена", subtext="Такой страницы нет — возможно, её перемотали в архив.", description=""), 404
    return render_template("artist.html", title=f"{name} | REC/Studio",
        description=f"Альбомы и биография исполнителя {name}, записанного в студии REC/Studio.",
        name=name, bio=ARTIST_BIO.get(name, "Исполнитель студии REC/Studio."), albums=rows, photos=ARTIST_PHOTOS,
        crumbs=[("Главная", "/"), ("Исполнители", "/artists"), (name, "/artist/" + name)])

@app.route("/search")
def search():
    q = request.args.get("q", "").strip()
    results = {"albums": [], "artists": [], "sessions": []}
    if q:
        db = get_db()
        ql = f"%{q.lower()}%"
        results["albums"] = db.execute(
            "SELECT * FROM albums WHERE lower(title) LIKE ? OR lower(artist) LIKE ? OR lower(description) LIKE ? ORDER BY plays DESC LIMIT 12",
            (ql, ql, ql)).fetchall()
        results["artists"] = [r[0] for r in db.execute(
            "SELECT DISTINCT artist FROM albums WHERE lower(artist) LIKE ? LIMIT 8", (ql,)).fetchall()]
        results["sessions"] = db.execute(
            "SELECT * FROM sessions WHERE lower(client) LIKE ? AND status != 'завершена' ORDER BY date LIMIT 8",
            (ql,)).fetchall()
    return render_template("search.html", title=f"Поиск: {q} | REC/Studio",
        description="Результаты поиска по каталогу альбомов, исполнителям и расписанию студии REC/Studio.",
        q=q, **results)

@app.route("/faq")
def faq():
    faqs = [
        ("Сколько стоит сессия в студии?", "Ставки — от 1 500 ₽/час (студия A) до 1 800 ₽/час (вокальная студия B). Сведение — 3 000 ₽ за трек, мастеринг — 2 500 ₽. Итоговая сумма считается прямо в форме заявки."),
        ("Как записаться?", "Откройте форму записи, выберите услугу, студию, дату и длительность. Занятое время показывается прямо в форме. После подтверждения менеджером сессия появится в расписании, а вам придёт уведомление."),
        ("Можно ли перенести или отменить заявку?", "Да, бесплатно не позднее чем за 24 часа. Напишите в поддержку или позвоните — статус заявки обновится в личном кабинете."),
        ("Как проходит запись, если я в студии впервые?", "Звукорежиссёр встретит вас в контрольной комнате, поможет с сетапом и уровнями. Первый час — это настройка микрофонов и пробные дубли, всё войдёт в оплаченное время."),
        ("Куда сохраняются мои треки?", "Материалы сессий хранятся на сервере студии в течение 6 месяцев, релизы — бессрочно. Вы получаете ссылки на WAV-файлы после подтверждения мастеринга."),
        ("Можно ли прийти со своими инструментами?", "Да. Гитары и аксессуары — свободно; для барабанов предупредите заранее — понадобится время на расстановку."),
        ("Как выйти из аккаунта на чужом компьютере?", "Нажмите «Выйти» в меню — сессия завершится сразу. Для смены пароля используйте настройки профиля."),
        ("Что делать, если заявка не подтверждается?", "Убедитесь, что время свободно — если слот занят, в панели появится сообщение. Проблемы со входом или заявку на перенос — через форму поддержки."),
    ]
    return render_template("faq.html", title="Вопросы и ответы | REC/Studio",
        description="Частые вопросы о студии REC/Studio: цены, запись, перенос заявок, сохранение треков и поддержка.", faqs=faqs)

@app.route("/support", methods=["GET", "POST"])
def support():
    sent = False
    error = None
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        contact = request.form.get("contact", "").strip()
        subject = request.form.get("subject", "Другое")
        text = request.form.get("text", "").strip()
        if not name or not contact or not text:
            error = "Заполните имя, контакт и описание вопроса"
        else:
            db = get_db()
            db.execute("INSERT INTO support_tickets (name, contact, subject, text, created_at) VALUES (?,?,?,?,?)",
                       (name, contact, subject, text[:1000], now_str()))
            db.commit()
            sent = True
    return render_template("support.html", title="Поддержка | REC/Studio",
        description="Поддержка REC/Studio: вопросы о записи, переносе заявок, доступе к аккаунту и оплате.", sent=sent, error=error,
        subjects=["Запись и перенос", "Оплата и документы", "Доступ к аккаунту", "Технические проблемы", "Сброс пароля", "Другое"])

@app.route("/reset-request", methods=["GET", "POST"])
def reset_request():
    username = request.form.get("username", "").strip()
    if request.method == "GET":
        return redirect(url_for("login"))
    if username:
        db = get_db()
        db.execute("INSERT INTO support_tickets (name, contact, subject, text, created_at) VALUES (?,?,?,?,?)",
                   (username, "аккаунт", "Сброс пароля", f"Прошу сбросить пароль для аккаунта «{username}».", now_str()))
        db.commit()
        flash("Заявка на сброс пароля отправлена. Менеджер свяжется с вами — обычно это занимает пару часов.")
    return redirect(url_for("login"))

@app.route("/privacy")
def privacy():
    return render_template("privacy.html", title="Политика конфиденциальности | REC/Studio",
        description="Как REC/Studio обрабатывает данные пользователей: аккаунты, заявки, прослушивания и файлы cookies.")

@app.route("/prices")
def prices_page():
    return render_template("prices.html", title="Услуги и цены | REC/Studio",
        description="Цены REC/Studio: запись 1 500 ₽/час, сведение 3 000 ₽, мастеринг 2 500 ₽, аранжировка от 5 000 ₽. Что входит в каждую услугу и как подготовиться.")

@app.route("/about")
def about():
    return render_template("about.html", title="О студии и контакты | REC/Studio",
        description="Студия звукозаписи REC/Studio в Новосибирске: две студии, оборудование, цены на запись, сведение и мастеринг. Контакты и часы работы.", price=PRICES)

@app.route("/booking", methods=["GET", "POST"])
def booking():
    error, saved = None, False
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        contact = request.form.get("contact", "").strip()
        service = request.form.get("service", "")
        studio = request.form.get("studio", "")
        bdate = request.form.get("date", "")
        btime = request.form.get("time", "")
        comment = request.form.get("comment", "").strip()
        if not name or not contact:
            error = "Укажите имя и контакт для связи"
        elif service not in SERVICES:
            error = "Выберите услугу"
        elif studio not in STUDIOS:
            error = "Выберите студию"
        elif not bdate or not btime:
            error = "Выберите дату и время"
        else:
            try:
                duration = max(1, min(8, int(request.form.get("duration", "2"))))
            except ValueError:
                duration = 2
            price = (SERVICE_PRICES.get(service, 0) + (STUDIO_B_EXTRA if studio == "Студия B" else 0)) * duration
            try:
                if date.fromisoformat(bdate) < date.today():
                    error = "Нельзя записаться на прошедшую дату"
            except ValueError:
                error = "Некорректная дата"
            if error is None and _to_min(btime) is None:
                error = "Некорректное время"
            if error is None:
                start_m = _to_min(btime)
                end_m = start_m + duration * 60
                if start_m < _to_min(WORK_START) or end_m > _to_min(WORK_END):
                    error = f"Студии работают с {WORK_START} до {WORK_END} — выберите другое время"
            db = get_db()
            if error is None and slot_taken(db, studio, bdate, btime, duration):
                error = "Это время уже занято — выберите другое или уменьшите длительность"
            if error is None:
                user_id = None
                if session.get("user"):
                    u = db.execute("SELECT id FROM users WHERE username = ?", (session["user"],)).fetchone()
                    user_id = u["id"] if u else None
                db.execute("INSERT INTO bookings (user_id, name, contact, service, studio, date, time, comment, status, created_at, duration, price) VALUES (?,?,?,?,?,?,?,?, 'новая', ?, ?, ?)",
                           (user_id, name, contact, service, studio, bdate, btime, comment, now_str(), duration, price))
                db.commit()
                notify(f"Новая заявка: {name}, {service}, {studio}, {bdate} {btime}, {duration} ч, {price} ₽")
                saved = True
    return render_template("booking.html", title="Запись на сессию | REC/Studio",
        description="Онлайн-запись на сессию в студии REC/Studio: запись, сведение и мастеринг в студиях A и B. Заявку подтвердит звукорежиссёр.",
        error=error, saved=saved)

# ---------- аккаунты ----------
@app.route("/register", methods=["GET", "POST"])
def register():
    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        password2 = request.form.get("password2", "")
        if len(username) < 3:
            error = "Логин должен быть не короче 3 символов"
        elif len(password) < 6:
            error = "Пароль должен быть не короче 6 символов"
        elif password != password2:
            error = "Пароли не совпадают"
        elif get_db().execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
            error = "Такой логин уже занят"
        else:
            db = get_db()
            db.execute("INSERT INTO users (username, password_hash, role, created_at) VALUES (?,?, 'client', ?)",
                       (username, generate_password_hash(password), now_str()))
            db.commit()
            session["user"] = username
            return redirect(url_for("profile"))
    return render_template("register.html", title="Регистрация | REC/Studio",
        description="Регистрация слушателя REC/Studio: избранное, личные заявки и история прослушиваний.", error=error)

@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        from datetime import datetime, timedelta
        blocked_until = session.get("blocked_until")
        if blocked_until:
            try:
                if datetime.now() < datetime.fromisoformat(blocked_until):
                    error = "Слишком много попыток входа. Подождите 5 минут или восстановите пароль через поддержку."
                    return render_template("login.html", title="Вход | REC/Studio",
                        description="Вход в личный кабинет студии звукозаписи REC/Studio.", error=error)
            except ValueError:
                session.pop("blocked_until", None)
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE username = ?", (request.form.get("username", ""),)).fetchone()
        if user and check_password_hash(user["password_hash"], request.form.get("password", "")):
            session["user"] = user["username"]
            session.pop("fail_count", None)
            session.pop("blocked_until", None)
            nxt = request.args.get("next")
            if nxt and (not nxt.startswith("/") or nxt.startswith("//")):
                nxt = None
            return redirect(nxt or url_for("dashboard" if user["role"] == "admin" else "profile"))
        fails = (session.get("fail_count") or 0) + 1
        session["fail_count"] = fails
        if fails >= 5:
            session["blocked_until"] = (datetime.now() + timedelta(minutes=5)).isoformat()
            session["fail_count"] = 0
            error = "Слишком много неудачных попыток — вход заблокирован на 5 минут."
        else:
            error = f"Неверный логин или пароль (осталось попыток: {5 - fails})"
    return render_template("login.html", title="Вход | REC/Studio",
        description="Вход в личный кабинет студии звукозаписи REC/Studio.", error=error)

@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("index"))

@app.route("/profile")
def profile():
    u = get_current_user()
    if u is None:
        flash("Сессия устарела: войдите снова, чтобы попасть в профиль.")
        return redirect(url_for("login"))
    db = get_db()
    my_bookings = db.execute("SELECT * FROM bookings WHERE user_id = ? ORDER BY id DESC", (u["id"],)).fetchall()
    favs = db.execute("SELECT a.* FROM favorites f JOIN albums a ON a.id = f.album_id WHERE f.user_id = ? ORDER BY a.id", (u["id"],)).fetchall()
    history = db.execute("SELECT a.id, a.title, a.artist, a.cover, MAX(p.ts) AS last FROM plays_log p JOIN albums a ON a.id = p.album_id WHERE p.user_id = ? GROUP BY a.id ORDER BY last DESC LIMIT 8", (u["id"],)).fetchall()
    plays_total = db.execute("SELECT COUNT(*) FROM plays_log WHERE user_id = ?", (u["id"],)).fetchone()[0]
    fav_genre = None
    g = db.execute("SELECT a.genre, COUNT(*) AS n FROM plays_log p JOIN albums a ON a.id = p.album_id WHERE p.user_id = ? GROUP BY a.genre ORDER BY n DESC LIMIT 1", (u["id"],)).fetchone()
    if g:
        fav_genre = g[0]
    genre_stats = db.execute("SELECT a.genre, COUNT(*) AS n FROM plays_log p JOIN albums a ON a.id = p.album_id WHERE p.user_id = ? GROUP BY a.genre ORDER BY n DESC", (u["id"],)).fetchall()
    my_notifs = db.execute("SELECT * FROM user_notifications WHERE user_id = ? ORDER BY id DESC LIMIT 6", (u["id"],)).fetchall()
    db.execute("UPDATE user_notifications SET read = 1 WHERE user_id = ?", (u["id"],))
    db.commit()
    return render_template("profile.html", title="Личный кабинет | REC/Studio",
        description="Личный кабинет REC/Studio: заявки на сессии, избранное, история прослушиваний, статистика и настройки.",
        user=u, my_bookings=my_bookings, favs=favs, history=history,
        plays_total=plays_total, fav_genre=fav_genre, genre_stats=genre_stats, my_notifs=my_notifs)

@app.route("/profile/settings", methods=["GET", "POST"])
def profile_settings():
    u = get_current_user()
    if u is None:
        flash("Сессия устарела: войдите снова, чтобы попасть в настройки.")
        return redirect(url_for("login"))
    error, ok = None, False
    if request.method == "POST":
        db = get_db()
        action = request.form.get("action", "profile")
        if action == "profile":
            display_name = request.form.get("display_name", "").strip()[:40]
            phone = request.form.get("phone", "").strip()[:30]
            db.execute("UPDATE users SET display_name = ?, phone = ? WHERE id = ?",
                       (display_name, phone, u["id"]))
            db.commit()
            ok = True
        elif action == "password":
            old_pw = request.form.get("old_password", "")
            new_pw = request.form.get("new_password", "")
            new_pw2 = request.form.get("new_password2", "")
            if not check_password_hash(u["password_hash"], old_pw):
                error = "Текущий пароль неверен"
            elif len(new_pw) < 6:
                error = "Новый пароль должен быть не короче 6 символов"
            elif new_pw != new_pw2:
                error = "Новые пароли не совпадают"
            elif old_pw == new_pw:
                error = "Новый пароль не должен совпадать со старым"
            else:
                db.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                           (generate_password_hash(new_pw), u["id"]))
                db.commit()
                flash("Пароль обновлён.")
                return redirect(url_for("profile_settings"))
    u = get_current_user()
    return render_template("profile_settings.html", title="Настройки | REC/Studio",
        description="Настройки аккаунта REC/Studio: отображаемое имя, телефон и смена пароля.",
        user=u, error=error, ok=ok)

@app.route("/albums/<int:aid>/fav", methods=["POST"])
def toggle_fav(aid):
    u = get_current_user()
    if u is None:
        return jsonify({"error": "login required"}), 401
    db = get_db()
    if db.execute("SELECT 1 FROM albums WHERE id = ?", (aid,)).fetchone() is None:
        return jsonify({"error": "not found"}), 404
    row = db.execute("SELECT 1 FROM favorites WHERE user_id = ? AND album_id = ?", (u["id"], aid)).fetchone()
    if row:
        db.execute("DELETE FROM favorites WHERE user_id = ? AND album_id = ?", (u["id"], aid))
        fav = False
    else:
        db.execute("INSERT INTO favorites (user_id, album_id) VALUES (?,?)", (u["id"], aid))
        fav = True
    db.commit()
    return jsonify({"fav": fav})

# ---------- API ----------
@app.route("/api/albums/<int:aid>/play", methods=["POST"])
def api_play(aid):
    db = get_db()
    cur = db.execute("UPDATE albums SET plays = plays + 1 WHERE id = ?", (aid,))
    if cur.rowcount == 0:
        return jsonify({"error": "not found"}), 404
    if session.get("user"):
        u = db.execute("SELECT id FROM users WHERE username = ?", (session["user"],)).fetchone()
        if u:
            db.execute("INSERT INTO plays_log (user_id, album_id, ts) VALUES (?,?,?)", (u["id"], aid, now_str()))
    db.commit()
    plays = db.execute("SELECT plays FROM albums WHERE id = ?", (aid,)).fetchone()[0]
    return jsonify({"album_id": aid, "plays": plays})

@app.route("/api/slots")
def api_slots():
    """Занятые интервалы студии на дату: для мини-карты в форме заявки."""
    bdate = request.args.get("date", "")
    studio = request.args.get("studio", "")
    if studio not in STUDIOS:
        return jsonify({"error": "bad studio"}), 400
    db = get_db()
    rows = []
    for r in db.execute("SELECT time, 2 FROM sessions WHERE studio = ? AND date = ? AND status != 'завершена'", (studio, bdate)).fetchall():
        s = _to_min(r[0])
        if s is not None:
            rows.append({"start": s, "end": s + 120})
    for r in db.execute("SELECT time, duration FROM bookings WHERE studio = ? AND date = ? AND status IN ('новая','подтверждена')", (studio, bdate)).fetchall():
        s = _to_min(r[0])
        if s is not None:
            rows.append({"start": s, "end": s + int(r[1] or 2) * 60})
    return jsonify({"date": bdate, "studio": studio, "busy": rows, "open": _to_min(WORK_START), "close": _to_min(WORK_END)})

@app.route("/api/albums")
def api_albums():
    rows = get_db().execute("SELECT id, title, artist, genre, year FROM albums ORDER BY id").fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/schedule")
def schedule():
    rows = get_db().execute("SELECT * FROM sessions ORDER BY date, time").fetchall()
    return render_template("schedule.html", title="Расписание сессий | REC/Studio",
        description="Расписание студий A и B: записи, сведение и мастеринг в REC/Studio. Заявки из онлайн-формы появляются здесь после подтверждения.", sessions=rows)

# ---------- панель управления ----------
@app.route("/dashboard")
def dashboard():
    adm = require_admin()
    if adm:
        return adm
    db = get_db()
    stats = {
        "albums": db.execute("SELECT COUNT(*) FROM albums").fetchone()[0],
        "sessions": db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0],
        "plays": db.execute("SELECT SUM(plays) FROM albums").fetchone()[0],
        "new_bookings": db.execute("SELECT COUNT(*) FROM bookings WHERE status = 'новая'").fetchone()[0],
        "users": db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        "month_income": db.execute("SELECT COALESCE(SUM(amount),0) FROM finance WHERE date LIKE ?", (date.today().strftime("%Y-%m") + "%",)).fetchone()[0],
    }
    by_genre = dict(db.execute("SELECT genre, COUNT(*) FROM albums GROUP BY genre").fetchall())
    upcoming = db.execute("SELECT * FROM sessions WHERE status NOT IN ('завершена','отменена') ORDER BY date, time LIMIT 5").fetchall()
    new_bookings = db.execute("SELECT * FROM bookings WHERE status = 'новая' ORDER BY id DESC").fetchall()
    notif = db.execute("SELECT * FROM notifications ORDER BY id DESC LIMIT 6").fetchall()
    return render_template("dashboard.html", title="Панель управления | REC/Studio",
        description="Панель управления студии REC/Studio.",
        stats=stats, by_genre=by_genre, upcoming=upcoming, new_bookings=new_bookings, notif=notif)

@app.route("/dashboard/albums")
def dash_albums():
    adm = require_admin()
    if adm:
        return adm
    rows = get_db().execute("SELECT * FROM albums ORDER BY id").fetchall()
    return render_template("dash_albums.html", title="Альбомы — панель | REC/Studio",
        description="Управление альбомами в панели управления REC/Studio.", albums=rows)

@app.route("/dashboard/albums/add", methods=["POST"])
def dash_album_add():
    adm = require_admin()
    if adm:
        return adm
    f = request.form
    db = get_db()
    try:
        year = int(f.get("year") or 2026)
        dur = int(f.get("duration") or 40)
    except ValueError:
        year, dur = 2026, 40
    cover = f.get("cover") if f.get("cover") in [f"cover-{i}.webp" for i in range(1, 9)] else "cover-1.webp"
    db.execute("INSERT INTO albums (title, artist, genre, year, cover, duration, plays, description) VALUES (?,?,?,?,?,0,?,?)",
               (f.get("title", "").strip() or "Без названия", f.get("artist", "").strip() or "Неизвестный исполнитель",
                f.get("genre") if f.get("genre") in GENRES else GENRES[0], year, cover, dur, f.get("description", "").strip()))
    db.commit()
    notify(f"Добавлен альбом: {f.get('title')}")
    return redirect(url_for("dash_albums"))

@app.route("/dashboard/albums/<int:aid>/edit", methods=["GET", "POST"])
def dash_album_edit(aid):
    adm = require_admin()
    if adm:
        return adm
    db = get_db()
    a = db.execute("SELECT * FROM albums WHERE id = ?", (aid,)).fetchone()
    if a is None:
        return redirect(url_for("dash_albums"))
    if request.method == "POST":
        f = request.form
        try:
            year = int(f.get("year") or a["year"])
        except ValueError:
            year = a["year"]
        db.execute("UPDATE albums SET title = ?, artist = ?, genre = ?, year = ?, description = ? WHERE id = ?",
                   (f.get("title", "").strip() or a["title"], f.get("artist", "").strip() or a["artist"],
                    f.get("genre") if f.get("genre") in GENRES else a["genre"], year,
                    f.get("description", "").strip(), aid))
        db.commit()
        return redirect(url_for("dash_albums"))
    return render_template("dash_album_edit.html", title="Редактирование альбома | REC/Studio",
        description="Редактирование альбома в панели управления REC/Studio.", album=a)

@app.route("/dashboard/albums/<int:aid>/delete", methods=["POST"])
def dash_album_delete(aid):
    adm = require_admin()
    if adm:
        return adm
    db = get_db()
    db.execute("DELETE FROM albums WHERE id = ?", (aid,))
    db.execute("DELETE FROM tracks WHERE album_id = ?", (aid,))
    db.commit()
    return redirect(url_for("dash_albums"))

@app.route("/dashboard/schedule")
def dash_schedule():
    adm = require_admin()
    if adm:
        return adm
    rows = get_db().execute("SELECT * FROM sessions ORDER BY date, time").fetchall()
    return render_template("dash_schedule.html", title="Расписание — панель | REC/Studio",
        description="Управление расписанием сессий в панели управления REC/Studio.", sessions=rows)

@app.route("/dashboard/schedule/add", methods=["POST"])
def dash_schedule_add():
    adm = require_admin()
    if adm:
        return adm
    f = request.form
    db = get_db()
    db.execute("INSERT INTO sessions (studio, client, date, time, status) VALUES (?,?,?,?,?)",
               (f.get("studio") if f.get("studio") in STUDIOS else STUDIOS[0],
                f.get("client", "").strip() or "Клиент", f.get("date") or date.today().isoformat(),
                f.get("time") or "12:00", f.get("status") if f.get("status") in STATUSES else "запланирована"))
    db.commit()
    return redirect(url_for("dash_schedule"))

@app.route("/dashboard/schedule/<int:sid>/status", methods=["POST"])
def dash_schedule_status(sid):
    adm = require_admin()
    if adm:
        return adm
    st = request.form.get("status")
    if st in STATUSES:
        db = get_db()
        db.execute("UPDATE sessions SET status = ? WHERE id = ?", (st, sid))
        db.commit()
    return redirect(url_for("dash_schedule"))

@app.route("/dashboard/schedule/<int:sid>/delete", methods=["POST"])
def dash_schedule_delete(sid):
    adm = require_admin()
    if adm:
        return adm
    db = get_db()
    db.execute("DELETE FROM sessions WHERE id = ?", (sid,))
    db.commit()
    return redirect(url_for("dash_schedule"))

@app.route("/dashboard/booking/<int:bid>/<action>", methods=["POST"])
def booking_action(bid, action):
    adm = require_admin()
    if adm:
        return adm
    if action not in ("confirm", "cancel"):
        return redirect(url_for("dashboard"))
    db = get_db()
    b = db.execute("SELECT * FROM bookings WHERE id = ?", (bid,)).fetchone()
    if b is not None:
        if action == "confirm":
            clash = slot_taken(db, b["studio"], b["date"], b["time"], b["duration"] or 2, exclude_bid=bid)
            if clash:
                flash("Нельзя подтвердить: в это время студия уже занята.")
                return redirect(url_for("dashboard"))
            db.execute("UPDATE bookings SET status = 'подтверждена' WHERE id = ?", (bid,))
            db.execute("INSERT INTO sessions (studio, client, date, time, status) VALUES (?,?,?,?,'запланирована')",
                       (b["studio"], b["name"], b["date"], b["time"]))
            notify(f"Заявка №{bid} ({b['name']}) подтверждена")
            if b["user_id"]:
                db.execute("INSERT INTO user_notifications (user_id, text, ts) VALUES (?,?,?)",
                           (b["user_id"], f"Ваша заявка «{b['service']}» на {b['date']} {b['time']} подтверждена — ждём вас!", now_str()))
        else:
            db.execute("UPDATE bookings SET status = 'отменена' WHERE id = ?", (bid,))
            notify(f"Заявка №{bid} ({b['name']}) отменена")
            if b["user_id"]:
                db.execute("INSERT INTO user_notifications (user_id, text, ts) VALUES (?,?,?)",
                           (b["user_id"], f"Ваша заявка «{b['service']}» на {b['date']} {b['time']} отклонена — уточните детали у студии.", now_str()))
        db.commit()
    return redirect(url_for("dashboard"))

@app.route("/dashboard/bookings")
def dash_bookings():
    adm = require_admin()
    if adm:
        return adm
    rows = get_db().execute("SELECT * FROM bookings ORDER BY id DESC").fetchall()
    return render_template("dash_bookings.html", title="Заявки — панель | REC/Studio",
        description="История заявок на запись сессий в панели управления REC/Studio.", bookings=rows)

@app.route("/dashboard/documents", methods=["GET", "POST"])
def dash_documents():
    adm = require_admin()
    if adm:
        return adm
    db = get_db()
    if request.method == "POST":
        db.execute("INSERT INTO documents (name, type, client, date, status) VALUES (?,?,?,?,?)",
                   (request.form.get("name", "").strip() or "Без названия",
                    request.form.get("type") if request.form.get("type") in DOC_TYPES else DOC_TYPES[0],
                    request.form.get("client", "").strip() or "Клиент",
                    request.form.get("date") or date.today().isoformat(),
                    request.form.get("status") if request.form.get("status") in DOC_STATUSES else DOC_STATUSES[0]))
        db.commit()
        return redirect(url_for("dash_documents"))
    rows = db.execute("SELECT * FROM documents ORDER BY date DESC").fetchall()
    return render_template("dash_documents.html", title="Документы — панель | REC/Studio",
        description="Договоры, акты и счета студии REC/Studio.", docs=rows)

@app.route("/dashboard/documents/<int:did>/status", methods=["POST"])
def dash_doc_status(did):
    adm = require_admin()
    if adm:
        return adm
    st = request.form.get("status")
    if st in DOC_STATUSES:
        db = get_db()
        db.execute("UPDATE documents SET status = ? WHERE id = ?", (st, did))
        db.commit()
    return redirect(url_for("dash_documents"))

@app.route("/dashboard/finance", methods=["GET", "POST"])
def dash_finance():
    adm = require_admin()
    if adm:
        return adm
    db = get_db()
    if request.method == "POST":
        try:
            amount = int(request.form.get("amount") or 0)
        except ValueError:
            amount = 0
        if amount > 0:
            db.execute("INSERT INTO finance (date, client, service, amount, method) VALUES (?,?,?,?,?)",
                       (request.form.get("date") or date.today().isoformat(),
                        request.form.get("client", "").strip() or "Клиент",
                        request.form.get("service", "").strip() or SERVICES[0], amount,
                        request.form.get("method", "перевод") or "перевод"))
            db.commit()
        return redirect(url_for("dash_finance"))
    rows = db.execute("SELECT * FROM finance ORDER BY date DESC").fetchall()
    month = db.execute("SELECT COALESCE(SUM(amount),0) FROM finance WHERE date LIKE ?", (date.today().strftime("%Y-%m") + "%",)).fetchone()[0]
    total = db.execute("SELECT COALESCE(SUM(amount),0) FROM finance").fetchone()[0]
    return render_template("dash_finance.html", title="Финансы — панель | REC/Studio",
        description="Платежи и доходы студии REC/Studio.", rows=rows, month=month, total=total)

@app.route("/dashboard/distribution", methods=["GET", "POST"])
def dash_distribution():
    adm = require_admin()
    if adm:
        return adm
    db = get_db()
    if request.method == "POST":
        try:
            alb = int(request.form.get("album_id") or 0)
        except ValueError:
            alb = 0
        db.execute("INSERT INTO distribution (album_id, platform, status, date) VALUES (?,?,?,?)",
                   (alb, request.form.get("platform") if request.form.get("platform") in PLATFORMS else PLATFORMS[0],
                    request.form.get("status") if request.form.get("status") in DIST_STATUSES else DIST_STATUSES[0],
                    request.form.get("date") or date.today().isoformat()))
        db.commit()
        return redirect(url_for("dash_distribution"))
    rows = db.execute("SELECT d.*, a.title AS album_title, a.artist FROM distribution d LEFT JOIN albums a ON a.id = d.album_id ORDER BY d.date DESC, d.id DESC").fetchall()
    albums = db.execute("SELECT id, title FROM albums ORDER BY id").fetchall()
    return render_template("dash_distribution.html", title="Дистрибуция — панель | REC/Studio",
        description="Статусы публикации релизов на площадках в панели управления REC/Studio.", rows=rows, albums=albums)

@app.route("/dashboard/distribution/<int:did>/status", methods=["POST"])
def dash_dist_status(did):
    adm = require_admin()
    if adm:
        return adm
    st = request.form.get("status")
    if st in DIST_STATUSES:
        db = get_db()
        db.execute("UPDATE distribution SET status = ? WHERE id = ?", (st, did))
        db.commit()
    return redirect(url_for("dash_distribution"))

@app.route("/dashboard/settings", methods=["GET", "POST"])
def dash_settings():
    adm = require_admin()
    if adm:
        return adm
    db = get_db()
    if request.method == "POST":
        for key in ("studio_name", "address", "phone", "email", "hours"):
            val = request.form.get(key, "").strip()
            if val:
                db.execute("INSERT INTO settings (key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, val))
        db.commit()
        return redirect(url_for("dash_settings"))
    settings = {r["key"]: r["value"] for r in db.execute("SELECT * FROM settings").fetchall()}
    return render_template("dash_settings.html", title="Настройки — панель | REC/Studio",
        description="Настройки студии REC/Studio: контакты отображаются на сайте.", s=settings)

@app.route("/dashboard/admin")
def dash_admin():
    adm = require_admin()
    if adm:
        return adm
    rows = get_db().execute("SELECT * FROM users ORDER BY id").fetchall()
    return render_template("dash_admin.html", title="Администрирование — панель | REC/Studio",
        description="Пользователи и роли в панели управления REC/Studio.", users=rows)

@app.route("/dashboard/admin/<int:uid>/role", methods=["POST"])
def dash_user_role(uid):
    adm = require_admin()
    if adm:
        return adm
    db = get_db()
    u = db.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    if u is not None and u["username"] != session.get("user"):
        db.execute("UPDATE users SET role = ? WHERE id = ?", ("admin" if u["role"] == "client" else "client", uid))
        db.commit()
    return redirect(url_for("dash_admin"))

# ---------- SEO ----------
@app.route("/dashboard/support")
def dash_support():
    adm = require_admin()
    if adm:
        return adm
    rows = get_db().execute("SELECT * FROM support_tickets ORDER BY id DESC").fetchall()
    return render_template("dash_support.html", title="Поддержка | REC/Studio",
        description="Обращения пользователей REC/Studio.", tickets=rows)

@app.route("/dashboard/support/<int:tid>/done")
def dash_support_done(tid):
    adm = require_admin()
    if adm:
        return adm
    db = get_db()
    db.execute("UPDATE support_tickets SET status = 'обработан' WHERE id = ?", (tid,))
    db.commit()
    return redirect(url_for("dash_support"))

@app.route("/dashboard/export/<what>.csv")
def dash_export(what):
    adm = require_admin()
    if adm:
        return adm
    import csv, io
    if what not in ("bookings", "finance"):
        return "not found", 404
    db = get_db()
    out = io.StringIO()
    w = csv.writer(out, delimiter=";")
    if what == "bookings":
        w.writerow(["id", "имя", "контакт", "услуга", "студия", "дата", "время", "длительность", "сумма", "статус", "создана"])
        for r in db.execute("SELECT * FROM bookings ORDER BY id").fetchall():
            w.writerow([r["id"], r["name"], r["contact"], r["service"], r["studio"], r["date"], r["time"],
                        r["duration"], r["price"], r["status"], r["created_at"]])
    else:
        w.writerow(["id", "дата", "клиент", "услуга", "сумма", "способ"])
        for r in db.execute("SELECT * FROM finance ORDER BY id").fetchall():
            w.writerow([r["id"], r["date"], r["client"], r["service"], r["amount"], r["method"]])
    data = out.getvalue()
    from io import StringIO
    return (data, 200, {"Content-Type": "text/csv; charset=utf-8",
                        "Content-Disposition": f"attachment; filename=rec-studio-{what}.csv"})

@app.route("/robots.txt")
def robots():
    return ("User-agent: *\nDisallow: /api/\nDisallow: /dashboard/\n"
            "Sitemap: https://recstudio.localhost/sitemap.xml\n"), 200, {"Content-Type": "text/plain; charset=utf-8"}

@app.route("/sitemap.xml")
def sitemap():
    pages = ["https://recstudio.localhost/", "https://recstudio.localhost/albums",
             "https://recstudio.localhost/schedule", "https://recstudio.localhost/booking",
             "https://recstudio.localhost/about", "https://recstudio.localhost/artists"]
    body = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    for u in pages:
        body += f"  <url><loc>{u}</loc></url>\n"
    body += "</urlset>\n"
    return body, 200, {"Content-Type": "application/xml; charset=utf-8"}

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
