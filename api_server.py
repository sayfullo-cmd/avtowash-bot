"""HTTP API for the AvtoWash Telegram Mini App."""
import hashlib
import hmac
import json
import logging
import os
import re
import threading
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl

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
        values = dict(parse_qsl(raw, keep_blank_values=True))
        received_hash = values.pop("hash", "")
        auth_date = int(values.get("auth_date", "0"))
        now_ts = int(db.now().timestamp())
        if not received_hash or auth_date > now_ts + 60 or now_ts - auth_date > 86400:
            return None
        check_string = "\n".join(f"{key}={value}" for key, value in sorted(values.items()))
        secret_key = hmac.new(b"WebAppData", config.BOT_TOKEN.encode(), hashlib.sha256).digest()
        expected = hmac.new(secret_key, check_string.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, received_hash):
            return None
        user = json.loads(values["user"])
        if not isinstance(user, dict) or not isinstance(user.get("id"), int):
            return None
        return user
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        return None


def _public_config() -> dict:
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
    return 201, {"order": _safe_order(saved)}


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
            self._send(200, _public_config())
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
