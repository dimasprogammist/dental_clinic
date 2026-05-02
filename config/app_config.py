# config/app_config.py
import os
import json
from pathlib import Path
from typing import Dict, Any, Optional
from dotenv import load_dotenv


class AppConfig:
    """
    Singleton для управления конфигурацией приложения.
    Загружает настройки из .env и settings.json
    """
    _instance = None
    _initialized = False

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(AppConfig, cls).__new__(cls)
        return cls._instance

    def __init__(self):
        if not self._initialized:
            self._load_config()
            self._initialized = True

    def _load_config(self):
        """Загружает все конфигурации"""
        # Определяем корневую папку проекта
        self.base_dir = Path(__file__).parent.parent

        # Загружаем .env файл
        env_path = self.base_dir / '.env'
        if env_path.exists():
            load_dotenv(env_path)

        # Загружаем settings.json
        self._settings = {}
        settings_path = self.base_dir / 'config' / 'settings.json'
        if settings_path.exists():
            with open(settings_path, 'r', encoding='utf-8') as f:
                self._settings = json.load(f)
        else:
            self._create_default_settings()

    def _create_default_settings(self):
        """Создает settings.json по умолчанию если его нет"""
        self._settings = {
            "app_settings": {
                "window_title": "Стоматологическая клиника",
                "window_width": 1400,
                "window_height": 800
            }
        }
        settings_path = self.base_dir / 'config' / 'settings.json'
        settings_path.parent.mkdir(parents=True, exist_ok=True)
        with open(settings_path, 'w', encoding='utf-8') as f:
            json.dump(self._settings, f, indent=2, ensure_ascii=False)

    @property
    def database(self) -> Dict[str, Any]:
        """Настройки подключения к БД"""
        return {
            'host': os.getenv('DB_HOST', 'localhost'),
            'port': int(os.getenv('DB_PORT', 5432)),
            'database': os.getenv('DB_NAME', 'dental_clinic'),
            'user': os.getenv('DB_USER', 'postgres'),
            'password': os.getenv('DB_PASSWORD', '')
        }

    @property
    def app(self) -> Dict[str, Any]:
        """Настройки приложения"""
        return self._settings.get('app_settings', {})

    @property
    def clinic(self) -> Dict[str, Any]:
        """Настройки клиники"""
        return self._settings.get('clinic', {})

    @property
    def security(self) -> Dict[str, Any]:
        """Настройки безопасности"""
        return self._settings.get('security', {})

    @property
    def ui(self) -> Dict[str, Any]:
        """Настройки интерфейса"""
        return self._settings.get('ui', {})

    def get(self, key: str, default: Any = None) -> Any:
        """Получить значение по ключу (например 'app.window_title')"""
        keys = key.split('.')
        value = self._settings

        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default

        return value if value is not None else default

    def set(self, key: str, value: Any):
        """Установить значение и сохранить в файл"""
        keys = key.split('.')
        target = self._settings

        # Проходим по всем ключам кроме последнего
        for k in keys[:-1]:
            if k not in target:
                target[k] = {}
            target = target[k]

        # Устанавливаем значение
        target[keys[-1]] = value

        # Сохраняем в файл
        settings_path = self.base_dir / 'config' / 'settings.json'
        with open(settings_path, 'w', encoding='utf-8') as f:
            json.dump(self._settings, f, indent=2, ensure_ascii=False)