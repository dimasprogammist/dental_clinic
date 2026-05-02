# database/models.py
from dataclasses import dataclass, field
from datetime import datetime, date
from typing import Optional, List, Dict


@dataclass
class User:
    """Модель пользователя системы (врач или администратор)"""
    id: Optional[int] = None
    username: str = ""
    password_hash: str = ""
    first_name: str = ""
    last_name: str = ""
    middle_name: Optional[str] = ""
    role: str = "doctor"  # 'admin' или 'doctor'
    specialization: Optional[str] = ""
    phone: Optional[str] = ""
    email: Optional[str] = ""
    cabinet_number: Optional[str] = ""
    is_active: bool = True
    last_login: Optional[datetime] = None
    created_at: Optional[datetime] = None

    @property
    def full_name(self) -> str:
        """Полное имя пользователя"""
        parts = [self.last_name, self.first_name]
        if self.middle_name:
            parts.append(self.middle_name)
        return ' '.join(parts)

    @property
    def short_name(self) -> str:
        """Краткое имя (Фамилия И.О.)"""
        initials = f"{self.first_name[0]}." if self.first_name else ""
        if self.middle_name:
            initials += f"{self.middle_name[0]}."
        return f"{self.last_name} {initials}".strip()

    @property
    def is_admin(self) -> bool:
        """Проверка на администратора"""
        return self.role == 'admin'


@dataclass
class Patient:
    """Модель пациента"""
    id: Optional[int] = None
    first_name: str = ""
    last_name: str = ""
    middle_name: Optional[str] = ""
    birth_date: Optional[date] = None
    phone: str = ""
    email: Optional[str] = ""
    address: Optional[str] = ""
    medical_history: Optional[str] = ""
    allergies: Optional[str] = ""
    chronic_diseases: Optional[str] = ""
    created_by: Optional[int] = None  # ID пользователя, создавшего запись
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @property
    def full_name(self) -> str:
        """Полное имя пациента"""
        parts = [self.last_name, self.first_name]
        if self.middle_name:
            parts.append(self.middle_name)
        return ' '.join(parts)

    @property
    def age(self) -> Optional[int]:
        """Возраст пациента"""
        if self.birth_date:
            today = date.today()
            return today.year - self.birth_date.year - (
                    (today.month, today.day) < (self.birth_date.month, self.birth_date.day)
            )
        return None

    def to_dict(self) -> Dict:
        """Преобразование в словарь для отображения"""
        return {
            'id': self.id,
            'full_name': self.full_name,
            'phone': self.phone,
            'email': self.email or '',
            'age': self.age,
            'birth_date': self.birth_date.strftime('%d.%m.%Y') if self.birth_date else '',
            'has_allergies': bool(self.allergies),
            'has_chronic': bool(self.chronic_diseases)
        }


@dataclass
class Appointment:
    """Модель записи на прием"""
    id: Optional[int] = None
    patient_id: int = 0
    doctor_id: int = 0
    appointment_date: datetime = field(default_factory=datetime.now)
    duration_minutes: int = 30
    status: str = "scheduled"  # scheduled, confirmed, completed, cancelled, no_show
    treatment_type: Optional[str] = ""
    notes: Optional[str] = ""
    tooth_number: Optional[str] = ""  # Номер зуба
    cost: Optional[float] = 0.0
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    # Дополнительные поля (не из БД)
    patient_name: Optional[str] = None
    doctor_name: Optional[str] = None

    @property
    def status_text(self) -> str:
        """Текстовое описание статуса"""
        statuses = {
            'scheduled': '📅 Запланирована',
            'confirmed': '✅ Подтверждена',
            'completed': '✔️ Завершена',
            'cancelled': '❌ Отменена',
            'no_show': '🚫 Неявка'
        }
        return statuses.get(self.status, self.status)

    @property
    def status_color(self) -> str:
        """Цвет для отображения статуса"""
        colors = {
            'scheduled': '#3498db',  # Синий
            'confirmed': '#2ecc71',  # Зеленый
            'completed': '#95a5a6',  # Серый
            'cancelled': '#e74c3c',  # Красный
            'no_show': '#e67e22'  # Оранжевый
        }
        return colors.get(self.status, '#000000')

    @property
    def time_str(self) -> str:
        """Время в формате ЧЧ:ММ"""
        return self.appointment_date.strftime('%H:%M') if self.appointment_date else ''

    @property
    def date_str(self) -> str:
        """Дата в формате ДД.ММ.ГГГГ"""
        return self.appointment_date.strftime('%d.%m.%Y') if self.appointment_date else ''

    def to_calendar_dict(self) -> Dict:
        """Для отображения в календаре"""
        return {
            'id': self.id,
            'title': self.patient_name or 'Пациент',
            'start': self.appointment_date.isoformat() if self.appointment_date else '',
            'end': (self.appointment_date + datetime.timedelta(
                minutes=self.duration_minutes)).isoformat() if self.appointment_date else '',
            'doctor': self.doctor_name,
            'status': self.status,
            'color': self.status_color
        }


@dataclass
class DailySchedule:
    """Расписание на день"""
    date: date
    doctor_id: int
    doctor_name: str = ""
    appointments: List[Appointment] = field(default_factory=list)

    @property
    def total_patients(self) -> int:
        """Общее количество пациентов"""
        return len([a for a in self.appointments if a.status != 'cancelled'])

    @property
    def completed(self) -> int:
        """Количество завершенных приемов"""
        return len([a for a in self.appointments if a.status == 'completed'])

    @property
    def cancelled(self) -> int:
        """Количество отмен"""
        return len([a for a in self.appointments if a.status == 'cancelled'])

    @property
    def workload_percentage(self) -> float:
        """Процент загрузки врача"""
        from config.app_config import AppConfig
        config = AppConfig()
        max_patients = config.clinic.get('max_patients_per_day', 20)
        return (self.total_patients / max_patients) * 100 if max_patients > 0 else 0