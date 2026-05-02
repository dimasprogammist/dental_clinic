# setup.py
import subprocess
import sys
import os
from pathlib import Path


def install_requirements():
    """Устанавливает зависимости"""
    print("📦 Установка зависимостей...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("✅ Зависимости установлены")
        return True
    except Exception as e:
        print(f"❌ Ошибка установки: {e}")
        return False


def check_postgresql():
    """Проверяет наличие PostgreSQL"""
    try:
        result = subprocess.run(["psql", "--version"], capture_output=True, text=True)
        if result.returncode == 0:
            print("✅ PostgreSQL найден")
            return True
        else:
            print("❌ PostgreSQL не найден")
            print("Установите PostgreSQL с https://www.postgresql.org/download/")
            return False
    except FileNotFoundError:
        print("❌ PostgreSQL не найден в PATH")
        return False


def create_directories():
    """Создает необходимые папки"""
    dirs = ['logs', 'backups', 'resources/icons']
    for d in dirs:
        Path(d).mkdir(parents=True, exist_ok=True)
    print("✅ Папки созданы")


def create_env_file():
    """Создает .env файл если его нет"""
    env_path = Path('.env')
    if not env_path.exists():
        env_example = """# Database
DB_HOST=localhost
DB_PORT=5432
DB_NAME=dental_clinic
DB_USER=postgres
DB_PASSWORD=your_password_here

# Admin
ADMIN_USERNAME=admin
ADMIN_PASSWORD=admin123

# App
APP_NAME=Стоматологическая клиника
DEBUG=False
LOG_LEVEL=INFO
"""
        env_path.write_text(env_example, encoding='utf-8')
        print("✅ Создан .env файл. Не забудьте изменить пароли!")
    else:
        print("ℹ️ .env файл уже существует")


if __name__ == "__main__":
    print("=" * 50)
    print("Установка Dental Clinic Management System")
    print("=" * 50)

    create_directories()
    create_env_file()
    check_postgresql()
    install_requirements()

    print("\n" + "=" * 50)
    print("Установка завершена!")
    print("Запустите приложение: python main.py")
    print("=" * 50)