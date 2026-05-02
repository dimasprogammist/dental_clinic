# services/appointment_service.py
from typing import List, Optional, Dict, Tuple
from datetime import datetime, date, timedelta
from database.models import Appointment, Patient
from database.queries import AppointmentRepository, PatientRepository
import logging

logger = logging.getLogger(__name__)


class AppointmentService:
    """
    Сервисный слой для работы с записями на прием.
    Содержит бизнес-логику: проверки, конфликты, статистику.
    """

    def __init__(self):
        self.appointment_repo = AppointmentRepository()
        self.patient_repo = PatientRepository()

    def create_appointment(self, data: Dict) -> Tuple[bool, str, Optional[int]]:
        """
        Создание новой записи с проверками.

        Returns:
            (успех, сообщение, id записи)
        """
        try:
            # Проверка обязательных полей
            patient_id = data.get('patient_id')
            doctor_id = data.get('doctor_id')
            appointment_datetime = data.get('appointment_date')

            if not all([patient_id, doctor_id, appointment_datetime]):
                return False, "Пациент, врач и дата обязательны", None

            # Проверяем существование пациента
            patient = self.patient_repo.get_by_id(patient_id)
            if not patient:
                return False, "Пациент не найден", None

            # Проверяем время
            if isinstance(appointment_datetime, str):
                try:
                    appointment_datetime = datetime.strptime(
                        appointment_datetime, '%Y-%m-%d %H:%M'
                    )
                except:
                    return False, "Неверный формат даты/времени", None

            # Нельзя записать в прошлое
            if appointment_datetime < datetime.now():
                return False, "Нельзя создать запись на прошедшее время", None

            # Проверка рабочего времени (9:00-18:00)
            hour = appointment_datetime.hour
            if hour < 9 or hour >= 18:
                return False, "Клиника работает с 9:00 до 18:00", None

            # Проверка на выходные
            if appointment_datetime.weekday() >= 5:  # 5=Сб, 6=Вс
                return False, "Клиника не работает в выходные дни", None

            # Проверка на перерыв (13:00-14:00)
            if hour == 13:
                return False, "В это время перерыв (13:00-14:00)", None

            # Проверка занятости времени
            if self.appointment_repo.is_time_busy(doctor_id, appointment_datetime):
                return False, (
                    f"Время {appointment_datetime.strftime('%d.%m.%Y %H:%M')} уже занято.\n"
                    "Выберите другое время."
                ), None

            # Проверка на дублирующую запись (тот же пациент, тот же день, тот же врач)
            if self._check_duplicate_appointment(patient_id, doctor_id, appointment_datetime.date()):
                return False, (
                    f"У пациента {patient.full_name} уже есть запись "
                    f"к этому врачу на {appointment_datetime.strftime('%d.%m.%Y')}"
                ), None

            # Создаем запись
            appointment = Appointment(
                patient_id=patient_id,
                doctor_id=doctor_id,
                appointment_date=appointment_datetime,
                duration_minutes=data.get('duration_minutes', 30),
                status='scheduled',
                treatment_type=data.get('treatment_type', ''),
                notes=data.get('notes', ''),
                tooth_number=data.get('tooth_number', ''),
                cost=data.get('cost', 0),
                created_by=data.get('created_by')
            )

            appointment_id = self.appointment_repo.create(appointment)

            if appointment_id:
                logger.info(
                    f"Создана запись ID={appointment_id}: "
                    f"{patient.full_name} -> {appointment_datetime}"
                )
                return True, (
                    f"Запись создана успешно!\n"
                    f"Пациент: {patient.full_name}\n"
                    f"Дата: {appointment_datetime.strftime('%d.%m.%Y')}\n"
                    f"Время: {appointment_datetime.strftime('%H:%M')}"
                ), appointment_id
            else:
                return False, "Ошибка при создании записи", None

        except Exception as e:
            logger.error(f"Ошибка создания записи: {e}")
            return False, f"Ошибка: {str(e)}", None

    def update_appointment(self, appointment_id: int, data: Dict) -> Tuple[bool, str]:
        """Обновление записи"""
        try:
            existing = self.appointment_repo.get_by_id(appointment_id)
            if not existing:
                return False, "Запись не найдена"

            # Нельзя изменить завершенную запись
            if existing.status in ['completed', 'cancelled']:
                return False, f"Нельзя изменить {existing.status_text} запись"

            # Обновляем поля
            if 'appointment_date' in data:
                new_datetime = data['appointment_date']
                if isinstance(new_datetime, str):
                    new_datetime = datetime.strptime(new_datetime, '%Y-%m-%d %H:%M')

                # Проверки времени
                if new_datetime < datetime.now():
                    return False, "Нельзя перенести запись на прошедшее время"

                if self.appointment_repo.is_time_busy(
                        data.get('doctor_id', existing.doctor_id),
                        new_datetime,
                        appointment_id
                ):
                    return False, "Это время уже занято"

                existing.appointment_date = new_datetime

            if 'status' in data:
                existing.status = data['status']

            if 'treatment_type' in data:
                existing.treatment_type = data['treatment_type']

            if 'notes' in data:
                existing.notes = data['notes']

            if 'cost' in data:
                existing.cost = data['cost']

            # Сохраняем
            if self.appointment_repo.update(existing):
                logger.info(f"Запись ID={appointment_id} обновлена")
                return True, "Запись обновлена"
            else:
                return False, "Ошибка при обновлении"

        except Exception as e:
            logger.error(f"Ошибка обновления записи: {e}")
            return False, f"Ошибка: {str(e)}"

    def cancel_appointment(self, appointment_id: int, reason: str = "") -> Tuple[bool, str]:
        """Отмена записи"""
        try:
            appointment = self.appointment_repo.get_by_id(appointment_id)
            if not appointment:
                return False, "Запись не найдена"

            if appointment.status in ['completed', 'cancelled']:
                return False, f"Запись уже {appointment.status_text.lower()}"

            if self.appointment_repo.update_status(appointment_id, 'cancelled'):
                logger.info(f"Запись ID={appointment_id} отменена. Причина: {reason}")
                return True, "Запись отменена"
            else:
                return False, "Ошибка при отмене записи"

        except Exception as e:
            logger.error(f"Ошибка отмены записи: {e}")
            return False, f"Ошибка: {str(e)}"

    def get_schedule_for_day(self, target_date: date, doctor_id: Optional[int] = None) -> Dict:
        """
        Получить расписание на день с анализом загрузки.
        """
        appointments = self.appointment_repo.get_for_date(target_date, doctor_id)

        # Группируем по статусам
        scheduled = [a for a in appointments if a.status == 'scheduled']
        completed = [a for a in appointments if a.status == 'completed']
        cancelled = [a for a in appointments if a.status == 'cancelled']

        # Свободные слоты
        busy_times = [a.appointment_date for a in appointments if a.status != 'cancelled']
        available_slots = self._get_available_slots(target_date, busy_times)

        return {
            'date': target_date,
            'appointments': appointments,
            'total': len(appointments),
            'scheduled_count': len(scheduled),
            'completed_count': len(completed),
            'cancelled_count': len(cancelled),
            'available_slots': available_slots,
            'workload_percentage': self._calculate_workload(appointments)
        }

    def get_patient_appointments(self, patient_id: int) -> List[Appointment]:
        """Получить все записи пациента"""
        return self.appointment_repo.get_for_patient(patient_id)

    def get_today_statistics(self) -> Dict:
        """Статистика на сегодня"""
        return self.appointment_repo.get_today_stats()

    def _check_duplicate_appointment(self, patient_id: int, doctor_id: int,
                                     target_date: date) -> bool:
        """Проверка на дублирующую запись"""
        appointments = self.appointment_repo.get_for_date(target_date, doctor_id)

        for app in appointments:
            if (app.patient_id == patient_id and
                    app.status in ['scheduled', 'confirmed']):
                return True

        return False

    def _get_available_slots(self, target_date: date, busy_times: List[datetime]) -> List[str]:
        """
        Вычисление свободных временных слотов.
        Рабочее время: 9:00-18:00, перерыв 13:00-14:00.
        """
        available = []

        # Рабочие часы
        work_start = 9
        work_end = 18
        slot_duration = 30  # минут

        current_time = datetime(target_date.year, target_date.month, target_date.day, work_start, 0)
        end_time = datetime(target_date.year, target_date.month, target_date.day, work_end, 0)

        while current_time < end_time:
            # Пропускаем обед
            if current_time.hour == 13:
                current_time += timedelta(hours=1)
                continue

            # Проверяем, занят ли слот
            is_busy = False
            for busy in busy_times:
                busy_start = busy
                busy_end = busy + timedelta(minutes=30)

                if (current_time >= busy_start and current_time < busy_end):
                    is_busy = True
                    break

            if not is_busy:
                available.append(current_time.strftime('%H:%M'))

            current_time += timedelta(minutes=slot_duration)

        return available

    def _calculate_workload(self, appointments: List[Appointment]) -> float:
        """Расчет процента загрузки"""
        if not appointments:
            return 0.0

        # Максимум 16 слотов по 30 минут (9:00-18:00 минус обед)
        max_slots = 16

        active_appointments = len([a for a in appointments if a.status != 'cancelled'])

        return min(100, round((active_appointments / max_slots) * 100, 1))

    def get_upcoming_appointments(self, days: int = 7) -> List[Appointment]:
        """Получить предстоящие записи на N дней вперед"""
        upcoming = []
        today = date.today()

        for i in range(days):
            target_date = today + timedelta(days=i)

            # Пропускаем выходные
            if target_date.weekday() >= 5:
                continue

            appointments = self.appointment_repo.get_for_date(target_date)
            upcoming.extend(appointments)

        return upcoming

    def get_appointments_count_for_period(self, start_date: date, end_date: date) -> Dict:
        """Количество записей за период"""
        count = 0
        current_date = start_date

        while current_date <= end_date:
            appointments = self.appointment_repo.get_for_date(current_date)
            count += len([a for a in appointments if a.status != 'cancelled'])
            current_date += timedelta(days=1)

        return {
            'start_date': start_date,
            'end_date': end_date,
            'total_appointments': count,
            'working_days': len([d for d in self._get_date_range(start_date, end_date) if d.weekday() < 5])
        }

    def _get_date_range(self, start: date, end: date) -> List[date]:
        """Генерация списка дат в диапазоне"""
        dates = []
        current = start
        while current <= end:
            dates.append(current)
            current += timedelta(days=1)
        return dates