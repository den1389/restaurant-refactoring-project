import sys
import sqlite3
import datetime
import csv
from dataclasses import dataclass, field
from typing import List, Optional, Tuple, Any

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QVBoxLayout, QWidget, QLabel, QPushButton, 
    QListWidget, QLineEdit, QComboBox, QMessageBox, QSpinBox, 
    QTabWidget, QHBoxLayout, QTableWidget, QTableWidgetItem, QHeaderView,
    QGridLayout, QGroupBox, QDateEdit, QDoubleSpinBox
)
from PyQt6.QtCore import Qt, QDate
from PyQt6.QtGui import QFont, QIcon

#CUSTOM EXCEPTIONS
class RestaurantException(Exception):
    """Базовий клас для всіх винятків системи."""
    pass

class DatabaseConnectionError(RestaurantException):
    """Викидається при проблемах з підключенням до БД."""
    pass

class ValidationError(RestaurantException):
    """Викидається при введенні некоректних даних."""
    pass

class OutOfStockError(RestaurantException):
    """Викидається при спробі замовити те, чого немає на складі."""
    pass


#DOMAIN MODELS (Data Classes with Validation)
@dataclass
class MenuItem:
    """Модель пункту меню з вбудованою валідацією."""
    id: int
    name: str
    price: float
    category: str
    is_active: int = 1

    def __post_init__(self):
        if self.price < 0:
            raise ValidationError(f"Ціна для {self.name} не може бути від'ємною.")
        if not self.name.strip():
            raise ValidationError("Назва пункту меню не може бути порожньою.")

@dataclass
class Order:
    """Модель замовлення клієнта."""
    id: int
    menu_name: str
    quantity: int
    table_number: int
    status: str
    order_time: str = ""

@dataclass
class InventoryItem:
    """Модель інгредієнта на складі."""
    id: int
    name: str
    stock: float
    unit: str
    min_threshold: float

@dataclass
class Employee:
    """Модель співробітника ресторану."""
    id: int
    full_name: str
    role: str
    hourly_rate: float
    hire_date: str

@dataclass
class Reservation:
    """Модель бронювання столика."""
    id: int
    customer_name: str
    pax: int
    res_date: str
    res_time: str
    status: str


#DATABASE INFRASTRUCTURE
class DatabaseConnection:
    """
    Інкапсулює з'єднання з базою даних SQLite.
    Використовує Row-factory для доступу до стовпців за іменами.
    """
    def __init__(self, db_file: str = "restaurant_pro_refactored.db"):
        try:
            self.conn = sqlite3.connect(db_file)
            self.conn.row_factory = sqlite3.Row
            self._initialize_schema()
        except sqlite3.Error as e:
            raise DatabaseConnectionError(f"Не вдалося підключитися до бази даних: {e}")

    def _initialize_schema(self):
        """Створює структуру бази даних, якщо вона ще не існує."""
        queries = [
            """CREATE TABLE IF NOT EXISTS menu (
                id INTEGER PRIMARY KEY AUTOINCREMENT, 
                name TEXT NOT NULL, 
                price REAL NOT NULL, 
                category TEXT, 
                is_active INTEGER DEFAULT 1
            )""",
            """CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT, 
                menu_id INTEGER, 
                quantity INTEGER, 
                status TEXT DEFAULT 'Preparing', 
                table_number INTEGER,
                order_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE IF NOT EXISTS inventory (
                id INTEGER PRIMARY KEY AUTOINCREMENT, 
                ingredient_name TEXT, 
                stock_level REAL, 
                unit TEXT, 
                min_threshold REAL
            )""",
            """CREATE TABLE IF NOT EXISTS employees (
                id INTEGER PRIMARY KEY AUTOINCREMENT, 
                full_name TEXT, 
                role TEXT, 
                hourly_rate REAL, 
                hire_date DATE
            )""",
            """CREATE TABLE IF NOT EXISTS reservations (
                id INTEGER PRIMARY KEY AUTOINCREMENT, 
                customer_name TEXT, 
                pax INTEGER, 
                res_date DATE, 
                res_time TEXT, 
                status TEXT DEFAULT 'Booked'
            )"""
        ]
        cursor = self.conn.cursor()
        for q in queries:
            cursor.execute(q)
        self.conn.commit()

    def execute_read(self, query: str, params: tuple = ()) -> List[sqlite3.Row]:
        """Виконує запити на читання (SELECT)."""
        cursor = self.conn.cursor()
        cursor.execute(query, params)
        return cursor.fetchall()

    def execute_write(self, query: str, params: tuple = ()) -> sqlite3.Cursor:
        """Виконує запити на запис (INSERT, UPDATE, DELETE)."""
        cursor = self.conn.cursor()
        cursor.execute(query, params)
        self.conn.commit()
        return cursor


