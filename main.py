# main.py
import sys
import os
from pathlib import Path
from PyQt6.QtWidgets import QApplication, QMessageBox, QDialog
from PyQt6.QtCore import Qt

# Добавляем корневую папку в Python path (на всякий случай)
sys.path.insert(0, str(Path(__file__).parent))

from config.app_config import AppConfig
from utils.logger import setup_logging
from database.database import DatabasePool
from database.db_manager import DatabaseManager
from auth.auth_service import AuthService
from gui.login_window import LoginWindow
from gui.main_window import MainWindow


def check_requirements():
    """Проверяет, что все необходимое установлено"""
    try:
        import psycopg2
        import PyQt6
        import bcrypt
        return True
    except ImportError as e:
        QMessageBox.critical(
            None,
            "Ошибка зависимостей",
            f"Не установлены необходимые библиотеки.\n\n"
            f"Выполните команду:\n"
            f"pip install -r requirements.txt\n\n"
            f"Ошибка: {e}"
        )
        return False


def setup_database():
    """Настраивает базу данных при первом запуске"""
    try:
        db_manager = DatabaseManager()

        # Проверяем, существует ли БД
        if not db_manager.check_database_exists():
            reply = QMessageBox.question(
                None,
                "Настройка базы данных",
                "База данных не найдена.\n\n"
                "Создать новую базу данных?\n"
                "Будет создана структура таблиц и администратор по умолчанию.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )

            if reply == QMessageBox.StandardButton.Yes:
                if db_manager.setup_database():
                    QMessageBox.information(
                        None,
                        "Успех",
                        "База данных успешно создана!\n\n"
                        "Создан администратор по умолчанию:\n"
                        "Логин: admin\n"
                        "Пароль: admin123\n\n"
                        "⚠️ Смените пароль при первом входе!"
                    )
                else:
                    QMessageBox.critical(
                        None,
                        "Ошибка",
                        "Не удалось создать базу данных.\n\n"
                        "Проверьте:\n"
                        "1. Запущен ли PostgreSQL\n"
                        "2. Правильные ли настройки в .env файле\n"
                        "3. Есть ли права на создание БД"
                    )
                    return False
            else:
                QMessageBox.warning(
                    None,
                    "Внимание",
                    "Без базы данных приложение не сможет работать.\n"
                    "Запустите настройку позже или проверьте .env файл."
                )
                return False

        return True

    except Exception as e:
        QMessageBox.critical(
            None,
            "Ошибка базы данных",
            f"Ошибка при настройке базы данных:\n\n{str(e)}\n\n"
            "Проверьте:\n"
            "1. Запущен ли PostgreSQL\n"
            "2. Правильные ли настройки в .env\n"
            "3. Установлен ли psycopg2: pip install psycopg2-binary"
        )
        return False


def main():
    """Главная функция запуска приложения"""
    # Настройка логирования
    logger = setup_logging()
    logger.info("Запуск приложения...")

    # Создаем приложение Qt
    app = QApplication(sys.argv)
    app.setStyle('Fusion')

    # Загружаем стили если есть
    style_path = Path(__file__).parent / 'resources' / 'styles.qss'
    if style_path.exists():
        with open(style_path, 'r', encoding='utf-8') as f:
            app.setStyleSheet(f.read())
    else:
        logger.warning("Файл стилей не найден")

    # Проверяем зависимости
    if not check_requirements():
        sys.exit(1)

    # Настраиваем базу данных
    if not setup_database():
        sys.exit(1)

    try:
        # Инициализируем пул соединений
        db_pool = DatabasePool()
        db_pool.initialize()
        logger.info("Пул соединений инициализирован")

        # Показываем окно входа
        login_window = LoginWindow()

        if login_window.exec() == QDialog.DialogCode.Accepted:
            user = login_window.get_authenticated_user()

            if user:
                logger.info(f"Пользователь {user.username} вошел в систему")

                # Показываем главное окно
                main_window = MainWindow(user)
                main_window.show()

                # Запускаем главный цикл приложения
                exit_code = app.exec()

                # При выходе делаем бэкап
                logger.info("Приложение закрывается, создаем бэкап...")
                try:
                    from utils.backup import BackupManager
                    backup_mgr = BackupManager()
                    backup_mgr.create_backup('auto')
                except:
                    pass

                sys.exit(exit_code)
            else:
                logger.error("Ошибка аутентификации")
                sys.exit(1)
        else:
            logger.info("Вход отменен пользователем")
            sys.exit(0)

    except Exception as e:
        logger.critical(f"Критическая ошибка: {e}", exc_info=True)
        QMessageBox.critical(
            None,
            "Критическая ошибка",
            f"Произошла критическая ошибка:\n\n{str(e)}\n\n"
            "Приложение будет закрыто.\n"
            "Проверьте логи в папке logs/"
        )
        sys.exit(1)
    finally:
        # Закрываем соединения с БД
        try:
            DatabasePool().close_all()
            logger.info("Соединения с БД закрыты")
        except:
            pass


if __name__ == "__main__":
    main()