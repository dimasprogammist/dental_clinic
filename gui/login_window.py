# gui/login_window.py
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *
from auth.auth_service import AuthService, UserSession
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class LoginWindow(QDialog):
    """
    Окно входа в систему.
    Стильное, с анимацией и защитой от перебора паролей.
    """

    login_successful = pyqtSignal(UserSession)

    def __init__(self):
        super().__init__()
        self.auth_service = AuthService()
        self.session: Optional[UserSession] = None
        self.init_ui()
        self.apply_style()

        # Центрируем окно
        self.center_on_screen()

    def init_ui(self):
        """Создание интерфейса"""
        self.setWindowTitle("Вход в систему")
        self.setFixedSize(450, 550)
        self.setWindowFlags(Qt.WindowType.WindowCloseButtonHint |
                            Qt.WindowType.WindowTitleHint)

        # Главный layout
        main_layout = QVBoxLayout()
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(40, 30, 40, 30)

        # === Верхняя часть с иконкой ===
        top_layout = QVBoxLayout()

        # Иконка (зуб)
        icon_label = QLabel("🦷")
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label.setStyleSheet("font-size: 64px;")
        top_layout.addWidget(icon_label)

        # Название
        title = QLabel("Стоматологическая клиника")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("""
            font-size: 22px;
            font-weight: bold;
            color: #2c3e50;
            margin-top: 10px;
        """)
        top_layout.addWidget(title)

        # Подзаголовок
        subtitle = QLabel("Система управления записями")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("font-size: 14px; color: #7f8c8d;")
        top_layout.addWidget(subtitle)

        main_layout.addLayout(top_layout)
        main_layout.addSpacing(20)

        # === Форма входа ===
        form_layout = QVBoxLayout()
        form_layout.setSpacing(10)

        # Логин
        login_label = QLabel("Логин")
        login_label.setStyleSheet("font-weight: bold; color: #34495e;")
        form_layout.addWidget(login_label)

        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("Введите имя пользователя")
        self.username_input.setMinimumHeight(42)
        self.username_input.setStyleSheet(self._input_style())
        self.username_input.textChanged.connect(self._clear_error)
        form_layout.addWidget(self.username_input)

        # Пароль
        password_label = QLabel("Пароль")
        password_label.setStyleSheet("font-weight: bold; color: #34495e; margin-top: 5px;")
        form_layout.addWidget(password_label)

        # Контейнер для пароля с кнопкой показать/скрыть
        password_container = QHBoxLayout()
        password_container.setSpacing(0)

        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("Введите пароль")
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setMinimumHeight(42)
        self.password_input.setStyleSheet(self._input_style(has_button=True))
        self.password_input.textChanged.connect(self._clear_error)
        password_container.addWidget(self.password_input)

        # Кнопка показать пароль
        self.show_password_btn = QPushButton("👁")
        self.show_password_btn.setFixedSize(42, 42)
        self.show_password_btn.setCheckable(True)
        self.show_password_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.show_password_btn.setStyleSheet("""
            QPushButton {
                background: white;
                border: 2px solid #dcdde1;
                border-left: none;
                border-radius: 0 8px 8px 0;
                font-size: 18px;
            }
            QPushButton:hover {
                background: #f5f6fa;
            }
            QPushButton:checked {
                background: #3498db;
                border-color: #3498db;
            }
        """)
        self.show_password_btn.toggled.connect(self._toggle_password_visibility)
        password_container.addWidget(self.show_password_btn)

        form_layout.addLayout(password_container)

        main_layout.addLayout(form_layout)

        # === Сообщение об ошибке ===
        self.error_label = QLabel("")
        self.error_label.setStyleSheet("""
            color: #e74c3c;
            font-weight: bold;
            padding: 10px;
            background: #fde8e8;
            border-radius: 5px;
        """)
        self.error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        main_layout.addWidget(self.error_label)

        # === Кнопка входа ===
        self.login_btn = QPushButton("Войти")
        self.login_btn.setMinimumHeight(45)
        self.login_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.login_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #3498db, stop:1 #2980b9);
                color: white;
                border: none;
                border-radius: 8px;
                font-size: 16px;
                font-weight: bold;
                margin-top: 10px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #2980b9, stop:1 #2471a3);
            }
            QPushButton:pressed {
                background: #2471a3;
            }
            QPushButton:disabled {
                background: #bdc3c7;
            }
        """)
        self.login_btn.clicked.connect(self._authenticate)
        main_layout.addWidget(self.login_btn)

        # === Нижняя часть ===
        bottom_layout = QVBoxLayout()

        # Забыли пароль
        forgot_btn = QPushButton("Забыли пароль? Обратитесь к администратору")
        forgot_btn.setFlat(True)
        forgot_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        forgot_btn.setStyleSheet("""
            QPushButton {
                color: #7f8c8d;
                font-size: 12px;
                text-decoration: underline;
                border: none;
                padding: 5px;
            }
            QPushButton:hover {
                color: #3498db;
            }
        """)
        forgot_btn.clicked.connect(self._show_forgot_password_info)
        bottom_layout.addWidget(forgot_btn)

        # Версия
        version = QLabel("Версия 1.0.0")
        version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        version.setStyleSheet("color: #bdc3c7; font-size: 11px;")
        bottom_layout.addWidget(version)

        main_layout.addLayout(bottom_layout)

        self.setLayout(main_layout)

        # Устанавливаем фокус на поле логина
        self.username_input.setFocus()

        # Enter = нажать кнопку Войти
        self.login_btn.setDefault(True)

    def _input_style(self, has_button: bool = False) -> str:
        """Стиль для полей ввода"""
        border_radius = "8px 0 0 8px" if has_button else "8px"
        return f"""
            QLineEdit {{
                padding: 10px 15px;
                border: 2px solid #dcdde1;
                border-radius: {border_radius};
                font-size: 14px;
                background: white;
            }}
            QLineEdit:focus {{
                border-color: #3498db;
                background: #f8f9fa;
            }}
        """

    def apply_style(self):
        """Применение стилей ко всему окну"""
        self.setStyleSheet("""
            QDialog {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #ffffff, stop:1 #f5f6fa);
            }
        """)

    def center_on_screen(self):
        """Центрирование окна на экране"""
        screen = QApplication.primaryScreen().geometry()
        x = (screen.width() - self.width()) // 2
        y = (screen.height() - self.height()) // 2
        self.move(x, y)

    def _toggle_password_visibility(self, checked: bool):
        """Переключение видимости пароля"""
        if checked:
            self.password_input.setEchoMode(QLineEdit.EchoMode.Normal)
            self.show_password_btn.setText("🔒")
        else:
            self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
            self.show_password_btn.setText("👁")

    def _clear_error(self):
        """Очистка сообщения об ошибке"""
        self.error_label.hide()
        self.error_label.setText("")
        self.login_btn.setEnabled(True)

    def _show_error(self, message: str):
        """Показать сообщение об ошибке"""
        self.error_label.setText(message)
        self.error_label.show()
        self.password_input.clear()
        self.password_input.setFocus()

        # Анимация встряхивания
        self._shake_window()

    def _shake_window(self):
        """Анимация встряхивания окна при ошибке"""
        animation = QPropertyAnimation(self, b"pos")
        animation.setDuration(100)
        animation.setLoopCount(3)

        original_pos = self.pos()

        animation.setKeyValueAt(0, original_pos)
        animation.setKeyValueAt(0.25, original_pos + QPoint(10, 0))
        animation.setKeyValueAt(0.5, original_pos + QPoint(-10, 0))
        animation.setKeyValueAt(0.75, original_pos + QPoint(10, 0))
        animation.setKeyValueAt(1, original_pos)

        animation.start()

    def _authenticate(self):
        """Процесс аутентификации"""
        username = self.username_input.text().strip()
        password = self.password_input.text()

        # Проверка на пустые поля
        if not username:
            self._show_error("Введите имя пользователя")
            self.username_input.setFocus()
            return

        if not password:
            self._show_error("Введите пароль")
            return

        # Блокируем кнопку на время проверки
        self.login_btn.setEnabled(False)
        self.login_btn.setText("Входим...")

        # Имитация небольшой задержки (чтобы не было мгновенного ответа)
        QTimer.singleShot(300, lambda: self._do_login(username, password))

    def _do_login(self, username: str, password: str):
        """Выполнение входа"""
        success, message, session = self.auth_service.login(username, password)

        if success and session:
            self.session = session
            self.login_successful.emit(session)
            self.accept()
        else:
            self._show_error(message)
            self.login_btn.setEnabled(True)
            self.login_btn.setText("Войти")

    def _show_forgot_password_info(self):
        """Информация о восстановлении пароля"""
        QMessageBox.information(
            self,
            "Забыли пароль?",
            "Для восстановления пароля обратитесь к администратору системы.\n\n"
            "Администратор может создать новый пароль для вашей учетной записи.",
            QMessageBox.StandardButton.Ok
        )

    def get_authenticated_user(self) -> Optional[UserSession]:
        """Возвращает авторизованного пользователя"""
        return self.session

    def keyPressEvent(self, event):
        """Обработка клавиш"""
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        elif event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self.username_input.hasFocus():
                self.password_input.setFocus()
            else:
                self._authenticate()
        else:
            super().keyPressEvent(event)