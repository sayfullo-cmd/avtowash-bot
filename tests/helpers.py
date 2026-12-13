"""Testlar uchun vaqtinchalik baza va soxta Telegram obyektlari."""
import os
import tempfile
import unittest
from unittest.mock import AsyncMock, MagicMock

import config
import db


class BazaTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.old, config.DB_PATH = config.DB_PATH, self.path
        db.init()

    def tearDown(self):
        config.DB_PATH = self.old
        os.remove(self.path)


def soxta(text=None, data=None, uid=1):
    update, ctx = MagicMock(), MagicMock()
    user = update.effective_user
    user.id, user.full_name, user.username, user.first_name = uid, "Ali", "ali", "Ali"
    msg = update.effective_message
    msg.text, msg.contact, msg.location = text, None, None
    msg.reply_text = AsyncMock()
    update.effective_chat.send_message = AsyncMock()
    if data is None:
        update.callback_query = None
    else:
        q = update.callback_query
        q.data, q.from_user.id = data, uid
        q.answer = AsyncMock()
        q.edit_message_text = AsyncMock()
        q.message.delete = AsyncMock()
        q.message.reply_text = AsyncMock()
        q.message.chat.send_message = AsyncMock()
    ctx.user_data = {}
    ctx.bot.send_message = AsyncMock()
    ctx.bot.send_location = AsyncMock()
    ctx.application.create_task = lambda coro: coro.close()
    return update, ctx
