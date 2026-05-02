# database/db_manager.py
import os
import subprocess
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any
import logging
import psycopg2
from psycopg2 import sql
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from config.app_config import AppConfig

logger = logging.getLogger(__name__)


class DatabaseManager:
    """
    Управление базой данных:
    - Автоматическое создание БД и таблиц
    - Создание и восстановление бэкапов
    - Проверка состояния БД
    """

    def __init__(self):
        self.config = AppConfig()
        self.db_config = self.config.database
        self.schema_file = Path(__file__).parent / 'schema.sql'
        self.backup_dir = Path(__file__).parent.parent / 'backups'
        self.backup_dir.mkdir(exist_ok=True)

    def check_database_exists(self) -> bool:
        """Проверяет, существует ли база данных"""
        try:
            conn = psycopg2.connect(
                host=self.db_config['host'],
                port=self.db_config['port'],
                user=self.db_config['user'],
                password=self.db_config['password'],
                database='postgres'
            )
            conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
            cur = conn.cursor()

            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s",
                        (self.db_config['database'],))
            exists = cur.fetchone() is not None

            cur.close()
            conn.close()

            return exists

        except Exception as e:
            logger.error(f"Ошибка проверки БД: {e}")
            return False

    def setup_database(self, force: bool = False) -> bool:
        """
        Полная настройка базы данных:
        1. Создает базу данных если её нет
        2. Создает схему clinic
        3. Создает все таблицы
        4. Создает администратора по умолчанию

        Args:
            force: пересоздать БД даже если существует

        Returns:
            True если всё успешно
        """
        try:
            logger.info("Начинаем настройку базы данных...")

            # Шаг 1: Создаем БД
            if not self._create_database(force):
                return False

            # Шаг 2: Применяем схему
            if not self._apply_schema():
                return False

            # Шаг 3: Создаем начальные данные
            if not self._create_initial_data():
                return False

            logger.info("✅ База данных успешно настроена")
            return True

        except Exception as e:
            logger.error(f"Ошибка настройки БД: {e}")
            return False

    def _create_database(self, force: bool = False) -> bool:
        """Создает базу данных"""
        try:
            # Подключаемся к дефолтной БД
            conn = psycopg2.connect(
                host=self.db_config['host'],
                port=self.db_config['port'],
                user=self.db_config['user'],
                password=self.db_config['password'],
                database='postgres'
            )
            conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
            cur = conn.cursor()

            # Проверяем существование БД
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s",
                        (self.db_config['database'],))
            exists = cur.fetchone()

            if exists and force:
                # Удаляем существующую БД
                cur.execute(sql.SQL("DROP DATABASE IF EXISTS {}").format(
                    sql.Identifier(self.db_config['database'])
                ))
                logger.info(f"База данных {self.db_config['database']} удалена")
                exists = None

            if not exists:
                # Создаем новую БД с правильной кодировкой
                create_query = sql.SQL("""
                    CREATE DATABASE {} 
                    WITH ENCODING 'UTF8' 
                    LC_COLLATE='ru_RU.UTF-8' 
                    LC_CTYPE='ru_RU.UTF-8' 
                    TEMPLATE template0
                """).format(sql.Identifier(self.db_config['database']))

                try:
                    cur.execute(create_query)
                    logger.info(f"База данных {self.db_config['database']} создана")
                except psycopg2.Error as e:
                    # Пробуем создать с кодировкой по умолчанию
                    logger.warning(f"Не удалось создать с ru_RU.UTF-8: {e}")
                    cur.execute(sql.SQL("CREATE DATABASE {} ENCODING 'UTF8'").format(
                        sql.Identifier(self.db_config['database'])
                    ))
                    logger.info(f"База данных {self.db_config['database']} создана (UTF-8)")
            else:
                logger.info(f"База данных {self.db_config['database']} уже существует")

            cur.close()
            conn.close()
            return True

        except Exception as e:
            logger.error(f"Ошибка создания БД: {e}")
            return False

    def _apply_schema(self) -> bool:
        """Применяет SQL схему к базе данных"""
        try:
            # Подключаемся к нашей БД
            conn = psycopg2.connect(
                host=self.db_config['host'],
                port=self.db_config['port'],
                user=self.db_config['user'],
                password=self.db_config['password'],
                database=self.db_config['database']
            )
            conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
            cur = conn.cursor()

            # Создаем схему clinic если её нет
            cur.execute("CREATE SCHEMA IF NOT EXISTS clinic")
            cur.execute("SET search_path TO clinic")

            # Проверяем, есть ли уже таблицы
            cur.execute("""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_schema = 'clinic' AND table_name = 'users'
                )
            """)
            schema_exists = cur.fetchone()[0]

            if schema_exists:
                logger.info("Схема уже существует, проверяем обновления...")
                # Здесь можно добавить миграции
                cur.close()
                conn.close()
                return True

            # Читаем и выполняем SQL файл
            if self.schema_file.exists():
                with open(self.schema_file, 'r', encoding='utf-8') as f:
                    schema_sql = f.read()

                # Выполняем SQL (может содержать несколько команд)
                cur.execute(schema_sql)
                logger.info("SQL схема применена успешно")
            else:
                logger.error(f"Файл схемы не найден: {self.schema_file}")
                # Создаем минимальную схему
                self._create_minimal_schema(cur)

            cur.close()
            conn.close()
            return True

        except Exception as e:
            logger.error(f"Ошибка применения схемы: {e}")
            return False

    def _create_minimal_schema(self, cur):
        """Создает минимально необходимую схему если SQL файл отсутствует"""
        logger.info("Создаем минимальную схему...")

        create_tables = """
        -- Пользователи
        CREATE TABLE clinic.users (
            id SERIAL PRIMARY KEY,
            username VARCHAR(100) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            first_name VARCHAR(100) NOT NULL,
            last_name VARCHAR(100) NOT NULL,
            middle_name VARCHAR(100),
            role VARCHAR(20) DEFAULT 'doctor' CHECK (role IN ('admin', 'doctor')),
            specialization VARCHAR(255),
            phone VARCHAR(20),
            email VARCHAR(255),
            cabinet_number VARCHAR(10),
            is_active BOOLEAN DEFAULT true,
            last_login TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Пациенты
        CREATE TABLE clinic.patients (
            id SERIAL PRIMARY KEY,
            first_name VARCHAR(100) NOT NULL,
            last_name VARCHAR(100) NOT NULL,
            middle_name VARCHAR(100),
            birth_date DATE,
            phone VARCHAR(20) UNIQUE NOT NULL,
            email VARCHAR(255),
            address TEXT,
            medical_history TEXT,
            allergies TEXT,
            chronic_diseases TEXT,
            created_by INTEGER REFERENCES clinic.users(id),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Записи на прием
        CREATE TABLE clinic.appointments (
            id SERIAL PRIMARY KEY,
            patient_id INTEGER REFERENCES clinic.patients(id) ON DELETE CASCADE,
            doctor_id INTEGER REFERENCES clinic.users(id),
            appointment_date TIMESTAMP NOT NULL,
            duration_minutes INTEGER DEFAULT 30,
            status VARCHAR(20) DEFAULT 'scheduled' 
                CHECK (status IN ('scheduled', 'confirmed', 'completed', 'cancelled', 'no_show')),
            treatment_type VARCHAR(255),
            notes TEXT,
            tooth_number VARCHAR(10),
            cost DECIMAL(10,2) DEFAULT 0,
            created_by INTEGER REFERENCES clinic.users(id),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Индексы
        CREATE INDEX idx_patients_phone ON clinic.patients(phone);
        CREATE INDEX idx_patients_name ON clinic.patients(last_name, first_name);
        CREATE INDEX idx_appointments_date ON clinic.appointments(appointment_date);
        CREATE INDEX idx_appointments_patient ON clinic.appointments(patient_id);
        CREATE INDEX idx_appointments_doctor ON clinic.appointments(doctor_id);
        """

        cur.execute(create_tables)
        logger.info("Минимальная схема создана")

    def _create_initial_data(self) -> bool:
        """Создает начальные данные (администратор)"""
        try:
            import hashlib
            import os as os_module

            conn = psycopg2.connect(
                host=self.db_config['host'],
                port=self.db_config['port'],
                user=self.db_config['user'],
                password=self.db_config['password'],
                database=self.db_config['database']
            )
            cur = conn.cursor()

            cur.execute("SELECT COUNT(*) FROM clinic.users")
            if cur.fetchone()[0] > 0:
                logger.info("Пользователи уже существуют")
                cur.close()
                conn.close()
                return True

            # Создаем администратора
            admin_password = os_module.environ.get('ADMIN_PASSWORD', 'admin123')

            # Хешируем пароль
            salt = os_module.urandom(32)
            key = hashlib.pbkdf2_hmac('sha256', admin_password.encode('utf-8'), salt, 100000)
            password_hash = salt.hex() + ':' + key.hex()

            cur.execute("""
                INSERT INTO clinic.users (username, password_hash, first_name, last_name, role)
                VALUES (%s, %s, %s, %s, %s)
            """, ('admin', password_hash, 'Системный', 'Администратор', 'admin'))

            conn.commit()
            cur.close()
            conn.close()

            logger.info("Создан администратор по умолчанию (логин: admin, пароль: admin123)")
            return True

        except Exception as e:
            logger.error(f"Ошибка создания начальных данных: {e}")
            return False

    def create_backup(self) -> Optional[Path]:
        """
        Создает бэкап базы данных с помощью pg_dump

        Returns:
            Путь к файлу бэкапа или None в случае ошибки
        """
        try:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_file = self.backup_dir / f"backup_{timestamp}.sql"

            # Используем pg_dump
            cmd = [
                'pg_dump',
                '-h', self.db_config['host'],
                '-p', str(self.db_config['port']),
                '-U', self.db_config['user'],
                '-d', self.db_config['database'],
                '-f', str(backup_file),
                '--encoding', 'UTF8',
                '--no-owner',
                '--no-acl',
                '--clean',
                '--if-exists'
            ]

            env = os.environ.copy()
            env['PGPASSWORD'] = self.db_config['password']

            result = subprocess.run(
                cmd,
                env=env,
                capture_output=True,
                text=True,
                timeout=300  # 5 минут максимум
            )

            if result.returncode == 0:
                logger.info(f"Бэкап создан: {backup_file.name}")
                self._cleanup_old_backups()
                return backup_file
            else:
                logger.error(f"Ошибка создания бэкапа: {result.stderr}")
                return None

        except subprocess.TimeoutExpired:
            logger.error("Таймаут создания бэкапа")
            return None
        except Exception as e:
            logger.error(f"Ошибка создания бэкапа: {e}")
            return None

    def restore_backup(self, backup_file: Path) -> bool:
        """
        Восстанавливает базу данных из бэкапа

        Args:
            backup_file: путь к файлу бэкапа

        Returns:
            True если успешно
        """
        try:
            if not backup_file.exists():
                logger.error(f"Файл бэкапа не найден: {backup_file}")
                return False

            # Восстанавливаем через psql
            cmd = [
                'psql',
                '-h', self.db_config['host'],
                '-p', str(self.db_config['port']),
                '-U', self.db_config['user'],
                '-d', self.db_config['database'],
                '-f', str(backup_file)
            ]

            env = os.environ.copy()
            env['PGPASSWORD'] = self.db_config['password']

            result = subprocess.run(cmd, env=env, capture_output=True, text=True)

            if result.returncode == 0:
                logger.info(f"Бэкап восстановлен: {backup_file.name}")
                return True
            else:
                logger.error(f"Ошибка восстановления: {result.stderr}")
                return False

        except Exception as e:
            logger.error(f"Ошибка восстановления: {e}")
            return False

    def _cleanup_old_backups(self, keep_count: int = 30):
        """Удаляет старые бэкапы, оставляя последние keep_count штук"""
        try:
            backups = sorted(
                self.backup_dir.glob('backup_*.sql'),
                key=lambda p: p.stat().st_mtime,
                reverse=True
            )

            # Удаляем старые
            for old_backup in backups[keep_count:]:
                old_backup.unlink()
                logger.debug(f"Удален старый бэкап: {old_backup.name}")

        except Exception as e:
            logger.error(f"Ошибка очистки бэкапов: {e}")

    def get_database_info(self) -> Dict[str, Any]:
        """Возвращает информацию о базе данных"""
        try:
            conn = psycopg2.connect(
                host=self.db_config['host'],
                port=self.db_config['port'],
                user=self.db_config['user'],
                password=self.db_config['password'],
                database=self.db_config['database']
            )
            cur = conn.cursor()

            # Размер БД
            cur.execute("SELECT pg_database_size(%s)", (self.db_config['database'],))
            db_size = cur.fetchone()[0]

            # Количество таблиц
            cur.execute("""
                SELECT COUNT(*) FROM information_schema.tables 
                WHERE table_schema = 'clinic'
            """)
            table_count = cur.fetchone()[0]

            # Количество записей в основных таблицах
            counts = {}
            for table in ['users', 'patients', 'appointments']:
                try:
                    cur.execute(sql.SQL("SELECT COUNT(*) FROM clinic.{}").format(
                        sql.Identifier(table)
                    ))
                    counts[table] = cur.fetchone()[0]
                except:
                    counts[table] = 0

            cur.close()
            conn.close()

            return {
                'database_name': self.db_config['database'],
                'size_mb': round(db_size / (1024 * 1024), 2),
                'table_count': table_count,
                **counts,
                'backup_count': len(list(self.backup_dir.glob('backup_*.sql')))
            }

        except Exception as e:
            return {'error': str(e)}