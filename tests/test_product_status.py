"""Тести для статусів товару, ліміту 20 шт і звіту «Статистика».

Запуск:  python tests/test_product_status.py
(у проєкті немає pytest, тому тести написані на stdlib unittest)
"""
import os
import sys
import sqlite3
import tempfile
import shutil
import unittest
from datetime import datetime, timedelta

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

import db_shop as S  # noqa: E402


class TestStatusHelpers(unittest.TestCase):
    """Чисті функції: нормалізація статусу та перевірка «можна купити»."""

    def test_normalize_known_statuses(self):
        for st in ("in_stock", "out_of_stock", "promo", "in_progress"):
            self.assertEqual(S.normalize_status(st), st)

    def test_normalize_is_case_and_space_insensitive(self):
        self.assertEqual(S.normalize_status("  PROMO "), "promo")

    def test_normalize_unknown_falls_back_to_out_of_stock(self):
        # Безпечний варіант: невідомий статус не дає купити товар
        self.assertEqual(S.normalize_status("sold_out"), "out_of_stock")
        self.assertEqual(S.normalize_status(None), "out_of_stock")
        self.assertEqual(S.normalize_status(""), "out_of_stock")

    def test_is_buyable_only_for_in_stock_and_promo(self):
        self.assertTrue(S.is_buyable("in_stock"))
        self.assertTrue(S.is_buyable("promo"))
        self.assertFalse(S.is_buyable("out_of_stock"))
        self.assertFalse(S.is_buyable("in_progress"))

    def test_max_item_qty_is_20(self):
        self.assertEqual(S.MAX_ITEM_QTY, 20)


