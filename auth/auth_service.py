# auth/auth_service.py
import hashlib
import os
import re
import logging
from typing import Optional, Tuple, List
from dataclasses import dataclass
from datetime import datetime, timedelta
from database.database import DatabasePool

logger = logging.getLogger('auth')


@dataclass
class UserSession:
    """Данные текущего пользователя в сессии"""
    id: int
    username: str
    first_name: str
    last_name: str
    role: str
    specialization: str = ""
    is_authenticated: bool = True

    @property
    def full_name(self) -> str:
        return f"{self.last_name} {self.first_name}"

    @property
    def is_admin(self) -> bool:
        return self.role == 'admin'

    @property
    def is_doctor(self) -> bool:
        return self.role == 'doctor'


class AuthService:
    """Сервис аутентификации и авторизации"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(AuthService, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if not self._initialized:
            self.db = DatabasePool()
            self._current_user: Optional[UserSession] = None
            self._login_attempts = {}
            self._blocked_until = {}
            self._initialized = True

    @property
    def current_user(self) -> Optional[UserSession]:
        return self._current_user

    @property
    def is_authenticated(self) -> bool:
        return self._current_user is not None and self._current_user.is_authenticated

    def _hash_password(self, password: str) -> str:
        """Хеширование пароля"""
        salt = os.urandom(32)
        key = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 100000)
        return salt.hex() + ':' + key.hex()

    def _verify_password(self, password: str, password_hash: str) -> bool:
        """Проверка пароля"""
        try:
            salt_hex, key_hex = password_hash.split(':')
            salt = bytes.fromhex(salt_hex)
            key = bytes.fromhex(key_hex)
            new_key = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 100000)
            return new_key == key
        except Exception:
            return False

    def login(self, username: str, password: str) -> Tuple[bool, str, Optional[UserSession]]:
        """Аутентификация пользователя"""
        try:
            if self._is_blocked(username):
                remaining = self._get_block_time_remaining(username)
                return False, f"Слишком много попыток. Подождите {remaining} секунд", None

            user_data = self._find_user(username)
            if not user_data:
                self._record_failed_attempt(username)
                return False, "Неверное имя пользователя или пароль", None

            if not user_data['is_active']:
                return False, "Учетная запись деактивирована", None

            if not self._verify_password(password, user_data['password_hash']):
                self._record_failed_attempt(username)
                return False, "Неверное имя пользователя или пароль", None

            self._login_attempts[username] = 0

            session = UserSession(
                id=user_data['id'],
                username=user_data['username'],
                first_name=user_data['first_name'],
                last_name=user_data['last_name'],
                role=user_data['role'],
                specialization=user_data.get('specialization', '')
            )

            self._current_user = session
            self._update_last_login(user_data['id'])

            logger.info(f"Пользователь {username} вошел в систему")
            return True, f"Добро пожаловать, {session.full_name}!", session

        except Exception as e:
            logger.error(f"Ошибка аутентификации: {e}")
            return False, "Произошла ошибка при входе", None

    def logout(self):
        """Выход из системы"""
        if self._current_user:
            logger.info(f"Пользователь {self._current_user.username} вышел")
            self._current_user = None

    def create_user(self, username: str, password: str, first_name: str,
                    last_name: str, role: str = 'doctor',
                    specialization: str = '') -> Tuple[bool, str]:
        """Создание нового пользователя"""
        try:
            if not self._current_user or not self._current_user.is_admin:
                return False, "Только администратор может создавать пользователей"

            if self._find_user(username):
                return False, "Пользователь с таким логином уже существует"

            if not username or len(username) < 3:
                return False, "Логин должен содержать минимум 3 символа"

            if not first_name or not last_name:
                return False, "Имя и фамилия обязательны"

            is_valid, message = self.validate_password_strength(password)
            if not is_valid:
                return False, message

            password_hash = self._hash_password(password)

            with self.db.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        INSERT INTO clinic.users 
                        (username, password_hash, first_name, last_name, role, specialization)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        RETURNING id
                    """, (username, password_hash, first_name, last_name, role, specialization))
                    user_id = cur.fetchone()[0]
                    conn.commit()

            logger.info(f"Создан пользователь: {username} (ID={user_id})")
            return True, f"Пользователь {username} создан"

        except Exception as e:
            logger.error(f"Ошибка создания пользователя: {e}")
            return False, f"Ошибка: {str(e)}"

    def get_all_users(self) -> List[dict]:
        """Получить список всех пользователей"""
        if not self._current_user or not self._current_user.is_admin:
            return []

        try:
            with self.db.get_cursor() as cur:
                cur.execute("""
                    SELECT id, username, first_name, last_name, role,
                           specialization, is_active, created_at
                    FROM clinic.users
                    ORDER BY role, last_name, first_name
                """)
                return [dict(row) for row in cur.fetchall()]
        except Exception as e:
            logger.error(f"Ошибка получения пользователей: {e}")
            return []

    def toggle_user_active(self, user_id: int) -> Tuple[bool, str]:
        """Включить/выключить пользователя"""
        if not self._current_user or not self._current_user.is_admin:
            return False, "Недостаточно прав"

        if user_id == self._current_user.id:
            return False, "Нельзя деактивировать себя"

        try:
            with self.db.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        UPDATE clinic.users 
                        SET is_active = NOT is_active
                        WHERE id = %s
                        RETURNING username, is_active
                    """, (user_id,))

                    result = cur.fetchone()
                    conn.commit()

                    if result:
                        status = "активирован" if result[1] else "деактивирован"
                        return True, f"Пользователь {result[0]} {status}"

            return False, "Пользователь не найден"

        except Exception as e:
            logger.error(f"Ошибка изменения статуса: {e}")
            return False, "Ошибка при изменении статуса"

    def change_password(self, user_id: int, old_password: str, new_password: str) -> Tuple[bool, str]:
        """Смена пароля"""
        try:
            user_data = self._get_user_by_id(user_id)
            if not user_data:
                return False, "Пользователь не найден"

            if not self._verify_password(old_password, user_data['password_hash']):
                return False, "Неверный текущий пароль"

            is_valid, message = self.validate_password_strength(new_password)
            if not is_valid:
                return False, message

            new_hash = self._hash_password(new_password)

            with self.db.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        UPDATE clinic.users SET password_hash = %s WHERE id = %s
                    """, (new_hash, user_id))
                    conn.commit()

            return True, "Пароль изменен"

        except Exception as e:
            logger.error(f"Ошибка смены пароля: {e}")
            return False, "Ошибка при смене пароля"

    def validate_password_strength(self, password: str) -> Tuple[bool, str]:
        """Проверка сложности пароля"""
        if len(password) < 8:
            return False, "Пароль должен содержать минимум 8 символов"
        if not re.search(r'[A-ZА-Я]', password):
            return False, "Пароль должен содержать заглавную букву"
        if not re.search(r'[a-zа-я]', password):
            return False, "Пароль должен содержать строчную букву"
        if not re.search(r'\d', password):
            return False, "Пароль должен содержать цифру"
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
            return False, "Пароль должен содержать спецсимвол"
        return True, "Пароль соответствует требованиям"

    def _find_user(self, username: str) -> Optional[dict]:
        """Поиск пользователя по логину"""
        try:
            with self.db.get_cursor() as cur:
                cur.execute("""
                    SELECT id, username, password_hash, first_name, last_name,
                           role, specialization, is_active
                    FROM clinic.users WHERE username = %s
                """, (username,))
                result = cur.fetchone()
                return dict(result) if result else None
        except Exception as e:
            logger.error(f"Ошибка поиска пользователя: {e}")
            return None

    def _get_user_by_id(self, user_id: int) -> Optional[dict]:
        """Поиск пользователя по ID"""
        try:
            with self.db.get_cursor() as cur:
                cur.execute("""
                    SELECT id, username, password_hash, first_name, last_name,
                           role, specialization, is_active
                    FROM clinic.users WHERE id = %s
                """, (user_id,))
                result = cur.fetchone()
                return dict(result) if result else None
        except Exception as e:
            logger.error(f"Ошибка поиска по ID: {e}")
            return None

    def _update_last_login(self, user_id: int):
        """Обновление времени входа"""
        try:
            with self.db.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        UPDATE clinic.users SET last_login = CURRENT_TIMESTAMP 
                        WHERE id = %s
                    """, (user_id,))
                    conn.commit()
        except Exception:
            pass

    def _record_failed_attempt(self, username: str):
        """Запись неудачной попытки"""
        self._login_attempts[username] = self._login_attempts.get(username, 0) + 1
        if self._login_attempts[username] >= 5:
            self._blocked_until[username] = datetime.now() + timedelta(minutes=15)
            logger.warning(f"Пользователь {username} заблокирован")

    def _is_blocked(self, username: str) -> bool:
        """Проверка блокировки"""
        if username in self._blocked_until:
            if datetime.now() < self._blocked_until[username]:
                return True
            else:
                del self._blocked_until[username]
                self._login_attempts[username] = 0
        return False

    def _get_block_time_remaining(self, username: str) -> int:
        """Оставшееся время блокировки"""
        if username in self._blocked_until:
            remaining = (self._blocked_until[username] - datetime.now()).seconds
            return max(0, remaining)
        return 0