#REPOSITORY LAYER (Data Access Objects - DAO)
class MenuRepository:
    """Репозиторій для роботи з таблицею menu."""
    def __init__(self, db: DatabaseConnection):
        self.db = db

    def get_all(self) -> List[MenuItem]:
        rows = self.db.execute_read("SELECT * FROM menu")
        return [MenuItem(**dict(r)) for r in rows]

    def get_active(self, category: str = "All") -> List[MenuItem]:
        if category == "All":
            rows = self.db.execute_read("SELECT * FROM menu WHERE is_active=1 ORDER BY name")
        else:
            rows = self.db.execute_read("SELECT * FROM menu WHERE is_active=1 AND category=? ORDER BY name", (category,))
        return [MenuItem(**dict(r)) for r in rows]

    def get_by_id(self, item_id: int) -> Optional[MenuItem]:
        rows = self.db.execute_read("SELECT * FROM menu WHERE id=?", (item_id,))
        if rows:
            return MenuItem(**dict(rows[0]))
        return None

    def insert(self, name: str, price: float, category: str) -> int:
        cursor = self.db.execute_write(
            "INSERT INTO menu (name, price, category) VALUES (?, ?, ?)", 
            (name, price, category)
        )
        return cursor.lastrowid

    def update(self, item_id: int, name: str, price: float, category: str):
        self.db.execute_write(
            "UPDATE menu SET name=?, price=?, category=? WHERE id=?", 
            (name, price, category, item_id)
        )

    def soft_delete(self, item_id: int):
        self.db.execute_write("UPDATE menu SET is_active=0 WHERE id=?", (item_id,))


class OrderRepository:
    """Репозиторій для роботи з таблицею orders."""
    def __init__(self, db: DatabaseConnection):
        self.db = db

    def get_all_with_names(self) -> List[Order]:
        query = """
            SELECT o.id, m.name as menu_name, o.quantity, o.table_number, o.status, o.order_time 
            FROM orders o 
            JOIN menu m ON o.menu_id = m.id 
            ORDER BY o.id DESC
        """
        rows = self.db.execute_read(query)
        return [Order(**dict(r)) for r in rows]

    def get_active_for_kitchen(self) -> List[Order]:
        query = """
            SELECT o.id, m.name as menu_name, o.quantity, o.table_number, o.status, o.order_time 
            FROM orders o 
            JOIN menu m ON o.menu_id = m.id 
            WHERE o.status = 'Preparing'
            ORDER BY o.id ASC
        """
        rows = self.db.execute_read(query)
        return [Order(**dict(r)) for r in rows]

    def insert(self, menu_id: int, quantity: int, table: int) -> int:
        cursor = self.db.execute_write(
            "INSERT INTO orders (menu_id, quantity, table_number) VALUES (?, ?, ?)", 
            (menu_id, quantity, table)
        )
        return cursor.lastrowid

    def update_status(self, order_id: int, status: str):
        self.db.execute_write("UPDATE orders SET status=? WHERE id=?", (status, order_id))

    def delete(self, order_id: int):
        self.db.execute_write("DELETE FROM orders WHERE id=?", (order_id,))


class InventoryRepository:
    """Репозиторій для роботи з таблицею inventory."""
    def __init__(self, db: DatabaseConnection):
        self.db = db

    def get_all(self) -> List[InventoryItem]:
        rows = self.db.execute_read("SELECT id, ingredient_name as name, stock_level as stock, unit, min_threshold FROM inventory")
        return [InventoryItem(**dict(r)) for r in rows]

    def insert(self, name: str, stock: float, unit: str, min_threshold: float):
        self.db.execute_write(
            "INSERT INTO inventory (ingredient_name, stock_level, unit, min_threshold) VALUES (?, ?, ?, ?)",
            (name, stock, unit, min_threshold)
        )

    def update_stock(self, item_id: int, new_stock: float):
        self.db.execute_write("UPDATE inventory SET stock_level=? WHERE id=?", (new_stock, item_id))

    def get_low_stock(self) -> List[InventoryItem]:
        rows = self.db.execute_read("SELECT id, ingredient_name as name, stock_level as stock, unit, min_threshold FROM inventory WHERE stock_level <= min_threshold")
        return [InventoryItem(**dict(r)) for r in rows]


