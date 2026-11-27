"""Тести для підготовки до деплою на сервер.

Перевіряємо дві речі:
  1. db_shop.DB_PATH не залежить від робочої директорії процесу
     (systemd/cron/Docker можуть запускати з будь-якої папки).
  2. Товар, доданий через бота (aiogram_bot/utils/db.add_product),
     отримує коректний status і тому доступний на вітрині.

Запуск:  python -m pytest tests/test_deploy_paths.py -q
"""
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, "aiogram_bot"))

import db_shop as S  # noqa: E402
import utils.db as BOT_DB  # noqa: E402


class TestDbPathIndependentOfCwd(unittest.TestCase):
    """DB_PATH має вказувати на <проєкт>/data/shop.db незалежно від cwd."""

    def test_db_path_is_absolute_and_inside_project(self):
        self.assertTrue(os.path.isabs(S.DB_PATH), "DB_PATH має бути абсолютним")
        expected = os.path.join(BASE, "data", "shop.db")
        self.assertEqual(os.path.normpath(S.DB_PATH), os.path.normpath(expected))

    def test_db_path_does_not_change_with_cwd(self):
        original_cwd = os.getcwd()
        tmp = tempfile.mkdtemp()
        try:
            os.chdir(tmp)
            # Перезавантажуємо модуль, щоб шлях обчислився заново
            import importlib
            reloaded = importlib.reload(S)
            self.assertEqual(
                os.path.normpath(reloaded.DB_PATH),
                os.path.normpath(os.path.join(BASE, "data", "shop.db")),
            )
        finally:
            os.chdir(original_cwd)
            shutil.rmtree(tmp, ignore_errors=True)
            import importlib
            importlib.reload(S)

    def test_connect_creates_missing_data_dir(self):
        """Після деплою папки data/ може не бути — _connect має її створити."""
        tmp = tempfile.mkdtemp()
        original = S.DB_PATH
        try:
            S.DB_PATH = os.path.join(tmp, "nested", "data", "shop.db")
            S.init_shop_db()
            self.assertTrue(os.path.exists(S.DB_PATH))
        finally:
            S.DB_PATH = original
            shutil.rmtree(tmp, ignore_errors=True)


class TestBotAddProductStatus(unittest.TestCase):
    """Товар з бота має status, інакше сайт вважає його недоступним."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.data_dir = os.path.join(self.tmp, "data")
        os.makedirs(self.data_dir, exist_ok=True)
        self._orig_dir = BOT_DB.DB_DIR
        BOT_DB.DB_DIR = self.data_dir
        BOT_DB.init_db()

    def tearDown(self):
        BOT_DB.DB_DIR = self._orig_dir
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _status_of(self, product_id):
        conn = sqlite3.connect(os.path.join(self.data_dir, "shop.db"))
        try:
            row = conn.execute(
                "SELECT status FROM products WHERE id = ?", (product_id,)
            ).fetchone()
        finally:
            conn.close()
        return row[0] if row else None

    def test_product_with_stock_is_in_stock(self):
        pid = BOT_DB.add_product("Троянда", "Троянди", 100, "Опис", "", 5)
        self.assertEqual(self._status_of(pid), "in_stock")

    def test_product_without_stock_is_out_of_stock(self):
        pid = BOT_DB.add_product("Півонія", "Півонії", 100, "Опис", "", 0)
        self.assertEqual(self._status_of(pid), "out_of_stock")

    def test_status_is_buyable_by_shop_module(self):
        """db_shop (сайт) має бачити товар з бота як доступний."""
        pid = BOT_DB.add_product("Айстра", "Айстри", 50, "", "", 3)
        original = S.DB_PATH
        try:
            S.DB_PATH = os.path.join(self.data_dir, "shop.db")
            product = S.get_product(pid)
            self.assertIsNotNone(product)
            self.assertTrue(S.is_buyable(product["status"]))
            ids = [p["id"] for p in S.get_all_products(only_in_stock=True)]
            self.assertIn(pid, ids)
        finally:
            S.DB_PATH = original

    def test_migration_adds_status_to_old_table(self):
        """Стара база без status отримує колонку з DEFAULT 'in_stock'."""
        old_path = os.path.join(self.tmp, "old.db")
        conn = sqlite3.connect(old_path)
        conn.execute(
            "CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT, category TEXT, "
            "price REAL, description TEXT, image_url TEXT, in_stock INTEGER, stock INTEGER)"
        )
        conn.commit()
        cur = conn.cursor()
        BOT_DB._migrate_products(cur)
        conn.commit()
        cols = [r[1] for r in cur.execute("PRAGMA table_info(products)").fetchall()]
        conn.close()
        self.assertIn("status", cols)


if __name__ == "__main__":
    unittest.main(verbosity=2)
