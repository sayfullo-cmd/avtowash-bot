"""Qora quti testlari: telefon, manzil, sana va baho kiritilishi."""
from datetime import timedelta

import bot
import db
import sheets
from tests.helpers import BazaTest, soxta


class Telefon(BazaTest):
    async def kirit(self, text):
        u, c = soxta(text)
        c.user_data = {"order": {"user_id": 1, "service": "tashqi", "car": "sedan",
                                 "date": db.now().date().isoformat(), "time": "18:00", "address": "Chilonzor 5"}}
        return await bot.got_phone(u, c)

    async def holat(self, text, qabul):
        self.assertEqual(await self.kirit(text), bot.CONFIRM if qabul else bot.PHONE)

    async def test_tc01_8_raqam(self):
        await self.holat("12345678", False)

    async def test_tc02_9_raqam(self):
        await self.holat("901234567", True)

    async def test_tc03_12_raqam(self):
        await self.holat("+998901234567", True)

    async def test_tc04_15_raqam(self):
        await self.holat("123456789012345", True)

    async def test_tc05_16_raqam(self):
        await self.holat("1234567890123456", False)

    async def test_tc06_harf(self):
        await self.holat("salom12345", False)

    async def test_tc07_chiziqchalar(self):
        await self.holat("1--------", False)

    async def test_tc08_boshliqlar(self):
        await self.holat("1        2", False)


class Manzil(BazaTest):
    async def kirit(self, text):
        u, c = soxta(text)
        c.user_data = {"order": {"user_id": 1}}
        return await bot.got_location(u, c)

    async def test_tc09_4_belgi(self):
        self.assertEqual(await self.kirit("abcd"), bot.LOCATION)

    async def test_tc10_5_belgi(self):
        self.assertEqual(await self.kirit("abcde"), bot.PHONE)

    async def test_tc11_4000_belgi(self):
        self.assertEqual(await self.kirit("a" * 4000), bot.LOCATION)


class Xavfsizlik(BazaTest):
    async def test_tc12_otgan_sana(self):
        kecha = (db.now().date() - timedelta(days=1)).isoformat()
        u, c = soxta(data=f"day:{kecha}")
        c.user_data = {"order": {"user_id": 1}}
        self.assertEqual(await bot.pick_day(u, c), bot.DAY)

    async def test_tc13_baho_999(self):
        oid = db.add_order({"user_id": 1, "service": "tashqi", "car": "sedan", "date": "2026-01-01",
                            "time": "10:00", "address": "x", "phone": "+998901234567", "price": 1})
        db.set_status(oid, "done")
        u, c = soxta(data=f"rate:{oid}:999")
        await bot.rate_order(u, c)
        self.assertIsNone(db.get_order(oid)["rating"])

    async def test_tc14_formula(self):
        row = sheets.build_row({"id": 1, "service": "tashqi", "car": "sedan", "date": "d", "time": "t",
                                "address": "=1+1", "price": 1}, {"name": "=2+2"})
        self.assertFalse(row[9].startswith("="))
        self.assertFalse(row[2].startswith("="))
