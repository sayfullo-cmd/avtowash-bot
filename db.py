"""Oddiy SQLite ma'lumotlar bazasi (qo'shimcha o'rnatish kerak emas)."""
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone

import config

TZ = timezone(timedelta(hours=5))  # O'zbekiston vaqti (UTC+5)


def now() -> datetime:
    return datetime.now(TZ)


def _conn():
    conn = sqlite3.connect(config.DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    return conn


def init() -> None:
    with closing(_conn()) as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                name TEXT,
                username TEXT,
                phone TEXT,
                created TEXT
            );
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                service TEXT,
                car TEXT,
                date TEXT,
                time TEXT,
                address TEXT,
                lat REAL,
                lon REAL,
                phone TEXT,
                price INTEGER,
                discount INTEGER DEFAULT 0,
                status TEXT DEFAULT 'new',
                rating INTEGER,
                created TEXT
            );
            """
        )
        c.commit()


def upsert_user(uid: int, name: str, username: str | None) -> None:
    with closing(_conn()) as c:
        c.execute(
            "INSERT INTO users (id, name, username, created) VALUES (?,?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET name=excluded.name, username=excluded.username",
            (uid, name, username, now().isoformat(timespec="seconds")),
        )
        c.commit()


def get_user(uid: int):
    with closing(_conn()) as c:
        row = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        return dict(row) if row else None


def save_phone(uid: int, phone: str) -> None:
    with closing(_conn()) as c:
        c.execute("UPDATE users SET phone=? WHERE id=?", (phone, uid))
        c.commit()


def all_user_ids() -> list[int]:
    with closing(_conn()) as c:
        return [r["id"] for r in c.execute("SELECT id FROM users")]


def add_order(o: dict) -> int:
    with closing(_conn()) as c:
        cur = c.execute(
            "INSERT INTO orders (user_id, service, car, date, time, address, lat, lon, phone, "
            "price, discount, status, created) VALUES (?,?,?,?,?,?,?,?,?,?,?,'new',?)",
            (
                o["user_id"], o["service"], o["car"], o["date"], o["time"], o["address"],
                o.get("lat"), o.get("lon"), o["phone"], o["price"], o.get("discount", 0),
                now().isoformat(timespec="seconds"),
            ),
        )
        c.commit()
        return cur.lastrowid


def add_order_if_slot_available(o: dict, max_per_slot: int) -> int | None:
    """Vaqt sig'imini tekshiradi va buyurtmani bitta tranzaksiyada saqlaydi."""
    with closing(_conn()) as c:
        c.execute("BEGIN IMMEDIATE")
        count = c.execute(
            "SELECT COUNT(*) FROM orders WHERE date=? AND time=? AND status IN ('new','confirmed')",
            (o["date"], o["time"]),
        ).fetchone()[0]
        if count >= max_per_slot:
            c.rollback()
            return None
        cur = c.execute(
            "INSERT INTO orders (user_id, service, car, date, time, address, lat, lon, phone, "
            "price, discount, status, created) VALUES (?,?,?,?,?,?,?,?,?,?,?,'new',?)",
            (
                o["user_id"], o["service"], o["car"], o["date"], o["time"], o["address"],
                o.get("lat"), o.get("lon"), o["phone"], o["price"], o.get("discount", 0),
                now().isoformat(timespec="seconds"),
            ),
        )
        c.commit()
        return cur.lastrowid


def transition_status(oid: int, expected: tuple[str, ...], new_status: str) -> bool:
    """Buyurtma holatini faqat kutilgan eski holatlardan atomik o'zgartiradi."""
    if not expected:
        return False
    placeholders = ",".join("?" for _ in expected)
    with closing(_conn()) as c:
        cur = c.execute(
            f"UPDATE orders SET status=? WHERE id=? AND status IN ({placeholders})",
            (new_status, oid, *expected),
        )
        c.commit()
        return cur.rowcount == 1


def get_order(oid: int):
    with closing(_conn()) as c:
        row = c.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
        return dict(row) if row else None


def set_status(oid: int, status: str) -> None:
    with closing(_conn()) as c:
        c.execute("UPDATE orders SET status=? WHERE id=?", (status, oid))
        c.commit()


def set_rating(oid: int, rating: int) -> None:
    with closing(_conn()) as c:
        c.execute("UPDATE orders SET rating=? WHERE id=?", (rating, oid))
        c.commit()


def user_orders(uid: int, limit: int = 5) -> list[dict]:
    with closing(_conn()) as c:
        rows = c.execute(
            "SELECT * FROM orders WHERE user_id=? ORDER BY id DESC LIMIT ?", (uid, limit)
        ).fetchall()
        return [dict(r) for r in rows]


def count_user_orders(uid: int) -> int:
    with closing(_conn()) as c:
        return c.execute(
            "SELECT COUNT(*) FROM orders WHERE user_id=? AND status!='cancelled'", (uid,)
        ).fetchone()[0]


def slot_count(date: str, time: str) -> int:
    with closing(_conn()) as c:
        return c.execute(
            "SELECT COUNT(*) FROM orders WHERE date=? AND time=? AND status IN ('new','confirmed')",
            (date, time),
        ).fetchone()[0]


def slot_counts(date: str) -> dict:
    """{'10:00': 2, '11:00': 1, ...} — shu kundagi faol buyurtmalar soni vaqt bo'yicha."""
    with closing(_conn()) as c:
        rows = c.execute(
            "SELECT time, COUNT(*) AS n FROM orders WHERE date=? AND status IN ('new','confirmed') GROUP BY time",
            (date,),
        ).fetchall()
        return {r["time"]: r["n"] for r in rows}


def orders_by_status(status: str, limit: int = 10) -> list[dict]:
    with closing(_conn()) as c:
        rows = c.execute(
            "SELECT * FROM orders WHERE status=? ORDER BY date, time LIMIT ?", (status, limit)
        ).fetchall()
        return [dict(r) for r in rows]


def orders_on(date: str) -> list[dict]:
    with closing(_conn()) as c:
        rows = c.execute(
            "SELECT * FROM orders WHERE date=? AND status!='cancelled' ORDER BY time", (date,)
        ).fetchall()
        return [dict(r) for r in rows]


def stats() -> dict:
    with closing(_conn()) as c:
        g = lambda sql: c.execute(sql).fetchone()[0] or 0  # noqa: E731
        return {
            "users": g("SELECT COUNT(*) FROM users"),
            "total": g("SELECT COUNT(*) FROM orders"),
            "new": g("SELECT COUNT(*) FROM orders WHERE status='new'"),
            "confirmed": g("SELECT COUNT(*) FROM orders WHERE status='confirmed'"),
            "done": g("SELECT COUNT(*) FROM orders WHERE status='done'"),
            "cancelled": g("SELECT COUNT(*) FROM orders WHERE status='cancelled'"),
            "revenue": g("SELECT SUM(price) FROM orders WHERE status='done'"),
            "avg_rating": g("SELECT ROUND(AVG(rating),1) FROM orders WHERE rating IS NOT NULL"),
            "repeat_users": g(
                "SELECT COUNT(*) FROM (SELECT user_id FROM orders WHERE status!='cancelled' "
                "GROUP BY user_id HAVING COUNT(*)>1)"
            ),
        }
