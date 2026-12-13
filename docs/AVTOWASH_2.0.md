# AvtoWash 2.0 — rivojlantirish rejasi

Asosiy tamoyil: mavjud Telegram bot, SQLite ma'lumotlari, C hisob-kitob moduli va Google Sheets integratsiyasi saqlanadi. Yangi imkoniyatlar kichik, tekshiriladigan bosqichlarda qo'shiladi.

## 1-bosqich — xavfsizlik va buyurtma ishonchliligi
- [x] Admin ID uchun kod ichidagi standart qiymatni olib tashlash.
- [x] Buyurtma vaqtini bazaga yozish bilan sig'im tekshiruvini bitta SQLite tranzaksiyasiga birlashtirish.
- [x] Buyurtma holati o'zgarishini atomik tekshirish.
- [x] Sana, vaqt va reyting qiymatlarini server tomonida tekshirish.
- [x] Ma'lumotlar bazasi uchun avtomatik testlar qo'shish.
- [ ] Hostingda doimiy saqlanadigan disk yoki boshqariladigan PostgreSQL tanlash.
- [ ] Google Sheets webhook sirini va loglarni mustahkamlash.

## 2-bosqich — mijoz tajribasi
- Telegram Mini App orqali xizmatlar katalogi va buyurtma formasi.
- Buyurtma holatini mijozga tushunarli timeline ko'rinishida ko'rsatish.
- Avtomatik eslatmalar va qayta buyurtma berish.
- Avtomobil raqami va mijozning bir nechta avtomobilini saqlash.

## 3-bosqich — ish jarayonlari
- Ustalarni ro'yxatga olish va buyurtmaga biriktirish.
- Usta ish jadvali, xizmat davomiyligi va hudud bo'yicha narx.
- Usta uchun alohida Telegram paneli.

## 4-bosqich — to'lov va sodiqlik
- To'lov provayderi webhook orqali to'lovni serverda tasdiqlash.
- Cashback, promo-kod, tavsiya bonusi va obuna paketlari.
- To'lovlar va qaytarishlar bo'yicha audit tarixi.

## 5-bosqich — boshqaruv va tahlil
- Admin web-panel, kunlik/oylik hisobotlar.
- Filiallar, xizmat zonalari va bandlik tahlili.
- Mijoz roziligi, ma'lumotlarni saqlash muddati va o'chirish jarayoni.


## Hosting arxitekturasi — Telegram Serverless + budget backend

Telegram Serverless Mini App frontendini `https://app<app_id>.tgcloud.ai/` manzilida joylashtira oladi. Platformaning backend modullari JavaScript/V8 muhitida ishlaydi; mavjud Python `bot.py` fayli u yerda to'g'ridan-to'g'ri ishga tushmaydi.

### Dastlabki, xavfsiz gibrid variant
- Mini App frontend: Telegram Serverless static hosting.
- Asosiy bot va biznes mantiq: mavjud Python bot, budget hostingda.
- Asosiy ma'lumotlar manbasi: Python backenddagi SQLite, faqat doimiy disk bilan.
- Mini App API: Python backenddagi HTTPS API; Telegram `initData` server tomonda BOT_TOKEN yordamida tekshiriladi. `initDataUnsafe` yoki frontend yuborgan Telegram user ID'ga ishonilmaydi.
- Google Sheets: faqat backenddan sinxronlanadi. Mini App hech qachon Sheets webhook URL yoki `SHEETS_SECRET` ni olmaydi. Mavjud `sheets.py` va Apps Script integratsiyasi dastlab saqlanadi.
- Agar Telegram Serverless endpointlari keyinchalik bridge sifatida ishlatilsa, serverlararo autentifikatsiya alohida sir bilan himoyalanadi; sir frontend kodiga joylanmaydi.

