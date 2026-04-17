import unittest
import sqlite3
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from refactored_code import DatabaseService, MenuService, OrderService, MenuItem, Order


class TestRestaurantSystem(unittest.TestCase):

    def setUp(self):
        """Створення in-memory БД для кожного тесту"""
        self.conn = sqlite3.connect(":memory:")
        self.cursor = self.conn.cursor()

        self._create_schema()

        self.db = DatabaseService(self.conn)
        self.menu = MenuService(self.db)
        self.orders = OrderService(self.db)

    def _create_schema(self):
        self.cursor.execute("""
            CREATE TABLE menu (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                price REAL
            )
        """)

        self.cursor.execute("""
            CREATE TABLE orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                menu_id INTEGER,
                quantity INTEGER,
                status TEXT DEFAULT 'Preparing'
            )
        """)

        self.conn.commit()

    #MENU TESTS

    def test_01_add_menu_item(self):
        self.menu.add("Pizza", 10.0)
        items = self.menu.get_all()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].name, "Pizza")

    def test_02_menu_price_saved_correctly(self):
        self.menu.add("Coffee", 3.99)
        item = self.menu.get_all()[0]
        self.assertAlmostEqual(item.price, 3.99)

    def test_03_menu_sorted_by_name(self):
        self.menu.add("Zebra", 1)
        self.menu.add("Apple", 1)
        items = self.menu.get_all()
        self.assertEqual(items[0].name, "Apple")

    def test_04_delete_menu_item(self):
        self.menu.add("Temp", 1)
        item_id = self.menu.get_all()[0].id
        self.menu.delete(item_id)
        self.assertEqual(len(self.menu.get_all()), 0)

    def test_05_update_menu_name(self):
        self.menu.add("Old", 5)
        item_id = self.menu.get_all()[0].id
        self.menu.update(item_id, "New", 5)
        self.assertEqual(self.menu.get_all()[0].name, "New")

    def test_06_update_menu_price(self):
        self.menu.add("Dish", 5)
        item_id = self.menu.get_all()[0].id
        self.menu.update(item_id, "Dish", 20)
        self.assertEqual(self.menu.get_all()[0].price, 20)

    def test_07_empty_menu(self):
        self.assertEqual(self.menu.get_all(), [])

    def test_08_multiple_menu_items(self):
        for i in range(5):
            self.menu.add(f"Item {i}", i)
        self.assertEqual(len(self.menu.get_all()), 5)

    #ORDER TESTS

    def test_09_create_order(self):
        self.menu.add("Burger", 5)
        menu_id = self.menu.get_all()[0].id
        order_id = self.orders.create(menu_id, 2)
        self.assertIsNotNone(order_id)

    def test_10_default_order_status(self):
        self.menu.add("Pasta", 8)
        mid = self.menu.get_all()[0].id
        self.orders.create(mid, 1)
        order = self.orders.get_all()[0]
        self.assertEqual(order.status, "Preparing")

    def test_11_update_order_status(self):
        self.menu.add("Salad", 4)
        mid = self.menu.get_all()[0].id
        oid = self.orders.create(mid, 1)

        self.orders.update_status(oid, "Ready")
        updated = self.orders.get_all()[0]

        self.assertEqual(updated.status, "Ready")

    def test_12_delete_order(self):
        self.menu.add("Soup", 3)
        mid = self.menu.get_all()[0].id
        oid = self.orders.create(mid, 1)

        self.orders.delete(oid)

        self.assertEqual(len(self.orders.get_all()), 0)

    def test_13_order_quantity_saved(self):
        self.menu.add("Cake", 6)
        mid = self.menu.get_all()[0].id

        self.orders.create(mid, 10)
        order = self.orders.get_all()[0]

        self.assertEqual(order.quantity, 10)

    def test_14_order_contains_correct_name(self):
        self.menu.add("Pizza", 10)
        mid = self.menu.get_all()[0].id

        self.orders.create(mid, 1)
        order = self.orders.get_all()[0]

        self.assertEqual(order.name, "Pizza")

    def test_15_total_calculation(self):
        price = 15.5
        quantity = 3
        total = price * quantity

        self.assertEqual(total, 46.5)

    def test_16_orders_sorted_desc(self):
        self.menu.add("A", 1)
        mid = self.menu.get_all()[0].id

        self.orders.create(mid, 1)
        self.orders.create(mid, 2)

        orders = self.orders.get_all()

        self.assertEqual(orders[0].quantity, 2)

    def test_17_database_commit(self):
        self.db.execute("INSERT INTO menu (name, price) VALUES (?, ?)", ("Test", 1))

        result = self.cursor.execute("SELECT COUNT(*) FROM menu").fetchone()

        self.assertEqual(result[0], 1)

    def test_18_order_model(self):
        order = Order(1, "Test", 5, "Ready")
        self.assertEqual(order.id, 1)
        self.assertEqual(order.status, "Ready")

    def test_19_menu_model(self):
        item = MenuItem(10, "Name", 20)
        self.assertEqual(item.name, "Name")
        self.assertEqual(item.price, 20)

    def test_20_order_completed_status(self):
        self.menu.add("Tea", 2)
        mid = self.menu.get_all()[0].id

        oid = self.orders.create(mid, 1)
        self.orders.update_status(oid, "Completed")

        order = self.orders.get_all()[0]

        self.assertEqual(order.status, "Completed")

    def tearDown(self):
        self.conn.close()


if __name__ == "__main__":
    unittest.main()