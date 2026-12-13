"""HTTP API for the AvtoWash Telegram Mini App."""
import hashlib
import hmac
import json
import logging
import os
import re
import threading
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, parse_qsl, urlsplit
from urllib.request import Request, urlopen

import config
import core_bridge
import db
import sheets

log = logging.getLogger("avtowash.api")
PHONE_RE = re.compile(r"^\+?\d[\d\s\-()]{8,16}$")
MAX_BODY = 8192


def verify_init_data(raw: str) -> dict | None:
    """Verify Telegram Mini App initData with the main AvtoWash bot token."""
    if not raw or not config.BOT_TOKEN:
        return None
    try:
        pairs = parse_qsl(raw, keep_blank_values=True)
        values = dict(pairs)
        if len(values) != len(pairs):
            return None
        received_hash = values.pop("hash", "")
        auth_date = int(values.get("auth_date", "0"))
        now_ts = int(db.now().timestamp())
        if not received_hash or auth_date > now_ts + 60 or now_ts - auth_date > 3600:
            return None
        check_string = "\n".join(f"{key}={value}" for key, value in sorted(values.items()))
        secret_key = hmac.new(config.BOT_TOKEN.encode(), b"WebAppData", hashlib.sha256).digest()
        expected = hmac.new(secret_key, check_string.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, received_hash):
            return None
        user = json.loads(values["user"])
        if not isinstance(user, dict) or not isinstance(user.get("id"), int):
            return None
        return user
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        return None


def _public_config(user: dict) -> dict:
    today = db.now().date()
    return {
        "brand": config.BRAND,
        "workHours": config.WORK_HOURS,
        "services": [
            {"id": key, "name": item[0], "description": item[1], "price": item[2], "subscription": item[3]}
            for key, item in config.SERVICES.items()
        ],
        "cars": [
            {"id": key, "name": item[0], "extra": item[1]}
            for key, item in config.CAR_CLASSES.items()
        ],
        "dates": [(today + timedelta(days=i)).isoformat() for i in range(3)],
        "slots": config.SLOTS,
        "firstOrder": db.count_user_orders(user["id"]) == 0,
        "firstOrderDiscount": config.FIRST_ORDER_DISCOUNT,
        "contactPhone": config.CONTACT_PHONE,
    }


def _safe_order(order: dict) -> dict:
    return {
        "id": order["id"],
        "service": config.SERVICES.get(order["service"], ("",))[0],
        "car": config.CAR_CLASSES.get(order["car"], ("",))[0],
        "date": order["date"],
        "time": order["time"],
        "address": order["address"],
        "price": order["price"],
        "status": order["status"],
        "created": order.get("created", ""),
    }


def _create_order(user: dict, payload: dict) -> tuple[int, dict]:
    service, car = payload.get("service"), payload.get("car")
    date, time = payload.get("date"), payload.get("time")
    address = str(payload.get("address", "")).strip()
    phone = str(payload.get("phone", "")).strip()
    allowed_dates = {(db.now().date() + timedelta(days=i)).isoformat() for i in range(3)}
    if service not in config.SERVICES or car not in config.CAR_CLASSES:
        return 400, {"error": "Xizmat yoki avtomobil turi noto'g'ri."}
    if date not in allowed_dates or time not in config.SLOTS:
        return 400, {"error": "Sana yoki vaqt noto'g'ri. Qaytadan tanlang."}
    slot_at = datetime.fromisoformat(f"{date}T{time}").replace(tzinfo=db.now().tzinfo)
    if slot_at < db.now() + timedelta(minutes=config.MIN_LEAD_MINUTES):
        return 400, {"error": "Bu vaqt juda yaqin yoki o'tib ketgan. Boshqa vaqt tanlang."}
    if not address or len(address) > 300:
        return 400, {"error": "Manzilni to'g'ri kiriting."}
    if not PHONE_RE.fullmatch(phone):
        return 400, {"error": "Telefon raqamini to'g'ri kiriting."}

    uid = user["id"]
    name = " ".join(part for part in [user.get("first_name", ""), user.get("last_name", "")] if part).strip()
    db.upsert_user(uid, name or "Telegram foydalanuvchisi", user.get("username"))
    db.save_phone(uid, phone)
    _, _, base_price, is_subscription = config.SERVICES[service]
    extra = config.CAR_CLASSES[car][1]
    is_first = db.count_user_orders(uid) == 0
    price = core_bridge.calc_price(
        base_price, extra, int(is_first), int(is_subscription), config.FIRST_ORDER_DISCOUNT
    )
    discount = config.FIRST_ORDER_DISCOUNT if is_first and not is_subscription else 0
    order = {
        "user_id": uid, "service": service, "car": car, "date": date, "time": time,
        "address": address, "lat": None, "lon": None, "phone": phone,
        "price": price, "discount": discount,
    }
    order_id = db.add_order_if_slot_available(order, config.MAX_PER_SLOT)
    if order_id is None:
        return 409, {"error": "Bu vaqt band bo'lib qoldi. Boshqa vaqtni tanlang."}
    saved = db.get_order(order_id)
    try:
        import asyncio
        ok, message = asyncio.run(sheets.push(saved))
        if not ok:
            log.warning("Mini App buyurtmasi Sheets'ga sinxronlanmadi: %s", message)
    except Exception:
        log.exception("Mini App Sheets sync error")
    _notify_admins(saved)
    return 201, {"order": _safe_order(saved)}


