"""AvtoWash — uyga chiqib mashina yuvish Telegram boti."""
import asyncio
import html
import logging
import os
import re
import sys
import threading
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer

from telegram import (
    BotCommand,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    MenuButtonWebApp,
    WebAppInfo,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    Update,
)
from telegram.constants import ParseMode
from telegram.error import BadRequest, Forbidden, TelegramError
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

import warnings

from telegram.warnings import PTBUserWarning

import config
import core_bridge
import db
import sheets
import api_server

warnings.filterwarnings("ignore", category=PTBUserWarning)  # per_message haqidagi ma'lumotli ogohlantirish
logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO)
log = logging.getLogger("avtowash")
HTML = ParseMode.HTML

# ---------------------------------------------------------------- matnlar / tugmalar
BTN_ORDER = "🚗 Buyurtma berish"
BTN_PRICES = "💰 Narxlar"
BTN_MY = "📋 Buyurtmalarim"
BTN_ABOUT = "ℹ️ Biz haqimizda"
BTN_CONTACT = "📞 Aloqa"
BTN_BACK = "⬅️ Orqaga"
BTN_CANCEL = "❌ Bekor qilish"

STATUS = {
    "new": "🆕 Yangi",
    "confirmed": "✅ Tasdiqlangan",
    "done": "🏁 Bajarilgan",
    "cancelled": "❌ Bekor qilingan",
}

SERVICE, CAR, DAY, TIME, LOCATION, PHONE, CONFIRM = range(7)
STEPS = [SERVICE, CAR, DAY, TIME, LOCATION, PHONE, CONFIRM]

PHONE_RE = re.compile(r"^\+?\d[\d\s\-()]{8,16}$")


def main_menu() -> ReplyKeyboardMarkup:
    rows = [[BTN_ORDER], [BTN_PRICES, BTN_MY], [BTN_ABOUT, BTN_CONTACT]]
    if config.MINI_APP_URL:
        rows.insert(0, [KeyboardButton("🌐 AvtoWash Mini App", web_app=WebAppInfo(url=config.MINI_APP_URL))])
    return ReplyKeyboardMarkup(rows, resize_keyboard=True)


def money(n: int) -> str:
    return f"{int(n):,}".replace(",", " ") + " so'm"


def esc(s) -> str:
    return html.escape(str(s or ""))


async def qa(q, *args, **kwargs) -> None:
    """callback_query.answer() — ikkinchi marta javob berilsa xato bermasin."""
    try:
        await q.answer(*args, **kwargs)
    except BadRequest:
        pass


def is_admin(uid: int) -> bool:
    return uid in config.ADMIN_IDS


def day_label(date_iso: str) -> str:
    today = db.now().date()
    d = datetime.fromisoformat(date_iso).date()
    delta = (d - today).days
    name = {0: "Bugun", 1: "Ertaga", 2: "Indinga"}.get(delta, "")
    return f"{d.strftime('%d.%m.%Y')}" + (f" ({name})" if name else "")


def calc_price(order: dict, is_first: bool) -> tuple[int, int]:
    """(yakuniy narx, chegirma foizi). Hisob-kitob core.c (C tili) da bajariladi."""
    _, _, base, is_sub = config.SERVICES[order["service"]]
    extra = config.CAR_CLASSES[order["car"]][1]
    d = config.FIRST_ORDER_DISCOUNT
    final = core_bridge.calc_price(base, extra, int(is_first), int(is_sub), d)
    discount = d if (is_first and not is_sub) else 0
    return final, discount


def order_text(o: dict, admin: bool = False, title: str | None = None) -> str:
    sname = config.SERVICES[o["service"]][0]
    cname = config.CAR_CLASSES[o["car"]][0]
    addr = "Lokatsiya yuborilgan" if o.get("lat") and not o.get("address") else esc(o["address"])
    head = title or "Buyurtma"
    lines = [f"<b>{head} #{o['id']}</b>" if o.get("id") else f"<b>{head}</b>"]
    if admin:
        u = db.get_user(o["user_id"]) or {}
        who = esc(u.get("name") or "Mijoz")
        if u.get("username"):
            who += f" (@{esc(u['username'])})"
        lines.append(f"👤 {who}")
    lines += [
        f"Xizmat: {sname}",
        f"Avto: {cname}",
        f"📅 {day_label(o['date'])}",
        f"⏰ {o['time']}",
        f"📍 {addr}",
        f"📞 {esc(o['phone'])}",
        f"💰 {money(o['price'])}" + (f" (−{o['discount']}% chegirma)" if o.get("discount") else ""),
    ]
    if o.get("status"):
        lines.append(f"Holat: {STATUS.get(o['status'], o['status'])}")
    return "\n".join(lines)


