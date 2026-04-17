import unittest
import sqlite3
import os
import csv
import tempfile
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from refactored_code import (
    MenuItem, Order, InventoryItem, Employee, Reservation,
    ValidationError, DatabaseConnection, DatabaseConnectionError,
    MenuRepository, OrderRepository, InventoryRepository, 
    EmployeeRepository, ReservationRepository, RestaurantService
)

class TestModels(unittest.TestCase):
    """Група 1: Тестування доменних моделей та валідації (8 тестів)"""
    
    def test_01_menu_item_valid_creation(self):
        item = MenuItem(id=1, name="Pizza", price=12.5, category="Main")
        self.assertEqual(item.name, "Pizza")
        self.assertEqual(item.price, 12.5)

    def test_02_menu_item_invalid_price(self):
        with self.assertRaises(ValidationError):
            MenuItem(id=2, name="Burger", price=-5.0, category="Main")

    def test_03_menu_item_empty_name(self):
        with self.assertRaises(ValidationError):
            MenuItem(id=3, name="", price=10.0, category="Main")
            
    def test_04_menu_item_default_active_status(self):
        item = MenuItem(id=4, name="Salad", price=8.0, category="Starter")
        self.assertEqual(item.is_active, 1)

    def test_05_order_model_creation(self):
        order = Order(id=1, menu_name="Pizza", quantity=2, table_number=5, status="Preparing")
        self.assertEqual(order.quantity, 2)
        self.assertEqual(order.status, "Preparing")

    def test_06_inventory_item_creation(self):
        inv = InventoryItem(id=1, name="Flour", stock=50.0, unit="kg", min_threshold=10.0)
        self.assertEqual(inv.stock, 50.0)

    def test_07_employee_creation(self):
        emp = Employee(id=1, full_name="John Doe", role="Chef", hourly_rate=20.0, hire_date="2023-01-01")
        self.assertEqual(emp.role, "Chef")

    def test_08_reservation_creation(self):
        res = Reservation(id=1, customer_name="Alice", pax=4, res_date="2023-10-10", res_time="18:00", status="Booked")
        self.assertEqual(res.pax, 4)


class TestDatabaseConnection(unittest.TestCase):
    """Група 2: Тестування інфраструктури бази даних (4 тести)"""
    
    def setUp(self):
        self.db = DatabaseConnection(":memory:")

    def test_09_db_connection_memory(self):
        self.assertIsInstance(self.db.conn, sqlite3.Connection)

    def test_10_db_schema_initialization(self):
        tables = self.db.execute_read("SELECT name FROM sqlite_master WHERE type='table' AND name='menu'")
        self.assertEqual(len(tables), 1)

    def test_11_execute_write_returns_cursor(self):
        cursor = self.db.execute_write("INSERT INTO menu (name, price, category) VALUES ('Test', 1.0, 'Cat')")
        self.assertTrue(cursor.lastrowid > 0)

    def test_12_execute_read_returns_rows(self):
        self.db.execute_write("INSERT INTO menu (name, price, category) VALUES ('Test', 1.0, 'Cat')")
        rows = self.db.execute_read("SELECT * FROM menu")
        self.assertEqual(len(rows), 1)