### Keyingi bosqich — to'liq Telegram Serverless migratsiyasi
Agar amaliy sinovlar muvaffaqiyatli o'tsa, Python bot funksiyalari JavaScript handler/endpoint/task modullariga bosqichma-bosqich ko'chirilishi mumkin. Shunda Telegram Serverless SQLite bazasi asosiy baza bo'ladi, Google Sheets esa tashqi hisobot/sinxron nusxa sifatida qoladi. Migratsiya vaqtida eski SQLite buyurtmalari tekshirilib ko'chirilmaguncha eski bot o'chirilmaydi.

### Google Sheets sinxronlash qoidalari
- Buyurtma avval asosiy bazaga yoziladi; Sheets sinxronlash keyin fon vazifasida bajariladi.
- Sinxronlash muvaffaqiyatsiz bo'lsa, buyurtma yo'qolmaydi; qayta urinish va xato logi bo'ladi.
- Bir buyurtma qayta yuborilganda dublikat qator hosil qilmaslik uchun order ID bo'yicha upsert/idempotency qo'llanadi.
- Telefon, manzil va koordinatalar faqat zarur bo'lsa yuboriladi; Google Sheet ulashish huquqlari cheklanadi.

## Budget hosting tamoyili
Dastlab mavjud arzon hosting va SQLite bilan ishlash mumkin, lekin SQLite fayli doimiy diskda bo'lishi shart. Agar hosting doimiy disk bermasa, production buyurtmalarini faqat Google Sheets'ga tayanib qoldirmaslik kerak; boshqariladigan PostgreSQL'ga o'tish rejalashtiriladi. Narx va limitlar deploy vaqtida qayta tekshiriladi.


## Gibrid Mini App implementatsiyasi

- Frontend: miniapp/ ichidagi HTML, CSS va JavaScript; Telegram Serverless static hosting source = miniapp.
- Python API: api_server.py; mavjud polling bot bilan bir process va bir SQLite DB_PATH ishlatadi.
- API start: bot ishga tushganda api_server.start() Render PORT portida HTTP serverni ishga tushiradi; / health-check, /api/v1/config, /api/v1/slots, /api/v1/orders endpointlari mavjud.
- Auth: Authorization: tma <initData>; Telegram HMAC tekshiruvi serverda, auth_date maksimal 1 soat.
- Buyurtma: server xizmat/avto/sana/vaqt/manzil/telefonni tekshiradi, narxni C/Python core orqali hisoblaydi va slot sig'imini atomik tekshiradi.
- Sheets: buyurtma DB'ga yozilgach mavjud Apps Script webhook'iga yuboriladi; xato loglanadi. Adminlarga Telegram Bot API orqali yangi buyurtma xabari yuboriladi.
- Bot UI: MINI_APP_URL berilsa, reply keyboard va chat menu button Mini App'ni ochadi.

### Deploydan oldin

1. Render'da doimiy disk sozlang va DB_PATH ni disk ichidagi aniq joyga qo'ying. Ephemeral filesystem'da production ma'lumot saqlamang.
2. Render Environment Variables: MINI_APP_URL, BOT_TOKEN, ADMIN_IDS, SHEETS_WEBHOOK_URL, SHEETS_SECRET.
3. miniapp/config.js ichida Render API HTTPS URL'ini kiriting.
4. Serverless static hostni alohida bot loyihasiga deploy qiling; asosiy polling botni Serverless webhook'iga ko'chirmang.
5. Telegram Mini App URL'ini asosiy bot menyusiga o'rnating.
6. GitHub Actions testlari, Render health-check va Sheets /sheettest tekshirilmaguncha production mijozlariga e'lon qilmang.

### Keyingi migratsiya

api_server.py ichidagi Telegram initData tekshiruvi, buyurtma yaratish va Sheets sync keyinchalik tgcloud/endpoints/*.js va tgcloud/tasks/*.js modullariga ko'chirilishi mumkin. Ko'chirishda mavjud SQLite buyurtmalarini import qilish va update delivery uchun alohida reja talab qilinadi.
