# gui/main_window.py
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *
from auth.auth_service import UserSession
from database.queries import PatientRepository, AppointmentRepository
from gui.dialogs.patient_dialog import PatientDialog
from gui.dialogs.appointment_dialog import AppointmentDialog
from gui.widgets.patient_table import PatientTableWidget
from gui.widgets.calendar_widget import CalendarWidget
from datetime import date, datetime
import logging

logger = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    """Главное окно приложения после входа"""

    def __init__(self, user: UserSession):
        super().__init__()
        self.user = user
        self.patient_repo = PatientRepository()
        self.appointment_repo = AppointmentRepository()

        self.init_ui()
        self.apply_permissions()
        self.load_today_appointments()
        self.update_status_bar()

    def init_ui(self):
        """Создание интерфейса главного окна"""
        self.setWindowTitle(f"Стоматологическая клиника - {self.user.full_name}")
        self.setMinimumSize(1200, 700)

        # Центральный виджет
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        # Главный layout
        main_layout = QVBoxLayout()
        main_layout.setSpacing(0)
        main_layout.setContentsMargins(0, 0, 0, 0)
        central_widget.setLayout(main_layout)

        # === Меню бар ===
        self._create_menu_bar()

        # === Панель инструментов ===
        self._create_toolbar()
        main_layout.addWidget(self.toolbar)

        # === Основной контент ===
        content_layout = QHBoxLayout()
        content_layout.setSpacing(10)
        content_layout.setContentsMargins(10, 10, 10, 10)

        # Левая панель - пациенты
        left_panel = self._create_patients_panel()
        content_layout.addWidget(left_panel, 1)

        # Правая панель - календарь и записи
        right_panel = self._create_appointments_panel()
        content_layout.addWidget(right_panel, 2)

        main_layout.addLayout(content_layout)

        # === Статус бар ===
        self._create_status_bar()

    def _create_menu_bar(self):
        """Создание меню"""
        menubar = self.menuBar()

        # Меню Файл
        file_menu = menubar.addMenu("📁 Файл")

        backup_action = QAction("💾 Создать бэкап", self)
        backup_action.triggered.connect(self._create_backup)
        file_menu.addAction(backup_action)

        file_menu.addSeparator()

        exit_action = QAction("🚪 Выход", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # Меню Пациенты
        patients_menu = menubar.addMenu("👥 Пациенты")

        add_patient_action = QAction("➕ Новый пациент", self)
        add_patient_action.setShortcut("Ctrl+N")
        add_patient_action.triggered.connect(self._add_patient)
        patients_menu.addAction(add_patient_action)

        patients_menu.addSeparator()

        export_action = QAction("📊 Экспорт в Excel", self)
        export_action.triggered.connect(self._export_patients)
        patients_menu.addAction(export_action)

        # Меню Администрирование (только для админа)
        if self.user.is_admin:
            admin_menu = menubar.addMenu("⚙️ Администрирование")

            users_action = QAction("👨‍⚕️ Управление врачами", self)
            users_action.triggered.connect(self._manage_users)
            admin_menu.addAction(users_action)

            settings_action = QAction("🔧 Настройки", self)
            settings_action.triggered.connect(self._open_settings)
            admin_menu.addAction(settings_action)

        # Меню Помощь
        help_menu = menubar.addMenu("❓ Помощь")

        about_action = QAction("ℹ️ О программе", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)

    def _create_toolbar(self):
        """Создание панели инструментов"""
        self.toolbar = QToolBar()
        self.toolbar.setMovable(False)
        self.toolbar.setStyleSheet("""
            QToolBar {
                background: #2c3e50;
                padding: 5px;
                spacing: 10px;
            }
            QToolButton {
                color: white;
                font-size: 13px;
                padding: 8px 15px;
                border-radius: 5px;
            }
            QToolButton:hover {
                background: #34495e;
            }
            QToolButton:pressed {
                background: #2980b9;
            }
        """)

        # Кнопки быстрого доступа
        self._add_toolbar_button("➕ Новый пациент", self._add_patient, "Ctrl+N")
        self._add_toolbar_button("📅 Новая запись", self._add_appointment, "Ctrl+A")
        self.toolbar.addSeparator()
        self._add_toolbar_button("🔄 Обновить", self._refresh_all, "F5")

        # Поиск
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.toolbar.addWidget(spacer)

        search_label = QLabel("🔍")
        search_label.setStyleSheet("color: white; font-size: 18px; padding: 5px;")
        self.toolbar.addWidget(search_label)

        self.global_search = QLineEdit()
        self.global_search.setPlaceholderText("Поиск пациента...")
        self.global_search.setMinimumWidth(250)
        self.global_search.setStyleSheet("""
            QLineEdit {
                padding: 8px;
                border: none;
                border-radius: 15px;
                background: rgba(255, 255, 255, 0.2);
                color: white;
                font-size: 13px;
            }
            QLineEdit::placeholder {
                color: rgba(255, 255, 255, 0.6);
            }
        """)
        self.global_search.textChanged.connect(self._search_patients)
        self.toolbar.addWidget(self.global_search)

        # Информация о пользователе
        user_info = QLabel(f"👤 {self.user.full_name} ({self.user.role})")
        user_info.setStyleSheet("color: white; padding: 5px 15px; font-weight: bold;")
        self.toolbar.addWidget(user_info)

    def _add_toolbar_button(self, text: str, slot, shortcut: str = None):
        """Добавление кнопки на панель инструментов"""
        btn = QToolButton()
        btn.setText(text)
        btn.clicked.connect(slot)
        if shortcut:
            btn.setShortcut(QKeySequence(shortcut))
        self.toolbar.addWidget(btn)
        return btn

    def _create_patients_panel(self) -> QWidget:
        """Создание панели пациентов"""
        panel = QWidget()
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        panel.setLayout(layout)

        # Заголовок
        title = QLabel("👥 Пациенты")
        title.setStyleSheet("""
            font-size: 18px;
            font-weight: bold;
            color: #2c3e50;
            padding: 10px;
            background: #ecf0f1;
            border-radius: 5px;
        """)
        layout.addWidget(title)

        # Таблица пациентов
        self.patient_table = PatientTableWidget()
        self.patient_table.patient_double_clicked.connect(self._edit_patient)
        layout.addWidget(self.patient_table)

        # Кнопки управления
        btn_layout = QHBoxLayout()

        add_btn = QPushButton("➕ Новый")
        add_btn.clicked.connect(self._add_patient)
        add_btn.setStyleSheet(self._button_style('#27ae60'))
        btn_layout.addWidget(add_btn)

        edit_btn = QPushButton("✏️ Изменить")
        edit_btn.clicked.connect(lambda: self._edit_patient(self.patient_table.get_selected_patient_id()))
        edit_btn.setStyleSheet(self._button_style('#2980b9'))
        btn_layout.addWidget(edit_btn)

        delete_btn = QPushButton("🗑️ Удалить")
        delete_btn.clicked.connect(self._delete_patient)
        delete_btn.setStyleSheet(self._button_style('#e74c3c'))
        btn_layout.addWidget(delete_btn)

        layout.addLayout(btn_layout)

        return panel

    def _create_appointments_panel(self) -> QWidget:
        """Создание панели записей"""
        panel = QWidget()
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        panel.setLayout(layout)

        # Заголовок
        title = QLabel("📅 Записи на прием")
        title.setStyleSheet("""
            font-size: 18px;
            font-weight: bold;
            color: #2c3e50;
            padding: 10px;
            background: #ecf0f1;
            border-radius: 5px;
        """)
        layout.addWidget(title)

        # Календарь и список записей
        splitter = QSplitter(Qt.Orientation.Vertical)

        # Календарь
        self.calendar = CalendarWidget()
        self.calendar.clicked.connect(self._date_selected)
        splitter.addWidget(self.calendar)

        # Список записей на выбранную дату
        appointments_widget = QWidget()
        appointments_layout = QVBoxLayout()
        appointments_widget.setLayout(appointments_layout)

        self.appointments_label = QLabel(f"Записи на {date.today().strftime('%d.%m.%Y')}:")
        self.appointments_label.setStyleSheet("font-weight: bold; padding: 5px;")
        appointments_layout.addWidget(self.appointments_label)

        self.appointments_list = QListWidget()
        self.appointments_list.setAlternatingRowColors(True)
        self.appointments_list.doubleClicked.connect(self._edit_appointment)
        self.appointments_list.setStyleSheet("""
            QListWidget {
                border: 1px solid #bdc3c7;
                border-radius: 5px;
                font-size: 13px;
            }
            QListWidget::item {
                padding: 8px;
                border-bottom: 1px solid #ecf0f1;
            }
            QListWidget::item:selected {
                background: #3498db;
                color: white;
            }
        """)
        appointments_layout.addWidget(self.appointments_list)

        splitter.addWidget(appointments_widget)

        layout.addWidget(splitter)

        # Кнопки управления записями
        btn_layout = QHBoxLayout()

        add_appointment_btn = QPushButton("📅 Новая запись")
        add_appointment_btn.clicked.connect(self._add_appointment)
        add_appointment_btn.setStyleSheet(self._button_style('#27ae60'))
        btn_layout.addWidget(add_appointment_btn)

        complete_btn = QPushButton("✅ Завершить")
        complete_btn.clicked.connect(self._complete_appointment)
        complete_btn.setStyleSheet(self._button_style('#2980b9'))
        btn_layout.addWidget(complete_btn)

        cancel_btn = QPushButton("❌ Отменить")
        cancel_btn.clicked.connect(self._cancel_appointment)
        cancel_btn.setStyleSheet(self._button_style('#e74c3c'))
        btn_layout.addWidget(cancel_btn)

        layout.addLayout(btn_layout)

        return panel

    def _create_status_bar(self):
        """Создание статус бара"""
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

        # Статус БД
        self.db_status_label = QLabel()
        self.status_bar.addWidget(self.db_status_label)

        self.status_bar.addPermanentWidget(QWidget())  # Растягивающийся спейсер

        # Количество пациентов
        self.patients_count_label = QLabel()
        self.status_bar.addPermanentWidget(self.patients_count_label)

        # Время
        self.time_label = QLabel()
        self.status_bar.addPermanentWidget(self.time_label)

        # Таймер обновления времени
        timer = QTimer()
        timer.timeout.connect(self._update_time)
        timer.start(1000)
        self._update_time()

    def _button_style(self, color: str) -> str:
        """Стиль для кнопок"""
        return f"""
            QPushButton {{
                background: {color};
                color: white;
                border: none;
                padding: 8px 15px;
                border-radius: 5px;
                font-weight: bold;
                font-size: 12px;
            }}
            QPushButton:hover {{
                opacity: 0.9;
            }}
            QPushButton:pressed {{
                opacity: 0.7;
            }}
        """

    def apply_permissions(self):
        """Применение прав доступа"""
        if not self.user.is_admin:
            # Скрываем админские функции
            pass

    def load_today_appointments(self):
        """Загрузка записей на сегодня"""
        today = date.today()
        self._date_selected(today)

    def _date_selected(self, selected_date: date):
        """Обработка выбора даты в календаре"""
        self.appointments_label.setText(f"Записи на {selected_date.strftime('%d.%m.%Y')}:")

        # Загружаем записи
        appointments = self.appointment_repo.get_for_date(selected_date)

        self.appointments_list.clear()

        if not appointments:
            item = QListWidgetItem("Нет записей на эту дату")
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.appointments_list.addItem(item)
            return

        for app in appointments:
            time_str = app.appointment_date.strftime('%H:%M')
            status_icon = {
                'scheduled': '📅',
                'confirmed': '✅',
                'completed': '✔️',
                'cancelled': '❌',
                'no_show': '🚫'
            }.get(app.status, '📅')

            item_text = f"{status_icon} {time_str} | {app.patient_name} | {app.doctor_name}"
            if app.treatment_type:
                item_text += f" | {app.treatment_type}"

            item = QListWidgetItem(item_text)
            item.setData(Qt.ItemDataRole.UserRole, app.id)

            # Цвет фона в зависимости от статуса
            if app.status == 'completed':
                item.setBackground(QColor('#d5f5e3'))
            elif app.status == 'cancelled':
                item.setBackground(QColor('#fadbd8'))
            elif app.status == 'scheduled':
                item.setBackground(QColor('#d6eaf8'))

            self.appointments_list.addItem(item)

    def _search_patients(self, text: str):
        """Поиск пациентов"""
        if len(text) >= 2:
            patients = self.patient_repo.search(text)
            self.patient_table.update_data(patients)
        elif len(text) == 0:
            self._load_all_patients()

    def _load_all_patients(self):
        """Загрузка всех пациентов"""
        patients = self.patient_repo.get_recent(50)
        self.patient_table.update_data(patients)

    def _add_patient(self):
        """Добавление нового пациента"""
        dialog = PatientDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            patient_data = dialog.get_patient_data()
            patient_data['created_by'] = self.user.id

            patient_id = self.patient_repo.create(patient_data)
            if patient_id:
                QMessageBox.information(self, "Успех", f"Пациент создан (ID: {patient_id})")
                self._load_all_patients()
            else:
                QMessageBox.critical(self, "Ошибка", "Не удалось создать пациента")

    def _edit_patient(self, patient_id: int = None):
        """Редактирование пациента"""
        if not patient_id:
            QMessageBox.warning(self, "Внимание", "Выберите пациента для редактирования")
            return

        patient = self.patient_repo.get_by_id(patient_id)
        if patient:
            dialog = PatientDialog(self, patient)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                updated_data = dialog.get_patient_data()
                updated_data.id = patient_id

                if self.patient_repo.update(updated_data):
                    QMessageBox.information(self, "Успех", "Данные пациента обновлены")
                    self._load_all_patients()
                else:
                    QMessageBox.critical(self, "Ошибка", "Не удалось обновить данные")

    def _delete_patient(self):
        """Удаление пациента"""
        patient_id = self.patient_table.get_selected_patient_id()
        if not patient_id:
            QMessageBox.warning(self, "Внимание", "Выберите пациента для удаления")
            return

        patient = self.patient_repo.get_by_id(patient_id)
        if not patient:
            return

        reply = QMessageBox.question(
            self,
            "Подтверждение",
            f"Вы действительно хотите удалить пациента:\n{patient.full_name}?\n\n"
            "Это действие нельзя отменить!",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            if self.patient_repo.delete(patient_id):
                QMessageBox.information(self, "Успех", "Пациент удален")
                self._load_all_patients()
            else:
                QMessageBox.critical(self, "Ошибка",
                                     "Не удалось удалить пациента.\n"
                                     "Возможно, у него есть активные записи на прием.")

    def _add_appointment(self):
        """Создание новой записи"""
        dialog = AppointmentDialog(self, self.user)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            appointment_data = dialog.get_appointment_data()
            appointment_data['created_by'] = self.user.id

            appointment_id = self.appointment_repo.create(appointment_data)
            if appointment_id:
                QMessageBox.information(self, "Успех", f"Запись создана (ID: {appointment_id})")
                self.load_today_appointments()
            else:
                QMessageBox.critical(self, "Ошибка",
                                     "Не удалось создать запись.\n"
                                     "Возможно, это время уже занято.")

    def _edit_appointment(self, item):
        """Редактирование записи"""
        appointment_id = item.data(Qt.ItemDataRole.UserRole)
        if appointment_id:
            QMessageBox.information(self, "Информация",
                                    f"Редактирование записи ID: {appointment_id}")

    def _complete_appointment(self):
        """Завершить прием"""
        current_item = self.appointments_list.currentItem()
        if current_item:
            appointment_id = current_item.data(Qt.ItemDataRole.UserRole)
            if appointment_id:
                self.appointment_repo.update_status(appointment_id, 'completed')
                self.load_today_appointments()
                QMessageBox.information(self, "Успех", "Прием завершен")

    def _cancel_appointment(self):
        """Отменить запись"""
        current_item = self.appointments_list.currentItem()
        if current_item:
            appointment_id = current_item.data(Qt.ItemDataRole.UserRole)
            if appointment_id:
                reply = QMessageBox.question(
                    self, "Подтверждение",
                    "Вы действительно хотите отменить запись?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )

                if reply == QMessageBox.StandardButton.Yes:
                    self.appointment_repo.update_status(appointment_id, 'cancelled')
                    self.load_today_appointments()

    def _refresh_all(self):
        """Обновление всех данных"""
        self._load_all_patients()
        self.load_today_appointments()
        self.update_status_bar()

    def update_status_bar(self):
        """Обновление статус бара"""
        # Статус БД
        from database.database import DatabasePool
        db_status = DatabasePool().get_status()

        if db_status.get('connected'):
            self.db_status_label.setText("🟢 БД подключена")
            patients_count = db_status.get('patients_count', 0)
            self.patients_count_label.setText(f"👥 Пациентов: {patients_count}")
        else:
            self.db_status_label.setText("🔴 БД отключена")

    def _update_time(self):
        """Обновление времени в статус баре"""
        current_time = datetime.now().strftime("%H:%M:%S")
        self.time_label.setText(f"🕐 {current_time}")

    def _create_backup(self):
        """Создание бэкапа БД"""
        from database.db_manager import DatabaseManager
        db_manager = DatabaseManager()

        backup_file = db_manager.create_backup()
        if backup_file:
            QMessageBox.information(self, "Бэкап", f"Бэкап создан:\n{backup_file}")
        else:
            QMessageBox.critical(self, "Ошибка", "Не удалось создать бэкап")

    def _export_patients(self):
        """Экспорт пациентов в Excel"""
        QMessageBox.information(self, "Экспорт", "Функция экспорта в разработке")

    def _manage_users(self):
        """Управление пользователями (для админа)"""
        QMessageBox.information(self, "Пользователи", "Управление пользователями в разработке")

    def _open_settings(self):
        """Открыть настройки (для админа)"""
        QMessageBox.information(self, "Настройки", "Настройки приложения в разработке")

    def _show_about(self):
        """О программе"""
        QMessageBox.about(
            self,
            "О программе",
            "<h2>Стоматологическая клиника</h2>"
            "<p>Система управления записями пациентов</p>"
            "<p><b>Версия:</b> 1.0.0</p>"
            "<p><b>Разработано:</b> 2024</p>"
        )

    def closeEvent(self, event):
        """Обработка закрытия окна"""
        reply = QMessageBox.question(
            self,
            "Выход",
            "Вы действительно хотите выйти из программы?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            from auth.auth_service import AuthService
            AuthService().logout()
            event.accept()
        else:
            event.ignore()