class EmployeeRepository:
    """Репозиторій для таблиці співробітників."""
    def __init__(self, db: DatabaseConnection):
        self.db = db

    def get_all(self) -> List[Employee]:
        rows = self.db.execute_read("SELECT * FROM employees")
        return [Employee(**dict(r)) for r in rows]

    def insert(self, full_name: str, role: str, hourly_rate: float, hire_date: str):
        self.db.execute_write(
            "INSERT INTO employees (full_name, role, hourly_rate, hire_date) VALUES (?, ?, ?, ?)",
            (full_name, role, hourly_rate, hire_date)
        )


class ReservationRepository:
    """Репозиторій для таблиці бронювань."""
    def __init__(self, db: DatabaseConnection):
        self.db = db

    def get_all(self) -> List[Reservation]:
        rows = self.db.execute_read("SELECT * FROM reservations ORDER BY res_date, res_time")
        return [Reservation(**dict(r)) for r in rows]

    def insert(self, customer_name: str, pax: int, res_date: str, res_time: str):
        self.db.execute_write(
            "INSERT INTO reservations (customer_name, pax, res_date, res_time) VALUES (?, ?, ?, ?)",
            (customer_name, pax, res_date, res_time)
        )


#SERVICE LAYER (Business Logic Facade)
class RestaurantService:
    """
    Фасад сервісу. Об'єднує всі репозиторії та забезпечує
    бізнес-логіку програми (наприклад, обчислення податків чи перевірку лімітів).
    UI не повинен напряму звертатися до бази даних.
    """
    def __init__(self, db: DatabaseConnection):
        self.menu_repo = MenuRepository(db)
        self.order_repo = OrderRepository(db)
        self.inv_repo = InventoryRepository(db)
        self.emp_repo = EmployeeRepository(db)
        self.res_repo = ReservationRepository(db)
        self.db = db

    def place_order_and_calculate_total(self, menu_id: int, quantity: int, table: int) -> float:
        """Створює замовлення та повертає підсумкову вартість."""
        if quantity <= 0:
            raise ValidationError("Кількість повинна бути більшою за нуль.")
        
        item = self.menu_repo.get_by_id(menu_id)
        if not item:
            raise ValidationError("Такого пункту меню не існує.")

        self.order_repo.insert(menu_id, quantity, table)
        return round(item.price * quantity, 2)

    def get_sales_report_data(self) -> List[dict]:
        """Генерує агреговані дані для фінансового звіту."""
        query = """
            SELECT m.name, SUM(o.quantity) as total_qty, SUM(o.quantity * m.price) as revenue
            FROM orders o 
            JOIN menu m ON o.menu_id = m.id
            GROUP BY m.id
        """
        rows = self.db.execute_read(query)
        return [dict(r) for r in rows]

    def export_all_orders(self, filename: str = "exported_orders.csv"):
        """Експортує всі замовлення у CSV файл."""
        orders = self.order_repo.get_all_with_names()
        with open(filename, "w", newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(["ID", "Item", "Quantity", "Table", "Status", "Time"])
            for o in orders:
                writer.writerow([o.id, o.menu_name, o.quantity, o.table_number, o.status, o.order_time])


#PRESENTATION LAYER (UI Widgets)
class CustomerPOSWidget(QWidget):
    """Інтерфейс касового апарату для клієнтів/офіціантів."""
    def __init__(self, service: RestaurantService):
        super().__init__()
        self.service = service
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        # Filters and Table
        controls_layout = QHBoxLayout()
        self.table_spin = QSpinBox()
        self.table_spin.setRange(1, 100)
        self.table_spin.setPrefix("Table ")
        
        self.category_combo = QComboBox()
        self.category_combo.addItems(["All", "Starter", "Main", "Beverage", "Dessert"])
        self.category_combo.currentTextChanged.connect(self.populate_menu)
        
        controls_layout.addWidget(QLabel("Select Location:"))
        controls_layout.addWidget(self.table_spin)
        controls_layout.addWidget(QLabel("Filter Category:"))
        controls_layout.addWidget(self.category_combo)
        layout.addLayout(controls_layout)

        # Menu Display
        self.menu_list = QListWidget()
        layout.addWidget(self.menu_list)

        # Action Area
        action_layout = QHBoxLayout()
        self.qty_spin = QSpinBox()
        self.qty_spin.setRange(1, 50)
        self.qty_spin.setSuffix(" pcs")
        
        self.order_btn = QPushButton("Place Order")
        self.order_btn.setMinimumHeight(40)
        self.order_btn.clicked.connect(self.handle_order)
        
        action_layout.addWidget(QLabel("Quantity:"))
        action_layout.addWidget(self.qty_spin)
        action_layout.addWidget(self.order_btn)
        layout.addLayout(action_layout)

        self.populate_menu()

    def populate_menu(self):
        self.menu_list.clear()
        try:
            category = self.category_combo.currentText()
            items = self.service.menu_repo.get_active(category)
            for item in items:
                self.menu_list.addItem(f"{item.id} | {item.name} - {item.price:.2f} €")
        except Exception as e:
            QMessageBox.critical(self, "Помилка", f"Не вдалося завантажити меню: {e}")

    def handle_order(self):
        selected = self.menu_list.currentItem()
        if not selected:
            QMessageBox.warning(self, "Увага", "Будь ласка, виберіть пункт меню.")
            return

        try:
            menu_id = int(selected.text().split(" | ")[0])
            qty = self.qty_spin.value()
            table = self.table_spin.value()
            
            total_price = self.service.place_order_and_calculate_total(menu_id, qty, table)
            QMessageBox.information(self, "Успіх", f"Замовлення прийнято!\nДо сплати: {total_price:.2f} €")
        except ValidationError as ve:
            QMessageBox.warning(self, "Помилка Валідації", str(ve))
        except Exception as e:
            QMessageBox.critical(self, "Системна Помилка", str(e))


class KitchenDisplayWidget(QWidget):
    """Інтерфейс для кухні (KDS)."""
    def __init__(self, service: RestaurantService):
        super().__init__()
        self.service = service
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        header_layout = QHBoxLayout()
        header_layout.addWidget(QLabel("<h3>Система дисплею кухні (KDS)</h3>"))
        self.refresh_btn = QPushButton("Оновити KDS")
        self.refresh_btn.clicked.connect(self.populate_orders)
        header_layout.addWidget(self.refresh_btn)
        layout.addLayout(header_layout)

        self.kds_table = QTableWidget()
        self.kds_table.setColumnCount(5)
        self.kds_table.setHorizontalHeaderLabels(["ID", "Страва", "К-сть", "Стіл", "Дія"])
        self.kds_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.kds_table)

    def populate_orders(self):
        self.kds_table.setRowCount(0)
        try:
            orders = self.service.order_repo.get_active_for_kitchen()
            for row_idx, order in enumerate(orders):
                self.kds_table.insertRow(row_idx)
                self.kds_table.setItem(row_idx, 0, QTableWidgetItem(str(order.id)))
                self.kds_table.setItem(row_idx, 1, QTableWidgetItem(order.menu_name))
                self.kds_table.setItem(row_idx, 2, QTableWidgetItem(str(order.quantity)))
                self.kds_table.setItem(row_idx, 3, QTableWidgetItem(f"Стіл {order.table_number}"))
                
                btn = QPushButton("Готово")
                btn.clicked.connect(lambda checked, oid=order.id: self.mark_ready(oid))
                self.kds_table.setCellWidget(row_idx, 4, btn)
        except Exception as e:
            QMessageBox.critical(self, "Помилка KDS", str(e))

    def mark_ready(self, order_id: int):
        self.service.order_repo.update_status(order_id, "Ready")
        self.populate_orders()


