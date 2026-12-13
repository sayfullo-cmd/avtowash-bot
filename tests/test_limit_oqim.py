from unittest.mock import patch

import bot
import config
import db
from tests.helpers import BazaTest, soxta


class TortinchiBuyurtma(BazaTest):
    async def test_tc15_tortinchi_rad_etiladi(self):
        o = {"user_id": 1, "service": "tashqi", "car": "sedan", "date": "2099-01-01",
             "time": "10:00", "address": "Chilonzor 5", "phone": "+998901234567", "price": 1}
        for i in range(3):
            db.add_order(dict(o, time=f"1{i}:00"))
        u, c = soxta(data="confirm")
        c.user_data = {"order": dict(o, time="15:00")}
        with patch.object(config, "ADMIN_IDS", []):
            await bot.confirm_order(u, c)
        self.assertEqual(db.active_orders(1), 3)
