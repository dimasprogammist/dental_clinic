# utils/validators.py
import re
from datetime import datetime, date
from typing import Tuple


def validate_phone(phone: str) -> Tuple[bool, str]:
    """
    Валидация российского номера телефона.
    Принимает форматы: +7XXXXXXXXXX, 8XXXXXXXXXX, +7-XXX-XXX-XX-XX
    """
    # Убираем все нецифровые символы кроме +
    cleaned = re.sub(r'[^\d+]', '', phone)

    # Проверяем форматы
    patterns = [
        r'^\+7\d{10}$',  # +7XXXXXXXXXX
        r'^8\d{10}$',  # 8XXXXXXXXXX
        r'^7\d{10}$',  # 7XXXXXXXXXX
    ]

    for pattern in patterns:
        if re.match(pattern, cleaned):
            # Форматируем в единый формат
            if cleaned.startswith('8'):
                cleaned = '+7' + cleaned[1:]
            elif cleaned.startswith('7'):
                cleaned = '+' + cleaned

            formatted = f"{cleaned[:2]} ({cleaned[2:5]}) {cleaned[5:8]}-{cleaned[8:10]}-{cleaned[10:12]}"
            return True, formatted

    return False, "Неверный формат телефона. Пример: +7 (999) 123-45-67"


def validate_email(email: str) -> Tuple[bool, str]:
    """Валидация email адреса"""
    if not email:
        return True, ""  # Email не обязателен

    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if re.match(pattern, email):
        return True, email.lower()

    return False, "Неверный формат email. Пример: patient@mail.ru"


def validate_date(date_str: str, allow_past: bool = False) -> Tuple[bool, str]:
    """
    Валидация даты в формате DD.MM.YYYY

    Args:
        date_str: строка с датой
        allow_past: разрешить прошедшие даты
    """
    try:
        # Пробуем разные форматы
        for fmt in ['%d.%m.%Y', '%Y-%m-%d']:
            try:
                parsed_date = datetime.strptime(date_str, fmt)
                break
            except ValueError:
                continue
        else:
            return False, "Неверный формат даты. Используйте ДД.ММ.ГГГГ"

        # Проверяем, не в прошлом ли дата
        if not allow_past and parsed_date.date() < date.today():
            return False, "Дата не может быть в прошлом"

        # Проверяем, что год реалистичный
        if parsed_date.year < 1900 or parsed_date.year > 2100:
            return False, "Нереалистичный год"

        formatted = parsed_date.strftime('%d.%m.%Y')
        return True, formatted

    except Exception as e:
        return False, f"Ошибка валидации даты: {str(e)}"


def validate_name(name: str, field_name: str = "Имя") -> Tuple[bool, str]:
    """Валидация имени/фамилии"""
    if not name or len(name.strip()) < 2:
        return False, f"{field_name} должно содержать минимум 2 символа"

    if not re.match(r'^[а-яА-ЯёЁa-zA-Z\s-]+$', name):
        return False, f"{field_name} может содержать только буквы, пробелы и дефис"

    return True, name.strip().title()


def validate_password(password: str) -> Tuple[bool, str]:
    """Проверка сложности пароля"""
    if len(password) < 8:
        return False, "Пароль должен быть минимум 8 символов"

    if not re.search(r'[A-ZА-Я]', password):
        return False, "Пароль должен содержать заглавную букву"

    if not re.search(r'[a-zа-я]', password):
        return False, "Пароль должен содержать строчную букву"

    if not re.search(r'\d', password):
        return False, "Пароль должен содержать цифру"

    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        return False, "Пароль должен содержать специальный символ"

    return True, "Пароль соответствует требованиям"