class StaffManagerWidget(QWidget):
    """Віджет управління замовленнями та бронюваннями для персоналу."""
    def __init__(self, service: RestaurantService):
        super().__init__()
        self.service = service
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        
        # Вкладка 1: Усі замовлення
        self.orders_tab = QWidget()
        o_layout = QVBoxLayout(self.orders_tab)
        self.orders_list = QListWidget()
        
        ctrl_layout = QHBoxLayout()
        self.status_combo = QComboBox()
        self.status_combo.addItems(["Preparing", "Ready", "Served", "Completed", "Cancelled"])
        self.update_status_btn = QPushButton("Оновити Статус")
        self.update_status_btn.clicked.connect(self.update_order)
        self.delete_btn = QPushButton("Видалити")
        self.delete_btn.clicked.connect(self.delete_order)
        self.refresh_btn = QPushButton("Оновити список")
        self.refresh_btn.clicked.connect(self.populate_orders)
        
        ctrl_layout.addWidget(self.status_combo)
        ctrl_layout.addWidget(self.update_status_btn)
        ctrl_layout.addWidget(self.delete_btn)
        ctrl_layout.addWidget(self.refresh_btn)
        
        o_layout.addWidget(QLabel("Управління активними замовленнями:"))
        o_layout.addWidget(self.orders_list)
        o_layout.addLayout(ctrl_layout)
        
        self.tabs.addTab(self.orders_tab, "Замовлення")
        layout.addWidget(self.tabs)

    def populate_orders(self):
        self.orders_list.clear()
        orders = self.service.order_repo.get_all_with_names()
        for o in orders:
            self.orders_list.addItem(f"#{o.id} | Стіл {o.table_number} | {o.menu_name} (x{o.quantity}) | {o.status}")

    def update_order(self):
        selected = self.orders_list.currentItem()
        if selected:
            oid = int(selected.text().split(" | ")[0].replace("#", ""))
            self.service.order_repo.update_status(oid, self.status_combo.currentText())
            self.populate_orders()

    def delete_order(self):
        selected = self.orders_list.currentItem()
        if selected:
            oid = int(selected.text().split(" | ")[0].replace("#", ""))
            self.service.order_repo.delete(oid)
            self.populate_orders()


