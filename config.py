"""AvtoWash sozlamalari.

Narxlar, vaqtlar va matnlarni shu faylda o'zgartirsangiz bo'ladi.
Maxfiy ma'lumotlar (token, admin ID) esa hostingdagi Environment Variables
orqali beriladi — ularni bu faylga YOZMANG.
"""
import os

# ---------- Maxfiy sozlamalar (hostingda Environment Variables sifatida) ----------
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_IDS = [
    int(value) for value in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",")
    if value.isdigit() and int(value) > 0
]
DB_PATH = os.getenv("DB_PATH", "avtowash.db")
MINI_APP_URL = os.getenv("MINI_APP_URL", "").strip()

# ---------- Brend va aloqa ----------
BRAND = "AvtoWash"
CONTACT_PHONE = os.getenv("CONTACT_PHONE", "+998 90 123 45 67")
CONTACT_TELEGRAM = os.getenv("CONTACT_TELEGRAM", "@avtowash_admin")
CITY = os.getenv("CITY", "Toshkent")

# ---------- Ish vaqti (soat oralig'i, har soatda yangi vaqt) ----------
SLOTS = ["09:00", "10:00", "11:00", "12:00", "13:00", "14:00", "15:00", "16:00", "17:00", "18:00"]
WORK_HOURS = "09:00 – 19:00"
MAX_PER_SLOT = int(os.getenv("MAX_PER_SLOT", "2"))   # bir vaqtga nechta usta (buyurtma) sig'adi
MIN_LEAD_MINUTES = 60                                  # bugungi buyurtma kamida 1 soat oldin

# ---------- Xizmatlar (NARXLAR NAMUNA — haqiqiy bozor narxiga qarab o'zgartiring) ----------
# kalit: (nomi, tavsif, narx so'mda, obunami)
SERVICES = {
    "tashqi": ("🚿 Tashqi yuvish", "Kuzov, oyna, disk, shinalar", 35_000, False),
    "komplekt": ("🧽 Komplekt", "Tashqi yuvish + salon changyutish va tozalash", 60_000, False),
    "premium": ("✨ Premium", "Komplekt + kuzov polirovka (vosk) + salon kimyoviy tozalash", 120_000, False),
    "obuna": ("📅 Oylik obuna", "Oyiga 4 marta «Komplekt» (har haftada bir marta)", 200_000, True),
}

# ---------- Avtomobil turi (qo'shimcha to'lov so'mda) ----------
CAR_CLASSES = {
    "sedan": ("🚗 Sedan / Xetchbek", 0),
    "krossover": ("🚙 Krossover", 10_000),
    "jip": ("🛻 Jip / Miniven", 20_000),
}

# Birinchi buyurtmaga chegirma (foizda, obunaga qo'llanmaydi). 0 qo'ysangiz o'chadi.
FIRST_ORDER_DISCOUNT = 10

ABOUT_TEXT = (
    f"<b>{BRAND}</b> — mashinangizni siz turgan joyda yuvamiz.\n\n"
    "🚐 Usta o'z uskunasi va suvi bilan manzilingizga keladi\n"
    "⏱ Navbat kutish va yo'lga vaqt sarflash yo'q\n"
    "💳 Naqd yoki karta orqali to'lov (xizmatdan keyin)\n"
    "🔁 Oylik obuna bilan har haftada toza mashina\n\n"
    f"🕘 Ish vaqti: {WORK_HOURS}\n"
    f"📍 Hudud: {CITY}"
)
