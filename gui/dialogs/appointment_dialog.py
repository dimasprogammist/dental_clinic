# gui/dialogs/appointment_dialog.py
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *
from database.models import Appointment, Patient
from database.queries import PatientRepository
from auth.auth_service import UserSession
from datetime import datetime, date, timedelta
from typing import Optional


class AppointmentDialog(QDialog):
    """Диалог создания/редактирования записи на прием"""

    def __init__(self, parent=None, user: UserSession = None,
                 appointment: Optional[Appointment] = None,
                 selected_date: Optional[date] = None,
                 selected_patient_id: Optional[int] = None):
        super().__init__(parent)
        self.user = user
        self.appointment = appointment
        self.is_edit = appointment is not None
        self.patient_repo = PatientRepository()

        self.init_ui()
        self.load_doctors()
        self.load_patients()

        if selected_date:
            self.date_edit.setDate(QDate(selected_date.year,
                                         selected_date.month,
                                         selected_date.day))

        if selected_patient_id:
            self._select_patient(selected_patient_id)

        if self.is_edit:
            self.load_appointment_data()
            self.setWindowTitle("Редактирование записи")
        else:
            self.setWindowTitle("Новая запись на прием")

    def init_ui(self):
        """Создание интерфейса"""
        self.setMinimumSize(600, 550)

        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(25, 25, 25, 25)

        # Заголовок
        title = QLabel("📅 Новая запись на прием")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #2c3e50;")
        layout.addWidget(title)

        # Форма
        form = QFormLayout()
        form.setSpacing(12)

        # Выбор пациента
        patient_layout = QHBoxLayout()

        self.patient_combo = QComboBox()
        self.patient_combo.setMinimumHeight(35)
        self.patient_combo.setEditable(True)
        self.patient_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.patient_combo.setPlaceholderText("Начните вводить имя или телефон...")
        self._style_widget(self.patient_combo)
        patient_layout.addWidget(self.patient_combo, 1)

        new_patient_btn = QPushButton("➕")
        new_patient_btn.setFixedSize(40, 40)
        new_patient_btn.setToolTip("Быстро добавить нового пациента")
        new_patient_btn.clicked.connect(self._quick_add_patient)
        new_patient_btn.setStyleSheet("""
            QPushButton {
                background: #27ae60;
                color: white;
                border: none;
                border-radius: 5px;
                font-size: 18px;
            }
            QPushButton:hover { background: #2ecc71; }
        """)
        patient_layout.addWidget(new_patient_btn)

        form.addRow("Пациент *:", patient_layout)

        # Быстрая информация о пациенте
        self.patient_info = QLabel("")
        self.patient_info.setStyleSheet("""
            color: #7f8c8d;
            font-size: 12px;
            padding: 5px;
            background: #f8f9fa;
            border-radius: 3px;
        """)
        self.patient_info.hide()
        form.addRow("", self.patient_info)

        self.patient_combo.currentIndexChanged.connect(self._on_patient_selected)

        # Выбор врача
        self.doctor_combo = QComboBox()
        self.doctor_combo.setMinimumHeight(35)
        self._style_widget(self.doctor_combo)
        form.addRow("Врач *:", self.doctor_combo)

        # Дата
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDate(QDate.currentDate())
        self.date_edit.setMinimumDate(QDate.currentDate())
        self.date_edit.setDisplayFormat("dd.MM.yyyy (dddd)")
        self.date_edit.setMinimumHeight(35)
        self._style_widget(self.date_edit)
        form.addRow("Дата *:", self.date_edit)

        # Время
        time_layout = QHBoxLayout()

        self.time_edit = QTimeEdit()
        self.time_edit.setDisplayFormat("HH:mm")
        self.time_edit.setTime(QTime.currentTime().addSecs(1800))  # +30 мин
        self.time_edit.setMinimumHeight(35)
        self._style_widget(self.time_edit)
        time_layout.addWidget(self.time_edit, 1)

        # Длительность
        self.duration_combo = QComboBox()
        self.duration_combo.addItems(["15 мин", "30 мин", "45 мин", "1 час", "1.5 часа"])
        self.duration_combo.setCurrentText("30 мин")
        self.duration_combo.setMinimumHeight(35)
        self._style_widget(self.duration_combo)
        time_layout.addWidget(QLabel("Длительность:"))
        time_layout.addWidget(self.duration_combo)

        form.addRow("Время *:", time_layout)

        # Тип лечения
        self.treatment_combo = QComboBox()
        self.treatment_combo.setMinimumHeight(35)
        self.treatment_combo.setEditable(True)
        self.treatment_combo.addItems([
            "Консультация",
            "Осмотр",
            "Лечение кариеса",
            "Удаление зуба",
            "Чистка зубов",
            "Пломбирование",
            "Протезирование",
            "Имплантация",
            "Рентген",
            "Другое"
        ])
        self._style_widget(self.treatment_combo)
        form.addRow("Тип лечения:", self.treatment_combo)

        # Номер зуба
        tooth_layout = QHBoxLayout()
        self.tooth_edit = QLineEdit()
        self.tooth_edit.setPlaceholderText("Например: 16, 24, 36")
        self.tooth_edit.setMinimumHeight(35)
        self._style_widget(self.tooth_edit)
        tooth_layout.addWidget(self.tooth_edit)

        tooth_help = QLabel("ℹ️")
        tooth_help.setToolTip(
            "Нумерация по FDI:\n1-8 верхняя правая\n9-16 верхняя левая\n17-24 нижняя левая\n25-32 нижняя правая")
        tooth_help.setStyleSheet("font-size: 18px; cursor: pointer;")
        tooth_layout.addWidget(tooth_help)

        form.addRow("Номер зуба:", tooth_layout)

        # Стоимость
        self.cost_spin = QDoubleSpinBox()
        self.cost_spin.setRange(0, 1000000)
        self.cost_spin.setPrefix("₽ ")
        self.cost_spin.setDecimals(0)
        self.cost_spin.setMinimumHeight(35)
        self._style_widget(self.cost_spin)
        form.addRow("Стоимость:", self.cost_spin)

        # Заметки
        self.notes_edit = QTextEdit()
        self.notes_edit.setPlaceholderText("Дополнительная информация, жалобы пациента...")
        self.notes_edit.setMaximumHeight(80)
        self._style_widget(self.notes_edit)
        form.addRow("Заметки:", self.notes_edit)

        layout.addLayout(form)

        # Предупреждение о занятости
        self.warning_label = QLabel("")
        self.warning_label.setStyleSheet("""
            color: #e67e22;
            font-weight: bold;
            padding: 10px;
            background: #fef5e7;
            border-radius: 5px;
        """)
        self.warning_label.hide()
        layout.addWidget(self.warning_label)

        # Кнопки
        buttons = QHBoxLayout()

        save_btn = QPushButton("💾 Сохранить запись")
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

        # Проверка занятости при изменении времени
        self.time_edit.timeChanged.connect(self._check_availability)
        self.date_edit.dateChanged.connect(self._check_availability)
        self.doctor_combo.currentIndexChanged.connect(self._check_availability)

    def _style_widget(self, widget):
        """Применить стиль к виджету"""
        widget.setStyleSheet("""
            QComboBox, QDateEdit, QTimeEdit, QLineEdit, QTextEdit, QDoubleSpinBox {
                padding: 8px;
                border: 2px solid #dcdde1;
                border-radius: 5px;
                font-size: 14px;
                background: white;
            }
            QComboBox:focus, QDateEdit:focus, QTimeEdit:focus, 
            QLineEdit:focus, QTextEdit:focus {
                border-color: #3498db;
            }
        """)

    def load_doctors(self):
        """Загрузка списка врачей"""
        from database.queries import AppointmentRepository
        repo = AppointmentRepository()

        # Получаем всех активных врачей
        with repo.db.get_cursor() as cur:
            cur.execute("""
                SELECT id, first_name, last_name, specialization 
                FROM clinic.users 
                WHERE role = 'doctor' AND is_active = true
                ORDER BY last_name, first_name
            """)
            doctors = cur.fetchall()

        self.doctor_combo.clear()

        if self.user.is_doctor:
            # Врач видит только себя
            self.doctor_combo.addItem(f"{self.user.full_name} (вы)", self.user.id)
            self.doctor_combo.setEnabled(False)
        else:
            # Админ видит всех врачей
            for doc in doctors:
                spec = f" - {doc['specialization']}" if doc.get('specialization') else ""
                self.doctor_combo.addItem(
                    f"{doc['last_name']} {doc['first_name']}{spec}",
                    doc['id']
                )

    def load_patients(self):
        """Загрузка списка последних пациентов"""
        patients = self.patient_repo.get_recent(50)

        self.patient_combo.clear()
        self.patient_combo.addItem("-- Выберите пациента --", None)

        for patient in patients:
            self.patient_combo.addItem(
                f"{patient.full_name} | {patient.phone}",
                patient.id
            )

    def _on_patient_selected(self, index):
        """Обработка выбора пациента"""
        patient_id = self.patient_combo.currentData()

        if patient_id:
            patient = self.patient_repo.get_by_id(patient_id)
            if patient:
                info_text = f"📞 {patient.phone}"
                if patient.age:
                    info_text += f" | 🎂 {patient.age} лет"
                if patient.allergies:
                    info_text += f" | ⚠️ Аллергии: {patient.allergies}"

                self.patient_info.setText(info_text)
                self.patient_info.show()
            else:
                self.patient_info.hide()
        else:
            self.patient_info.hide()

    def _select_patient(self, patient_id: int):
        """Выбрать пациента в комбобоксе"""
        for i in range(self.patient_combo.count()):
            if self.patient_combo.itemData(i) == patient_id:
                self.patient_combo.setCurrentIndex(i)
                break

    def _quick_add_patient(self):
        """Быстрое добавление пациента"""
        from gui.dialogs.patient_dialog import PatientDialog

        dialog = PatientDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            patient_data = dialog.get_patient_data()
            patient_data.created_by = self.user.id

            patient_id = self.patient_repo.create(patient_data)
            if patient_id:
                # Обновляем список и выбираем нового пациента
                self.load_patients()
                self._select_patient(patient_id)

    def _check_availability(self):
        """Проверка занятости времени"""
        doctor_id = self.doctor_combo.currentData()
        if not doctor_id:
            return

        appointment_time = self._get_appointment_datetime()
        if not appointment_time:
            return

        from database.queries import AppointmentRepository
        repo = AppointmentRepository()

        exclude_id = self.appointment.id if self.is_edit else None

        if repo.is_time_busy(doctor_id, appointment_time, exclude_id):
            self.warning_label.setText(
                "⚠️ Это время уже занято! Запись не может быть создана."
            )
            self.warning_label.show()
        else:
            self.warning_label.hide()

    def _get_appointment_datetime(self) -> Optional[datetime]:
        """Получить datetime из полей даты и времени"""
        qdate = self.date_edit.date()
        qtime = self.time_edit.time()

        return datetime(
            qdate.year(), qdate.month(), qdate.day(),
            qtime.hour(), qtime.minute()
        )

    def _get_duration_minutes(self) -> int:
        """Получить длительность в минутах"""
        text = self.duration_combo.currentText()
        if "15" in text:
            return 15
        elif "30" in text:
            return 30
        elif "45" in text:
            return 45
        elif "1.5" in text:
            return 90
        elif "1" in text:
            return 60
        return 30

    def _validate(self) -> bool:
        """Валидация данных"""
        errors = []

        if not self.patient_combo.currentData():
            errors.append("Выберите пациента")

        if not self.doctor_combo.currentData():
            errors.append("Выберите врача")

        appointment_time = self._get_appointment_datetime()
        if appointment_time and appointment_time < datetime.now():
            errors.append("Нельзя создать запись на прошедшее время")

        # Проверка рабочего времени
        if appointment_time:
            hour = appointment_time.hour
            if hour < 9 or hour >= 18:
                errors.append("Клиника работает с 9:00 до 18:00")

        if errors:
            QMessageBox.warning(self, "Ошибка", "\n".join(errors))
            return False

        return True

    def _save(self):
        """Сохранение записи"""
        if not self._validate():
            return

        # Проверяем занятость
        doctor_id = self.doctor_combo.currentData()
        appointment_time = self._get_appointment_datetime()

        from database.queries import AppointmentRepository
        repo = AppointmentRepository()

        exclude_id = self.appointment.id if self.is_edit else None

        if repo.is_time_busy(doctor_id, appointment_time, exclude_id):
            QMessageBox.critical(self, "Ошибка",
                                 "Это время уже занято!\nВыберите другое время.")
            return

        self.accept()

    def get_appointment_data(self) -> Appointment:
        """Получить данные записи"""
        return Appointment(
            id=self.appointment.id if self.is_edit else None,
            patient_id=self.patient_combo.currentData(),
            doctor_id=self.doctor_combo.currentData(),
            appointment_date=self._get_appointment_datetime(),
            duration_minutes=self._get_duration_minutes(),
            status='scheduled',
            treatment_type=self.treatment_combo.currentText(),
            tooth_number=self.tooth_edit.text().strip() or None,
            cost=self.cost_spin.value() if self.cost_spin.value() > 0 else None,
            notes=self.notes_edit.toPlainText().strip() or None
        )