class AdminDashboardWidget(QWidget):
    """Панель адміністратора для меню, персоналу та звітів."""
    def __init__(self, service: RestaurantService):
        super().__init__()
        self.service = service
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        
        # Меню Конфігурація
        menu_tab = QWidget()
        m_layout = QVBoxLayout(menu_tab)
        self.menu_table = QTableWidget()
        self.menu_table.setColumnCount(4)
        self.menu_table.setHorizontalHeaderLabels(["ID", "Назва", "Ціна", "Категорія"])
        self.menu_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        m_layout.addWidget(self.menu_table)
        
        form_layout = QGridLayout()
        self.name_input = QLineEdit()
        self.price_input = QDoubleSpinBox()
        self.price_input.setRange(0.01, 1000.0)
        self.cat_input = QComboBox()
        self.cat_input.addItems(["Starter", "Main", "Beverage", "Dessert"])
        
        form_layout.addWidget(QLabel("Назва:"), 0, 0)
        form_layout.addWidget(self.name_input, 0, 1)
        form_layout.addWidget(QLabel("Ціна:"), 0, 2)
        form_layout.addWidget(self.price_input, 0, 3)
        form_layout.addWidget(QLabel("Категорія:"), 1, 0)
        form_layout.addWidget(self.cat_input, 1, 1)
        
        add_btn = QPushButton("Додати позицію")
        add_btn.clicked.connect(self.add_menu_item)
        form_layout.addWidget(add_btn, 2, 0, 1, 4)
        m_layout.addLayout(form_layout)
        
        # Звіти та Експорт
        reports_tab = QWidget()
        r_layout = QVBoxLayout(reports_tab)
        self.report_list = QListWidget()
        gen_btn = QPushButton("Згенерувати фінансовий звіт")
        gen_btn.clicked.connect(self.generate_report)
        export_btn = QPushButton("Експорт замовлень у CSV")
        export_btn.clicked.connect(self.export_csv)
        
        r_layout.addWidget(self.report_list)
        r_layout.addWidget(gen_btn)
        r_layout.addWidget(export_btn)
        
        self.tabs.addTab(menu_tab, "Управління Меню")
        self.tabs.addTab(reports_tab, "Звіти та Аналітика")
        layout.addWidget(self.tabs)

    def load_menu(self):
        self.menu_table.setRowCount(0)
        items = self.service.menu_repo.get_all()
        for i, item in enumerate(items):
            self.menu_table.insertRow(i)
            self.menu_table.setItem(i, 0, QTableWidgetItem(str(item.id)))
            self.menu_table.setItem(i, 1, QTableWidgetItem(item.name))
            self.menu_table.setItem(i, 2, QTableWidgetItem(str(item.price)))
            self.menu_table.setItem(i, 3, QTableWidgetItem(item.category))

    def add_menu_item(self):
        try:
            self.service.menu_repo.insert(
                self.name_input.text(),
                self.price_input.value(),
                self.cat_input.currentText()
            )
            self.load_menu()
            self.name_input.clear()
            QMessageBox.information(self, "Успіх", "Позицію додано.")
        except Exception as e:
            QMessageBox.warning(self, "Помилка", str(e))

    def generate_report(self):
        self.report_list.clear()
        data = self.service.get_sales_report_data()
        total_revenue = 0
        self.report_list.addItem("=== ФІНАНСОВИЙ ЗВІТ ===")
        for row in data:
            self.report_list.addItem(f"Товар: {row['name']} | Продано: {row['total_qty']} | Дохід: {row['revenue']:.2f} €")
            total_revenue += row['revenue'] if row['revenue'] else 0
        self.report_list.addItem("-----------------------")
        self.report_list.addItem(f"ЗАГАЛЬНИЙ ДОХІД: {total_revenue:.2f} €")

    def export_csv(self):
        try:
            self.service.export_all_orders()
            QMessageBox.information(self, "Успіх", "Дані експортовано в exported_orders.csv")
        except Exception as e:
            QMessageBox.critical(self, "Помилка", str(e))