def admin_buttons(o: dict) -> InlineKeyboardMarkup | None:
    oid = o["id"]
    if o["status"] == "new":
        row = [
            InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"adm:ok:{oid}"),
            InlineKeyboardButton("❌ Bekor", callback_data=f"adm:no:{oid}"),
        ]
    elif o["status"] == "confirmed":
        row = [
            InlineKeyboardButton("🏁 Bajarildi", callback_data=f"adm:done:{oid}"),
            InlineKeyboardButton("❌ Bekor", callback_data=f"adm:no:{oid}"),
        ]
    else:
        return None
    return InlineKeyboardMarkup([row])


# ---------------------------------------------------------------- yordamchi yuborish funksiyalari
async def edit_or_send(update: Update, text: str, markup: InlineKeyboardMarkup | None = None) -> None:
    """Inline bosqichlar uchun: callback bo'lsa xabarni tahrirlaydi, aks holda yangisini yuboradi."""
    q = update.callback_query
    if q:
        await qa(q)
        try:
            await q.edit_message_text(text, reply_markup=markup, parse_mode=HTML)
        except BadRequest as e:
            if "not modified" not in str(e).lower():
                raise
        return
    await update.effective_chat.send_message(text, reply_markup=markup, parse_mode=HTML)


async def clear_reply_kb(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Pastdagi (reply) klaviaturani olib tashlaydi."""
    if ctx.user_data.pop("kb", False):
        m = await update.effective_chat.send_message("⏳", reply_markup=ReplyKeyboardRemove())
        try:
            await m.delete()
        except TelegramError:
            pass


async def show_main_menu(update: Update, text: str = "Bosh menyu 👇") -> None:
    await update.effective_chat.send_message(text, reply_markup=main_menu(), parse_mode=HTML)


# ---------------------------------------------------------------- start / oddiy bo'limlar
async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    db.upsert_user(u.id, u.full_name, u.username)
    ctx.user_data.clear()
    await update.effective_chat.send_message(
        f"Salom, <b>{esc(u.first_name)}</b>! 👋\n\n"
        f"<b>{config.BRAND}</b> — mashinangizni siz turgan joyda yuvamiz 🚿\n"
        "Pastdagi tugmalar orqali buyurtma bering — 1 daqiqa yetadi.",
        reply_markup=main_menu(),
        parse_mode=HTML,
    )
    return ConversationHandler.END


async def cmd_id(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        f"Sizning Telegram ID raqamingiz: <code>{update.effective_user.id}</code>", parse_mode=HTML
    )


async def show_prices(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    lines = [f"💰 <b>{config.BRAND} narxlari</b>\n"]
    for name, desc, price, _ in config.SERVICES.values():
        lines.append(f"{name} — <b>{money(price)}</b>\n<i>{desc}</i>\n")
    lines.append("<b>Avtomobil turiga qo'shimcha:</b>")
    for name, extra in config.CAR_CLASSES.values():
        lines.append(f"{name}: " + ("qo'shimcha yo'q" if not extra else f"+{money(extra)}"))
    if config.FIRST_ORDER_DISCOUNT:
        lines.append(f"\n🎁 Birinchi buyurtmaga <b>{config.FIRST_ORDER_DISCOUNT}% chegirma</b>!")
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("🚗 Buyurtma berish", callback_data="go_order")]])
    await update.effective_message.reply_text("\n".join(lines), reply_markup=kb, parse_mode=HTML)


async def show_about(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(config.ABOUT_TEXT, parse_mode=HTML)


async def show_contact(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        f"📞 Telefon: {config.CONTACT_PHONE}\n"
        f"✈️ Telegram: {config.CONTACT_TELEGRAM}\n"
        f"🕘 Ish vaqti: {config.WORK_HOURS}"
    )


async def show_my_orders(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    orders = db.user_orders(update.effective_user.id)
    if not orders:
        await update.effective_message.reply_text(
            "Hali buyurtmangiz yo'q. «🚗 Buyurtma berish» tugmasini bosing 🙂"
        )
        return
    for o in orders:
        kb = None
        if o["status"] in ("new", "confirmed"):
            kb = InlineKeyboardMarkup(
                [[InlineKeyboardButton("❌ Bekor qilish", callback_data=f"usr:cancel:{o['id']}")]]
            )
        await update.effective_message.reply_text(order_text(o), reply_markup=kb, parse_mode=HTML)


# ---------------------------------------------------------------- buyurtma bosqichlari (ko'rsatish)
async def show_service(update, ctx):
    await clear_reply_kb(update, ctx)
    rows = [
        [InlineKeyboardButton(f"{n} — {money(p)}", callback_data=f"svc:{k}")]
        for k, (n, _, p, _) in config.SERVICES.items()
    ]
    rows.append([InlineKeyboardButton(BTN_CANCEL, callback_data="cancel")])
    await edit_or_send(update, "🧼 <b>Xizmat turini tanlang:</b>", InlineKeyboardMarkup(rows))


async def show_car(update, ctx):
    await clear_reply_kb(update, ctx)
    rows = [
        [InlineKeyboardButton(n + (f"  (+{money(x)})" if x else ""), callback_data=f"car:{k}")]
        for k, (n, x) in config.CAR_CLASSES.items()
    ]
    rows.append(
        [InlineKeyboardButton(BTN_BACK, callback_data="back"), InlineKeyboardButton(BTN_CANCEL, callback_data="cancel")]
    )
    await edit_or_send(update, "🚘 <b>Avtomobil turini tanlang:</b>", InlineKeyboardMarkup(rows))


async def show_day(update, ctx):
    await clear_reply_kb(update, ctx)
    today = db.now().date()
    row = []
    for i, name in enumerate(["Bugun", "Ertaga", "Indinga"]):
        d = today + timedelta(days=i)
        row.append(InlineKeyboardButton(f"{name} ({d.strftime('%d.%m')})", callback_data=f"day:{d.isoformat()}"))
    kb = InlineKeyboardMarkup(
        [row, [InlineKeyboardButton(BTN_BACK, callback_data="back"), InlineKeyboardButton(BTN_CANCEL, callback_data="cancel")]]
    )
    await edit_or_send(update, "📅 <b>Qaysi kuni kelaylik?</b>", kb)


def free_slots(date_iso: str) -> list[str]:
    """Bo'sh vaqtlar. Tanlash mantig'i core.c (C tili) dagi free_slots() da."""
    now = db.now()
    counts = db.slot_counts(date_iso)
    booked = [counts.get(s, 0) for s in config.SLOTS]
    minutes = [int(s[:2]) * 60 + int(s[3:]) for s in config.SLOTS]
    idx = core_bridge.free_slots(
        booked, minutes, config.MAX_PER_SLOT,
        date_iso == now.date().isoformat(), now.hour * 60 + now.minute, config.MIN_LEAD_MINUTES,
    )
    return [config.SLOTS[i] for i in idx]


async def show_time(update, ctx):
    await clear_reply_kb(update, ctx)
    date_iso = ctx.user_data["order"]["date"]
    slots = free_slots(date_iso)
    nav = [InlineKeyboardButton(BTN_BACK, callback_data="back"), InlineKeyboardButton(BTN_CANCEL, callback_data="cancel")]
    if not slots:
        await edit_or_send(
            update,
            "😔 Bu kunga bo'sh vaqt qolmadi. Boshqa kunni tanlang.",
            InlineKeyboardMarkup([nav]),
        )
        return
    btns = [InlineKeyboardButton(s, callback_data=f"time:{s}") for s in slots]
    rows = [btns[i : i + 3] for i in range(0, len(btns), 3)]
    rows.append(nav)
    await edit_or_send(update, "⏰ <b>Qulay vaqtni tanlang:</b>", InlineKeyboardMarkup(rows))


async def _send_reply_kb_step(update, ctx, text, markup):
    """Reply-klaviaturali bosqich: oldingi inline xabarni o'chirib, yangi xabar yuboradi."""
    q = update.callback_query
    if q:
        await qa(q)
        try:
            await q.message.delete()
        except TelegramError:
            pass
    ctx.user_data["kb"] = True
    await update.effective_chat.send_message(text, reply_markup=markup, parse_mode=HTML)


async def show_location(update, ctx):
    kb = ReplyKeyboardMarkup(
        [[KeyboardButton("📍 Joylashuvni yuborish", request_location=True)], [BTN_BACK, BTN_CANCEL]],
        resize_keyboard=True,
    )
    await _send_reply_kb_step(
        update,
        ctx,
        "📍 <b>Manzilingiz qayerda?</b>\n\nPastdagi tugma bilan joylashuvni yuboring "
        "yoki manzilni yozib yuboring (ko'cha, uy, mo'ljal).",
        kb,
    )


async def show_phone(update, ctx):
    saved = (db.get_user(update.effective_user.id) or {}).get("phone")
    rows = [[KeyboardButton("📞 Raqamimni yuborish", request_contact=True)]]
    if saved:
        rows.append([KeyboardButton(saved)])
    rows.append([BTN_BACK, BTN_CANCEL])
    await _send_reply_kb_step(
        update,
        ctx,
        "📞 <b>Telefon raqamingiz?</b>\n\nTugmani bosing yoki raqamni yozing (masalan: +998901234567).",
        ReplyKeyboardMarkup(rows, resize_keyboard=True),
    )


async def show_confirm(update, ctx):
    o = ctx.user_data["order"]
    o["price"], o["discount"] = calc_price(o, db.count_user_orders(update.effective_user.id) == 0)
    text = order_text(o, title="📋 Buyurtmani tekshiring") + "\n\nHammasi to'g'rimi?"
    kb = InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("✅ Tasdiqlash", callback_data="confirm")],
            [InlineKeyboardButton(BTN_BACK, callback_data="back"), InlineKeyboardButton(BTN_CANCEL, callback_data="cancel")],
        ]
    )
    await clear_reply_kb(update, ctx)
    await edit_or_send(update, text, kb)


