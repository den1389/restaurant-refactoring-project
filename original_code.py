import sys
import sqlite3
import datetime
import csv
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QVBoxLayout, QWidget, QLabel, QPushButton, 
    QListWidget, QLineEdit, QComboBox, QMessageBox, QSpinBox, QStyle, 
    QTabWidget, QHBoxLayout, QTableWidget, QTableWidgetItem, QHeaderView,
    QGridLayout, QGroupBox, QDateEdit, QDoubleSpinBox, QCheckBox
)
from PyQt6.QtCore import Qt, QDate
from PyQt6.QtGui import QIcon, QPixmap, QFont

# ==========================================
# DATABASE SETUP (Integrated)
# ==========================================
def create_connection(db_file):
    conn = None
    try:
        conn = sqlite3.connect(db_file)
        return conn
    except Exception as e:
        print(e)
    return conn

def create_tables(conn):
    try:
        cursor = conn.cursor()
        # Menu Table
        cursor.execute('''CREATE TABLE IF NOT EXISTS menu (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            name TEXT NOT NULL,
                            price REAL NOT NULL,
                            category TEXT,
                            is_active INTEGER DEFAULT 1
                          );''')
        # Orders Table
        cursor.execute('''CREATE TABLE IF NOT EXISTS orders (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            menu_id INTEGER,
                            quantity INTEGER,
                            status TEXT DEFAULT 'Preparing',
                            order_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                            table_number INTEGER,
                            customer_id INTEGER
                          );''')
        # Inventory Table
        cursor.execute('''CREATE TABLE IF NOT EXISTS inventory (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            ingredient_name TEXT NOT NULL,
                            stock_level REAL NOT NULL,
                            unit TEXT NOT NULL,
                            min_threshold REAL NOT NULL
                          );''')
        # Employees Table
        cursor.execute('''CREATE TABLE IF NOT EXISTS employees (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            full_name TEXT NOT NULL,
                            role TEXT NOT NULL,
                            hourly_rate REAL,
                            hire_date DATE
                          );''')
        # Loyalty Customers Table
        cursor.execute('''CREATE TABLE IF NOT EXISTS loyalty_customers (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            phone TEXT UNIQUE NOT NULL,
                            name TEXT NOT NULL,
                            points INTEGER DEFAULT 0
                          );''')
        # Reservations Table
        cursor.execute('''CREATE TABLE IF NOT EXISTS reservations (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            customer_name TEXT NOT NULL,
                            pax INTEGER NOT NULL,
                            res_date DATE NOT NULL,
                            res_time TEXT NOT NULL,
                            status TEXT DEFAULT 'Booked'
                          );''')
        # Insert some dummy categories if empty
        cursor.execute("SELECT COUNT(*) FROM menu")
        if cursor.fetchone()[0] == 0:
            dummy_menu = [('Margherita Pizza', 12.5, 'Main'), ('Caesar Salad', 8.0, 'Starter'), 
                          ('Cola', 2.5, 'Beverage'), ('Tiramisu', 6.0, 'Dessert')]
            cursor.executemany("INSERT INTO menu (name, price, category) VALUES (?, ?, ?)", dummy_menu)
        conn.commit()
    except Exception as e:
        print("DB Error:", e)