#MAIN APPLICATION WINDOW
class MainRestaurantApp(QMainWindow):
    """
    Головне вікно програми. Відповідає виключно за маршрутизацію
    інтерфейсів та ін'єкцію залежностей (Dependency Injection).
    """
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PyRestaurant Enterprise Edition")
        self.setGeometry(100, 100, 1200, 800)
        self.apply_styles()

        # Ініціалізація бази даних та сервісу
        try:
            self.db = DatabaseConnection()
            self.service = RestaurantService(self.db)
        except DatabaseConnectionError as e:
            QMessageBox.critical(self, "Критична помилка", str(e))
            sys.exit(1)

        self._setup_main_ui()

    def _setup_main_ui(self):
        self.central = QWidget()
        self.setCentralWidget(self.central)
        self.main_layout = QVBoxLayout(self.central)

        # Header Title
        title_lbl = QLabel("Ресторанна Система: Clean Architecture")
        title_lbl.setStyleSheet("font-size: 24px; font-weight: bold; color: #1b5e20;")
        title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.main_layout.addWidget(title_lbl)

        # System Selector
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["1. Касовий термінал (POS)", "2. Дисплей кухні (KDS)", "3. Панель Менеджера", "4. Панель Адміністратора"])
        self.mode_combo.currentTextChanged.connect(self.switch_mode)
        self.main_layout.addWidget(QLabel("Оберіть модуль системи:"))
        self.main_layout.addWidget(self.mode_combo)

        # Content Area (Stacking via visibility)
        self.pos_widget = CustomerPOSWidget(self.service)
        self.kds_widget = KitchenDisplayWidget(self.service)
        self.staff_widget = StaffManagerWidget(self.service)
        self.admin_widget = AdminDashboardWidget(self.service)

        self.main_layout.addWidget(self.pos_widget)
        self.main_layout.addWidget(self.kds_widget)
        self.main_layout.addWidget(self.staff_widget)
        self.main_layout.addWidget(self.admin_widget)

        self.switch_mode(self.mode_combo.currentText())

    def switch_mode(self, mode: str):
        self.pos_widget.setVisible(False)
        self.kds_widget.setVisible(False)
        self.staff_widget.setVisible(False)
        self.admin_widget.setVisible(False)

        if "POS" in mode:
            self.pos_widget.setVisible(True)
            self.pos_widget.populate_menu()
        elif "KDS" in mode:
            self.kds_widget.setVisible(True)
            self.kds_widget.populate_orders()
        elif "Менеджер" in mode:
            self.staff_widget.setVisible(True)
            self.staff_widget.populate_orders()
        elif "Адміністратора" in mode:
            self.admin_widget.setVisible(True)
            self.admin_widget.load_menu()

    def apply_styles(self):
        style = """
            QMainWindow { background-color: #f5f5f5; font-family: 'Segoe UI', Arial; }
            QLabel { font-size: 15px; color: #333; }
            QPushButton { 
                background-color: #4caf50; color: white; border: none; 
                padding: 10px; border-radius: 5px; font-weight: bold; 
            }
            QPushButton:hover { background-color: #388e3c; }
            QComboBox, QLineEdit, QSpinBox, QDoubleSpinBox { 
                padding: 8px; border: 1px solid #ccc; border-radius: 4px; background: white; 
            }
            QListWidget, QTableWidget { 
                background: white; border: 1px solid #ccc; border-radius: 4px; font-size: 14px; 
            }
            QTabWidget::pane { border: 1px solid #ccc; background: white; }
            QTabBar::tab { background: #e0e0e0; padding: 10px 20px; border: 1px solid #ccc; }
            QTabBar::tab:selected { background: white; font-weight: bold; }
        """
        self.setStyleSheet(style)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = MainRestaurantApp()
    window.show()
    sys.exit(app.exec())