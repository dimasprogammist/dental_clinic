# utils/logger.py
import logging
import logging.handlers
from pathlib import Path
from datetime import datetime
from typing import Optional


def setup_logging(app_name: str = "dental_clinic", log_level: str = "INFO"):
    """
    Настраивает систему логирования.
    Создает отдельные логи для приложения и аутентификации.
    """
    # Создаем папку для логов
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)

    # Настраиваем формат логов
    formatter = logging.Formatter(
        '%(asctime)s | %(name)s | %(levelname)s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # Основной лог приложения
    app_logger = logging.getLogger(app_name)
    app_logger.setLevel(getattr(logging, log_level.upper()))

    # Файловый обработчик с ротацией (10 МБ)
    app_handler = logging.handlers.RotatingFileHandler(
        log_dir / 'app.log',
        maxBytes=10 * 1024 * 1024,  # 10 MB
        backupCount=5,
        encoding='utf-8'
    )
    app_handler.setFormatter(formatter)
    app_logger.addHandler(app_handler)

    # Обработчик для консоли (если DEBUG)
    if log_level.upper() == 'DEBUG':
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        app_logger.addHandler(console_handler)

    # Отдельный лог для аутентификации
    auth_logger = logging.getLogger('auth')
    auth_handler = logging.handlers.RotatingFileHandler(
        log_dir / 'auth.log',
        maxBytes=5 * 1024 * 1024,  # 5 MB
        backupCount=3,
        encoding='utf-8'
    )
    auth_handler.setFormatter(formatter)
    auth_logger.addHandler(auth_handler)

    # Логгируем запуск
    app_logger.info(f"Приложение {app_name} запущено")
    app_logger.info(f"Уровень логирования: {log_level}")

    return app_logger