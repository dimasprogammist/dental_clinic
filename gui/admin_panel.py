# gui/admin_panel.py
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *
from auth.auth_service import AuthService, UserSession
from typing import List


class AdminPanel(QDialog):
    """Панель управления врачами (только для админа)"""

    def __init__(self, parent=None, user: UserSession = None):
        super().__init__(parent)
        self.user = user
        self.auth_service = AuthService()
        self.init_ui()
        self.load_users()

    def init_ui(self):
        """Создание интерфейса"""
        self.setWindowTitle("⚙️ Управление пользователями")
        self.setMinimumSize(700, 500)

        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)

        # Заголовок
        title = QLabel("👨‍⚕️ Управление врачами и администраторами")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #2c3e50;")
        layout.addWidget(title)

        # Таблица пользователей
        self.users_table = QTableWidget()
        self.users_table.setColumnCount(6)
        self.users_table.setHorizontalHeaderLabels([
            "ID", "Логин", "ФИО", "Роль", "Специализация", "Активен"
        ])
        self.users_table.setAlternatingRowColors(True)
        self.users_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.users_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.users_table.horizontalHeader().setStretchLastSection(True)
        self.users_table.verticalHeader().setVisible(False)
        self.users_table.setStyleSheet("""
            QTableWidget {
                border: 1px solid #bdc3c7;
                border-radius: 5px;
                font-size: 13px;
            }
            QHeaderView::section {
                background: #34495e;
                color: white;
                padding: 8px;
                font-weight: bold;
            }
        """)
        layout.addWidget(self.users_table)

        # Кнопки управления
        btn_layout = QHBoxLayout()

        add_btn = QPushButton("➕ Добавить врача")
        add_btn.clicked.connect(self._add_user)
        add_btn.setStyleSheet(self._btn_style('#27ae60'))
        btn_layout.addWidget(add_btn)

        toggle_btn = QPushButton("🔄 Вкл/Выкл")
        toggle_btn.clicked.connect(self._toggle_user)
        toggle_btn.setStyleSheet(self._btn_style('#f39c12'))
        btn_layout.addWidget(toggle_btn)

        reset_password_btn = QPushButton("🔑 Сбросить пароль")
        reset_password_btn.clicked.connect(self._reset_password)
        reset_password_btn.setStyleSheet(self._btn_style('#3498db'))
        btn_layout.addWidget(reset_password_btn)

        layout.addLayout(btn_layout)

        # Кнопка закрыть
        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(self.accept)
        close_btn.setStyleSheet(self._btn_style('#95a5a6'))
        layout.addWidget(close_btn)

        self.setLayout(layout)

    def _btn_style(self, color: str) -> str:
        """Стиль кнопки"""
        return f"""
            QPushButton {{
                background: {color};
                color: white;
                border: none;
                border-radius: 5px;
                padding: 10px 15px;
                font-weight: bold;
                font-size: 13px;
            }}
            QPushButton:hover {{ opacity: 0.9; }}
        """

    def load_users(self):
        """Загрузка списка пользователей"""
        users = self.auth_service.get_all_users()

        self.users_table.setRowCount(len(users))

        for row, user in enumerate(users):
            self.users_table.setItem(row, 0, QTableWidgetItem(str(user['id'])))
            self.users_table.setItem(row, 1, QTableWidgetItem(user['username']))

            full_name = f"{user['last_name']} {user['first_name']}"
            self.users_table.setItem(row, 2, QTableWidgetItem(full_name))

            role_text = "👑 Админ" if user['role'] == 'admin' else "👨‍⚕️ Врач"
            self.users_table.setItem(row, 3, QTableWidgetItem(role_text))

            self.users_table.setItem(row, 4, QTableWidgetItem(user.get('specialization', '')))

            active_text = "✅ Да" if user['is_active'] else "❌ Нет"
            active_item = QTableWidgetItem(active_text)
            if not user['is_active']:
                active_item.setForeground(QColor('#e74c3c'))
            self.users_table.setItem(row, 5, active_item)

    def _add_user(self):
        """Добавление нового пользователя"""
        dialog = AddUserDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            data = dialog.get_data()

            success, message = self.auth_service.create_user(
                username=data['username'],
                password=data['password'],
                first_name=data['first_name'],
                last_name=data['last_name'],
                role=data['role'],
                specialization=data.get('specialization', '')
            )

            if success:
                QMessageBox.information(self, "Успех", message)
                self.load_users()
            else:
                QMessageBox.critical(self, "Ошибка", message)

    def _toggle_user(self):
        """Включить/выключить пользователя"""
        current_row = self.users_table.currentRow()
        if current_row < 0:
            QMessageBox.warning(self, "Внимание", "Выберите пользователя")
            return

        user_id = int(self.users_table.item(current_row, 0).text())

        success, message = self.auth_service.toggle_user_active(user_id)

        if success:
            QMessageBox.information(self, "Успех", message)
            self.load_users()
        else:
            QMessageBox.critical(self, "Ошибка", message)

    def _reset_password(self):
        """Сброс пароля пользователя"""
        QMessageBox.information(
            self,
            "Сброс пароля",
            "Для сброса пароля обратитесь к разработчику.\n\n"
            "В текущей версии пароль можно изменить только через вход в систему."
        )


