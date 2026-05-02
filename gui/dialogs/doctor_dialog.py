# gui/dialogs/doctor_dialog.py
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *
from database.models import User
from typing import Optional, Dict


class DoctorDialog(QDialog):
    """Диалог просмотра информации о враче и его расписания"""

    def __init__(self, parent=None, doctor: Optional[Dict] = None):
        super().__init__(parent)
        self.doctor = doctor
        self.init_ui()

        if doctor:
            self.load_doctor_data()

    def init_ui(self):
        """Создание интерфейса"""
        self.setWindowTitle("Информация о враче")
        self.setMinimumSize(500, 400)

        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(25, 25, 25, 25)

        # Заголовок
        title = QLabel("👨‍⚕️ Информация о враче")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #2c3e50;")
        layout.addWidget(title)

        # Информация о враче
        info_group = QGroupBox("Основная информация")
        info_layout = QFormLayout()
        info_layout.setSpacing(10)

        self.name_label = QLabel()
        self.name_label.setStyleSheet("font-size: 16px; font-weight: bold;")
        info_layout.addRow("ФИО:", self.name_label)

        self.specialization_label = QLabel()
        info_layout.addRow("Специализация:", self.specialization_label)

        self.phone_label = QLabel()
        info_layout.addRow("Телефон:", self.phone_label)

        self.email_label = QLabel()
        info_layout.addRow("Email:", self.email_label)

        self.cabinet_label = QLabel()
        info_layout.addRow("Кабинет:", self.cabinet_label)

        self.status_label = QLabel()
        info_layout.addRow("Статус:", self.status_label)

        info_group.setLayout(info_layout)
        layout.addWidget(info_group)

        # Статистика врача
        stats_group = QGroupBox("📊 Статистика работы")
        stats_layout = QFormLayout()
        stats_layout.setSpacing(8)

        self.total_patients_label = QLabel()
        stats_layout.addRow("Всего пациентов:", self.total_patients_label)

        self.today_appointments_label = QLabel()
        stats_layout.addRow("Записей на сегодня:", self.today_appointments_label)

        self.completed_label = QLabel()
        stats_layout.addRow("Завершено приемов:", self.completed_label)

        self.cancelled_label = QLabel()
        stats_layout.addRow("Отменено:", self.cancelled_label)

        stats_group.setLayout(stats_layout)
        layout.addWidget(stats_group)

        # Кнопки действий
        btn_layout = QHBoxLayout()

        schedule_btn = QPushButton("📅 Посмотреть расписание")
        schedule_btn.clicked.connect(self._view_schedule)
        schedule_btn.setStyleSheet("""
            QPushButton {
                background: #3498db;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 10px;
                font-weight: bold;
                font-size: 13px;
            }
            QPushButton:hover { background: #2980b9; }
        """)
        btn_layout.addWidget(schedule_btn)

        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(self.accept)
        close_btn.setStyleSheet("""
            QPushButton {
                background: #95a5a6;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 10px;
                font-size: 13px;
            }
            QPushButton:hover { background: #7f8c8d; }
        """)
        btn_layout.addWidget(close_btn)

        layout.addLayout(btn_layout)
        self.setLayout(layout)

    def load_doctor_data(self):
        """Загрузка данных врача"""
        if not self.doctor:
            return

        # Основная информация
        full_name = f"{self.doctor.get('last_name', '')} {self.doctor.get('first_name', '')}"
        if self.doctor.get('middle_name'):
            full_name += f" {self.doctor['middle_name']}"

        self.name_label.setText(full_name)
        self.specialization_label.setText(self.doctor.get('specialization', 'Не указана'))
        self.phone_label.setText(self.doctor.get('phone', 'Не указан'))
        self.email_label.setText(self.doctor.get('email', 'Не указан'))
        self.cabinet_label.setText(self.doctor.get('cabinet_number', 'Не указан'))

        # Статус
        if self.doctor.get('is_active'):
            self.status_label.setText("✅ Активен")
            self.status_label.setStyleSheet("color: #27ae60; font-weight: bold;")
        else:
            self.status_label.setText("❌ Неактивен")
            self.status_label.setStyleSheet("color: #e74c3c; font-weight: bold;")

        # Загружаем статистику
        self._load_stats()

    def _load_stats(self):
        """Загрузка статистики врача"""
        try:
            from database.database import DatabasePool
            from datetime import date

            db = DatabasePool()
            doctor_id = self.doctor.get('id')

            with db.get_cursor() as cur:
                # Общая статистика
                cur.execute("""
                    SELECT 
                        COUNT(*) as total,
                        COUNT(CASE WHEN status = 'completed' THEN 1 END) as completed,
                        COUNT(CASE WHEN status = 'cancelled' THEN 1 END) as cancelled,
                        COUNT(CASE WHEN DATE(appointment_date) = CURRENT_DATE THEN 1 END) as today
                    FROM clinic.appointments
                    WHERE doctor_id = %s
                """, (doctor_id,))

                stats = dict(cur.fetchone())

                self.total_patients_label.setText(str(stats.get('total', 0)))
                self.today_appointments_label.setText(str(stats.get('today', 0)))
                self.completed_label.setText(str(stats.get('completed', 0)))
                self.cancelled_label.setText(str(stats.get('cancelled', 0)))

        except Exception as e:
            print(f"Ошибка загрузки статистики: {e}")

    def _view_schedule(self):
        """Открыть расписание врача"""
        if self.doctor and self.doctor.get('id'):
            from gui.widgets.schedule_view import ScheduleViewDialog
            dialog = ScheduleViewDialog(self, self.doctor['id'])
            dialog.exec()