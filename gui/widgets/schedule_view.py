# gui/widgets/schedule_view.py
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *
from datetime import date, datetime, timedelta
from typing import Optional, List, Dict
from database.models import Appointment


class ScheduleView(QWidget):
    """
    Виджет отображения расписания на день/неделю.
    Показывает временные слоты с записями.
    """

    appointment_clicked = pyqtSignal(int)  # Сигнал: appointment_id

    def __init__(self, doctor_id: Optional[int] = None):
        super().__init__()
        self.doctor_id = doctor_id
        self.current_date = date.today()
        self.view_mode = "day"  # "day" или "week"
        self.appointments: List[Appointment] = []

        self.init_ui()
        self.load_appointments()

    def init_ui(self):
        """Создание интерфейса"""
        layout = QVBoxLayout()
        layout.setSpacing(10)
        layout.setContentsMargins(0, 0, 0, 0)

        # Заголовок с датой и переключением режимов
        header = QHBoxLayout()

        # Навигация по датам
        self.prev_btn = QPushButton("◀")
        self.prev_btn.setFixedSize(35, 35)
        self.prev_btn.clicked.connect(self._prev_day)
        self.prev_btn.setStyleSheet("""
            QPushButton {
                background: #ecf0f1;
                border: none;
                border-radius: 5px;
                font-size: 16px;
                font-weight: bold;
            }
            QPushButton:hover { background: #bdc3c7; }
        """)
        header.addWidget(self.prev_btn)

        self.date_label = QLabel()
        self.date_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.date_label.setStyleSheet("""
            font-size: 16px;
            font-weight: bold;
            color: #2c3e50;
        """)
        header.addWidget(self.date_label, 1)

        self.next_btn = QPushButton("▶")
        self.next_btn.setFixedSize(35, 35)
        self.next_btn.clicked.connect(self._next_day)
        self.next_btn.setStyleSheet("""
            QPushButton {
                background: #ecf0f1;
                border: none;
                border-radius: 5px;
                font-size: 16px;
                font-weight: bold;
            }
            QPushButton:hover { background: #bdc3c7; }
        """)
        header.addWidget(self.next_btn)

        layout.addLayout(header)

        # Кнопки режимов
        mode_layout = QHBoxLayout()

        self.day_btn = QPushButton("📅 День")
        self.day_btn.setCheckable(True)
        self.day_btn.setChecked(True)
        self.day_btn.clicked.connect(lambda: self._switch_mode("day"))
        mode_layout.addWidget(self.day_btn)

        self.week_btn = QPushButton("📊 Неделя")
        self.week_btn.setCheckable(True)
        self.week_btn.clicked.connect(lambda: self._switch_mode("week"))
        mode_layout.addWidget(self.week_btn)

        # Стиль кнопок режимов
        mode_style = """
            QPushButton {
                padding: 8px 15px;
                border: 2px solid #bdc3c7;
                border-radius: 5px;
                font-weight: bold;
                background: white;
            }
            QPushButton:checked {
                background: #3498db;
                color: white;
                border-color: #2980b9;
            }
            QPushButton:hover {
                background: #ecf0f1;
            }
            QPushButton:checked:hover {
                background: #2980b9;
            }
        """
        self.day_btn.setStyleSheet(mode_style)
        self.week_btn.setStyleSheet(mode_style)

        layout.addLayout(mode_layout)

        # Область с расписанием
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet("""
            QScrollArea {
                border: 1px solid #dcdde1;
                border-radius: 5px;
                background: white;
            }
        """)

        self.schedule_widget = QWidget()
        self.schedule_layout = QVBoxLayout()
        self.schedule_layout.setSpacing(2)
        self.schedule_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.schedule_widget.setLayout(self.schedule_layout)

        self.scroll_area.setWidget(self.schedule_widget)
        layout.addWidget(self.scroll_area)

        # Легенда
        legend = QHBoxLayout()

        legend_data = [
            ("📅", "#3498db", "Запланирована"),
            ("✅", "#2ecc71", "Подтверждена"),
            ("✔️", "#95a5a6", "Завершена"),
            ("❌", "#e74c3c", "Отменена")
        ]

        for icon, color, text in legend_data:
            lbl = QLabel(f"{icon} {text}")
            lbl.setStyleSheet(f"""
                color: {color};
                padding: 3px 8px;
                font-size: 12px;
            """)
            legend.addWidget(lbl)

        legend.addStretch()
        layout.addLayout(legend)

        self.setLayout(layout)
        self._update_date_label()

    def _switch_mode(self, mode: str):
        """Переключение режима отображения"""
        self.view_mode = mode
        self.day_btn.setChecked(mode == "day")
        self.week_btn.setChecked(mode == "week")
        self.load_appointments()
        self._update_view()

    def _prev_day(self):
        """Предыдущий день/неделя"""
        if self.view_mode == "day":
            self.current_date -= timedelta(days=1)
        else:
            self.current_date -= timedelta(days=7)

        self._update_date_label()
        self.load_appointments()

    def _next_day(self):
        """Следующий день/неделя"""
        if self.view_mode == "day":
            self.current_date += timedelta(days=1)
        else:
            self.current_date += timedelta(days=7)

        self._update_date_label()
        self.load_appointments()

    def _update_date_label(self):
        """Обновление заголовка с датой"""
        if self.view_mode == "day":
            # Определяем день недели
            days = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
            day_name = days[self.current_date.weekday()]

            # Подсвечиваем сегодня
            if self.current_date == date.today():
                self.date_label.setText(f"Сегодня - {day_name}, {self.current_date.strftime('%d.%m.%Y')}")
                self.date_label.setStyleSheet("""
                    font-size: 16px;
                    font-weight: bold;
                    color: #27ae60;
                """)
            else:
                self.date_label.setText(f"{day_name}, {self.current_date.strftime('%d.%m.%Y')}")
                self.date_label.setStyleSheet("""
                    font-size: 16px;
                    font-weight: bold;
                    color: #2c3e50;
                """)
        else:
            # Для недели показываем диапазон
            week_start = self.current_date - timedelta(days=self.current_date.weekday())
            week_end = week_start + timedelta(days=6)
            self.date_label.setText(f"{week_start.strftime('%d.%m')} - {week_end.strftime('%d.%m.%Y')}")

    def load_appointments(self):
        """Загрузка записей на выбранную дату"""
        try:
            from database.queries import AppointmentRepository
            repo = AppointmentRepository()

            if self.view_mode == "day":
                self.appointments = repo.get_for_date(self.current_date, self.doctor_id)
            else:
                # Загружаем записи за неделю
                self.appointments = []
                week_start = self.current_date - timedelta(days=self.current_date.weekday())

                for i in range(7):
                    day = week_start + timedelta(days=i)
                    day_appointments = repo.get_for_date(day, self.doctor_id)
                    self.appointments.extend(day_appointments)

            self._update_view()

        except Exception as e:
            print(f"Ошибка загрузки расписания: {e}")

    def _update_view(self):
        """Обновление отображения расписания"""
        # Очищаем старые элементы
        for i in reversed(range(self.schedule_layout.count())):
            widget = self.schedule_layout.itemAt(i).widget()
            if widget:
                widget.deleteLater()

        if not self.appointments:
            empty_label = QLabel("Нет записей на выбранную дату")
            empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty_label.setStyleSheet("""
                color: #95a5a6;
                font-size: 16px;
                padding: 30px;
            """)
            self.schedule_layout.addWidget(empty_label)
            return

        # Группируем записи по времени
        appointments_sorted = sorted(self.appointments, key=lambda x: x.appointment_date)

        for app in appointments_sorted:
            card = self._create_appointment_card(app)
            self.schedule_layout.addWidget(card)

    def _create_appointment_card(self, appointment: Appointment) -> QWidget:
        """Создание карточки записи"""
        card = QFrame()
        card.setFrameStyle(QFrame.Shape.StyledPanel)
        card.setCursor(Qt.CursorShape.PointingHandCursor)

        # Цвет в зависимости от статуса
        colors = {
            'scheduled': '#d6eaf8',  # Голубой
            'confirmed': '#d5f5e3',  # Зеленый
            'completed': '#eaecee',  # Серый
            'cancelled': '#fadbd8',  # Красный
            'no_show': '#fdebd0'  # Оранжевый
        }

        border_colors = {
            'scheduled': '#3498db',
            'confirmed': '#2ecc71',
            'completed': '#95a5a6',
            'cancelled': '#e74c3c',
            'no_show': '#e67e22'
        }

        bg_color = colors.get(appointment.status, '#ffffff')
        border_color = border_colors.get(appointment.status, '#bdc3c7')

        card.setStyleSheet(f"""
            QFrame {{
                background: {bg_color};
                border: 2px solid {border_color};
                border-radius: 8px;
                margin: 2px 5px;
                padding: 10px;
            }}
            QFrame:hover {{
                border-width: 3px;
            }}
        """)

        # Содержимое карточки
        card_layout = QHBoxLayout()
        card_layout.setSpacing(10)

        # Время
        time_widget = QWidget()
        time_layout = QVBoxLayout()

        time_label = QLabel(appointment.time_str)
        time_label.setStyleSheet("""
            font-size: 18px;
            font-weight: bold;
            color: #2c3e50;
        """)
        time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        time_layout.addWidget(time_label)

        # Длительность
        duration_label = QLabel(f"{appointment.duration_minutes} мин")
        duration_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        duration_label.setStyleSheet("color: #7f8c8d; font-size: 11px;")
        time_layout.addWidget(duration_label)

        time_widget.setLayout(time_layout)
        time_widget.setFixedWidth(80)
        card_layout.addWidget(time_widget)

        # Разделитель
        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.VLine)
        separator.setStyleSheet(f"color: {border_color};")
        card_layout.addWidget(separator)

        # Информация о пациенте и лечении
        info_layout = QVBoxLayout()
        info_layout.setSpacing(3)

        # Имя пациента
        patient_name = appointment.patient_name or "Неизвестный пациент"
        name_label = QLabel(f"👤 {patient_name}")
        name_label.setStyleSheet("font-weight: bold; font-size: 14px; color: #2c3e50;")
        info_layout.addWidget(name_label)

        # Тип лечения
        if appointment.treatment_type:
            treatment_label = QLabel(f"🔧 {appointment.treatment_type}")
            treatment_label.setStyleSheet("color: #34495e;")
            info_layout.addWidget(treatment_label)

        # Номер зуба
        if appointment.tooth_number:
            tooth_label = QLabel(f"🦷 Зуб: {appointment.tooth_number}")
            tooth_label.setStyleSheet("color: #7f8c8d;")
            info_layout.addWidget(tooth_label)

        # Заметки
        if appointment.notes:
            notes_label = QLabel(f"📝 {appointment.notes[:50]}{'...' if len(appointment.notes or '') > 50 else ''}")
            notes_label.setStyleSheet("color: #7f8c8d; font-style: italic; font-size: 12px;")
            notes_label.setWordWrap(True)
            info_layout.addWidget(notes_label)

        # Статус
        status_label = QLabel(appointment.status_text)
        status_label.setStyleSheet(f"""
            color: {border_color};
            font-weight: bold;
            font-size: 11px;
        """)
        info_layout.addWidget(status_label)

        card_layout.addLayout(info_layout, 1)

        # Кнопки действий
        actions_layout = QVBoxLayout()
        actions_layout.setSpacing(5)

        if appointment.status == 'scheduled':
            complete_btn = QPushButton("✅")
            complete_btn.setFixedSize(35, 35)
            complete_btn.setToolTip("Завершить прием")
            complete_btn.clicked.connect(lambda: self._change_status(appointment.id, 'completed'))
            complete_btn.setStyleSheet("""
                QPushButton {
                    background: #2ecc71;
                    border: none;
                    border-radius: 5px;
                    font-size: 16px;
                }
                QPushButton:hover { background: #27ae60; }
            """)
            actions_layout.addWidget(complete_btn)

            cancel_btn = QPushButton("❌")
            cancel_btn.setFixedSize(35, 35)
            cancel_btn.setToolTip("Отменить запись")
            cancel_btn.clicked.connect(lambda: self._change_status(appointment.id, 'cancelled'))
            cancel_btn.setStyleSheet("""
                QPushButton {
                    background: #e74c3c;
                    border: none;
                    border-radius: 5px;
                    font-size: 16px;
                }
                QPushButton:hover { background: #c0392b; }
            """)
            actions_layout.addWidget(cancel_btn)

        actions_widget = QWidget()
        actions_widget.setLayout(actions_layout)
        actions_widget.setFixedWidth(40)
        card_layout.addWidget(actions_widget)

        card.setLayout(card_layout)

        # При клике на карточку
        card.mousePressEvent = lambda event, aid=appointment.id: self.appointment_clicked.emit(aid)

        return card

    def _change_status(self, appointment_id: int, status: str):
        """Изменение статуса записи"""
        reply = QMessageBox.question(
            self,
            "Подтверждение",
            f"Изменить статус записи на '{status}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            try:
                from database.queries import AppointmentRepository
                repo = AppointmentRepository()

                if repo.update_status(appointment_id, status):
                    self.load_appointments()
                else:
                    QMessageBox.critical(self, "Ошибка", "Не удалось изменить статус")
            except Exception as e:
                QMessageBox.critical(self, "Ошибка", str(e))


class ScheduleViewDialog(QDialog):
    """Диалог с расписанием врача"""

    def __init__(self, parent=None, doctor_id: Optional[int] = None):
        super().__init__(parent)
        self.setWindowTitle("📅 Расписание врача")
        self.setMinimumSize(800, 600)

        layout = QVBoxLayout()

        # Заголовок с именем врача
        if doctor_id:
            try:
                from database.database import DatabasePool
                db = DatabasePool()
                with db.get_cursor() as cur:
                    cur.execute("""
                        SELECT first_name, last_name, specialization 
                        FROM clinic.users 
                        WHERE id = %s
                    """, (doctor_id,))
                    doc = cur.fetchone()

                    if doc:
                        title_text = f"Расписание: {doc['last_name']} {doc['first_name']}"
                        if doc.get('specialization'):
                            title_text += f" ({doc['specialization']})"

                        title = QLabel(title_text)
                        title.setStyleSheet("font-size: 18px; font-weight: bold; padding: 10px;")
                        layout.addWidget(title)
            except:
                pass

        # Виджет расписания
        schedule = ScheduleView(doctor_id)
        layout.addWidget(schedule)

        # Кнопка закрыть
        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(self.accept)
        close_btn.setStyleSheet("""
            QPushButton {
                background: #95a5a6;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 10px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover { background: #7f8c8d; }
        """)
        layout.addWidget(close_btn)

        self.setLayout(layout)