class TestProductStatusDb(unittest.TestCase):
    """Робота зі статусом у базі: міграція, фільтр вітрини, зміна статусу."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.tmp, "data"), exist_ok=True)
        self._orig_path = S.DB_PATH
        S.DB_PATH = os.path.join(self.tmp, "data", "shop.db")
        S.init_shop_db()
        S.init_orders_db()

    def tearDown(self):
        S.DB_PATH = self._orig_path
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_new_product_has_status(self):
        pid = S.add_product("Троянда", "Троянди", 100, "Опис", "", 5)
        prod = S.get_product(pid)
        self.assertEqual(prod["status"], "in_stock")
        # stock лишається в базі, але на вітрині його не показують (див. server.py)
        self.assertEqual(prod["stock"], 5)

    def test_add_product_with_each_status(self):
        for st in ("in_stock", "out_of_stock", "promo", "in_progress"):
            pid = S.add_product("Товар " + st, "Кат", 10, "", "", 1, status=st)
            self.assertEqual(S.get_product(pid)["status"], st)

    def test_showcase_returns_only_buyable(self):
        S.add_product("В наявності", "К", 10, "", "", 1, status="in_stock")
        S.add_product("Акція", "К", 10, "", "", 1, status="promo")
        S.add_product("Немає", "К", 10, "", "", 0, status="out_of_stock")
        S.add_product("Скоро", "К", 10, "", "", 0, status="in_progress")

        names = [p["name"] for p in S.get_all_products(only_in_stock=True)]
        self.assertEqual(sorted(names), ["Акція", "В наявності"])

        # Адмінка бачить усі товари
        self.assertEqual(len(S.get_all_products(only_in_stock=False)), 4)

    def test_update_product_status_syncs_in_stock(self):
        pid = S.add_product("Троянда", "К", 10, "", "", 3)
        self.assertTrue(S.update_product_status(pid, "out_of_stock"))
        prod = S.get_product(pid)
        self.assertEqual(prod["status"], "out_of_stock")
        # Стара колонка in_stock синхронізується для Telegram-бота
        self.assertFalse(prod["in_stock"])

        self.assertTrue(S.update_product_status(pid, "promo"))
        self.assertTrue(S.get_product(pid)["in_stock"])

    def test_update_product_status_rejects_unknown(self):
        pid = S.add_product("Троянда", "К", 10, "", "", 1)
        self.assertFalse(S.update_product_status(pid, "banana"))
        self.assertEqual(S.get_product(pid)["status"], "in_stock")

    def test_migration_adds_status_to_old_table(self):
        # Стара база без колонки status
        old_path = os.path.join(self.tmp, "old.db")
        conn = sqlite3.connect(old_path)
        conn.execute(
            "CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT, category TEXT, "
            "price REAL, description TEXT, image_url TEXT, in_stock INTEGER, stock INTEGER)"
        )
        conn.execute("INSERT INTO products (name, price, in_stock, stock) VALUES ('Стара', 10, 1, 4)")
        conn.execute("INSERT INTO products (name, price, in_stock, stock) VALUES ('Стара2', 10, 0, 0)")
        conn.commit()
        cur = conn.cursor()
        S._migrate_products(cur)
        conn.commit()

        cols = [r[1] for r in cur.execute("PRAGMA table_info(products)").fetchall()]
        self.assertIn("status", cols)

        # Старі записи отримують статус за значенням in_stock
        rows = dict(cur.execute("SELECT name, status FROM products").fetchall())
        conn.close()
        self.assertEqual(rows["Стара"], "in_stock")
        self.assertEqual(rows["Стара2"], "out_of_stock")


class TestSalesStats(unittest.TestCase):
    """Звіт «Статистика»: агрегація продажів за період."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.tmp, "data"), exist_ok=True)
        self._orig_path = S.DB_PATH
        S.DB_PATH = os.path.join(self.tmp, "data", "shop.db")
        S.init_shop_db()
        S.init_orders_db()

    def tearDown(self):
        S.DB_PATH = self._orig_path
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _order(self, items, total=None):
        total = total if total is not None else sum(i["price"] * i["count"] for i in items)
        return S.save_order(1, "tester", "текст", total, items=items)

    def test_stats_aggregates_by_product(self):
        self._order([
            {"product_id": 1, "name": "Троянда", "price": 100, "count": 2},
            {"product_id": 2, "name": "Півонія", "price": 50, "count": 3},
        ])
        self._order([
            {"product_id": 1, "name": "Троянда", "price": 100, "count": 1},
        ])

        stats = S.get_sales_stats()
        by_name = {r["name"]: r for r in stats["rows"]}

        self.assertEqual(by_name["Троянда"]["qty"], 3)
        self.assertEqual(by_name["Троянда"]["total"], 300)
        self.assertEqual(by_name["Півонія"]["qty"], 3)
        self.assertEqual(by_name["Півонія"]["total"], 150)

        self.assertEqual(stats["total_qty"], 6)
        self.assertEqual(stats["total_sum"], 450)
        self.assertEqual(stats["orders_count"], 2)

    def test_stats_sorted_by_total_desc(self):
        self._order([{"product_id": 1, "name": "Дешевий", "price": 10, "count": 1}])
        self._order([{"product_id": 2, "name": "Дорогий", "price": 500, "count": 1}])
        names = [r["name"] for r in S.get_sales_stats()["rows"]]
        self.assertEqual(names, ["Дорогий", "Дешевий"])

    def test_stats_empty_period(self):
        stats = S.get_sales_stats("2000-01-01", "2000-01-02")
        self.assertEqual(stats["rows"], [])
        self.assertEqual(stats["total_qty"], 0)
        self.assertEqual(stats["total_sum"], 0)
        self.assertEqual(stats["orders_count"], 0)

    def test_stats_period_excludes_old_orders(self):
        order_id = self._order([{"product_id": 1, "name": "Стара", "price": 10, "count": 1}])
        # Переносимо замовлення в минуле (поза періодом)
        old = (datetime.now() - timedelta(days=90)).strftime("%Y-%m-%d %H:%M:%S")
        conn = sqlite3.connect(S.DB_PATH)
        conn.execute("UPDATE orders SET created_at = ? WHERE id = ?", (old, order_id))
        conn.execute("UPDATE order_items SET created_at = ? WHERE order_id = ?", (old, order_id))
        conn.commit()
        conn.close()

        today = datetime.now().strftime("%Y-%m-%d")
        stats = S.get_sales_stats(today, today)
        self.assertEqual(stats["rows"], [])

        # А за широкий період — знаходиться
        wide = S.get_sales_stats("2000-01-01", today)
        self.assertEqual(wide["rows"][0]["name"], "Стара")

    def test_stats_ignores_zero_qty_items(self):
        self._order([{"product_id": 1, "name": "Нуль", "price": 10, "count": 0}])
        self.assertEqual(S.get_sales_stats()["rows"], [])

    def test_period_bounds_defaults_to_30_days(self):
        start, end = S._period_bounds(None, None)
        start_dt = datetime.strptime(start, "%Y-%m-%d %H:%M:%S")
        end_dt = datetime.strptime(end, "%Y-%m-%d %H:%M:%S")
        self.assertAlmostEqual((end_dt - start_dt).days, 30, delta=1)

    def test_period_bounds_invalid_date_falls_back(self):
        # Сміття замість дати не має ламати звіт
        start, end = S._period_bounds("не-дата", "теж-не-дата")
        self.assertRegex(start, r"^\d{4}-\d{2}-\d{2} ")
        self.assertRegex(end, r"^\d{4}-\d{2}-\d{2} ")


if __name__ == "__main__":
    unittest.main(verbosity=2)
