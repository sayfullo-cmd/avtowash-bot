import db
from tests.helpers import BazaTest


class Limit(BazaTest):
    async def test_faol_buyurtmalar_soni(self):
        o = {"user_id": 1, "service": "tashqi", "car": "sedan", "date": "2099-01-01",
             "time": "10:00", "address": "x", "phone": "+998901234567", "price": 1}
        ids = [db.add_order(o) for _ in range(3)]
        db.set_status(ids[0], "cancelled")
        self.assertEqual(db.active_orders(1), 2)