# ==========================================
# MAIN APPLICATION CLASS
# ==========================================
class RestaurantApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PyRestaurant Management System PRO MAX")
        self.setGeometry(50, 50, 1200, 800)
        
        self.conn = create_connection("restaurant_pro.db")
        if self.conn:
            create_tables(self.conn)
            
        self.selected_menu_id = None
        self.selected_inventory_id = None
        self.selected_employee_id = None
        
        self.init_ui()
        self.apply_styles()
        self.load_all_data()

    def init_ui(self):
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QVBoxLayout(self.central_widget)

        # Header Section
        self.build_header()

        # Interface Selector
        self.interface_label = QLabel("Select System Mode:")
        self.interface_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.main_layout.addWidget(self.interface_label)

        self.interface_combo = QComboBox()
        self.interface_combo.addItems(["Customer POS", "Kitchen Display", "Staff/Manager Dashboard", "System Admin"])
        self.interface_combo.setCurrentIndex(-1)
        self.interface_combo.currentTextChanged.connect(self.switch_interface)
        self.main_layout.addWidget(self.interface_combo)

        # Workspaces
        self.customer_widget = QWidget()
        self.customer_layout = QVBoxLayout(self.customer_widget)
        self.build_customer_ui()
        self.main_layout.addWidget(self.customer_widget)
        self.customer_widget.setVisible(False)

        self.kitchen_widget = QWidget()
        self.kitchen_layout = QVBoxLayout(self.kitchen_widget)
        self.build_kitchen_ui()
        self.main_layout.addWidget(self.kitchen_widget)
        self.kitchen_widget.setVisible(False)

        self.staff_widget = QWidget()
        self.staff_layout = QVBoxLayout(self.staff_widget)
        self.build_staff_ui()
        self.main_layout.addWidget(self.staff_widget)
        self.staff_widget.setVisible(False)

        self.admin_widget = QWidget()
        self.admin_layout = QVBoxLayout(self.admin_widget)
        self.build_admin_ui()
        self.main_layout.addWidget(self.admin_widget)
        self.admin_widget.setVisible(False)

        # Menu Bar
        self.build_menubar()

    def build_header(self):
        title_layout = QHBoxLayout()
        icon_label = QLabel()
        try:
            pixmap = QPixmap("images/order.png")
            icon_label.setPixmap(pixmap.scaled(48, 48, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        except:
            icon_label.setText("🍔")
            icon_label.setStyleSheet("font-size: 36px;")
            
        title_layout.addWidget(icon_label)
        self.title_label = QLabel("PyRestaurant PRO")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title_label.setStyleSheet("font-size: 32px; font-weight: bold; color: #2e7d32;")
        title_layout.addWidget(self.title_label)
        title_layout.addStretch()
        
        self.clock_label = QLabel()
        self.clock_label.setStyleSheet("font-size: 18px; font-weight: bold;")
        self.update_clock()
        title_layout.addWidget(self.clock_label)
        
        self.main_layout.addLayout(title_layout)

    def update_clock(self):
        now = datetime.datetime.now()
        self.clock_label.setText(now.strftime("%Y-%m-%d %H:%M:%S"))

    def build_menubar(self):
        self.menu_bar = self.menuBar()
        
        file_menu = self.menu_bar.addMenu("File")
        export_action = file_menu.addAction("Export Orders to CSV")
        export_action.triggered.connect(self.export_orders_csv)
        exit_action = file_menu.addAction("Exit")
        exit_action.triggered.connect(self.close)

        view_menu = self.menu_bar.addMenu("View")
        refresh_action = view_menu.addAction("Refresh All Data")
        refresh_action.triggered.connect(self.load_all_data)

        help_menu = self.menu_bar.addMenu("Help")
        about_action = help_menu.addAction("About")
        about_action.triggered.connect(self.show_about)
        manual_action = help_menu.addAction("User Manual")
        manual_action.triggered.connect(self.show_manual)

    # ==========================================
    # CUSTOMER UI
    # ==========================================
    def build_customer_ui(self):
        # Top Row: Table and Loyalty
        top_row = QHBoxLayout()
        
        table_group = QGroupBox("Table Details")
        t_layout = QVBoxLayout()
        self.table_number_spin = QSpinBox()
        self.table_number_spin.setRange(1, 50)
        t_layout.addWidget(QLabel("Table Number:"))
        t_layout.addWidget(self.table_number_spin)
        table_group.setLayout(t_layout)
        top_row.addWidget(table_group)

        loyalty_group = QGroupBox("Loyalty Program")
        l_layout = QVBoxLayout()
        self.loyalty_phone = QLineEdit()
        self.loyalty_phone.setPlaceholderText("Enter Phone Number")
        l_layout.addWidget(self.loyalty_phone)
        self.check_loyalty_btn = QPushButton("Check Points")
        self.check_loyalty_btn.clicked.connect(self.check_loyalty)
        l_layout.addWidget(self.check_loyalty_btn)
        self.loyalty_status = QLabel("Not identified")
        l_layout.addWidget(self.loyalty_status)
        loyalty_group.setLayout(l_layout)
        top_row.addWidget(loyalty_group)

        self.customer_layout.addLayout(top_row)

        # Menu Categories
        cat_layout = QHBoxLayout()
        self.cat_filter = QComboBox()
        self.cat_filter.addItems(["All", "Starter", "Main", "Beverage", "Dessert"])
        self.cat_filter.currentTextChanged.connect(self.filter_customer_menu)
        cat_layout.addWidget(QLabel("Filter Category:"))
        cat_layout.addWidget(self.cat_filter)
        self.customer_layout.addLayout(cat_layout)

        # Menu List
        self.customer_menu_list = QListWidget()
        self.customer_layout.addWidget(self.customer_menu_list)

        # Bottom Row: Order
        bot_row = QHBoxLayout()
        self.quantity_spin = QSpinBox()
        self.quantity_spin.setMinimum(1)
        bot_row.addWidget(QLabel("Quantity:"))
        bot_row.addWidget(self.quantity_spin)
        
        self.customer_order_btn = QPushButton("Place Order")
        self.customer_order_btn.setMinimumHeight(50)
        self.customer_order_btn.clicked.connect(self.place_order)
        bot_row.addWidget(self.customer_order_btn)
        
        self.customer_layout.addLayout(bot_row)

    # ==========================================
    # KITCHEN UI
    # ==========================================
    def build_kitchen_ui(self):
        k_header = QHBoxLayout()
        k_header.addWidget(QLabel("<h2>KITCHEN DISPLAY SYSTEM (KDS)</h2>"))
        self.refresh_kds_btn = QPushButton("Refresh KDS")
        self.refresh_kds_btn.clicked.connect(self.load_kitchen_orders)
        k_header.addWidget(self.refresh_kds_btn)
        self.kitchen_layout.addLayout(k_header)

        self.kds_table = QTableWidget()
        self.kds_table.setColumnCount(5)
        self.kds_table.setHorizontalHeaderLabels(["Order ID", "Item", "Qty", "Table", "Action"])
        self.kds_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.kitchen_layout.addWidget(self.kds_table)

    # ==========================================
    # STAFF / MANAGER UI
    # ==========================================
    def build_staff_ui(self):
        self.staff_tabs = QTabWidget()
        
        # Tab 1: Orders Management
        orders_tab = QWidget()
        o_layout = QVBoxLayout(orders_tab)
        self.staff_orders_list = QListWidget()
        o_layout.addWidget(QLabel("All Active Orders:"))
        o_layout.addWidget(self.staff_orders_list)
        
        o_actions = QHBoxLayout()
        self.staff_status_combo = QComboBox()
        self.staff_status_combo.addItems(["Preparing", "Ready", "Served", "Completed", "Cancelled"])
        o_actions.addWidget(QLabel("Change Status:"))
        o_actions.addWidget(self.staff_status_combo)
        
        self.update_order_btn = QPushButton("Update Status")
        self.update_order_btn.clicked.connect(self.update_order_status)
        o_actions.addWidget(self.update_order_btn)
        
        self.delete_order_btn = QPushButton("Delete Order")
        self.delete_order_btn.clicked.connect(self.delete_order)
        o_actions.addWidget(self.delete_order_btn)
        
        o_layout.addLayout(o_actions)
        self.staff_tabs.addTab(orders_tab, "Order Management")

        # Tab 2: Reservations
        res_tab = QWidget()
        r_layout = QVBoxLayout(res_tab)
        self.res_table = QTableWidget()
        self.res_table.setColumnCount(6)
        self.res_table.setHorizontalHeaderLabels(["ID", "Name", "Pax", "Date", "Time", "Status"])
        r_layout.addWidget(QLabel("Reservations:"))
        r_layout.addWidget(self.res_table)
        
        r_form = QGridLayout()
        self.res_name = QLineEdit()
        self.res_pax = QSpinBox()
        self.res_pax.setRange(1, 20)
        self.res_date = QDateEdit()
        self.res_date.setDate(QDate.currentDate())
        self.res_date.setCalendarPopup(True)
        self.res_time = QComboBox()
        self.res_time.addItems([f"{h:02d}:00" for h in range(10, 23)])
        
        r_form.addWidget(QLabel("Customer Name:"), 0, 0)
        r_form.addWidget(self.res_name, 0, 1)
        r_form.addWidget(QLabel("Pax:"), 0, 2)
        r_form.addWidget(self.res_pax, 0, 3)
        r_form.addWidget(QLabel("Date:"), 1, 0)
        r_form.addWidget(self.res_date, 1, 1)
        r_form.addWidget(QLabel("Time:"), 1, 2)
        r_form.addWidget(self.res_time, 1, 3)
        
        self.add_res_btn = QPushButton("Add Reservation")
        self.add_res_btn.clicked.connect(self.add_reservation)
        r_form.addWidget(self.add_res_btn, 2, 0, 1, 4)
        
        r_layout.addLayout(r_form)
        self.staff_tabs.addTab(res_tab, "Reservations")

        self.staff_layout.addWidget(self.staff_tabs)

    # ==========================================
    # SYSTEM ADMIN UI
    # ==========================================
    def build_admin_ui(self):
        self.admin_tabs = QTabWidget()
        
        # Tab 1: Menu Config
        menu_tab = QWidget()
        m_layout = QVBoxLayout(menu_tab)
        self.admin_menu_table = QTableWidget()
        self.admin_menu_table.setColumnCount(4)
        self.admin_menu_table.setHorizontalHeaderLabels(["ID", "Name", "Price", "Category"])
        self.admin_menu_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.admin_menu_table.itemSelectionChanged.connect(self.select_admin_menu_item)
        m_layout.addWidget(self.admin_menu_table)
        
        m_form = QGridLayout()
        self.admin_m_name = QLineEdit()
        self.admin_m_price = QDoubleSpinBox()
        self.admin_m_price.setRange(0.0, 999.99)
        self.admin_m_cat = QComboBox()
        self.admin_m_cat.addItems(["Starter", "Main", "Beverage", "Dessert"])
        
        m_form.addWidget(QLabel("Item Name:"), 0, 0)
        m_form.addWidget(self.admin_m_name, 0, 1)
        m_form.addWidget(QLabel("Price:"), 0, 2)
        m_form.addWidget(self.admin_m_price, 0, 3)
        m_form.addWidget(QLabel("Category:"), 1, 0)
        m_form.addWidget(self.admin_m_cat, 1, 1)
        
        self.admin_m_add = QPushButton("Add Menu Item")
        self.admin_m_add.clicked.connect(self.add_menu_item)
        self.admin_m_edit = QPushButton("Update Selected")
        self.admin_m_edit.clicked.connect(self.edit_menu_item)
        self.admin_m_del = QPushButton("Delete Selected")
        self.admin_m_del.clicked.connect(self.delete_menu_item)
        
        m_form.addWidget(self.admin_m_add, 2, 0)
        m_form.addWidget(self.admin_m_edit, 2, 1)
        m_form.addWidget(self.admin_m_del, 2, 2)
        
        m_layout.addLayout(m_form)
        self.admin_tabs.addTab(menu_tab, "Menu Configuration")

        # Tab 2: Inventory
        inv_tab = QWidget()
        i_layout = QVBoxLayout(inv_tab)
        self.inv_table = QTableWidget()
        self.inv_table.setColumnCount(5)
        self.inv_table.setHorizontalHeaderLabels(["ID", "Ingredient", "Stock", "Unit", "Min Alert"])
        i_layout.addWidget(self.inv_table)
        
        i_form = QGridLayout()
        self.inv_name = QLineEdit()
        self.inv_stock = QDoubleSpinBox()
        self.inv_unit = QComboBox()
        self.inv_unit.addItems(["kg", "liters", "pcs", "boxes"])
        self.inv_min = QDoubleSpinBox()
        
        i_form.addWidget(QLabel("Ingredient:"), 0, 0)
        i_form.addWidget(self.inv_name, 0, 1)
        i_form.addWidget(QLabel("Stock Level:"), 0, 2)
        i_form.addWidget(self.inv_stock, 0, 3)
        i_form.addWidget(QLabel("Unit:"), 1, 0)
        i_form.addWidget(self.inv_unit, 1, 1)
        i_form.addWidget(QLabel("Alert Threshold:"), 1, 2)
        i_form.addWidget(self.inv_min, 1, 3)
        
        self.add_inv_btn = QPushButton("Add Inventory")
        self.add_inv_btn.clicked.connect(self.add_inventory)
        i_form.addWidget(self.add_inv_btn, 2, 0, 1, 4)
        
        i_layout.addLayout(i_form)
        self.admin_tabs.addTab(inv_tab, "Inventory")

        # Tab 3: Employees
        emp_tab = QWidget()
        e_layout = QVBoxLayout(emp_tab)
        self.emp_table = QTableWidget()
        self.emp_table.setColumnCount(5)
        self.emp_table.setHorizontalHeaderLabels(["ID", "Full Name", "Role", "Rate/Hr", "Hire Date"])
        e_layout.addWidget(self.emp_table)
        
        e_form = QGridLayout()
        self.emp_name = QLineEdit()
        self.emp_role = QComboBox()
        self.emp_role.addItems(["Waiter", "Chef", "Manager", "Cleaner"])
        self.emp_rate = QDoubleSpinBox()
        self.emp_date = QDateEdit()
        self.emp_date.setDate(QDate.currentDate())
        
        e_form.addWidget(QLabel("Name:"), 0, 0)
        e_form.addWidget(self.emp_name, 0, 1)
        e_form.addWidget(QLabel("Role:"), 0, 2)
        e_form.addWidget(self.emp_role, 0, 3)
        e_form.addWidget(QLabel("Hourly Rate:"), 1, 0)
        e_form.addWidget(self.emp_rate, 1, 1)
        e_form.addWidget(QLabel("Hire Date:"), 1, 2)
        e_form.addWidget(self.emp_date, 1, 3)
        
        self.add_emp_btn = QPushButton("Add Employee")
        self.add_emp_btn.clicked.connect(self.add_employee)
        e_form.addWidget(self.add_emp_btn, 2, 0, 1, 4)
        
        e_layout.addLayout(e_form)
        self.admin_tabs.addTab(emp_tab, "Employees")

        # Tab 4: Reports & Analytics
        rep_tab = QWidget()
        rep_layout = QVBoxLayout(rep_tab)
        self.report_text = QListWidget()
        rep_layout.addWidget(QLabel("System Diagnostics & Reports"))
        rep_layout.addWidget(self.report_text)
        
        btn_layout = QHBoxLayout()
        self.btn_sales_report = QPushButton("Generate Sales Report")
        self.btn_sales_report.clicked.connect(self.generate_sales_report)
        self.btn_inv_report = QPushButton("Generate Inventory Alert")
        self.btn_inv_report.clicked.connect(self.generate_inv_report)
        btn_layout.addWidget(self.btn_sales_report)
        btn_layout.addWidget(self.btn_inv_report)
        
        rep_layout.addLayout(btn_layout)
        self.admin_tabs.addTab(rep_tab, "Reports")
        
        # Tab 5: Settings
        set_tab = QWidget()
        set_layout = QVBoxLayout(set_tab)
        set_layout.addWidget(QLabel("<h2>Global Settings</h2>"))
        self.tax_rate_spin = QDoubleSpinBox()
        self.tax_rate_spin.setValue(20.0)
        set_layout.addWidget(QLabel("Standard Tax Rate (%):"))
        set_layout.addWidget(self.tax_rate_spin)
        
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Light Green", "Dark Mode", "Classic Windows"])
        set_layout.addWidget(QLabel("System Theme:"))
        set_layout.addWidget(self.theme_combo)
        
        self.save_settings_btn = QPushButton("Apply Settings")
        self.save_settings_btn.clicked.connect(self.apply_settings)
        set_layout.addWidget(self.save_settings_btn)
        set_layout.addStretch()
        self.admin_tabs.addTab(set_tab, "Settings")

        self.admin_layout.addWidget(self.admin_tabs)

    # ==========================================
    # STYLES & THEMING
    # ==========================================
    def apply_styles(self):
        style = """
            QMainWindow {
                background-color: #f1f8e9;
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            }
            QLabel {
                font-size: 16px;
                color: #1b5e20;
            }
            QPushButton {
                background-color: #4caf50;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 6px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #388e3c;
            }
            QPushButton:pressed {
                background-color: #2e7d32;
            }
            QListWidget, QTableWidget {
                background-color: white;
                border: 1px solid #a5d6a7;
                border-radius: 4px;
                font-size: 16px;
            }
            QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit {
                padding: 8px;
                border: 1px solid #81c784;
                border-radius: 4px;
                background-color: white;
            }
            QGroupBox {
                border: 2px solid #81c784;
                border-radius: 8px;
                margin-top: 1ex;
                font-weight: bold;
                color: #2e7d32;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 3px 0 3px;
            }
            QTabWidget::pane {
                border: 2px solid #4caf50;
                background: white;
            }
            QTabBar::tab {
                background: #e8f5e8;
                border: 1px solid #4caf50;
                padding: 10px;
                color: #1b5e20;
                font-weight: bold;
            }
            QTabBar::tab:selected {
                background: white;
            }
        """
        self.setStyleSheet(style)

    def apply_settings(self):
        theme = self.theme_combo.currentText()
        if theme == "Dark Mode":
            self.setStyleSheet("QMainWindow { background-color: #2d2d2d; color: white; } QLabel { color: #81c784; }")
        elif theme == "Classic Windows":
            self.setStyleSheet("") # Default OS style
        else:
            self.apply_styles()
        QMessageBox.information(self, "Settings", "Settings applied successfully!")

    # ==========================================
    # LOGIC & DATA LOADING
    # ==========================================
    def switch_interface(self, interface):
        self.update_clock()
        self.customer_widget.setVisible(False)
        self.kitchen_widget.setVisible(False)
        self.staff_widget.setVisible(False)
        self.admin_widget.setVisible(False)

        if interface == "Customer POS":
            self.customer_widget.setVisible(True)
        elif interface == "Kitchen Display":
            self.kitchen_widget.setVisible(True)
            self.load_kitchen_orders()
        elif interface == "Staff/Manager Dashboard":
            self.staff_widget.setVisible(True)
        elif interface == "System Admin":
            self.admin_widget.setVisible(True)
            
        self.load_all_data()

    def load_all_data(self):
        self.update_clock()
        if not self.conn: return
        self.load_menu()
        self.load_orders()
        self.load_kitchen_orders()
        self.load_inventory()
        self.load_employees()
        self.load_reservations()

    # --- MENU LOGIC ---
    def load_menu(self):
        try:
            cursor = self.conn.cursor()
            cat = self.cat_filter.currentText()
            if cat == "All" or cat == "":
                cursor.execute("SELECT id, name, price, category FROM menu WHERE is_active=1 ORDER BY category, name")
            else:
                cursor.execute("SELECT id, name, price, category FROM menu WHERE is_active=1 AND category=? ORDER BY name", (cat,))
            items = cursor.fetchall()
            
            # Update Customer List
            self.customer_menu_list.clear()
            for item in items:
                self.customer_menu_list.addItem(f"{item[0]} | {item[1]} - {item[2]} € [{item[3]}]")
                
            # Update Admin Table
            cursor.execute("SELECT id, name, price, category FROM menu ORDER BY id")
            all_items = cursor.fetchall()
            self.admin_menu_table.setRowCount(0)
            for row_idx, row_data in enumerate(all_items):
                self.admin_menu_table.insertRow(row_idx)
                for col_idx, data in enumerate(row_data):
                    self.admin_menu_table.setItem(row_idx, col_idx, QTableWidgetItem(str(data)))
        except Exception as e:
            print("Load Menu Error:", e)

    def filter_customer_menu(self):
        self.load_menu()

    def select_admin_menu_item(self):
        selected = self.admin_menu_table.selectedItems()
        if selected:
            row = selected[0].row()
            self.selected_menu_id = int(self.admin_menu_table.item(row, 0).text())
            self.admin_m_name.setText(self.admin_menu_table.item(row, 1).text())
            self.admin_m_price.setValue(float(self.admin_menu_table.item(row, 2).text()))
            self.admin_m_cat.setCurrentText(self.admin_menu_table.item(row, 3).text())

    def add_menu_item(self):
        name = self.admin_m_name.text()
        price = self.admin_m_price.value()
        cat = self.admin_m_cat.currentText()
        if name:
            cursor = self.conn.cursor()
            cursor.execute("INSERT INTO menu (name, price, category) VALUES (?, ?, ?)", (name, price, cat))
            self.conn.commit()
            self.load_menu()
            self.admin_m_name.clear()
            QMessageBox.information(self, "Success", "Menu item added!")
        else:
            QMessageBox.warning(self, "Error", "Name cannot be empty!")

    def edit_menu_item(self):
        if self.selected_menu_id:
            name = self.admin_m_name.text()
            price = self.admin_m_price.value()
            cat = self.admin_m_cat.currentText()
            cursor = self.conn.cursor()
            cursor.execute("UPDATE menu SET name=?, price=?, category=? WHERE id=?", (name, price, cat, self.selected_menu_id))
            self.conn.commit()
            self.load_menu()
            QMessageBox.information(self, "Success", "Menu item updated!")

    def delete_menu_item(self):
        if self.selected_menu_id:
            reply = QMessageBox.question(self, "Confirm", "Delete item?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                cursor = self.conn.cursor()
                cursor.execute("UPDATE menu SET is_active=0 WHERE id=?", (self.selected_menu_id,))
                self.conn.commit()
                self.load_menu()

    # --- ORDER LOGIC ---
    def place_order(self):
        selected = self.customer_menu_list.currentItem()
        if not selected:
            QMessageBox.warning(self, "Wait", "Please select an item from the menu.")
            return
            
        try:
            menu_id = int(selected.text().split(" | ")[0])
            qty = self.quantity_spin.value()
            table = self.table_number_spin.value()
            
            cursor = self.conn.cursor()
            cursor.execute("INSERT INTO orders (menu_id, quantity, table_number) VALUES (?, ?, ?)", (menu_id, qty, table))
            self.conn.commit()
            
            # Fetch price to show total
            cursor.execute("SELECT price, name FROM menu WHERE id=?", (menu_id,))
            price, name = cursor.fetchone()
            total = price * qty
            
            QMessageBox.information(self, "Order Placed", f"Ordered {qty}x {name} for Table {table}.\nTotal: {total} €")
            self.load_orders()
            self.load_kitchen_orders()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def load_orders(self):
        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                SELECT o.id, m.name, o.quantity, o.table_number, o.status 
                FROM orders o JOIN menu m ON o.menu_id = m.id 
                ORDER BY o.id DESC LIMIT 100
            """)
            orders = cursor.fetchall()
            self.staff_orders_list.clear()
            for o in orders:
                self.staff_orders_list.addItem(f"Order #{o[0]} | Table {o[3]} | {o[2]}x {o[1]} | Status: {o[4]}")
        except Exception as e:
            print("Load Orders Error:", e)

    def load_kitchen_orders(self):
        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                SELECT o.id, m.name, o.quantity, o.table_number 
                FROM orders o JOIN menu m ON o.menu_id = m.id 
                WHERE o.status = 'Preparing'
                ORDER BY o.id ASC
            """)
            orders = cursor.fetchall()
            self.kds_table.setRowCount(0)
            for row_idx, row_data in enumerate(orders):
                self.kds_table.insertRow(row_idx)
                for col_idx, data in enumerate(row_data):
                    self.kds_table.setItem(row_idx, col_idx, QTableWidgetItem(str(data)))
                
                # Add action button to mark as ready
                btn = QPushButton("Mark Ready")
                btn.clicked.connect(lambda checked, oid=row_data[0]: self.mark_order_ready(oid))
                self.kds_table.setCellWidget(row_idx, 4, btn)
        except Exception as e:
            print("Load KDS Error:", e)

    def mark_order_ready(self, order_id):
        try:
            cursor = self.conn.cursor()
            cursor.execute("UPDATE orders SET status='Ready' WHERE id=?", (order_id,))
            self.conn.commit()
            self.load_kitchen_orders()
            self.load_orders()
        except Exception as e:
            print(e)

    def update_order_status(self):
        selected = self.staff_orders_list.currentItem()
        if selected:
            order_id = int(selected.text().split(" | ")[0].replace("Order #", ""))
            new_status = self.staff_status_combo.currentText()
            cursor = self.conn.cursor()
            cursor.execute("UPDATE orders SET status=? WHERE id=?", (new_status, order_id))
            self.conn.commit()
            self.load_orders()
            self.load_kitchen_orders()

    def delete_order(self):
        selected = self.staff_orders_list.currentItem()
        if selected:
            order_id = int(selected.text().split(" | ")[0].replace("Order #", ""))
            cursor = self.conn.cursor()
            cursor.execute("DELETE FROM orders WHERE id=?", (order_id,))
            self.conn.commit()
            self.load_orders()

    # --- LOYALTY LOGIC ---
    def check_loyalty(self):
        phone = self.loyalty_phone.text()
        if not phone: return
        cursor = self.conn.cursor()
        cursor.execute("SELECT name, points FROM loyalty_customers WHERE phone=?", (phone,))
        res = cursor.fetchone()
        if res:
            self.loyalty_status.setText(f"Welcome back, {res[0]}! Points: {res[1]}")
        else:
            self.loyalty_status.setText("New customer. Can register at checkout.")

    # --- RESERVATION LOGIC ---
    def add_reservation(self):
        name = self.res_name.text()
        pax = self.res_pax.value()
        date = self.res_date.date().toString("yyyy-MM-dd")
        time = self.res_time.currentText()
        if name:
            cursor = self.conn.cursor()
            cursor.execute("INSERT INTO reservations (customer_name, pax, res_date, res_time) VALUES (?, ?, ?, ?)", (name, pax, date, time))
            self.conn.commit()
            self.load_reservations()
            self.res_name.clear()
            QMessageBox.information(self, "Success", "Reservation Added!")
            
    def load_reservations(self):
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT id, customer_name, pax, res_date, res_time, status FROM reservations ORDER BY res_date, res_time")
            res_data = cursor.fetchall()
            self.res_table.setRowCount(0)
            for row_idx, row_data in enumerate(res_data):
                self.res_table.insertRow(row_idx)
                for col_idx, data in enumerate(row_data):
                    self.res_table.setItem(row_idx, col_idx, QTableWidgetItem(str(data)))
        except Exception as e:
            print("Load Res Error:", e)

    # --- INVENTORY LOGIC ---
    def add_inventory(self):
        name = self.inv_name.text()
        stock = self.inv_stock.value()
        unit = self.inv_unit.currentText()
        min_lvl = self.inv_min.value()
        if name:
            cursor = self.conn.cursor()
            cursor.execute("INSERT INTO inventory (ingredient_name, stock_level, unit, min_threshold) VALUES (?, ?, ?, ?)", (name, stock, unit, min_lvl))
            self.conn.commit()
            self.load_inventory()
            self.inv_name.clear()

    def load_inventory(self):
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT id, ingredient_name, stock_level, unit, min_threshold FROM inventory")
            data = cursor.fetchall()
            self.inv_table.setRowCount(0)
            for row_idx, row_data in enumerate(data):
                self.inv_table.insertRow(row_idx)
                for col_idx, item in enumerate(row_data):
                    self.inv_table.setItem(row_idx, col_idx, QTableWidgetItem(str(item)))
        except Exception as e:
            print("Load Inv Error:", e)

    # --- EMPLOYEE LOGIC ---
    def add_employee(self):
        name = self.emp_name.text()
        role = self.emp_role.currentText()
        rate = self.emp_rate.value()
        date = self.emp_date.date().toString("yyyy-MM-dd")
        if name:
            cursor = self.conn.cursor()
            cursor.execute("INSERT INTO employees (full_name, role, hourly_rate, hire_date) VALUES (?, ?, ?, ?)", (name, role, rate, date))
            self.conn.commit()
            self.load_employees()
            self.emp_name.clear()

    def load_employees(self):
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT id, full_name, role, hourly_rate, hire_date FROM employees")
            data = cursor.fetchall()
            self.emp_table.setRowCount(0)
            for row_idx, row_data in enumerate(data):
                self.emp_table.insertRow(row_idx)
                for col_idx, item in enumerate(row_data):
                    self.emp_table.setItem(row_idx, col_idx, QTableWidgetItem(str(item)))
        except Exception as e:
            print("Load Emp Error:", e)

    # --- REPORTS & EXPORT ---
    def generate_sales_report(self):
        self.report_text.clear()
        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                SELECT m.name, SUM(o.quantity), SUM(o.quantity * m.price)
                FROM orders o JOIN menu m ON o.menu_id = m.id
                GROUP BY m.id
            """)
            data = cursor.fetchall()
            total_rev = 0
            self.report_text.addItem("=== SALES REPORT ===")
            for row in data:
                self.report_text.addItem(f"Item: {row[0]} | Sold: {row[1]} | Revenue: {row[2]} €")
                total_rev += row[2]
            self.report_text.addItem(f"-------------------")
            self.report_text.addItem(f"TOTAL REVENUE: {total_rev} €")
        except Exception as e:
            self.report_text.addItem(f"Error generating report: {str(e)}")

    def generate_inv_report(self):
        self.report_text.clear()
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT ingredient_name, stock_level, min_threshold FROM inventory WHERE stock_level <= min_threshold")
            data = cursor.fetchall()
            self.report_text.addItem("=== INVENTORY ALERTS ===")
            if not data:
                self.report_text.addItem("All stock levels are optimal.")
            for row in data:
                self.report_text.addItem(f"WARNING: {row[0]} is running low! Current: {row[1]}, Min: {row[2]}")
        except Exception as e:
            self.report_text.addItem(f"Error generating report: {str(e)}")

    def export_orders_csv(self):
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT * FROM orders")
            data = cursor.fetchall()
            with open("orders_export.csv", "w", newline='') as f:
                writer = csv.writer(f)
                writer.writerow(["ID", "MenuID", "Qty", "Status", "Time", "Table", "CustomerID"])
                writer.writerows(data)
            QMessageBox.information(self, "Export", "Orders exported to orders_export.csv successfully.")
        except Exception as e:
            QMessageBox.critical(self, "Export Error", str(e))

    def show_about(self):
        QMessageBox.about(self, "About", "PyRestaurant Management System PRO\nVersion 2.0\nExpanded for Refactoring Project")

    def show_manual(self):
        QMessageBox.information(self, "Manual", "Select mode from top dropdown.\nAdmin configures menu.\nCustomer places orders.\nStaff manages status.")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = RestaurantApp()
    window.show()
    sys.exit(app.exec())