class TestRepositories(unittest.TestCase):
    """Група 3: Тестування Репозиторіїв (Data Access Layer) (21 тест)"""
    
    def setUp(self):
        self.db = DatabaseConnection(":memory:")
        self.menu_repo = MenuRepository(self.db)
        self.order_repo = OrderRepository(self.db)
        self.inv_repo = InventoryRepository(self.db)
        self.emp_repo = EmployeeRepository(self.db)
        self.res_repo = ReservationRepository(self.db)

    # MenuRepository 
    def test_13_menu_insert(self):
        item_id = self.menu_repo.insert("Pasta", 15.0, "Main")
        self.assertEqual(item_id, 1)

    def test_14_menu_get_all(self):
        self.menu_repo.insert("A", 10, "Cat")
        self.menu_repo.insert("B", 20, "Cat")
        self.assertEqual(len(self.menu_repo.get_all()), 2)

    def test_15_menu_get_active_all(self):
        self.menu_repo.insert("A", 10, "Cat")
        self.menu_repo.soft_delete(1)
        self.menu_repo.insert("B", 20, "Cat")
        active = self.menu_repo.get_active()
        self.assertEqual(len(active), 1)
        self.assertEqual(active[0].name, "B")

    def test_16_menu_get_active_by_category(self):
        self.menu_repo.insert("Cake", 5, "Dessert")
        self.menu_repo.insert("Cola", 2, "Beverage")
        desserts = self.menu_repo.get_active("Dessert")
        self.assertEqual(len(desserts), 1)
        self.assertEqual(desserts[0].name, "Cake")

    def test_17_menu_get_by_id(self):
        self.menu_repo.insert("Water", 1, "Beverage")
        item = self.menu_repo.get_by_id(1)
        self.assertIsNotNone(item)
        self.assertEqual(item.name, "Water")

    # OrderRepository 
    def test_18_order_insert(self):
        self.menu_repo.insert("Pizza", 10, "Main")
        oid = self.order_repo.insert(menu_id=1, quantity=2, table=5)
        self.assertTrue(oid > 0)

    def test_19_order_get_all_with_names(self):
        self.menu_repo.insert("Pizza", 10, "Main")
        self.order_repo.insert(1, 2, 5)
        orders = self.order_repo.get_all_with_names()
        self.assertEqual(orders[0].menu_name, "Pizza")

    def test_20_order_get_active_for_kitchen(self):
        self.menu_repo.insert("Pizza", 10, "Main")
        self.order_repo.insert(1, 1, 1) # default 'Preparing'
        self.order_repo.insert(1, 1, 2)
        self.order_repo.update_status(2, "Ready")
        kitchen_orders = self.order_repo.get_active_for_kitchen()
        self.assertEqual(len(kitchen_orders), 1) # Тільки одне має статус 'Preparing'

    def test_21_order_update_status(self):
        self.menu_repo.insert("Pizza", 10, "Main")
        self.order_repo.insert(1, 1, 1)
        self.order_repo.update_status(1, "Served")
        orders = self.order_repo.get_all_with_names()
        self.assertEqual(orders[0].status, "Served")

    def test_22_order_delete(self):
        self.menu_repo.insert("Pizza", 10, "Main")
        self.order_repo.insert(1, 1, 1)
        self.order_repo.delete(1)
        self.assertEqual(len(self.order_repo.get_all_with_names()), 0)

    # InventoryRepository 
    def test_23_inventory_insert(self):
        self.inv_repo.insert("Sugar", 10.0, "kg", 2.0)
        items = self.inv_repo.get_all()
        self.assertEqual(len(items), 1)

    def test_24_inventory_update_stock(self):
        self.inv_repo.insert("Sugar", 10.0, "kg", 2.0)
        self.inv_repo.update_stock(1, 5.0)
        item = self.inv_repo.get_all()[0]
        self.assertEqual(item.stock, 5.0)

    def test_25_inventory_get_low_stock_triggered(self):
        self.inv_repo.insert("Salt", 1.0, "kg", 5.0) # 1.0 <= 5.0
        low = self.inv_repo.get_low_stock()
        self.assertEqual(len(low), 1)

    def test_26_inventory_get_low_stock_not_triggered(self):
        self.inv_repo.insert("Meat", 20.0, "kg", 5.0) # 20.0 > 5.0
        low = self.inv_repo.get_low_stock()
        self.assertEqual(len(low), 0)
        
    def test_27_inventory_multiple_items(self):
        self.inv_repo.insert("A", 10, "kg", 5)
        self.inv_repo.insert("B", 20, "kg", 5)
        self.assertEqual(len(self.inv_repo.get_all()), 2)

    # EmployeeRepository 
    def test_28_employee_insert(self):
        self.emp_repo.insert("Anna", "Manager", 25.0, "2023-01-01")
        self.assertEqual(len(self.emp_repo.get_all()), 1)

    def test_29_employee_data_mapping(self):
        self.emp_repo.insert("Bob", "Chef", 30.0, "2023-01-01")
        emp = self.emp_repo.get_all()[0]
        self.assertEqual(emp.full_name, "Bob")
        self.assertEqual(emp.hourly_rate, 30.0)

    def test_30_employee_multiple(self):
        self.emp_repo.insert("A", "Role", 10, "2023")
        self.emp_repo.insert("B", "Role", 10, "2023")
        self.assertEqual(len(self.emp_repo.get_all()), 2)

    # ReservationRepository 
    def test_31_reservation_insert(self):
        self.res_repo.insert("Client 1", 2, "2023-12-01", "19:00")
        self.assertEqual(len(self.res_repo.get_all()), 1)

    def test_32_reservation_data_mapping(self):
        self.res_repo.insert("Client 2", 4, "2023-12-01", "20:00")
        res = self.res_repo.get_all()[0]
        self.assertEqual(res.customer_name, "Client 2")
        self.assertEqual(res.pax, 4)

    def test_33_reservation_sorting(self):
        self.res_repo.insert("Late", 2, "2023-12-01", "21:00")
        self.res_repo.insert("Early", 2, "2023-12-01", "18:00")
        reservations = self.res_repo.get_all()
        self.assertEqual(reservations[0].customer_name, "Early")


