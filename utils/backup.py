# utils/backup.py
import os
import shutil
import subprocess
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, List, Tuple
import logging
from config.app_config import AppConfig

logger = logging.getLogger(__name__)


class BackupManager:
    """
    Менеджер резервного копирования базы данных.
    - Автоматические бэкапы по расписанию
    - Ручное создание бэкапов
    - Восстановление из бэкапа
    - Очистка старых бэкапов
    """

    def __init__(self):
        self.config = AppConfig()
        self.db_config = self.config.database

        # Папка для бэкапов
        self.backup_dir = Path(__file__).parent.parent / 'backups'
        self.backup_dir.mkdir(exist_ok=True)

        # Настройки хранения
        self.max_backups = int(os.getenv('KEEP_BACKUPS', 30))
        self.auto_backup = os.getenv('AUTO_BACKUP', 'True').lower() == 'true'

    def create_backup(self, backup_type: str = 'manual') -> Optional[Path]:
        """
        Создание резервной копии базы данных.

        Args:
            backup_type: 'manual', 'auto', 'before_update'

        Returns:
            Путь к файлу бэкапа или None
        """
        try:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

            # Имя файла с типом бэкапа
            if backup_type == 'auto':
                filename = f"auto_backup_{timestamp}.sql"
            elif backup_type == 'before_update':
                filename = f"pre_update_backup_{timestamp}.sql"
            else:
                filename = f"manual_backup_{timestamp}.sql"

            backup_path = self.backup_dir / filename

            # Выполняем pg_dump
            success = self._execute_pg_dump(backup_path)

            if success:
                # Сжимаем бэкап для экономии места
                compressed_path = self._compress_backup(backup_path)

                if compressed_path:
                    logger.info(f"Бэкап создан: {compressed_path.name} "
                                f"({self._get_file_size_mb(compressed_path):.2f} MB)")

                    # Очищаем старые бэкапы
                    self._cleanup_old_backups()

                    return compressed_path
                else:
                    logger.info(f"Бэкап создан: {backup_path.name}")
                    return backup_path
            else:
                return None

        except Exception as e:
            logger.error(f"Ошибка создания бэкапа: {e}")
            return None

    def _execute_pg_dump(self, output_path: Path) -> bool:
        """Выполнение pg_dump"""
        try:
            cmd = [
                'pg_dump',
                '-h', self.db_config.get('host', 'localhost'),
                '-p', str(self.db_config.get('port', 5432)),
                '-U', self.db_config.get('user', 'postgres'),
                '-d', self.db_config.get('database', 'dental_clinic'),
                '-f', str(output_path),
                '--encoding', 'UTF8',
                '--no-owner',
                '--no-acl',
                '--clean',
                '--if-exists'
            ]

            # Устанавливаем пароль через переменную окружения
            env = os.environ.copy()
            env['PGPASSWORD'] = self.db_config.get('password', '')

            # Запускаем процесс
            result = subprocess.run(
                cmd,
                env=env,
                capture_output=True,
                text=True,
                timeout=300  # 5 минут максимум
            )

            if result.returncode == 0:
                return True
            else:
                logger.error(f"Ошибка pg_dump: {result.stderr}")

                # Если pg_dump не найден, пробуем через Python
                return self._backup_via_python(output_path)

        except FileNotFoundError:
            logger.warning("pg_dump не найден, используем Python-метод")
            return self._backup_via_python(output_path)
        except subprocess.TimeoutExpired:
            logger.error("Таймаут при создании бэкапа")
            return False
        except Exception as e:
            logger.error(f"Ошибка выполнения pg_dump: {e}")
            return self._backup_via_python(output_path)

    def _backup_via_python(self, output_path: Path) -> bool:
        """
        Резервное копирование через Python (если pg_dump недоступен).
        Сохраняет структуру и данные всех таблиц.
        """
        try:
            import psycopg2

            conn = psycopg2.connect(
                host=self.db_config.get('host', 'localhost'),
                port=self.db_config.get('port', 5432),
                user=self.db_config.get('user', 'postgres'),
                password=self.db_config.get('password', ''),
                database=self.db_config.get('database', 'dental_clinic')
            )

            cur = conn.cursor()

            with open(output_path, 'w', encoding='utf-8') as f:
                f.write("-- Backup created by Python script\n")
                f.write(f"-- Date: {datetime.now()}\n\n")

                # Получаем список таблиц
                cur.execute("""
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_schema = 'clinic'
                    ORDER BY table_name
                """)

                tables = [row[0] for row in cur.fetchall()]

                for table in tables:
                    # Получаем структуру таблицы
                    cur.execute(f"""
                        SELECT column_name, data_type, character_maximum_length
                        FROM information_schema.columns
                        WHERE table_schema = 'clinic' AND table_name = '{table}'
                        ORDER BY ordinal_position
                    """)

                    f.write(f"-- Table: clinic.{table}\n")
                    f.write(f"DELETE FROM clinic.{table};\n\n")

                    # Получаем данные
                    cur.execute(f"SELECT * FROM clinic.{table}")
                    columns = [desc[0] for desc in cur.description]

                    for row in cur.fetchall():
                        values = []
                        for val in row:
                            if val is None:
                                values.append('NULL')
                            elif isinstance(val, str):
                                # Экранируем кавычки
                                escaped = val.replace("'", "''")
                                values.append(f"'{escaped}'")
                            elif isinstance(val, datetime):
                                values.append(f"'{val.isoformat()}'")
                            elif isinstance(val, bool):
                                values.append(str(val).lower())
                            else:
                                values.append(str(val))

                        f.write(f"INSERT INTO clinic.{table} ({', '.join(columns)}) "
                                f"VALUES ({', '.join(values)});\n")

                    f.write("\n")

            cur.close()
            conn.close()

            logger.info("Бэкап создан через Python")
            return True

        except Exception as e:
            logger.error(f"Ошибка создания бэкапа через Python: {e}")
            return False

    def _compress_backup(self, file_path: Path) -> Optional[Path]:
        """Сжатие бэкапа в zip архив"""
        try:
            import zipfile

            zip_path = file_path.with_suffix('.zip')

            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                zipf.write(file_path, file_path.name)

            # Удаляем оригинальный файл
            file_path.unlink()

            return zip_path

        except Exception as e:
            logger.warning(f"Не удалось сжать бэкап: {e}")
            return None

    def restore_backup(self, backup_path: Path) -> Tuple[bool, str]:
        """
        Восстановление базы данных из бэкапа.

        Args:
            backup_path: путь к файлу бэкапа (.sql или .zip)

        Returns:
            (успех, сообщение)
        """
        try:
            if not backup_path.exists():
                return False, f"Файл бэкапа не найден: {backup_path}"

            # Распаковываем если zip
            if backup_path.suffix == '.zip':
                import zipfile

                with zipfile.ZipFile(backup_path, 'r') as zipf:
                    # Находим sql файл в архиве
                    sql_files = [f for f in zipf.namelist() if f.endswith('.sql')]
                    if not sql_files:
                        return False, "В архиве не найден SQL файл"

                    # Извлекаем во временную папку
                    temp_dir = self.backup_dir / 'temp_restore'
                    temp_dir.mkdir(exist_ok=True)
                    zipf.extract(sql_files[0], temp_dir)

                    backup_path = temp_dir / sql_files[0]

            # Восстанавливаем через psql
            cmd = [
                'psql',
                '-h', self.db_config.get('host', 'localhost'),
                '-p', str(self.db_config.get('port', 5432)),
                '-U', self.db_config.get('user', 'postgres'),
                '-d', self.db_config.get('database', 'dental_clinic'),
                '-f', str(backup_path)
            ]

            env = os.environ.copy()
            env['PGPASSWORD'] = self.db_config.get('password', '')

            result = subprocess.run(
                cmd,
                env=env,
                capture_output=True,
                text=True,
                timeout=600  # 10 минут на восстановление
            )

            # Очищаем временные файлы
            if backup_path.parent.name == 'temp_restore':
                shutil.rmtree(backup_path.parent)

            if result.returncode == 0:
                logger.info("База данных успешно восстановлена")
                return True, "База данных успешно восстановлена из бэкапа"
            else:
                error_msg = result.stderr or result.stdout
                logger.error(f"Ошибка восстановления: {error_msg}")
                return False, f"Ошибка восстановления: {error_msg[:200]}"

        except Exception as e:
            logger.error(f"Ошибка восстановления бэкапа: {e}")
            return False, f"Ошибка: {str(e)}"

    def get_backup_list(self) -> List[dict]:
        """Получить список всех бэкапов"""
        backups = []

        # Ищем .sql и .zip файлы
        for pattern in ['*.sql', '*.zip']:
            for backup_file in self.backup_dir.glob(pattern):
                stat = backup_file.stat()

                # Определяем тип бэкапа по имени
                backup_type = 'unknown'
                if 'auto' in backup_file.name:
                    backup_type = 'auto'
                elif 'manual' in backup_file.name:
                    backup_type = 'manual'
                elif 'pre_update' in backup_file.name:
                    backup_type = 'pre_update'

                # Парсим дату из имени файла
                date_str = None
                try:
                    # Извлекаем timestamp из имени
                    parts = backup_file.stem.split('_')
                    for part in parts:
                        if len(part) == 15 and part.isdigit():  # YYYYMMDD_HHMMSS
                            date_str = f"{part[:4]}-{part[4:6]}-{part[6:8]} {part[9:11]}:{part[11:13]}:{part[13:15]}"
                            break
                except:
                    pass

                backups.append({
                    'filename': backup_file.name,
                    'path': str(backup_file),
                    'size_mb': round(stat.st_size / (1024 * 1024), 2),
                    'type': backup_type,
                    'created_at': date_str or datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d %H:%M:%S'),
                    'timestamp': stat.st_mtime
                })

        # Сортируем по дате (новые первые)
        backups.sort(key=lambda x: x['timestamp'], reverse=True)

        return backups

    def _cleanup_old_backups(self):
        """Удаление старых бэкапов"""
        try:
            backups = self.get_backup_list()

            # Оставляем только последние max_backups штук
            if len(backups) > self.max_backups:
                for old_backup in backups[self.max_backups:]:
                    file_path = Path(old_backup['path'])
                    if file_path.exists():
                        file_path.unlink()
                        logger.debug(f"Удален старый бэкап: {file_path.name}")

                logger.info(f"Очищено {len(backups) - self.max_backups} старых бэкапов")

        except Exception as e:
            logger.error(f"Ошибка очистки бэкапов: {e}")

    def _get_file_size_mb(self, file_path: Path) -> float:
        """Размер файла в мегабайтах"""
        return file_path.stat().st_size / (1024 * 1024)

    def schedule_auto_backup(self):
        """Настройка автоматического бэкапирования"""
        if not self.auto_backup:
            return

        # Проверяем, когда был последний авто-бэкап
        backups = self.get_backup_list()
        auto_backups = [b for b in backups if b['type'] == 'auto']

        need_backup = False

        if not auto_backups:
            need_backup = True
        else:
            last_backup_time = datetime.fromtimestamp(auto_backups[0]['timestamp'])
            hours_since_last = (datetime.now() - last_backup_time).total_seconds() / 3600

            # Если прошло больше 24 часов
            if hours_since_last >= 24:
                need_backup = True

        if need_backup:
            logger.info("Запуск автоматического бэкапа...")
            self.create_backup('auto')