class AddUserDialog(QDialog):
    """Диалог добавления нового пользователя"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Добавить пользователя")
        self.setFixedSize(450, 400)
        self.init_ui()

    def init_ui(self):
        """Создание интерфейса"""
        layout = QVBoxLayout()
        layout.setSpacing(15)

        form = QFormLayout()
        form.setSpacing(10)

        # Логин
        self.username_edit = QLineEdit()
        self.username_edit.setPlaceholderText("doctor_ivanov")
        self._style_input(self.username_edit)
        form.addRow("Логин:", self.username_edit)

        # Пароль
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setPlaceholderText("Минимум 8 символов")
        self._style_input(self.password_edit)
        form.addRow("Пароль:", self.password_edit)

        # Фамилия
        self.last_name_edit = QLineEdit()
        self.last_name_edit.setPlaceholderText("Иванов")
        self._style_input(self.last_name_edit)
        form.addRow("Фамилия:", self.last_name_edit)

        # Имя
        self.first_name_edit = QLineEdit()
        self.first_name_edit.setPlaceholderText("Иван")
        self._style_input(self.first_name_edit)
        form.addRow("Имя:", self.first_name_edit)

        # Роль
        self.role_combo = QComboBox()
        self.role_combo.addItems(["doctor", "admin"])
        self._style_input(self.role_combo)
        form.addRow("Роль:", self.role_combo)

        # Специализация
        self.spec_edit = QLineEdit()
        self.spec_edit.setPlaceholderText("Терапевт, Хирург, Ортодонт...")
        self._style_input(self.spec_edit)
        form.addRow("Специализация:", self.spec_edit)

        layout.addLayout(form)

        # Кнопки
        buttons = QHBoxLayout()

        save_btn = QPushButton("Сохранить")
        save_btn.clicked.connect(self._validate_and_save)
        save_btn.setStyleSheet("""
            QPushButton {
                background: #27ae60; color: white;
                border: none; border-radius: 5px;
                padding: 10px; font-weight: bold;
            }
        """)
        buttons.addWidget(save_btn)

        cancel_btn = QPushButton("Отмена")
        cancel_btn.clicked.connect(self.reject)
        cancel_btn.setStyleSheet("""
            QPushButton {
                background: #95a5a6; color: white;
                border: none; border-radius: 5px;
                padding: 10px;
            }
        """)
        buttons.addWidget(cancel_btn)

        layout.addLayout(buttons)
        self.setLayout(layout)

    def _style_input(self, widget):
        """Стиль поля ввода"""
        widget.setStyleSheet("""
            QLineEdit, QComboBox {
                padding: 8px;
                border: 2px solid #dcdde1;
                border-radius: 5px;
                font-size: 14px;
                min-height: 35px;
            }
            QLineEdit:focus, QComboBox:focus {
                border-color: #3498db;
            }
        """)

    def _validate_and_save(self):
        """Валидация и сохранение"""
        if not self.username_edit.text().strip():
            QMessageBox.warning(self, "Ошибка", "Введите логин")
            return

        if len(self.password_edit.text()) < 8:
            QMessageBox.warning(self, "Ошибка", "Пароль должен быть минимум 8 символов")
            return

        if not self.last_name_edit.text().strip():
            QMessageBox.warning(self, "Ошибка", "Введите фамилию")
            return

        self.accept()

    def get_data(self) -> dict:
        """Получить данные формы"""
        return {
            'username': self.username_edit.text().strip(),
            'password': self.password_edit.text(),
            'first_name': self.first_name_edit.text().strip(),
            'last_name': self.last_name_edit.text().strip(),
            'role': self.role_combo.currentText(),
            'specialization': self.spec_edit.text().strip()
        }