SHOW = {
    SERVICE: show_service,
    CAR: show_car,
    DAY: show_day,
    TIME: show_time,
    LOCATION: show_location,
    PHONE: show_phone,
    CONFIRM: show_confirm,
}


async def goto(update, ctx, state: int):
    ctx.user_data["step"] = state
    await SHOW[state](update, ctx)
    return state


async def go_back(update, ctx):
    cur = ctx.user_data.get("step", SERVICE)
    return await goto(update, ctx, STEPS[max(0, STEPS.index(cur) - 1)])


# ---------------------------------------------------------------- buyurtma bosqichlari (qabul qilish)
async def start_order(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    db.upsert_user(u.id, u.full_name, u.username)
    ctx.user_data.clear()
    ctx.user_data["order"] = {"user_id": u.id}
    q = update.callback_query
    if q:  # narxlar sahifasidagi tugmadan kelsa — yangi xabar bilan boshlaymiz
        await qa(q)
        ctx.user_data["step"] = SERVICE
        rows = [
            [InlineKeyboardButton(f"{n} — {money(p)}", callback_data=f"svc:{k}")]
            for k, (n, _, p, _) in config.SERVICES.items()
        ]
        rows.append([InlineKeyboardButton(BTN_CANCEL, callback_data="cancel")])
        await q.message.reply_text("🧼 <b>Xizmat turini tanlang:</b>", reply_markup=InlineKeyboardMarkup(rows), parse_mode=HTML)
        return SERVICE
    return await goto(update, ctx, SERVICE)


async def pick_service(update, ctx):
    key = update.callback_query.data.split(":", 1)[1]
    if key not in config.SERVICES:
        return SERVICE
    ctx.user_data["order"]["service"] = key
    return await goto(update, ctx, CAR)


async def pick_car(update, ctx):
    key = update.callback_query.data.split(":", 1)[1]
    if key not in config.CAR_CLASSES:
        return CAR
    ctx.user_data["order"]["car"] = key
    return await goto(update, ctx, DAY)


async def pick_day(update, ctx):
    date_iso = update.callback_query.data.split(":", 1)[1]
    allowed_dates = {
        (db.now().date() + timedelta(days=offset)).isoformat()
        for offset in range(3)
    }
    if date_iso not in allowed_dates:
        await qa(update.callback_query, "Bu sana uchun buyurtma qabul qilinmaydi.", show_alert=True)
        return await goto(update, ctx, DAY)
    ctx.user_data["order"]["date"] = date_iso
    return await goto(update, ctx, TIME)


async def pick_time(update, ctx):
    t = update.callback_query.data.split(":", 1)[1]
    o = ctx.user_data["order"]
    if t not in config.SLOTS or t not in free_slots(o["date"]):
        await qa(update.callback_query, "Bu vaqt band bo'lib qoldi, boshqasini tanlang", show_alert=True)
        return await goto(update, ctx, TIME)
    o["time"] = t
    return await goto(update, ctx, LOCATION)


async def got_location(update, ctx):
    msg = update.effective_message
    o = ctx.user_data["order"]
    if msg.location:
        o["lat"], o["lon"] = msg.location.latitude, msg.location.longitude
        o["address"] = ""
    else:
        text = (msg.text or "").strip()
        if text == BTN_BACK:
            return await go_back(update, ctx)
        if text == BTN_CANCEL:
            return await cancel(update, ctx)
        if len(text) < 5:
            await msg.reply_text("Manzil juda qisqa. Iltimos, ko'cha va uy raqamini yozing yoki joylashuvni yuboring.")
            return LOCATION
        o["address"], o["lat"], o["lon"] = text, None, None
    return await goto(update, ctx, PHONE)


async def got_phone(update, ctx):
    msg = update.effective_message
    o = ctx.user_data["order"]
    if msg.contact:
        phone = msg.contact.phone_number
    else:
        text = (msg.text or "").strip()
        if text == BTN_BACK:
            return await go_back(update, ctx)
        if text == BTN_CANCEL:
            return await cancel(update, ctx)
        if not PHONE_RE.match(text):
            await msg.reply_text("Raqam noto'g'ri ko'rinadi. Masalan: +998901234567")
            return PHONE
        phone = text
    digits = re.sub(r"\D", "", phone)
    if len(digits) == 9:  # 901234567 -> 998901234567
        digits = "998" + digits
    o["phone"] = "+" + digits
    db.save_phone(update.effective_user.id, o["phone"])
    return await goto(update, ctx, CONFIRM)


async def confirm_order(update, ctx):
    q = update.callback_query
    o = ctx.user_data.get("order")
    if not o or "phone" not in o:
        await qa(q)
        await q.edit_message_text("Sessiya tugadi. /start ni bosing.")
        return ConversationHandler.END
    await qa(q)
    allowed_dates = {
        (db.now().date() + timedelta(days=offset)).isoformat()
        for offset in range(3)
    }
    if (o.get("service") not in config.SERVICES or o.get("car") not in config.CAR_CLASSES
            or o.get("date") not in allowed_dates or o.get("time") not in config.SLOTS):
        await q.message.reply_text("Buyurtma ma'lumotlari eskirgan. Iltimos, qaytadan tanlang.")
        return await goto(update, ctx, SERVICE)
    order_id = db.add_order_if_slot_available(o, config.MAX_PER_SLOT)
    if order_id is None:
        await q.message.reply_text("Afsus, bu vaqt hozir band bo'ldi. Boshqa vaqtni tanlang 👇")
        return await goto(update, ctx, TIME)
    o["id"] = order_id
    saved = db.get_order(o["id"])
    ctx.application.create_task(sheets.push(saved))  # Google Sheets'ga yozish (fonda)
    await q.edit_message_text(
        order_text(saved, title="✅ Buyurtma qabul qilindi")
        + "\n\nOperatorimiz tez orada tasdiqlaydi va sizga xabar beramiz 🙌",
        parse_mode=HTML,
    )
    await show_main_menu(update, "Yana nimadir kerak bo'lsa, menyudan foydalaning 👇")
    # adminlarga xabar
    for admin_id in config.ADMIN_IDS:
        try:
            await ctx.bot.send_message(
                admin_id,
                order_text(saved, admin=True, title="🔔 Yangi buyurtma"),
                reply_markup=admin_buttons(saved),
                parse_mode=HTML,
            )
            if saved.get("lat"):
                await ctx.bot.send_location(admin_id, saved["lat"], saved["lon"])
        except (Forbidden, BadRequest) as e:
            log.warning("Adminga (%s) yuborib bo'lmadi: %s", admin_id, e)
    ctx.user_data.clear()
    return ConversationHandler.END


async def back_cb(update, ctx):
    await qa(update.callback_query)
    return await go_back(update, ctx)


async def cancel(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ctx.user_data.pop("order", None)
    q = update.callback_query
    if q:
        await qa(q)
        try:
            await q.edit_message_text("❌ Buyurtma bekor qilindi.")
        except BadRequest:
            pass
    await clear_reply_kb(update, ctx)
    await show_main_menu(update, "Bekor qilindi. Bosh menyu 👇")
    ctx.user_data.clear()
    return ConversationHandler.END


async def stale_button(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Bot qayta ishga tushgandan keyin eski tugma bosilsa."""
    await qa(update.callback_query, "Bu tugma eskirgan. /start ni bosing.", show_alert=True)


# ---------------------------------------------------------------- mijoz: bekor qilish, baho
async def user_cancel_order(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    oid = int(q.data.split(":")[2])
    o = db.get_order(oid)
    if not o or o["user_id"] != q.from_user.id or o["status"] not in ("new", "confirmed"):
        await qa(q, "Bu buyurtmani bekor qilib bo'lmaydi", show_alert=True)
        return
    if not db.transition_status(oid, ("new", "confirmed"), "cancelled"):
        await qa(q, "Buyurtma holati o'zgargan.", show_alert=True)
        return
    o["status"] = "cancelled"
    ctx.application.create_task(sheets.push(o))
    await qa(q, "Bekor qilindi")
    await q.edit_message_text(order_text(o), parse_mode=HTML)
    for admin_id in config.ADMIN_IDS:
        try:
            await ctx.bot.send_message(admin_id, f"⚠️ Mijoz #{oid} buyurtmani bekor qildi.")
        except TelegramError:
            pass


async def rate_order(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    _, oid, stars = q.data.split(":")
    if stars not in {"1", "3", "5"}:
        await qa(q, "Noto'g'ri baho.", show_alert=True)
        return
    o = db.get_order(int(oid))
    if not o or o["user_id"] != q.from_user.id or o["status"] != "done":
        await qa(q)
        return
    db.set_rating(int(oid), int(stars))
    ctx.application.create_task(sheets.push(db.get_order(int(oid))))
    await qa(q, "Rahmat!")
    await q.edit_message_text(f"Bahoyingiz uchun rahmat! {'⭐' * int(stars)}")


# ---------------------------------------------------------------- admin paneli
def admin_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("🆕 Yangi buyurtmalar", callback_data="admp:new")],
            [InlineKeyboardButton("✅ Tasdiqlanganlar", callback_data="admp:confirmed")],
            [InlineKeyboardButton("📅 Bugungi jadval", callback_data="admp:today")],
            [InlineKeyboardButton("📊 Statistika", callback_data="admp:stats")],
        ]
    )


async def cmd_admin(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.effective_message.reply_text("Bu bo'lim faqat adminlar uchun.")
        return
    await update.effective_message.reply_text(
        f"🛠 <b>{config.BRAND} — admin paneli</b>\n\nQuyidagilardan birini tanlang. "
        "Hammaga xabar yuborish: <code>/broadcast matn</code>\n\n"
        f"⚙️ Hisob-kitob: {'C kutubxona (core.c)' if core_bridge.using_c() else 'Python zaxira kodi'}\n"
        f"📄 Google Sheets: {'ulangan ✅ (/sheettest bilan tekshiring)' if sheets.enabled() else 'ulanmagan'}",
        reply_markup=admin_menu(),
        parse_mode=HTML,
    )


async def admin_panel_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not is_admin(q.from_user.id):
        await qa(q, "Ruxsat yo'q", show_alert=True)
        return
    await qa(q)
    what = q.data.split(":")[1]
    chat = q.message.chat
    if what in ("new", "confirmed"):
        orders = db.orders_by_status(what)
        if not orders:
            await chat.send_message("Hozircha bunday buyurtma yo'q.")
        for o in orders:
            await chat.send_message(
                order_text(o, admin=True, title="Buyurtma"), reply_markup=admin_buttons(o), parse_mode=HTML
            )
    elif what == "today":
        today = db.now().date().isoformat()
        orders = db.orders_on(today)
        if not orders:
            await chat.send_message("Bugunga buyurtma yo'q.")
        else:
            lines = [f"📅 <b>Bugungi jadval ({len(orders)} ta)</b>\n"]
            for o in orders:
                lines.append(
                    f"{o['time']} — #{o['id']} {config.SERVICES[o['service']][0]} "
                    f"| {esc(o['phone'])} | {STATUS[o['status']]}"
                )
            await chat.send_message("\n".join(lines), parse_mode=HTML)
    elif what == "stats":
        s = db.stats()
        await chat.send_message(
            "📊 <b>Statistika</b>\n\n"
            f"👥 Foydalanuvchilar: {s['users']}\n"
            f"🧾 Jami buyurtmalar: {s['total']}\n"
            f"🆕 Yangi: {s['new']} | ✅ Tasdiqlangan: {s['confirmed']}\n"
            f"🏁 Bajarilgan: {s['done']} | ❌ Bekor: {s['cancelled']}\n"
            f"🔁 Takroriy mijozlar: {s['repeat_users']}\n"
            f"⭐ O'rtacha baho: {s['avg_rating'] or '—'}\n"
            f"💰 Daromad (bajarilganlar): {money(s['revenue'])}",
            parse_mode=HTML,
        )


async def admin_order_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not is_admin(q.from_user.id):
        await qa(q, "Ruxsat yo'q", show_alert=True)
        return
    _, action, oid = q.data.split(":")
    o = db.get_order(int(oid))
    if not o:
        await qa(q, "Buyurtma topilmadi", show_alert=True)
        return
    transitions = {
        "ok": ("confirmed", ("new",)),
        "done": ("done", ("confirmed",)),
        "no": ("cancelled", ("new", "confirmed")),
    }
    if action not in transitions:
        await qa(q, "Noto'g'ri amal.", show_alert=True)
        return
    new_status, allowed = transitions[action]
    if not db.transition_status(o["id"], allowed, new_status):
        latest = db.get_order(o["id"])
        current = STATUS.get(latest["status"], "noma'lum") if latest else "topilmadi"
        await qa(q, f"Buyurtma holati o'zgargan: {current}", show_alert=True)
        return
    o["status"] = new_status
    ctx.application.create_task(sheets.push(o))
    await qa(q, "Bajarildi")
    try:
        await q.edit_message_text(
            order_text(o, admin=True, title="Buyurtma"), reply_markup=admin_buttons(o), parse_mode=HTML
        )
    except BadRequest:
        pass
    # mijozga xabar
    try:
        if new_status == "confirmed":
            await ctx.bot.send_message(
                o["user_id"],
                f"✅ <b>#{o['id']} buyurtmangiz tasdiqlandi!</b>\n"
                f"Usta {day_label(o['date'])} kuni soat {o['time']} da keladi. Telefoningiz yoqilgan bo'lsin 📞",
                parse_mode=HTML,
            )
        elif new_status == "done":
            kb = InlineKeyboardMarkup(
                [[InlineKeyboardButton("⭐" * i, callback_data=f"rate:{o['id']}:{i}") for i in (1, 3, 5)]]
            )
            await ctx.bot.send_message(
                o["user_id"],
                f"🏁 <b>#{o['id']} xizmat bajarildi.</b> Rahmat!\nXizmatimizni baholang:",
                reply_markup=kb,
                parse_mode=HTML,
            )
        else:
            await ctx.bot.send_message(
                o["user_id"],
                f"❌ #{o['id']} buyurtma bekor qilindi.\nSavol bo'lsa: {config.CONTACT_PHONE}",
            )
    except (Forbidden, BadRequest):
        pass


async def cmd_sheettest(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Admin uchun: Google Sheets ulanishini tekshirish (jadvalga TEST qatori yoziladi)."""
    if not is_admin(update.effective_user.id):
        return
    if not sheets.enabled():
        await update.effective_message.reply_text("Google Sheets ulanmagan: SHEETS_WEBHOOK_URL kiritilmagan.")
        return
    test = {
        "id": 0, "created": db.now().isoformat(timespec="seconds"), "user_id": update.effective_user.id,
        "service": next(iter(config.SERVICES)), "car": next(iter(config.CAR_CLASSES)),
        "date": db.now().date().isoformat(), "time": "00:00", "address": "TEST", "phone": "+998000000000",
        "price": 0, "discount": 0, "status": "new",
    }
    ok, msg = await sheets.push(test)
    await update.effective_message.reply_text(
        "✅ Jadvalga TEST qatori yozildi. Jadvalni oching va tekshiring." if ok else f"❌ Yozib bo'lmadi: {msg}"
    )


async def cmd_broadcast(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    text = update.effective_message.text.partition(" ")[2].strip()
    if not text:
        await update.effective_message.reply_text("Foydalanish: /broadcast xabar matni")
        return
    sent = 0
    for uid in db.all_user_ids():
        try:
            await ctx.bot.send_message(uid, text)
            sent += 1
        except TelegramError:
            pass
        await asyncio.sleep(0.05)
    await update.effective_message.reply_text(f"✅ {sent} ta foydalanuvchiga yuborildi.")


# ---------------------------------------------------------------- xatolar, health-server, ishga tushirish
async def on_error(update: object, ctx: ContextTypes.DEFAULT_TYPE):
    log.error("Xatolik:", exc_info=ctx.error)
    if isinstance(update, Update) and update.effective_chat:
        try:
            await update.effective_chat.send_message("Kutilmagan xatolik yuz berdi. /start ni bosib qayta urinib ko'ring.")
        except TelegramError:
            pass


class _Health(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(f"{config.BRAND} bot is running".encode())

    do_HEAD = do_GET  # UptimeRobot HEAD so'rovi uchun

    def log_message(self, *args):  # jim tursin
        pass


def start_health_server() -> None:
    port = os.getenv("PORT")
    if not port:
        return
    server = HTTPServer(("0.0.0.0", int(port)), _Health)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    log.info("Health-server %s portda ishlayapti", port)


async def post_init(app: Application) -> None:
    if config.MINI_APP_URL:
        await app.bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(text="AvtoWash", web_app=WebAppInfo(url=config.MINI_APP_URL))
        )
    await app.bot.set_my_commands(
        [
            BotCommand("start", "Botni boshlash"),
            BotCommand("order", "Buyurtma berish"),
            BotCommand("cancel", "Joriy amalni bekor qilish"),
            BotCommand("id", "Telegram ID ni ko'rish"),
        ]
    )


def build_app(request=None) -> Application:
    builder = Application.builder().token(config.BOT_TOKEN).post_init(post_init)
    if request is not None:  # faqat sinov uchun
        builder = builder.request(request)
    app = builder.build()

    menu_filter = lambda b: filters.Regex(f"^{re.escape(b)}$")  # noqa: E731
    text_step = filters.TEXT & ~filters.COMMAND
    order_conv = ConversationHandler(
        entry_points=[
            CommandHandler("order", start_order),
            MessageHandler(menu_filter(BTN_ORDER), start_order),
            CallbackQueryHandler(start_order, pattern="^go_order$"),
        ],
        states={
            SERVICE: [CallbackQueryHandler(pick_service, pattern="^svc:")],
            CAR: [CallbackQueryHandler(pick_car, pattern="^car:")],
            DAY: [CallbackQueryHandler(pick_day, pattern="^day:")],
            TIME: [CallbackQueryHandler(pick_time, pattern="^time:")],
            LOCATION: [MessageHandler(filters.LOCATION | text_step, got_location)],
            PHONE: [MessageHandler(filters.CONTACT | text_step, got_phone)],
            CONFIRM: [CallbackQueryHandler(confirm_order, pattern="^confirm$")],
        },
        fallbacks=[
            CallbackQueryHandler(back_cb, pattern="^back$"),
            CallbackQueryHandler(cancel, pattern="^cancel$"),
            CommandHandler("cancel", cancel),
            CommandHandler("start", cmd_start),
        ],
        allow_reentry=True,
    )
    app.add_handler(order_conv)

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("id", cmd_id))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CommandHandler("admin", cmd_admin))
    app.add_handler(CommandHandler("broadcast", cmd_broadcast))
    app.add_handler(CommandHandler("sheettest", cmd_sheettest))
    app.add_handler(MessageHandler(menu_filter(BTN_PRICES), show_prices))
    app.add_handler(MessageHandler(menu_filter(BTN_MY), show_my_orders))
    app.add_handler(MessageHandler(menu_filter(BTN_ABOUT), show_about))
    app.add_handler(MessageHandler(menu_filter(BTN_CONTACT), show_contact))

    app.add_handler(CallbackQueryHandler(admin_panel_cb, pattern="^admp:"))
    app.add_handler(CallbackQueryHandler(admin_order_cb, pattern="^adm:"))
    app.add_handler(CallbackQueryHandler(user_cancel_order, pattern="^usr:cancel:"))
    app.add_handler(CallbackQueryHandler(rate_order, pattern="^rate:"))
    app.add_handler(CallbackQueryHandler(stale_button))  # eng oxirida: boshqa hech kim ushlamagan tugmalar

    app.add_error_handler(on_error)
    return app


def main() -> None:
    if not config.BOT_TOKEN:
        sys.exit("BOT_TOKEN topilmadi. Hostingda Environment Variables bo'limiga BOT_TOKEN qo'shing.")
    if not config.ADMIN_IDS:
        sys.exit("ADMIN_IDS topilmadi. Hosting Environment Variables bo'limiga admin Telegram ID raqamini kiriting.")
    db.init()
    api_server.start()
    log.info("Hisob-kitob: %s", "C kutubxona (core.c) ishlatilmoqda" if core_bridge.using_c() else "Python zaxira kodi")
    log.info("Google Sheets: %s", "ulangan" if sheets.enabled() else "ulanmagan")
    log.info("%s boti ishga tushdi", config.BRAND)
    build_app().run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
