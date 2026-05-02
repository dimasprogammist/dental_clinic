# gui/widgets/calendar_widget.py
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *
from datetime import date
from typing import List, Dict
from database.queries import AppointmentRepository


class CalendarWidget(QWidget):
    """Календарь с отображением записей"""

    clicked = pyqtSignal(date)  # Сигнал выбора даты

    def __init__(self):
        super().__init__()
        self.appointment_repo = AppointmentRepository()
        self.current_date = date.today()
        self.selected_date = date.today()
        self.appointments_by_date = {}  # Кэш записей
        self.init_ui()
        self.load_appointments_for_month()

    def init_ui(self):
        """Создание интерфейса"""
        layout = QVBoxLayout()
        layout.setContentsMargins(10, 10, 10, 10)

        # Заголовок с месяцем и годом
        header_layout = QHBoxLayout()

        self.prev_btn = QPushButton("◀")
        self.prev_btn.setFixedSize(40, 40)
        self.prev_btn.clicked.connect(self._prev_month)
        self.prev_btn.setStyleSheet(self._nav_button_style())
        header_layout.addWidget(self.prev_btn)

        self.month_label = QLabel()
        self.month_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.month_label.setStyleSheet("""
            font-size: 18px;
            font-weight: bold;
            color: #2c3e50;
        """)
        header_layout.addWidget(self.month_label, 1)

        self.next_btn = QPushButton("▶")
        self.next_btn.setFixedSize(40, 40)
        self.next_btn.clicked.connect(self._next_month)
        self.next_btn.setStyleSheet(self._nav_button_style())
        header_layout.addWidget(self.next_btn)

        layout.addLayout(header_layout)

        # Дни недели
        days_layout = QHBoxLayout()
        days = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]

        for day in days:
            label = QLabel(day)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setStyleSheet("""
                font-weight: bold;
                color: #7f8c8d;
                padding: 5px;
            """)
            days_layout.addWidget(label)

        layout.addLayout(days_layout)

        # Сетка календаря
        self.grid_widget = QWidget()
        self.grid_layout = QGridLayout()
        self.grid_layout.setSpacing(2)
        self.grid_widget.setLayout(self.grid_layout)

        layout.addWidget(self.grid_widget)

        # Кнопка "Сегодня"
        today_btn = QPushButton("📅 Сегодня")
        today_btn.clicked.connect(self._go_to_today)
        today_btn.setStyleSheet("""
            QPushButton {
                background: #3498db;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 8px;
                font-weight: bold;
            }
            QPushButton:hover { background: #2980b9; }
        """)
        layout.addWidget(today_btn)

        self.setLayout(layout)
        self._update_calendar()

    def _nav_button_style(self) -> str:
        """Стиль кнопок навигации"""
        return """
            QPushButton {
                background: #ecf0f1;
                border: none;
                border-radius: 5px;
                font-size: 18px;
                color: #2c3e50;
            }
            QPushButton:hover {
                background: #bdc3c7;
            }
        """

    def load_appointments_for_month(self):
        """Загрузка записей на текущий месяц"""
        # Получаем первый и последний день месяца
        first_day = date(self.current_date.year, self.current_date.month, 1)

        if self.current_date.month == 12:
            last_day = date(self.current_date.year + 1, 1, 1)
        else:
            last_day = date(self.current_date.year, self.current_date.month + 1, 1)

        # Загружаем записи из БД
        from database.database import DatabasePool
        db = DatabasePool()

        try:
            with db.get_cursor() as cur:
                cur.execute("""
                    SELECT 
                        DATE(appointment_date) as apt_date,
                        COUNT(*) as count
                    FROM clinic.appointments
                    WHERE DATE(appointment_date) >= %s 
                      AND DATE(appointment_date) < %s
                      AND status != 'cancelled'
                    GROUP BY DATE(appointment_date)
                """, (first_day, last_day))

                # Сохраняем в кэш
                self.appointments_by_date = {}
                for row in cur.fetchall():
                    self.appointments_by_date[row['apt_date']] = row['count']

        except Exception as e:
            print(f"Ошибка загрузки записей: {e}")

    def _update_calendar(self):
        """Обновление сетки календаря"""
        # Очищаем старые кнопки
        for i in reversed(range(self.grid_layout.count())):
            widget = self.grid_layout.itemAt(i).widget()
            if widget:
                widget.deleteLater()

        # Обновляем заголовок
        months = [
            "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
            "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"
        ]
        self.month_label.setText(f"{months[self.current_date.month - 1]} {self.current_date.year}")

        # Вычисляем первый день месяца и день недели
        first_day = date(self.current_date.year, self.current_date.month, 1)
        first_weekday = first_day.weekday()  # 0 = Понедельник

        # Количество дней в месяце
        if self.current_date.month == 12:
            days_in_month = 31
        else:
            next_month = date(self.current_date.year, self.current_date.month + 1, 1)
            days_in_month = (next_month - first_day).days

        # Создаем кнопки дней
        row, col = 0, first_weekday
        today = date.today()

        for day in range(1, days_in_month + 1):
            current = date(self.current_date.year, self.current_date.month, day)

            # Текст кнопки
            btn_text = str(day)

            # Создаем кнопку
            btn = QPushButton(btn_text)
            btn.setFixedSize(45, 45)
            btn.clicked.connect(lambda checked, d=current: self._on_date_clicked(d))

            # Стиль кнопки
            style = """
                QPushButton {
                    font-size: 14px;
                    border-radius: 5px;
                    border: 2px solid transparent;
                }
            """

            # Подсветка сегодняшнего дня
            if current == today:
                style += """
                    QPushButton {
                        background: #3498db;
                        color: white;
                        font-weight: bold;
                        border: 2px solid #2980b9;
                    }
                """
            elif current == self.selected_date:
                style += """
                    QPushButton {
                        background: #2ecc71;
                        color: white;
                        font-weight: bold;
                    }
                """
            else:
                style += """
                    QPushButton {
                        background: white;
                        color: #2c3e50;
                    }
                    QPushButton:hover {
                        background: #ecf0f1;
                    }
                """

            # Индикатор записей
            if current in self.appointments_by_date:
                count = self.appointments_by_date[current]
                style += f"""
                    QPushButton::after {{
                        content: "{count}";
                    }}
                """
                btn.setToolTip(f"Записей: {count}")

            btn.setStyleSheet(style)

            self.grid_layout.addWidget(btn, row, col)

            col += 1
            if col > 6:
                col = 0
                row += 1

    def _on_date_clicked(self, clicked_date: date):
        """Обработка клика по дате"""
        self.selected_date = clicked_date
        self._update_calendar()
        self.clicked.emit(clicked_date)

    def _prev_month(self):
        """Предыдущий месяц"""
        if self.current_date.month == 1:
            self.current_date = date(self.current_date.year - 1, 12, 1)
        else:
            self.current_date = date(self.current_date.year, self.current_date.month - 1, 1)

        self.load_appointments_for_month()
        self._update_calendar()

    def _next_month(self):
        """Следующий месяц"""
        if self.current_date.month == 12:
            self.current_date = date(self.current_date.year + 1, 1, 1)
        else:
            self.current_date = date(self.current_date.year, self.current_date.month + 1, 1)

        self.load_appointments_for_month()
        self._update_calendar()

    def _go_to_today(self):
        """Перейти к сегодняшней дате"""
        self.current_date = date.today()
        self.selected_date = date.today()
        self.load_appointments_for_month()
        self._update_calendar()
        self.clicked.emit(self.selected_date)