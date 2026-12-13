"""Integratsion testlar: buyurtma oqimi, menyu va admin paneli."""
from unittest.mock import patch

import bot
import config
import db
from tests.helpers import BazaTest, soxta


class Oqim(BazaTest):
    async def test_toliq_buyurtma_va_admin(self):
        u, c = soxta("/order")
        self.assertEqual(await bot.start_order(u, c), bot.SERVICE)
        today = db.now().date()
        for data, fn, state in [("svc:tashqi", bot.pick_service, bot.CAR), ("car:jip", bot.pick_car, bot.DAY)]:
            q = soxta(data=data)[0]
            self.assertEqual(await fn(q, c), state)
        kun = (today.toordinal() + 1)
        ertaga = today.fromordinal(kun).isoformat()
        self.assertEqual(await bot.pick_day(soxta(data=f"day:{ertaga}")[0], c), bot.TIME)
        self.assertEqual(await bot.pick_time(soxta(data="time:10:00")[0], c), bot.LOCATION)
        self.assertEqual(await bot.got_location(soxta("Chilonzor 5-uy")[0], c), bot.PHONE)
        self.assertEqual(await bot.got_phone(soxta("901234567")[0], c), bot.CONFIRM)
        with patch.object(config, "ADMIN_IDS", [99]):
            await bot.confirm_order(soxta(data="confirm")[0], c)
        order = db.user_orders(1)[0]
        self.assertEqual((order["status"], order["price"]), ("new", 49500))

        with patch.object(config, "ADMIN_IDS", [99]):
            for action in ("ok", "done"):
                await bot.admin_order_cb(*soxta(data=f"adm:{action}:{order['id']}", uid=99))
            await bot.rate_order(*soxta(data=f"rate:{order['id']}:5"))
            for what in ("new", "confirmed", "today", "stats"):
                await bot.admin_panel_cb(*soxta(data=f"admp:{what}", uid=99))
            await bot.cmd_admin(*soxta("/admin", uid=99))
            await bot.cmd_broadcast(*soxta("/broadcast salom", uid=99))
        self.assertEqual(db.get_order(order["id"])["rating"], 5)

    async def test_begona_admin_bola_olmaydi(self):
        u, c = soxta(data="adm:ok:1", uid=5)
        await bot.admin_order_cb(u, c)
        u.callback_query.answer.assert_awaited_with("Ruxsat yo'q", show_alert=True)

    async def test_menyu_va_bekor(self):
        for fn in (bot.cmd_start, bot.cmd_id, bot.show_prices, bot.show_about,
                   bot.show_contact, bot.show_my_orders):
            await fn(*soxta("x"))
        await bot.cancel(*soxta(data="cancel"))
        oid = db.add_order({"user_id": 1, "service": "tashqi", "car": "sedan", "date": "2099-01-01",
                            "time": "10:00", "address": "x", "phone": "+998901234567", "price": 1})
        await bot.show_my_orders(*soxta("x"))
        await bot.user_cancel_order(*soxta(data=f"usr:cancel:{oid}"))
        self.assertEqual(db.get_order(oid)["status"], "cancelled")
