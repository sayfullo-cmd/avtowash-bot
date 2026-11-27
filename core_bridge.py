"""core.c (C tili) ni Python'dan chaqirish.

Tartib:
  1) tayyor libcore.so bo'lsa — uni yuklaydi;
  2) yo'q bo'lsa — gcc bilan o'zi kompilyatsiya qilishga urinadi;
  3) ikkalasi ham bo'lmasa — xuddi shu mantiqdagi Python zaxira kodi ishlaydi (bot to'xtamaydi).
"""
import ctypes
import logging
import os
import subprocess
import sys
import tempfile

log = logging.getLogger("avtowash.core")

_HERE = os.path.dirname(os.path.abspath(__file__))
_SRC = os.path.join(_HERE, "core.c")
_EXT = ".dll" if sys.platform.startswith("win") else (".dylib" if sys.platform == "darwin" else ".so")
_lib = None


def _try_load(path: str):
    lib = ctypes.CDLL(path)
    lib.calc_price.argtypes = [ctypes.c_int] * 5
    lib.calc_price.restype = ctypes.c_int
    lib.free_slots.argtypes = [
        ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int), ctypes.c_int,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_int),
    ]
    lib.free_slots.restype = ctypes.c_int
    return lib


def _compile(out_path: str) -> bool:
    cmd = ["gcc", "-shared", "-fPIC", "-O2", "-o", out_path, _SRC]
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=60)
        return True
    except (OSError, subprocess.SubprocessError) as e:
        log.warning("C kompilyatsiya bo'lmadi: %s", e)
        return False


def _init() -> None:
    global _lib
    candidates = [os.path.join(_HERE, "libcore" + _EXT), os.path.join(_HERE, "core" + _EXT)]
    for path in candidates:
        if os.path.exists(path):
            try:
                _lib = _try_load(path)
                log.info("C kutubxona yuklandi: %s", path)
                return
            except OSError as e:
                log.warning("C kutubxonani yuklab bo'lmadi (%s): %s", path, e)
    if os.path.exists(_SRC):
        for folder in (_HERE, tempfile.gettempdir()):
            out = os.path.join(folder, "libcore" + _EXT)
            if _compile(out):
                try:
                    _lib = _try_load(out)
                    log.info("C kutubxona kompilyatsiya qilindi va yuklandi: %s", out)
                    return
                except OSError as e:
                    log.warning("Kompilyatsiya qilingan kutubxonani yuklab bo'lmadi: %s", e)
    log.warning("C kutubxona ishlamadi — Python zaxira kodi ishlatiladi")


_init()


def using_c() -> bool:
    return _lib is not None


# ---------------------------------------------------------------- narx
def calc_price(base: int, car_extra: int, is_first: int, is_subscription: int, discount_pct: int) -> int:
    if _lib is not None:
        return int(_lib.calc_price(int(base), int(car_extra), int(is_first), int(is_subscription), int(discount_pct)))
    # Python zaxira (core.c bilan bir xil mantiq)
    price = max(0, base + car_extra)
    discount_pct = max(0, min(100, discount_pct))
    if is_first and not is_subscription and discount_pct > 0:
        price = (price * (100 - discount_pct) + 50) // 100
    return int(price)


# ---------------------------------------------------------------- bo'sh vaqtlar
def free_slots(booked: list[int], slot_minutes: list[int], max_per_slot: int,
               is_today: bool, now_minutes: int, lead_minutes: int) -> list[int]:
    """Bo'sh vaqtlarning indekslarini qaytaradi."""
    n = len(slot_minutes)
    if _lib is not None:
        arr_t = ctypes.c_int * n
        out = arr_t()
        cnt = _lib.free_slots(arr_t(*booked), arr_t(*slot_minutes), n, int(max_per_slot),
                              int(is_today), int(now_minutes), int(lead_minutes), out)
        return [out[i] for i in range(cnt)]
    result = []
    for i in range(n):
        if is_today and slot_minutes[i] < now_minutes + lead_minutes:
            continue
        if booked[i] >= max_per_slot:
            continue
        result.append(i)
    return result
