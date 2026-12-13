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

## Budget hosting tamoyili
Dastlab mavjud arzon hosting va SQLite bilan ishlash mumkin, lekin SQLite fayli doimiy diskda bo'lishi shart. Agar hosting doimiy disk bermasa, production buyurtmalarini faqat Google Sheets'ga tayanib qoldirmaslik kerak; boshqariladigan PostgreSQL'ga o'tish rejalashtiriladi. Narx va limitlar deploy vaqtida qayta tekshiriladi.
