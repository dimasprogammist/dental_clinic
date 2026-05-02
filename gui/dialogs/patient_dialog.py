# gui/dialogs/patient_dialog.py
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *
from database.models import Patient
from typing import Optional
from datetime import date
import re


class PatientDialog(QDialog):
    """Диалог добавления/редактирования пациента"""

    def __init__(self, parent=None, patient: Optional[Patient] = None):
        super().__init__(parent)
        self.patient = patient
        self.is_edit = patient is not None
        self.init_ui()

        if self.is_edit:
            self.load_patient_data()
            self.setWindowTitle("Редактирование пациента")
        else:
            self.setWindowTitle("Новый пациент")

    def init_ui(self):
        """Создание интерфейса"""
        self.setMinimumSize(550, 600)

        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(25, 25, 25, 25)

        # Заголовок
        title = QLabel("✏️ Редактирование пациента" if self.is_edit else "➕ Новый пациент")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #2c3e50;")
        layout.addWidget(title)

        # Форма
        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        # Фамилия
        self.last_name_edit = QLineEdit()
        self.last_name_edit.setPlaceholderText("Иванов")
        self.last_name_edit.setMinimumHeight(35)
        self._style_input(self.last_name_edit)
        form.addRow("Фамилия *:", self.last_name_edit)

        # Имя
        self.first_name_edit = QLineEdit()
        self.first_name_edit.setPlaceholderText("Иван")
        self.first_name_edit.setMinimumHeight(35)
        self._style_input(self.first_name_edit)
        form.addRow("Имя *:", self.first_name_edit)

        # Отчество
        self.middle_name_edit = QLineEdit()
        self.middle_name_edit.setPlaceholderText("Иванович")
        self.middle_name_edit.setMinimumHeight(35)
        self._style_input(self.middle_name_edit)
        form.addRow("Отчество:", self.middle_name_edit)

        # Дата рождения
        self.birth_date_edit = QDateEdit()
        self.birth_date_edit.setCalendarPopup(True)
        self.birth_date_edit.setDate(QDate.currentDate().addYears(-30))
        self.birth_date_edit.setMaximumDate(QDate.currentDate())
        self.birth_date_edit.setMinimumDate(QDate(1900, 1, 1))
        self.birth_date_edit.setDisplayFormat("dd.MM.yyyy")
        self.birth_date_edit.setMinimumHeight(35)
        self._style_input(self.birth_date_edit)
        form.addRow("Дата рождения *:", self.birth_date_edit)

        # Телефон
        self.phone_edit = QLineEdit()
        self.phone_edit.setPlaceholderText("+7 (999) 123-45-67")
        self.phone_edit.setMinimumHeight(35)
        self.phone_edit.setInputMask("+7 (999) 999-99-99")
        self._style_input(self.phone_edit)
        form.addRow("Телефон *:", self.phone_edit)

        # Email
        self.email_edit = QLineEdit()
        self.email_edit.setPlaceholderText("patient@mail.ru")
        self.email_edit.setMinimumHeight(35)
        self._style_input(self.email_edit)
        form.addRow("Email:", self.email_edit)

        # Адрес
        self.address_edit = QTextEdit()
        self.address_edit.setPlaceholderText("г. Москва, ул. Примерная, д. 1, кв. 1")
        self.address_edit.setMaximumHeight(60)
        self._style_input(self.address_edit)
        form.addRow("Адрес:", self.address_edit)

        layout.addLayout(form)

        # Медицинская информация
        medical_group = QGroupBox("🏥 Медицинская информация")
        medical_layout = QVBoxLayout()

        self.medical_history_edit = QTextEdit()
        self.medical_history_edit.setPlaceholderText("История болезней, предыдущее лечение...")
        self.medical_history_edit.setMaximumHeight(80)
        self._style_input(self.medical_history_edit)
        medical_layout.addWidget(QLabel("История болезни:"))
        medical_layout.addWidget(self.medical_history_edit)

        self.allergies_edit = QLineEdit()
        self.allergies_edit.setPlaceholderText("Аллергия на лекарства, анестезию...")
        self.allergies_edit.setMinimumHeight(35)
        self._style_input(self.allergies_edit)
        medical_layout.addWidget(QLabel("Аллергии:"))
        medical_layout.addWidget(self.allergies_edit)

        self.chronic_edit = QTextEdit()
        self.chronic_edit.setPlaceholderText("Хронические заболевания...")
        self.chronic_edit.setMaximumHeight(60)
        self._style_input(self.chronic_edit)
        medical_layout.addWidget(QLabel("Хронические заболевания:"))
        medical_layout.addWidget(self.chronic_edit)

        medical_group.setLayout(medical_layout)
        layout.addWidget(medical_group)

        # Кнопки
        buttons = QHBoxLayout()

        save_btn = QPushButton("💾 Сохранить")
        save_btn.setMinimumHeight(40)
        save_btn.setStyleSheet("""
            QPushButton {
                background: #27ae60;
                color: white;
                border: none;
                border-radius: 5px;
                font-weight: bold;
                font-size: 14px;
                padding: 10px 20px;
            }
            QPushButton:hover { background: #2ecc71; }
            QPushButton:pressed { background: #229954; }
        """)
        save_btn.clicked.connect(self._save)
        buttons.addWidget(save_btn)

        cancel_btn = QPushButton("Отмена")
        cancel_btn.setMinimumHeight(40)
        cancel_btn.setStyleSheet("""
            QPushButton {
                background: #95a5a6;
                color: white;
                border: none;
                border-radius: 5px;
                font-size: 14px;
                padding: 10px 20px;
            }
            QPushButton:hover { background: #7f8c8d; }
        """)
        cancel_btn.clicked.connect(self.reject)
        buttons.addWidget(cancel_btn)

        layout.addLayout(buttons)
        self.setLayout(layout)

    def _style_input(self, widget):
        """Применить стиль к полю ввода"""
        widget.setStyleSheet("""
            QLineEdit, QDateEdit, QTextEdit {
                padding: 8px;
                border: 2px solid #dcdde1;
                border-radius: 5px;
                font-size: 14px;
                background: white;
            }
            QLineEdit:focus, QDateEdit:focus, QTextEdit:focus {
                border-color: #3498db;
                background: #f8f9fa;
            }
        """)

    def load_patient_data(self):
        """Загрузка данных пациента в форму"""
        if not self.patient:
            return

        self.last_name_edit.setText(self.patient.last_name)
        self.first_name_edit.setText(self.patient.first_name)
        self.middle_name_edit.setText(self.patient.middle_name or "")

        if self.patient.birth_date:
            qdate = QDate(self.patient.birth_date.year,
                          self.patient.birth_date.month,
                          self.patient.birth_date.day)
            self.birth_date_edit.setDate(qdate)

        self.phone_edit.setText(self.patient.phone)
        self.email_edit.setText(self.patient.email or "")
        self.address_edit.setText(self.patient.address or "")
        self.medical_history_edit.setText(self.patient.medical_history or "")
        self.allergies_edit.setText(self.patient.allergies or "")
        self.chronic_edit.setText(self.patient.chronic_diseases or "")

    def _validate(self) -> bool:
        """Валидация данных перед сохранением"""
        errors = []

        # Проверка обязательных полей
        if not self.last_name_edit.text().strip():
            errors.append("Фамилия обязательна для заполнения")

        if not self.first_name_edit.text().strip():
            errors.append("Имя обязательно для заполнения")

        # Проверка телефона
        phone = self.phone_edit.text().strip()
        if not phone or phone == "+7 () --":
            errors.append("Телефон обязателен для заполнения")
        elif len(phone.replace(' ', '').replace('-', '').replace('(', '').replace(')', '')) < 11:
            errors.append("Неверный формат телефона")

        # Проверка email
        email = self.email_edit.text().strip()
        if email and not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
            errors.append("Неверный формат email")

        if errors:
            QMessageBox.warning(self, "Ошибка валидации", "\n".join(errors))
            return False

        return True

    def _save(self):
        """Сохранение данных"""
        if not self._validate():
            return

        # Проверяем, что телефон не занят
        phone = self._clean_phone(self.phone_edit.text())

        from database.queries import PatientRepository
        repo = PatientRepository()

        exclude_id = self.patient.id if self.is_edit else None
        if repo.check_phone_exists(phone, exclude_id):
            QMessageBox.warning(self, "Ошибка",
                                "Пациент с таким телефоном уже существует")
            return

        self.accept()

    def _clean_phone(self, phone: str) -> str:
        """Очистка телефона от маски"""
        cleaned = re.sub(r'[^\d+]', '', phone)
        if cleaned.startswith('8'):
            cleaned = '+7' + cleaned[1:]
        elif len(cleaned) == 10:
            cleaned = '+7' + cleaned
        return cleaned

    def get_patient_data(self) -> Patient:
        """Получить данные пациента из формы"""
        qdate = self.birth_date_edit.date()
        birth_date = date(qdate.year(), qdate.month(), qdate.day())

        return Patient(
            id=self.patient.id if self.is_edit else None,
            first_name=self.first_name_edit.text().strip(),
            last_name=self.last_name_edit.text().strip(),
            middle_name=self.middle_name_edit.text().strip() or None,
            birth_date=birth_date,
            phone=self._clean_phone(self.phone_edit.text()),
            email=self.email_edit.text().strip() or None,
            address=self.address_edit.toPlainText().strip() or None,
            medical_history=self.medical_history_edit.toPlainText().strip() or None,
            allergies=self.allergies_edit.text().strip() or None,
            chronic_diseases=self.chronic_edit.toPlainText().strip() or None
        )