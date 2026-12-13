"""Oq quti testlari: core_bridge.calc_price va free_slots (C va Python tarmoqlari)."""
import unittest
from unittest import mock

import core_bridge


class Narx(unittest.TestCase):
    def check(self):
        p = core_bridge.calc_price
        self.assertEqual(p(35000, 0, 0, 0, 10), 35000)      # oddiy buyurtma
        self.assertEqual(p(35000, 10000, 1, 0, 10), 40500)  # birinchi buyurtma
        self.assertEqual(p(200000, 0, 1, 1, 10), 200000)    # obunaga chegirma yo'q
        self.assertEqual(p(-5, 0, 0, 0, 0), 0)              # manfiy narx
        self.assertEqual(p(1000, 0, 1, 0, -10), 1000)       # manfiy foiz
        self.assertEqual(p(1000, 0, 1, 0, 150), 0)          # foiz > 100

    def test_c(self):
        if not core_bridge.using_c():
            self.skipTest("C kutubxona yo'q")
        self.check()

    def test_python(self):
        with mock.patch.object(core_bridge, "_lib", None):
            self.check()


class Vaqtlar(unittest.TestCase):
    def check(self):
        f = core_bridge.free_slots
        m = [540, 600, 660]
        self.assertEqual(f([0, 0, 0], m, 2, False, 1000, 60), [0, 1, 2])  # boshqa kun
        self.assertEqual(f([0, 0, 0], m, 2, True, 540, 60), [1, 2])       # chegara: 600 = 540+60
        self.assertEqual(f([2, 1, 3], m, 2, False, 0, 60), [1])           # band vaqtlar

    def test_c(self):
        if not core_bridge.using_c():
            self.skipTest("C kutubxona yo'q")
        self.check()

    def test_python(self):
        with mock.patch.object(core_bridge, "_lib", None):
            self.check()
