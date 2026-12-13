import hashlib
import hmac
import json
import unittest
from urllib.parse import urlencode

import api_server
import config
import db


class TelegramInitDataTests(unittest.TestCase):
    def setUp(self):
        self.old_token = config.BOT_TOKEN
        config.BOT_TOKEN = "123456:unit-test-token"

    def tearDown(self):
        config.BOT_TOKEN = self.old_token

    def signed_init_data(self):
        values = {
            "auth_date": str(int(db.now().timestamp())),
            "user": json.dumps({"id": 987654321, "first_name": "Test"}, separators=(",", ":")),
        }
        check_string = "\n".join(f"{key}={value}" for key, value in sorted(values.items()))
        secret_key = hmac.new(config.BOT_TOKEN.encode(), b"WebAppData", hashlib.sha256).digest()
        values["hash"] = hmac.new(secret_key, check_string.encode(), hashlib.sha256).hexdigest()
        return urlencode(values)

    def test_valid_init_data_returns_telegram_user(self):
        self.assertEqual(
            api_server.verify_init_data(self.signed_init_data()),
            {"id": 987654321, "first_name": "Test"},
        )

    def test_duplicate_query_parameters_are_rejected(self):
        self.assertIsNone(api_server.verify_init_data(self.signed_init_data() + "&auth_date=1"))

    def test_invalid_signature_is_rejected(self):
        self.assertIsNone(api_server.verify_init_data(self.signed_init_data().replace("hash=", "hash=bad")))


if __name__ == "__main__":
    unittest.main()
