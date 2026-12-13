import os
import tempfile
import unittest

import config
import db


class DatabaseSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.old_path = config.DB_PATH
        config.DB_PATH = os.path.join(self.temp_dir.name, "test.db")
        db.init()

    def tearDown(self):
        config.DB_PATH = self.old_path
        self.temp_dir.cleanup()

    def order(self):
        return {
            "user_id": 12345,
            "service": "tashqi",
            "car": "sedan",
            "date": "2030-01-02",
            "time": "10:00",
            "address": "Test manzil",
            "phone": "+998901234567",
            "price": 35000,
            "discount": 0,
        }

    def test_slot_capacity_is_enforced(self):
        self.assertIsNotNone(db.add_order_if_slot_available(self.order(), 1))
        self.assertIsNone(db.add_order_if_slot_available(self.order(), 1))

    def test_status_transition_requires_expected_state(self):
        order_id = db.add_order_if_slot_available(self.order(), 2)
        self.assertTrue(db.transition_status(order_id, ("new",), "confirmed"))
        self.assertFalse(db.transition_status(order_id, ("new",), "cancelled"))
        self.assertEqual(db.get_order(order_id)["status"], "confirmed")


if __name__ == "__main__":
    unittest.main()
