/*
 * AvtoWash — hisob-kitob yadrosi (C tilida)
 *
 * Bu fayl ikkita funksiyani o'z ichiga oladi:
 *   1) calc_price()  — buyurtma narxini hisoblash (chegirma qoidalari bilan)
 *   2) free_slots()  — bo'sh vaqtlarni aniqlash (band, o'tib ketgan va kech qolgan vaqtlarni olib tashlaydi)
 *
 * Kompilyatsiya (Linux/Mac):   gcc -shared -fPIC -O2 -o libcore.so core.c
 * Kompilyatsiya (Windows):     gcc -shared -O2 -o core.dll core.c
 * Konsolda sinash:             gcc -O2 -o demo demo.c && ./demo
 *
 * Bot (Python) bu funksiyalarni ctypes orqali chaqiradi (core_bridge.py).
 */

/*
 * Buyurtma narxi (so'mda).
 *
 *   base_price        — xizmatning asosiy narxi
 *   car_extra         — avtomobil turiga qo'shimcha to'lov (sedan 0, krossover, jip ...)
 *   is_first_order    — 1: mijozning birinchi buyurtmasi, 0: yo'q
 *   is_subscription   — 1: oylik obuna (obunaga chegirma qo'llanmaydi), 0: oddiy xizmat
 *   discount_percent  — birinchi buyurtma chegirmasi (foizda)
 *
 * Natija: yakuniy narx (butun so'm, eng yaqin songa yaxlitlangan).
 */
int calc_price(int base_price, int car_extra, int is_first_order,
               int is_subscription, int discount_percent)
{
    long price = (long)base_price + (long)car_extra;

    if (price < 0)
        price = 0;
    if (discount_percent < 0)
        discount_percent = 0;
    if (discount_percent > 100)
        discount_percent = 100;

    if (is_first_order && !is_subscription && discount_percent > 0)
        price = (price * (100 - discount_percent) + 50) / 100;

    return (int)price;
}

/*
 * Bo'sh vaqtlarni aniqlash.
 *
 *   booked[i]        — i-vaqtga allaqachon nechta buyurtma bor
 *   slot_minutes[i]  — i-vaqt kun boshidan necha daqiqada (09:00 -> 540)
 *   n                — vaqtlar soni
 *   max_per_slot     — bir vaqtga ko'pi bilan nechta buyurtma sig'adi
 *   is_today         — 1: tanlangan kun bugun (o'tib ketgan vaqtlar chiqarib tashlanadi)
 *   now_minutes      — hozirgi vaqt (kun boshidan daqiqada)
 *   lead_minutes     — kamida necha daqiqa oldin buyurtma berish kerak
 *   out_idx          — bo'sh vaqtlarning indekslari shu massivga yoziladi (hajmi kamida n)
 *
 * Natija: bo'sh vaqtlar soni.
 */
int free_slots(const int *booked, const int *slot_minutes, int n,
               int max_per_slot, int is_today, int now_minutes,
               int lead_minutes, int *out_idx)
{
    int count = 0;
    int i;

    for (i = 0; i < n; i++) {
        if (is_today && slot_minutes[i] < now_minutes + lead_minutes)
            continue;                       /* vaqt o'tib ketgan yoki juda yaqin */
        if (booked[i] >= max_per_slot)
            continue;                       /* vaqt band */
        out_idx[count++] = i;
    }
    return count;
}
