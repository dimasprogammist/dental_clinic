# database/queries.py
from typing import List, Optional, Dict, Any
from datetime import datetime, date, timedelta
import logging
from .database import DatabasePool
from .models import Patient, Appointment, User

logger = logging.getLogger(__name__)


class PatientRepository:
    """Работа с пациентами в базе данных"""

    def __init__(self):
        self.db = DatabasePool()

    def create(self, patient: Patient) -> Optional[int]:
        """Создание нового пациента"""
        try:
            with self.db.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        INSERT INTO clinic.patients 
                        (first_name, last_name, middle_name, birth_date, 
                         phone, email, address, medical_history, 
                         allergies, chronic_diseases, created_by)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        RETURNING id
                    """, (
                        patient.first_name,
                        patient.last_name,
                        patient.middle_name,
                        patient.birth_date,
                        patient.phone,
                        patient.email,
                        patient.address,
                        patient.medical_history,
                        patient.allergies,
                        patient.chronic_diseases,
                        patient.created_by
                    ))
                    patient_id = cur.fetchone()[0]
                    conn.commit()
                    logger.info(f"Создан пациент ID={patient_id}: {patient.full_name}")
                    return patient_id
        except Exception as e:
            logger.error(f"Ошибка создания пациента: {e}")
            return None

    def update(self, patient: Patient) -> bool:
        """Обновление данных пациента"""
        try:
            with self.db.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        UPDATE clinic.patients 
                        SET first_name = %s, last_name = %s, middle_name = %s,
                            birth_date = %s, phone = %s, email = %s,
                            address = %s, medical_history = %s,
                            allergies = %s, chronic_diseases = %s
                        WHERE id = %s
                    """, (
                        patient.first_name, patient.last_name, patient.middle_name,
                        patient.birth_date, patient.phone, patient.email,
                        patient.address, patient.medical_history,
                        patient.allergies, patient.chronic_diseases, patient.id
                    ))
                    conn.commit()
                    return True
        except Exception as e:
            logger.error(f"Ошибка обновления пациента: {e}")
            return False

    def delete(self, patient_id: int) -> bool:
        """Удаление пациента"""
        try:
            with self.db.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        SELECT COUNT(*) FROM clinic.appointments 
                        WHERE patient_id = %s AND status = 'scheduled'
                    """, (patient_id,))

                    if cur.fetchone()[0] > 0:
                        return False

                    cur.execute("DELETE FROM clinic.patients WHERE id = %s", (patient_id,))
                    conn.commit()
                    return True
        except Exception as e:
            logger.error(f"Ошибка удаления пациента: {e}")
            return False

    def get_by_id(self, patient_id: int) -> Optional[Patient]:
        """Получить пациента по ID"""
        try:
            with self.db.get_cursor() as cur:
                cur.execute("SELECT * FROM clinic.patients WHERE id = %s", (patient_id,))
                result = cur.fetchone()
                return Patient(**dict(result)) if result else None
        except Exception as e:
            logger.error(f"Ошибка поиска пациента: {e}")
            return None

    def search(self, query: str) -> List[Patient]:
        """Поиск пациентов"""
        try:
            search_pattern = f"%{query}%"
            with self.db.get_cursor() as cur:
                cur.execute("""
                    SELECT * FROM clinic.patients
                    WHERE first_name ILIKE %s 
                       OR last_name ILIKE %s
                       OR middle_name ILIKE %s
                       OR phone LIKE %s
                    ORDER BY last_name, first_name
                    LIMIT 50
                """, (search_pattern, search_pattern, search_pattern, search_pattern))
                return [Patient(**dict(row)) for row in cur.fetchall()]
        except Exception as e:
            logger.error(f"Ошибка поиска: {e}")
            return []

    def get_all(self, limit: int = 100, offset: int = 0) -> List[Patient]:
        """Получить всех пациентов"""
        try:
            with self.db.get_cursor() as cur:
                cur.execute("""
                    SELECT * FROM clinic.patients
                    ORDER BY last_name, first_name
                    LIMIT %s OFFSET %s
                """, (limit, offset))
                return [Patient(**dict(row)) for row in cur.fetchall()]
        except Exception as e:
            logger.error(f"Ошибка получения списка: {e}")
            return []

    def get_recent(self, limit: int = 20) -> List[Patient]:
        """Последние добавленные пациенты"""
        try:
            with self.db.get_cursor() as cur:
                cur.execute("""
                    SELECT * FROM clinic.patients
                    ORDER BY created_at DESC
                    LIMIT %s
                """, (limit,))
                return [Patient(**dict(row)) for row in cur.fetchall()]
        except Exception as e:
            logger.error(f"Ошибка получения последних: {e}")
            return []

    def get_total_count(self) -> int:
        """Общее количество пациентов"""
        try:
            with self.db.get_cursor() as cur:
                cur.execute("SELECT COUNT(*) as count FROM clinic.patients")
                return cur.fetchone()['count']
        except:
            return 0

    def check_phone_exists(self, phone: str, exclude_id: Optional[int] = None) -> bool:
        """Проверка существования телефона"""
        try:
            with self.db.get_cursor() as cur:
                if exclude_id:
                    cur.execute("""
                        SELECT COUNT(*) as count FROM clinic.patients 
                        WHERE phone = %s AND id != %s
                    """, (phone, exclude_id))
                else:
                    cur.execute("""
                        SELECT COUNT(*) as count FROM clinic.patients WHERE phone = %s
                    """, (phone,))
                return cur.fetchone()['count'] > 0
        except:
            return False


class AppointmentRepository:
    """Работа с записями на прием"""

    def __init__(self):
        self.db = DatabasePool()

    def create(self, appointment: Appointment) -> Optional[int]:
        """Создание новой записи"""
        try:
            if self.is_time_busy(appointment.doctor_id, appointment.appointment_date):
                return None

            with self.db.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        INSERT INTO clinic.appointments 
                        (patient_id, doctor_id, appointment_date, duration_minutes,
                         status, treatment_type, notes, tooth_number, cost, created_by)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        RETURNING id
                    """, (
                        appointment.patient_id, appointment.doctor_id,
                        appointment.appointment_date, appointment.duration_minutes,
                        appointment.status, appointment.treatment_type,
                        appointment.notes, appointment.tooth_number,
                        appointment.cost, appointment.created_by
                    ))
                    appointment_id = cur.fetchone()[0]
                    conn.commit()
                    return appointment_id
        except Exception as e:
            logger.error(f"Ошибка создания записи: {e}")
            return None

    def update(self, appointment: Appointment) -> bool:
        """Обновление записи"""
        try:
            with self.db.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        UPDATE clinic.appointments 
                        SET patient_id = %s, doctor_id = %s,
                            appointment_date = %s, duration_minutes = %s,
                            status = %s, treatment_type = %s,
                            notes = %s, tooth_number = %s, cost = %s
                        WHERE id = %s
                    """, (
                        appointment.patient_id, appointment.doctor_id,
                        appointment.appointment_date, appointment.duration_minutes,
                        appointment.status, appointment.treatment_type,
                        appointment.notes, appointment.tooth_number,
                        appointment.cost, appointment.id
                    ))
                    conn.commit()
                    return True
        except Exception as e:
            logger.error(f"Ошибка обновления записи: {e}")
            return False

    def delete(self, appointment_id: int) -> bool:
        """Удаление записи"""
        try:
            with self.db.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM clinic.appointments WHERE id = %s", (appointment_id,))
                    conn.commit()
                    return True
        except Exception as e:
            logger.error(f"Ошибка удаления записи: {e}")
            return False

    def get_by_id(self, appointment_id: int) -> Optional[Appointment]:
        """Получить запись по ID"""
        try:
            with self.db.get_cursor() as cur:
                cur.execute("""
                    SELECT 
                        a.*,
                        p.first_name || ' ' || p.last_name as patient_name,
                        u.first_name || ' ' || u.last_name as doctor_name
                    FROM clinic.appointments a
                    JOIN clinic.patients p ON a.patient_id = p.id
                    JOIN clinic.users u ON a.doctor_id = u.id
                    WHERE a.id = %s
                """, (appointment_id,))
                result = cur.fetchone()
                if result:
                    return Appointment(**dict(result))
                return None
        except Exception as e:
            logger.error(f"Ошибка получения записи: {e}")
            return None

    def get_for_date(self, target_date: date, doctor_id: Optional[int] = None) -> List[Appointment]:
        """Получить записи на дату"""
        try:
            with self.db.get_cursor() as cur:
                if doctor_id:
                    cur.execute("""
                        SELECT 
                            a.*,
                            p.first_name || ' ' || p.last_name as patient_name,
                            u.first_name || ' ' || u.last_name as doctor_name
                        FROM clinic.appointments a
                        JOIN clinic.patients p ON a.patient_id = p.id
                        JOIN clinic.users u ON a.doctor_id = u.id
                        WHERE DATE(a.appointment_date) = %s AND a.doctor_id = %s
                        ORDER BY a.appointment_date
                    """, (target_date, doctor_id))
                else:
                    cur.execute("""
                        SELECT 
                            a.*,
                            p.first_name || ' ' || p.last_name as patient_name,
                            u.first_name || ' ' || u.last_name as doctor_name
                        FROM clinic.appointments a
                        JOIN clinic.patients p ON a.patient_id = p.id
                        JOIN clinic.users u ON a.doctor_id = u.id
                        WHERE DATE(a.appointment_date) = %s
                        ORDER BY a.appointment_date
                    """, (target_date,))

                return [Appointment(**dict(row)) for row in cur.fetchall()]
        except Exception as e:
            logger.error(f"Ошибка получения записей на дату: {e}")
            return []

    def get_for_patient(self, patient_id: int) -> List[Appointment]:
        """Получить записи пациента"""
        try:
            with self.db.get_cursor() as cur:
                cur.execute("""
                    SELECT 
                        a.*,
                        p.first_name || ' ' || p.last_name as patient_name,
                        u.first_name || ' ' || u.last_name as doctor_name
                    FROM clinic.appointments a
                    JOIN clinic.patients p ON a.patient_id = p.id
                    JOIN clinic.users u ON a.doctor_id = u.id
                    WHERE a.patient_id = %s
                    ORDER BY a.appointment_date DESC
                    LIMIT 50
                """, (patient_id,))
                return [Appointment(**dict(row)) for row in cur.fetchall()]
        except Exception as e:
            logger.error(f"Ошибка получения записей пациента: {e}")
            return []

    def is_time_busy(self, doctor_id: int, appointment_time: datetime,
                     exclude_id: Optional[int] = None) -> bool:
        """Проверка занятости времени"""
        try:
            with self.db.get_cursor() as cur:
                if exclude_id:
                    cur.execute("""
                        SELECT COUNT(*) as count FROM clinic.appointments
                        WHERE doctor_id = %s 
                          AND appointment_date = %s
                          AND status != 'cancelled'
                          AND id != %s
                    """, (doctor_id, appointment_time, exclude_id))
                else:
                    cur.execute("""
                        SELECT COUNT(*) as count FROM clinic.appointments
                        WHERE doctor_id = %s 
                          AND appointment_date = %s
                          AND status != 'cancelled'
                    """, (doctor_id, appointment_time))
                return cur.fetchone()['count'] > 0
        except:
            return True

    def update_status(self, appointment_id: int, status: str) -> bool:
        """Обновление статуса записи"""
        try:
            with self.db.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        UPDATE clinic.appointments SET status = %s WHERE id = %s
                    """, (status, appointment_id))
                    conn.commit()
                    return True
        except Exception as e:
            logger.error(f"Ошибка обновления статуса: {e}")
            return False

    def get_today_stats(self) -> Dict[str, Any]:
        """Статистика на сегодня"""
        try:
            today = date.today()
            with self.db.get_cursor() as cur:
                cur.execute("""
                    SELECT 
                        COUNT(*) as total,
                        COUNT(CASE WHEN status = 'completed' THEN 1 END) as completed,
                        COUNT(CASE WHEN status = 'scheduled' THEN 1 END) as scheduled,
                        COUNT(CASE WHEN status = 'cancelled' THEN 1 END) as cancelled
                    FROM clinic.appointments
                    WHERE DATE(appointment_date) = %s
                """, (today,))
                return dict(cur.fetchone())
        except:
            return {}