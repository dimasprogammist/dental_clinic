# services/patient_service.py
from typing import List, Optional, Dict, Tuple
from datetime import date, datetime
from database.models import Patient
from database.queries import PatientRepository
from utils.validators import validate_phone, validate_email, validate_name
import logging

logger = logging.getLogger(__name__)


class PatientService:
    """
    Сервисный слой для работы с пациентами.
    Содержит бизнес-логику и валидацию.
    """

    def __init__(self):
        self.repo = PatientRepository()

    def create_patient(self, data: Dict) -> Tuple[bool, str, Optional[int]]:
        """
        Создание нового пациента с полной валидацией.

        Returns:
            (успех, сообщение, id пациента)
        """
        try:
            # Валидация обязательных полей
            if not data.get('first_name') or not data.get('last_name'):
                return False, "Имя и фамилия обязательны", None

            # Валидация имени
            valid, result = validate_name(data['first_name'], "Имя")
            if not valid:
                return False, result, None

            valid, result = validate_name(data['last_name'], "Фамилия")
            if not valid:
                return False, result, None

            # Валидация телефона
            phone = data.get('phone', '')
            valid, formatted_phone = validate_phone(phone)
            if not valid:
                return False, formatted_phone, None

            # Проверка уникальности телефона
            if self.repo.check_phone_exists(formatted_phone):
                return False, "Пациент с таким телефоном уже существует", None

            # Валидация email (если указан)
            email = data.get('email', '')
            if email:
                valid, formatted_email = validate_email(email)
                if not valid:
                    return False, formatted_email, None
                email = formatted_email

            # Валидация даты рождения
            birth_date = data.get('birth_date')
            if birth_date:
                if isinstance(birth_date, str):
                    try:
                        birth_date = datetime.strptime(birth_date, '%d.%m.%Y').date()
                    except:
                        return False, "Неверный формат даты рождения", None

                # Проверка возраста
                if birth_date > date.today():
                    return False, "Дата рождения не может быть в будущем", None

                age = date.today().year - birth_date.year
                if age > 120:
                    return False, "Проверьте дату рождения", None

            # Создаем объект пациента
            patient = Patient(
                first_name=data['first_name'].strip().title(),
                last_name=data['last_name'].strip().title(),
                middle_name=data.get('middle_name', '').strip().title() or None,
                birth_date=birth_date,
                phone=formatted_phone,
                email=email or None,
                address=data.get('address', '').strip() or None,
                medical_history=data.get('medical_history', '').strip() or None,
                allergies=data.get('allergies', '').strip() or None,
                chronic_diseases=data.get('chronic_diseases', '').strip() or None,
                created_by=data.get('created_by')
            )

            # Сохраняем в БД
            patient_id = self.repo.create(patient)

            if patient_id:
                logger.info(f"Создан пациент: {patient.full_name} (ID: {patient_id})")
                return True, f"Пациент {patient.full_name} успешно создан", patient_id
            else:
                return False, "Ошибка при сохранении пациента", None

        except Exception as e:
            logger.error(f"Ошибка создания пациента: {e}")
            return False, f"Ошибка: {str(e)}", None

    def update_patient(self, patient_id: int, data: Dict) -> Tuple[bool, str]:
        """Обновление данных пациента"""
        try:
            # Получаем текущие данные
            existing = self.repo.get_by_id(patient_id)
            if not existing:
                return False, "Пациент не найден"

            # Валидация и обновление полей
            if 'first_name' in data:
                valid, result = validate_name(data['first_name'], "Имя")
                if not valid:
                    return False, result
                existing.first_name = data['first_name'].strip().title()

            if 'last_name' in data:
                valid, result = validate_name(data['last_name'], "Фамилия")
                if not valid:
                    return False, result
                existing.last_name = data['last_name'].strip().title()

            if 'phone' in data:
                valid, formatted_phone = validate_phone(data['phone'])
                if not valid:
                    return False, formatted_phone

                if self.repo.check_phone_exists(formatted_phone, patient_id):
                    return False, "Этот телефон уже используется другим пациентом"

                existing.phone = formatted_phone

            if 'email' in data:
                email = data['email']
                if email:
                    valid, formatted_email = validate_email(email)
                    if not valid:
                        return False, formatted_email
                    existing.email = formatted_email
                else:
                    existing.email = None

            # Сохраняем изменения
            if self.repo.update(existing):
                logger.info(f"Пациент ID={patient_id} обновлен")
                return True, "Данные пациента обновлены"
            else:
                return False, "Ошибка при обновлении"

        except Exception as e:
            logger.error(f"Ошибка обновления пациента: {e}")
            return False, f"Ошибка: {str(e)}"

    def delete_patient(self, patient_id: int) -> Tuple[bool, str]:
        """Удаление пациента с проверками"""
        try:
            patient = self.repo.get_by_id(patient_id)
            if not patient:
                return False, "Пациент не найден"

            # Проверяем наличие активных записей
            from database.queries import AppointmentRepository
            app_repo = AppointmentRepository()
            appointments = app_repo.get_for_patient(patient_id)

            active_appointments = [a for a in appointments if a.status == 'scheduled']
            if active_appointments:
                return False, (
                    f"Нельзя удалить пациента: есть активные записи на прием ({len(active_appointments)} шт.)\n"
                    "Сначала отмените или завершите все записи."
                )

            # Удаляем
            if self.repo.delete(patient_id):
                logger.info(f"Пациент {patient.full_name} удален")
                return True, f"Пациент {patient.full_name} удален"
            else:
                return False, "Ошибка при удалении пациента"

        except Exception as e:
            logger.error(f"Ошибка удаления пациента: {e}")
            return False, f"Ошибка: {str(e)}"

    def search_patients(self, query: str) -> List[Patient]:
        """Поиск пациентов с обработкой запроса"""
        if not query or len(query) < 2:
            return self.repo.get_recent(50)

        return self.repo.search(query.strip())

    def get_patient_full_info(self, patient_id: int) -> Optional[Dict]:
        """
        Получить полную информацию о пациенте,
        включая историю посещений.
        """
        patient = self.repo.get_by_id(patient_id)
        if not patient:
            return None

        # Получаем записи пациента
        from database.queries import AppointmentRepository
        app_repo = AppointmentRepository()
        appointments = app_repo.get_for_patient(patient_id)

        # Формируем статистику
        total_visits = len(appointments)
        completed = len([a for a in appointments if a.status == 'completed'])
        cancelled = len([a for a in appointments if a.status == 'cancelled'])

        # Последнее посещение
        last_visit = None
        if appointments:
            last_appointment = appointments[0]
            last_visit = last_appointment.appointment_date

        return {
            'patient': patient,
            'appointments': appointments,
            'stats': {
                'total_visits': total_visits,
                'completed': completed,
                'cancelled': cancelled,
                'last_visit': last_visit
            }
        }

    def get_patients_statistics(self) -> Dict:
        """Получить общую статистику по пациентам"""
        total = self.repo.get_total_count()
        recent = len(self.repo.get_recent(30))

        # Пациенты с аллергиями
        all_patients = self.repo.get_all(limit=1000)
        with_allergies = len([p for p in all_patients if p.allergies])

        # Возрастная статистика
        ages = [p.age for p in all_patients if p.age]
        avg_age = sum(ages) / len(ages) if ages else 0

        return {
            'total_patients': total,
            'new_last_30_days': recent,
            'with_allergies': with_allergies,
            'allergy_percentage': round((with_allergies / total * 100) if total > 0 else 0, 1),
            'average_age': round(avg_age, 1),
            'patients_this_month': len(all_patients[:30])
        }