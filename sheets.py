"""Buyurtmalarni Google Sheets'ga yozish (Google Apps Script veb-ilova orqali).

Hech qanday Google Cloud / kalit kerak emas: jadvalingizga Apps Script qo'yasiz (google_apps_script.gs),
u bergan havolani SHEETS_WEBHOOK_URL ga yozasiz. Bot har bir buyurtmani (va uning holati o'zgarganda
qayta) jadvalga yozib boradi.
"""
import logging
import os

import httpx

import db

log = logging.getLogger("avtowash.sheets")

URL = os.getenv("SHEETS_WEBHOOK_URL", "").strip()
SECRET = os.getenv("SHEETS_SECRET", "").strip()

STATUS_UZ = {
    "new": "Yangi",
    "confirmed": "Tasdiqlangan",
    "done": "Bajarilgan",
    "cancelled": "Bekor qilingan",
}


def enabled() -> bool:
    return bool(URL)


def safe_cell(value: str) -> str:
    """Jadvalda formula sifatida bajarilib ketmasligi uchun matnni zararsizlantiradi."""
    return "'" + value if value.startswith(("=", "+", "-", "@")) else value


def build_row(o: dict, user: dict) -> list:
    import config  # kechiktirilgan import: sinovda config o'zgartirilishi mumkin

    lat, lon = o.get("lat"), o.get("lon")
    return [
        o["id"],
        o.get("created", ""),
        safe_cell(user.get("name") or ""),
        ("@" + user["username"]) if user.get("username") else "",
        o.get("phone", ""),
        config.SERVICES[o["service"]][0],
        config.CAR_CLASSES[o["car"]][0],
        o["date"],
        o["time"],
        safe_cell(o.get("address") or ""),
        f"https://maps.google.com/?q={lat},{lon}" if lat else "",
        o["price"],
        o.get("discount") or 0,
        STATUS_UZ.get(o.get("status"), o.get("status", "")),
        o.get("rating") or "",
    ]


async def push(o: dict) -> tuple[bool, str]:
    """Buyurtmani jadvalga yozadi (bo'lsa — yangilaydi). Hech qachon xato ko'tarmaydi."""
    if not enabled():
        return False, "SHEETS_WEBHOOK_URL kiritilmagan"
    user = db.get_user(o["user_id"]) or {}
    try:
        payload = {"secret": SECRET, "row": build_row(o, user)}
        async with httpx.AsyncClient(timeout=25, follow_redirects=True) as client:
            r = await client.post(URL, json=payload)
        try:
            data = r.json()
        except ValueError:
            log.warning("Sheets: kutilmagan javob (HTTP %s): %.120s", r.status_code, r.text)
            return False, f"Kutilmagan javob (HTTP {r.status_code}). Apps Script 'Anyone' ruxsat bilan e'lon qilinganmi?"
        if data.get("ok"):
            return True, "OK"
        log.warning("Sheets xatosi: %s", data)
        return False, str(data.get("error", "noma'lum xato"))
    except Exception as e:  # noqa: BLE001 — jadval ishlamasa ham bot ishlayveradi
        log.warning("Sheets'ga yozib bo'lmadi: %s", e)
        return False, str(e)