def _notify_admins(order: dict) -> None:
    if not config.ADMIN_IDS:
        return
    import html
    user = db.get_user(order["user_id"]) or {}
    name = html.escape(user.get("name") or "Mijoz")
    phone = html.escape(order.get("phone") or "")
    address = html.escape(order.get("address") or "")
    service = html.escape(config.SERVICES[order["service"]][0])
    car = html.escape(config.CAR_CLASSES[order["car"]][0])
    message = (
        f"<b>🔔 Mini App orqali yangi buyurtma #{order['id']}</b>\n"
        f"👤 {name}\n🚿 {service}\n🚗 {car}\n"
        f"📅 {order['date']} · {order['time']}\n📍 {address}\n"
        f"📞 {phone}\n💰 {order['price']:,} so'm"
    )
    url = f"https://api.telegram.org/bot{config.BOT_TOKEN}/sendMessage"
    for admin_id in config.ADMIN_IDS:
        try:
            keyboard = {
                "inline_keyboard": [[
                    {"text": "Tasdiqlash", "callback_data": f"adm:ok:{order['id']}"},
                    {"text": "Bekor qilish", "callback_data": f"adm:no:{order['id']}"},
                ]]
            }
            body = json.dumps({
                "chat_id": admin_id,
                "text": message,
                "parse_mode": "HTML",
                "reply_markup": keyboard,
            }).encode()
            request = Request(url, data=body, headers={"Content-Type": "application/json"})
            with urlopen(request, timeout=8) as response:
                if response.status != 200:
                    log.warning("Admin notification HTTP status: %s", response.status)
        except Exception:
            log.exception("Mini App admin notification failed for admin %s", admin_id)


def _available_slots(date: str) -> list[str]:
    allowed_dates = {(db.now().date() + timedelta(days=i)).isoformat() for i in range(3)}
    if date not in allowed_dates:
        return []
    booked = db.slot_counts(date)
    now = db.now()
    available = []
    for slot in config.SLOTS:
        slot_at = datetime.fromisoformat(f"{date}T{slot}").replace(tzinfo=now.tzinfo)
        if slot_at < now + timedelta(minutes=config.MIN_LEAD_MINUTES):
            continue
        if booked.get(slot, 0) < config.MAX_PER_SLOT:
            available.append(slot)
    return available


class ApiHandler(BaseHTTPRequestHandler):
    def _headers(self, status: int, length: int = 0):
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(length))
        self.end_headers()

    def _send(self, status: int, data: dict):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self._headers(status, len(body))
        self.wfile.write(body)

    def do_OPTIONS(self):
        self._headers(204, 0)

    def _user(self):
        header = self.headers.get("Authorization", "")
        return verify_init_data(header[4:]) if header.startswith("tma ") else None

    def do_GET(self):
        if self.path == "/":
            body = f"{config.BRAND} API is running".encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        user = self._user()
        if not user:
            self._send(401, {"error": "Telegram sessiyasi tasdiqlanmadi. Botni qayta oching."})
        elif self.path == "/api/v1/config":
            self._send(200, _public_config(user))
        elif self.path.startswith("/api/v1/slots"):
            date = parse_qs(urlsplit(self.path).query).get("date", [""])[0]
            self._send(200, {"slots": _available_slots(date)})
        elif self.path == "/api/v1/orders":
            self._send(200, {"orders": [_safe_order(o) for o in db.user_orders(user["id"], limit=10)]})
        else:
            self._send(404, {"error": "Endpoint topilmadi."})

    def do_POST(self):
        if self.path != "/api/v1/orders":
            self._send(404, {"error": "Endpoint topilmadi."})
            return
        user = self._user()
        if not user:
            self._send(401, {"error": "Telegram sessiyasi tasdiqlanmadi. Botni qayta oching."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 2 or length > MAX_BODY:
                self._send(413, {"error": "So'rov hajmi noto'g'ri."})
                return
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict):
                raise ValueError("JSON object required")
            status, result = _create_order(user, payload)
            self._send(status, result)
        except (ValueError, json.JSONDecodeError):
            self._send(400, {"error": "So'rov formati noto'g'ri."})
        except Exception:
            log.exception("Mini App order error")
            self._send(500, {"error": "Buyurtma saqlanmadi. Birozdan keyin urinib ko'ring."})

    def log_message(self, fmt, *args):
        log.info("API %s - %s", self.address_string(), fmt % args)


def start(port: int | None = None):
    port = port or int(os.getenv("PORT", "0"))
    if not port:
        return None
    server = ThreadingHTTPServer(("0.0.0.0", port), ApiHandler)
    threading.Thread(target=server.serve_forever, daemon=True, name="avtowash-api").start()
    log.info("AvtoWash API %s portda ishga tushdi", port)
    return server
