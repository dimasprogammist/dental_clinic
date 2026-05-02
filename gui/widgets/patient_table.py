# gui/widgets/patient_table.py
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *
from database.models import Patient
from typing import List, Optional


class PatientTableWidget(QWidget):
    """Виджет таблицы пациентов с поиском и сортировкой"""

    patient_double_clicked = pyqtSignal(int)  # Сигнал: patient_id

    def __init__(self):
        super().__init__()
        self.init_ui()
        self.patients_data = []  # Храним данные для сортировки

    def init_ui(self):
        """Создание интерфейса"""
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)

        # Таблица
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "ID", "Фамилия", "Имя", "Телефон", "Возраст", "Дата создания"
        ])

        # Настройка таблицы
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setSortingEnabled(True)

        # Сигналы
        self.table.doubleClicked.connect(self._on_double_click)

        # Стиль
        self.table.setStyleSheet("""
            QTableWidget {
                border: 1px solid #bdc3c7;
                border-radius: 5px;
                font-size: 13px;
                gridline-color: #ecf0f1;
            }
            QTableWidget::item {
                padding: 8px;
            }
            QTableWidget::item:selected {
                background: #3498db;
                color: white;
            }
            QHeaderView::section {
                background: #34495e;
                color: white;
                padding: 8px;
                border: none;
                font-weight: bold;
            }
        """)

        layout.addWidget(self.table)
        self.setLayout(layout)

    def update_data(self, patients: List[Patient]):
        """Обновить данные в таблице"""
        self.patients_data = patients
        self.table.setRowCount(len(patients))

        for row, patient in enumerate(patients):
            # ID
            id_item = QTableWidgetItem(str(patient.id))
            id_item.setData(Qt.ItemDataRole.UserRole, patient.id)
            self.table.setItem(row, 0, id_item)

            # Фамилия
            self.table.setItem(row, 1, QTableWidgetItem(patient.last_name))

            # Имя
            self.table.setItem(row, 2, QTableWidgetItem(patient.first_name))

            # Телефон
            phone_item = QTableWidgetItem(patient.phone)
            phone_item.setToolTip(patient.phone)
            self.table.setItem(row, 3, phone_item)

            # Возраст
            age_text = str(patient.age) if patient.age else "—"
            age_item = QTableWidgetItem(age_text)
            age_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row, 4, age_item)

            # Дата создания
            if patient.created_at:
                date_text = patient.created_at.strftime('%d.%m.%Y')
            else:
                date_text = "—"
            self.table.setItem(row, 5, QTableWidgetItem(date_text))

            # Подсветка аллергиков
            if patient.allergies:
                for col in range(self.table.columnCount()):
                    item = self.table.item(row, col)
                    if item:
                        item.setBackground(QColor('#ffeaa7'))
                        item.setToolTip(f"⚠️ Аллергии: {patient.allergies}")

        # Авто-подгонка колонок
        self.table.resizeColumnsToContents()

    def get_selected_patient_id(self) -> Optional[int]:
        """Получить ID выбранного пациента"""
        current_row = self.table.currentRow()
        if current_row >= 0:
            id_item = self.table.item(current_row, 0)
            return id_item.data(Qt.ItemDataRole.UserRole)
        return None

    def _on_double_click(self, index):
        """Обработка двойного клика"""
        patient_id = self.get_selected_patient_id()
        if patient_id:
            self.patient_double_clicked.emit(patient_id)

    def filter_by_text(self, text: str):
        """Фильтрация таблицы по тексту"""
        if not text:
            # Показать все строки
            for row in range(self.table.rowCount()):
                self.table.setRowHidden(row, False)
            return

        text_lower = text.lower()

        for row in range(self.table.rowCount()):
            show_row = False

            # Проверяем все колонки
            for col in range(self.table.columnCount()):
                item = self.table.item(row, col)
                if item and text_lower in item.text().lower():
                    show_row = True
                    break

            self.table.setRowHidden(row, not show_row)