class TestRestaurantService(unittest.TestCase):
    """Група 4: Тестування Бізнес-логіки (Service Layer) (7 тестів)"""
    
    def setUp(self):
        self.db = DatabaseConnection(":memory:")
        self.service = RestaurantService(self.db)
        self.service.menu_repo.insert("Steak", 25.0, "Main")

    def test_34_service_place_order_success(self):
        total = self.service.place_order_and_calculate_total(menu_id=1, quantity=2, table=1)
        self.assertEqual(total, 50.0) # 25.0 * 2
        orders = self.service.order_repo.get_all_with_names()
        self.assertEqual(len(orders), 1)

    def test_35_service_place_order_invalid_quantity(self):
        with self.assertRaises(ValidationError):
            self.service.place_order_and_calculate_total(menu_id=1, quantity=0, table=1)

    def test_36_service_place_order_invalid_menu_id(self):
        with self.assertRaises(ValidationError):
            self.service.place_order_and_calculate_total(menu_id=999, quantity=1, table=1)

    def test_37_service_sales_report_empty(self):
        report = self.service.get_sales_report_data()
        self.assertEqual(len(report), 0)

    def test_38_service_sales_report_with_data(self):
        self.service.place_order_and_calculate_total(1, 2, 1)
        report = self.service.get_sales_report_data()
        self.assertEqual(len(report), 1)
        self.assertEqual(report[0]['name'], "Steak")
        self.assertEqual(report[0]['total_qty'], 2)
        self.assertEqual(report[0]['revenue'], 50.0)

    def test_39_service_export_csv_creates_file(self):
        self.service.place_order_and_calculate_total(1, 1, 1)
        # Використовуємо тимчасовий файл для тесту
        with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
            filepath = tmp.name
        
        try:
            self.service.export_all_orders(filepath)
            self.assertTrue(os.path.exists(filepath))
            self.assertTrue(os.path.getsize(filepath) > 0)
        finally:
            os.remove(filepath)

    def test_40_service_export_csv_data_correctness(self):
        self.service.place_order_and_calculate_total(1, 3, 5)
        with tempfile.NamedTemporaryFile(delete=False, mode='w+', suffix=".csv", newline='', encoding='utf-8') as tmp:
            filepath = tmp.name
        
        try:
            self.service.export_all_orders(filepath)
            with open(filepath, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                rows = list(reader)
                self.assertEqual(rows[0], ["ID", "Item", "Quantity", "Table", "Status", "Time"])
                self.assertEqual(rows[1][1], "Steak")
                self.assertEqual(rows[1][2], "3")
                self.assertEqual(rows[1][3], "5")
        finally:
            os.remove(filepath)


if __name__ == "__main__":
    unittest.main(verbosity=2)