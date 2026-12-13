# 🚗 AvtoWash — uyga chiqib mashina yuvish Telegram boti

Tayyor bot. **Kod yozish shart emas**: bot tokeni, o'zingizning Telegram ID raqamingiz va bepul hosting yetadi.

## Nimalar bor

> AvtoWash 2.0 yangilanishlari `avtowash-2.0` branchida olib boriladi. Asosiy `main` branch saqlanadi. Rivojlantirish rejasi: [`docs/AVTOWASH_2.0.md`](docs/AVTOWASH_2.0.md).


**Mijoz uchun:**
- 🚗 Buyurtma berish: xizmat → avto turi → kun → vaqt → manzil/lokatsiya → telefon → tasdiqlash
- 💰 Narxlar, 📋 Buyurtmalarim (bekor qilish bilan), ℹ️ Biz haqimizda, 📞 Aloqa
- 🎁 Birinchi buyurtmaga 10% chegirma, 📅 Oylik obuna, ⭐ xizmatdan keyin baholash

**Admin uchun (`/admin`):**
- Yangi buyurtma darhol keladi (lokatsiya bilan), **Tasdiqlash / Bekor / Bajarildi** tugmalari, mijozga avtomatik xabar
- Bugungi jadval, statistika, `/broadcast matn`, `/sheettest` (Google Sheets'ni tekshirish)

**Yangi:**
- 📄 **Google Sheets**: har bir buyurtma jadvalga tushadi, holati o'zgarsa qator yangilanadi
- ⚙️ **C tilida hisob-kitob** (`core.c`): narx hisoblash va bo'sh vaqtlarni aniqlash

---

## 1–5. Botni ishga tushirish (bir marta)

1. **Bot yaratish.** Telegramda **@BotFather** → `/newbot` → nom `AvtoWash` → username (oxiri `bot`). Bergan **tokenni** saqlang.
2. **ID raqamingiz.** **@userinfobot** ga `/start` yozing.
3. **GitHub.** github.com → **+ → New repository** (`avtowash-bot`) → **uploading an existing file** → zip'ni ochib, **ichidagi barcha fayllarni** sudrab tashlang → **Commit changes**.
4. **Render.** render.com → GitHub bilan kiring → **New + → Blueprint** → repozitoriy → `BOT_TOKEN` va `ADMIN_IDS` ni kiriting → **Apply**. Holat **Live** bo'lsa tayyor.
5. **Uxlab qolmasligi uchun.** uptimerobot.com → **Add New Monitor** → HTTP(s) → Render manzili → har **5 daqiqa**.

> Blueprint ishlamasa: **New + → Web Service** → Build: `pip install -r requirements.txt && (gcc -shared -fPIC -O2 -o libcore.so core.c || echo yoq)` → Start: `python bot.py` → Free → Environment'ga `BOT_TOKEN`, `ADMIN_IDS`.

**Bot dizayni (BotFather):** `/setuserpic` (logo.png), `/setdescription`, `/setabouttext`.

---

## 📄 Google Sheets ulash (5 daqiqa, kodsiz)

Natija: har bir buyurtma jadvalga avtomatik tushadi, admin «Tasdiqlash/Bajarildi» bosganda qatorning **Holat** ustuni, mijoz baho qo'yganda **Baho** ustuni yangilanadi.

1. **sheets.google.com** → yangi bo'sh jadval (nomi: `AvtoWash buyurtmalar`).
2. Jadvalda **Extensions (Kengaytmalar) → Apps Script**.
3. U yerdagi kodni o'chirib, shu zip'dagi **`google_apps_script.gs`** ichidagini qo'ying.
4. Kodning tepasida `SECRET = '...'` ni **o'zingiz o'ylab topgan parolga** o'zgartiring (masalan `avtowash-2026-xyz`).
5. **Saqlang** (💾) → o'ng yuqorida **Deploy → New deployment** → ⚙️ **Web app**:
   - *Execute as:* **Me**
   - *Who has access:* **Anyone**
   - **Deploy** → Google ruxsat so'raydi: **Authorize access** → akkauntingiz → *Advanced → Go to ... (unsafe) → Allow* (bu o'zingizning skriptingiz, xavf yo'q).
6. Chiqqan **Web app URL** (`https://script.google.com/macros/s/.../exec`) ni nusxalang.
7. **Render → bot → Environment** ga ikkita o'zgaruvchi qo'shing:
   - `SHEETS_WEBHOOK_URL` = nusxalagan URL
   - `SHEETS_SECRET` = 4-qadamdagi parol (**aynan bir xil**)
8. Render o'zi qayta ishga tushadi. Botda `/admin` yozing, «Google Sheets: ulangan ✅» chiqishi kerak. So'ng **`/sheettest`** yozing, jadvalda `Buyurtmalar` varag'i va TEST qatori paydo bo'ladi (uni keyin o'chirib tashlang).

Xato bo'lsa `/sheettest` sababini aytadi:
- «secret noto'g'ri» → 4- va 7-qadamdagi parollar farq qiladi.
- «Kutilmagan javob» → 5-qadamda *Who has access* **Anyone** bo'lmagan.
- Skriptni keyin o'zgartirsangiz: **Deploy → Manage deployments → ✏️ → Version: New version → Deploy**.

Jadvaldagi ustunlar: ID · Yaratilgan · Mijoz · Username · Telefon · Xizmat · Avto · Sana · Vaqt · Manzil · Lokatsiya (Google Maps havolasi) · Narx · Chegirma % · Holat · Baho.

---

## ⚙️ C tilidagi qism (`core.c`)

Bot Python'da, lekin ikkita hisob-kitob funksiyasi **C tilida** yozilgan va bot ularni har buyurtmada chaqiradi:

| C funksiya | Nima qiladi |
|---|---|
| `calc_price(base, car_extra, is_first, is_subscription, discount_percent)` | Yakuniy narx: asosiy narx + avto turi qo'shimchasi − birinchi buyurtma chegirmasi (obunaga chegirma yo'q) |
| `free_slots(booked, slot_minutes, n, max_per_slot, is_today, now_minutes, lead_minutes, out_idx)` | Bo'sh vaqtlar: band, o'tib ketgan va juda yaqin vaqtlarni olib tashlaydi |

**Qanday ulangan:** `core_bridge.py` C kodini kutubxona (`libcore.so`) qilib yuklaydi va `ctypes` orqali chaqiradi. Kutubxona yo'q bo'lsa `gcc` bilan o'zi kompilyatsiya qiladi. Hosting kompilyator bermasa, xuddi shu mantiqdagi Python zaxira kodi ishlaydi, shuning uchun bot to'xtab qolmaydi.

**Qaysi biri ishlayotganini bilish:** botda `/admin` → «Hisob-kitob: C kutubxona (core.c)» yoki «Python zaxira kodi».

**Konsolda sinash (hisobot va himoya uchun skrinshot):**
```bash
gcc -O2 -o demo demo.c
./demo            # Windows: demo.exe
```
`demo.c` barcha xizmatlar narxini (oddiy va birinchi buyurtma) va «soat 12:30 da bo'sh vaqtlar» ni chiqaradi.

**Kutubxonani qo'lda kompilyatsiya qilish:** `gcc -shared -fPIC -O2 -o libcore.so core.c`

---

## Mavjud botni yangilash (oldin joylagan bo'lsangiz)

1. GitHub'dagi repozitoriyda **Add file → Upload files** → yangi zip ichidagi **barcha fayllarni** tashlang (bir xil nomli fayllar almashadi) → **Commit changes**. Render o'zi qayta ishga tushiradi.
2. Agar Render'da **Web Service**ni qo'lda yaratgan bo'lsangiz: **Settings → Build Command** ni shunga o'zgartiring:
   `pip install -r requirements.txt && (gcc -shared -fPIC -O2 -o libcore.so core.c || echo yoq)`
   (Blueprint orqali yaratgan bo'lsangiz, `render.yaml` buni o'zi yangilaydi.)
3. Google Sheets ulash bo'limidagi 7-qadamni bajaring.

## Narx va matnlarni o'zgartirish

GitHub'da `config.py` → ✏️ → o'zgartiring → **Commit**. (Narxlar, ish vaqti, chegirma foizi, aloqa ma'lumotlari shu yerda.) Narxlar **namuna**: topshiriq talabiga ko'ra ularni haqiqiy bozor narxlariga qarab o'zgartirib, manbasini yozing.

## Telegram Mini App (gibrid hosting)

Mini App frontendini Telegram Serverless static hosting'da joylashtirish mumkin, Python bot va API esa hozircha budget hostingda qoladi. Bot va API bir xil SQLite bazasidan foydalanadi; buyurtmalar Google Sheets'ga backend orqali uzatiladi.

1. miniapp/config.js ichidagi AVTOWASH_API_URL ni Render servisining HTTPS URL manziliga almashtiring.
2. Serverless CLI uchun Node.js 18+ o'rnating va repo ichida npm install bajaring.
3. npx tgcloud login uchun BotFather → Serverless → CLI Access token kerak. Bu token BOT_TOKEN bilan bir xil emas.
4. Muhim: mavjud bot run_polling() bilan ishlaydi. Serverless loyihasi shu botga ulanganda Telegram webhookni boshqaradi. Shu sabab Mini App static hosting uchun alohida hosting bot ishlating; asosiy AvtoWash botini pollingda qoldiring.
5. npm run deploy Mini App fayllarini Serverless'ga joylaydi va https://app<id>.tgcloud.ai/ manzilini beradi.
6. Shu URL'ni asosiy bot hostingidagi MINI_APP_URL Environment Variable'iga qo'ying. Bot qayta ishga tushgach, Mini App tugmasi chiqadi.

Mini App Telegram initData ni API'ga yuboradi. Python backend imzoni asosiy AvtoWash BOT_TOKEN bilan tekshiradi. SHEETS_SECRET hech qachon frontendga berilmaydi.

## Environment Variables

| Nomi | Majburiymi | Nima |
|---|---|---|
| `BOT_TOKEN` | ha | BotFather tokeni |
| `ADMIN_IDS` | ha | Admin ID (vergul bilan bir nechta; kod ichida standart admin ID yo'q) |
| `MINI_APP_URL` | yo'q | Telegram Serverless Mini App URL (`https://app...tgcloud.ai/`) |
| `SHEETS_WEBHOOK_URL` | yo'q | Apps Script Web app URL |
| `SHEETS_SECRET` | yo'q | Apps Script'dagi `SECRET` bilan bir xil parol |

## Cheklovlar

- Hostingda doimiy disk sozlanmagan bo'lsa, `avtowash.db` qayta deploy yoki restartdan keyin yo'qolishi mumkin. Google Sheets zaxira nusxasi bo'lishi mumkin, lekin asosiy ma'lumotlar bazasi o'rnini bosmaydi.
- Render bepul serveri uxlab qolishi mumkin (5-qadamdagi UptimeRobot buni hal qiladi). Bepul hosting shartlari o'zgarib turadi, Render saytida tekshirib oling.
- Google Sheets ishlamay qolsa ham bot buyurtmalarni qabul qilaveradi (xato faqat logga yoziladi).

## Kompyuterda sinash (ixtiyoriy)

```bash
pip install -r requirements.txt
export BOT_TOKEN="..."  ADMIN_IDS="123456789"     # Windows: set BOT_TOKEN=...
python bot.py
```
