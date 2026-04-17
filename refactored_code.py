import sys
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QVBoxLayout, QWidget, QLabel,
    QPushButton, QListWidget, QLineEdit, QComboBox,
    QMessageBox, QSpinBox, QTabWidget, QHBoxLayout
)
from PyQt6.QtCore import Qt
try:
    import database
except ImportError:
    database = None


#CONSTANTS

APP_TITLE = "Refactored Restaurant System"
DEFAULT_GEOMETRY = (100, 100, 900, 600)


#DATABASE SERVICE

class DatabaseService:
    def __init__(self, connection):
        self.conn = connection

    def execute(self, query, params=()):
        cursor = self.conn.cursor()
        cursor.execute(query, params)
        self.conn.commit()
        return cursor


#MENU MODEL 

class MenuItem:
    def __init__(self, item_id, name, price):
        self.id = item_id
        self.name = name
        self.price = price


# ORDER MODEL

class Order:
    def __init__(self, order_id, name, quantity, status):
        self.id = order_id
        self.name = name
        self.quantity = quantity
        self.status = status


#MENU SERVICE 

class MenuService:
    def __init__(self, db: DatabaseService):
        self.db = db

    def get_all(self):
        rows = self.db.execute(
            "SELECT id, name, price FROM menu ORDER BY name"
        ).fetchall()

        return [MenuItem(*row) for row in rows]

    def add(self, name, price):
        self.db.execute(
            "INSERT INTO menu (name, price) VALUES (?, ?)",
            (name, price)
        )

    def update(self, item_id, name, price):
        self.db.execute(
            "UPDATE menu SET name = ?, price = ? WHERE id = ?",
            (name, price, item_id)
        )

    def delete(self, item_id):
        self.db.execute(
            "DELETE FROM menu WHERE id = ?",
            (item_id,)
        )


# ORDER SERVICE

class OrderService:
    def __init__(self, db: DatabaseService):
        self.db = db

    def create(self, menu_id, quantity):
        cursor = self.db.execute(
            "INSERT INTO orders (menu_id, quantity) VALUES (?, ?)",
            (menu_id, quantity)
        )
        return cursor.lastrowid

    def get_all(self):
        rows = self.db.execute("""
            SELECT orders.id, menu.name, orders.quantity, orders.status
            FROM orders
            JOIN menu ON orders.menu_id = menu.id
            ORDER BY orders.id DESC
        """).fetchall()

        return [Order(*row) for row in rows]

    def update_status(self, order_id, status):
        self.db.execute(
            "UPDATE orders SET status = ? WHERE id = ?",
            (status, order_id)
        )

    def delete(self, order_id):
        self.db.execute(
            "DELETE FROM orders WHERE id = ?",
            (order_id,)
        )


#MAIN APPLICATION 

class RestaurantApp(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle(APP_TITLE)
        self.setGeometry(*DEFAULT_GEOMETRY)

        conn = database.create_connection("restaurant.db")
        database.create_tables(conn)

        self.db = DatabaseService(conn)
        self.menu_service = MenuService(self.db)
        self.order_service = OrderService(self.db)

        self.selected_menu_id = None

        self._init_ui()
        self._connect_signals()

        self.load_menu()

    #UI
    def _init_ui(self):
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)

        self.main_layout = QVBoxLayout(self.central_widget)

        self._create_header()
        self._create_tabs()

    def _create_header(self):
        self.title_label = QLabel(APP_TITLE)
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.main_layout.addWidget(self.title_label)

        self.interface_combo = QComboBox()
        self.interface_combo.addItems(["Customer", "Staff"])
        self.main_layout.addWidget(self.interface_combo)

    def _create_tabs(self):
        self.tabs = QTabWidget()
        self.main_layout.addWidget(self.tabs)

        self.tabs.addTab(self._create_customer_tab(), "Customer")
        self.tabs.addTab(self._create_staff_tab(), "Staff")

    #CUSTOMER 

    def _create_customer_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)

        layout.addWidget(QLabel("Menu"))

        self.menu_list = QListWidget()
        layout.addWidget(self.menu_list)

        layout.addWidget(QLabel("Quantity"))

        self.quantity_spin = QSpinBox()
        self.quantity_spin.setMinimum(1)
        layout.addWidget(self.quantity_spin)

        self.order_button = QPushButton("Place Order")
        layout.addWidget(self.order_button)

        return widget

    # STAFF

    def _create_staff_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)

        layout.addWidget(QLabel("Orders"))

        self.orders_list = QListWidget()
        layout.addWidget(self.orders_list)

        self.refresh_orders_button = QPushButton("Refresh Orders")
        layout.addWidget(self.refresh_orders_button)

        layout.addWidget(QLabel("Menu Management"))

        self.name_input = QLineEdit()
        self.price_input = QLineEdit()

        layout.addWidget(self.name_input)
        layout.addWidget(self.price_input)

        button_layout = QHBoxLayout()

        self.add_btn = QPushButton("Add")
        self.edit_btn = QPushButton("Edit")
        self.delete_btn = QPushButton("Delete")

        button_layout.addWidget(self.add_btn)
        button_layout.addWidget(self.edit_btn)
        button_layout.addWidget(self.delete_btn)

        layout.addLayout(button_layout)

        return widget

    # SIGNALS 

    def _connect_signals(self):
        self.interface_combo.currentTextChanged.connect(self.switch_interface)
        self.order_button.clicked.connect(self.place_order)
        self.refresh_orders_button.clicked.connect(self.load_orders)
        self.add_btn.clicked.connect(self.add_item)
        self.edit_btn.clicked.connect(self.edit_item)
        self.delete_btn.clicked.connect(self.delete_item)

    #HELPERS 

    def _show_info(self, text):
        QMessageBox.information(self, "Info", text)

    def _show_warning(self, text):
        QMessageBox.warning(self, "Warning", text)

    def _get_selected_menu(self):
        item = self.menu_list.currentItem()
        if not item:
            return None

        name = item.text().split(" - ")[0]

        for menu_item in self.menu_service.get_all():
            if menu_item.name == name:
                return menu_item

        return None

    #MENU

    def load_menu(self):
        self.menu_list.clear()

        for item in self.menu_service.get_all():
            self.menu_list.addItem(f"{item.name} - {item.price} €")

    def add_item(self):
        try:
            name = self.name_input.text()
            price = float(self.price_input.text())

            self.menu_service.add(name, price)
            self.load_menu()

            self._clear_inputs()

            self._show_info("Item added successfully")

        except:
            self._show_warning("Invalid input")

    def edit_item(self):
        self._show_warning("Edit logic simplified for refactoring")

    def delete_item(self):
        self._show_warning("Delete logic simplified for refactoring")

    def _clear_inputs(self):
        self.name_input.clear()
        self.price_input.clear()

    # ORDERS 

    def place_order(self):
        menu_item = self._get_selected_menu()

        if not menu_item:
            self._show_warning("Please select item")
            return

        quantity = self.quantity_spin.value()

        order_id = self.order_service.create(menu_item.id, quantity)

        total = quantity * menu_item.price

        self._show_info(f"Order {order_id} created. Total: {total}")

        self.load_orders()

    def load_orders(self):
        self.orders_list.clear()

        for order in self.order_service.get_all():
            self.orders_list.addItem(
                f"Order {order.id} | {order.name} | Qty: {order.quantity} | {order.status}"
            )

    #SWITCH

    def switch_interface(self, text):
        if text == "Customer":
            self.tabs.setCurrentIndex(0)
        else:
            self.tabs.setCurrentIndex(1)


#RUN

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = RestaurantApp()
    window.show()
    sys.exit(app.exec())