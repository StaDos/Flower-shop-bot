"""Тести для категорій (папок) і мультивибору кольорів товарів.

Запуск:  python tests/test_catalog_colors.py
(у проєкті немає pytest, тому тести написані на stdlib unittest)
"""
import os
import sys
import sqlite3
import tempfile
import shutil
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "aiogram_bot"))

import utils.colors as C  # noqa: E402
import utils.db as DB  # noqa: E402


class TestColors(unittest.TestCase):
    """Довідник кольорів: зберігання, показ, розпізнавання в тексті."""

    def test_join_colors_dedup_and_normalize(self):
        # "розовый" має стати "рожевий", дублі прибираються
        self.assertEqual(C.join_colors(["Рожевий", "розовый", "білий"]), "рожевий,білий")

    def test_parse_colors(self):
        self.assertEqual(C.parse_colors("білий, мікс"), ["білий", "мікс"])
        self.assertEqual(C.parse_colors(None), [])
        self.assertEqual(C.parse_colors(""), [])

    def test_format_colors_has_emoji(self):
        self.assertIn("🌸", C.format_colors("рожевий"))
        self.assertEqual(C.format_colors(""), "")

    def test_detect_colors_inflected_forms(self):
        # Клієнт пише у відмінках — маємо все одно знайти колір
        self.assertEqual(C.detect_colors_in_text("є рожеві хризантеми?"), ["рожевий"])
        self.assertEqual(C.detect_colors_in_text("хочу білих троянд"), ["білий"])
        self.assertEqual(C.detect_colors_in_text("жовті є?"), ["жовтий"])
        self.assertEqual(C.detect_colors_in_text("червоних і синіх"), ["червоний", "синій"])

    def test_detect_colors_synonyms(self):
        self.assertEqual(C.detect_colors_in_text("розовый есть?"), ["рожевий"])
        self.assertEqual(C.detect_colors_in_text("purple please"), ["фіолетовий"])

    def test_detect_colors_no_false_positive(self):
        self.assertEqual(C.detect_colors_in_text("просто питання без кольору"), [])


class TestProductDb(unittest.TestCase):
    """Товари: категорія як текстове поле + кольори рядком."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.tmp, "data"), exist_ok=True)
        self._orig_dir = DB.DB_DIR
        DB.DB_DIR = os.path.join(self.tmp, "data")
        DB.init_db()

    def tearDown(self):
        DB.DB_DIR = self._orig_dir
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_add_product_with_category_and_colors(self):
        pid = DB.add_product("Айстра", "Айстра", 120.0, "Опис", "", 5, "рожевий,білий")
        prod = next(p for p in DB.get_all_products() if p["id"] == pid)
        self.assertEqual(prod["category"], "Айстра")
        self.assertEqual(prod["colors"], "рожевий,білий")

    def test_get_categories_returns_unique_non_empty(self):
        DB.add_product("A", "Айстра", 10, "", "", 1, "")
        DB.add_product("B", "Айстра", 10, "", "", 1, "")
        DB.add_product("C", "Овочі", 10, "", "", 1, "")
        DB.add_product("D", "", 10, "", "", 1, "")
        self.assertEqual(DB.get_categories(), ["Айстра", "Овочі"])

    def test_update_product_colors(self):
        pid = DB.add_product("A", "Айстра", 10, "", "", 1, "рожевий")
        DB.update_product_colors(pid, "жовтий")
        prod = next(p for p in DB.get_all_products() if p["id"] == pid)
        self.assertEqual(prod["colors"], "жовтий")

    def test_get_products_by_color(self):
        DB.add_product("Рожева", "Айстра", 10, "", "", 1, "рожевий,білий")
        DB.add_product("Жовта", "Айстра", 10, "", "", 1, "жовтий")
        names = [p["name"] for p in DB.get_products_by_color("рожевий")]
        self.assertEqual(names, ["Рожева"])

    def test_migration_adds_colors_to_old_table(self):
        # Імітуємо стару базу без колонки colors
        old_path = os.path.join(self.tmp, "old.db")
        conn = sqlite3.connect(old_path)
        conn.execute(
            "CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT, category TEXT, "
            "price REAL, description TEXT, image_url TEXT, in_stock INTEGER, stock INTEGER)"
        )
        conn.commit()
        cur = conn.cursor()
        DB._migrate_products(cur)
        conn.commit()
        cols = [r[1] for r in cur.execute("PRAGMA table_info(products)").fetchall()]
        conn.close()
        self.assertIn("colors", cols)


if __name__ == "__main__":
    unittest.main(verbosity=2)
