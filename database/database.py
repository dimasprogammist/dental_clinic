# database/database.py
import psycopg2
from psycopg2 import pool, sql
from psycopg2.extras import RealDictCursor, DictCursor
from contextlib import contextmanager
from typing import Optional, List, Dict, Any
import logging
from config.app_config import AppConfig

logger = logging.getLogger(__name__)


class DatabasePool:
    """
    Менеджер пула соединений с PostgreSQL.
    Реализован как Singleton для одного экземпляра на приложение.
    """
    _instance = None
    _pool: Optional[pool.SimpleConnectionPool] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(DatabasePool, cls).__new__(cls)
        return cls._instance

    def initialize(self, min_connections: int = 1, max_connections: int = 10):
        """
        Инициализирует пул соединений.

        Args:
            min_connections: минимальное количество соединений
            max_connections: максимальное количество соединений
        """
        if self._pool is not None:
            logger.warning("Пул соединений уже инициализирован")
            return

        try:
            config = AppConfig()
            db_config = config.database

            self._pool = psycopg2.pool.SimpleConnectionPool(
                minconn=min_connections,
                maxconn=max_connections,
                host=db_config['host'],
                port=db_config['port'],
                database=db_config['database'],
                user=db_config['user'],
                password=db_config['password'],
                options=f'-c search_path=clinic,public'
            )

            logger.info(f"Пул соединений создан (мин: {min_connections}, макс: {max_connections})")
            self._test_connection()

        except psycopg2.Error as e:
            logger.error(f"Ошибка создания пула соединений: {e}")
            raise ConnectionError(f"Не удалось подключиться к базе данных: {e}")

    def _test_connection(self):
        """Проверяет работоспособность соединения"""
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1")
                    result = cur.fetchone()
                    if result and result[0] == 1:
                        logger.info("✅ Соединение с базой данных успешно")
                    else:
                        raise ConnectionError("Неверный ответ от базы данных")
        except Exception as e:
            logger.error(f"Ошибка тестового соединения: {e}")
            raise

    @contextmanager
    def get_connection(self):
        """
        Контекстный менеджер для получения соединения из пула.

        Использование:
            with DatabasePool().get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT * FROM patients")
        """
        conn = None
        try:
            if self._pool is None:
                raise RuntimeError("Пул соединений не инициализирован. Вызовите initialize()")

            conn = self._pool.getconn()
            # Устанавливаем search_path
            with conn.cursor() as cur:
                cur.execute("SET search_path TO clinic, public")

            yield conn

        except psycopg2.Error as e:
            logger.error(f"Ошибка при работе с БД: {e}")
            if conn:
                conn.rollback()
            raise
        finally:
            if conn and self._pool:
                self._pool.putconn(conn)

    @contextmanager
    def get_cursor(self, cursor_factory=RealDictCursor):
        """
        Упрощенный контекстный менеджер для получения курсора.
        Возвращает сразу курсор, который можно использовать.

        Использование:
            with DatabasePool().get_cursor() as cur:
                cur.execute("SELECT * FROM patients")
                patients = cur.fetchall()
        """
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=cursor_factory) as cur:
                yield cur
                conn.commit()

    def execute_query(self, query: str, params: tuple = None, fetch: bool = True) -> Optional[List[Dict]]:
        """
        Выполняет SQL запрос.

        Args:
            query: SQL запрос
            params: параметры для запроса
            fetch: нужно ли возвращать результат

        Returns:
            Список словарей с результатами или None
        """
        with self.get_cursor() as cur:
            cur.execute(query, params or ())

            if fetch and cur.description:
                results = cur.fetchall()
                return [dict(row) for row in results]
            return None

    def execute_many(self, query: str, params_list: List[tuple]):
        """Выполняет множество запросов в одной транзакции"""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.executemany(query, params_list)
                conn.commit()

    def table_exists(self, table_name: str) -> bool:
        """Проверяет существование таблицы"""
        with self.get_cursor() as cur:
            cur.execute("""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_schema = 'clinic' 
                    AND table_name = %s
                )
            """, (table_name,))
            return cur.fetchone()['exists']

    def get_table_count(self, table_name: str) -> int:
        """Возвращает количество записей в таблице"""
        with self.get_cursor() as cur:
            cur.execute(sql.SQL("SELECT COUNT(*) as count FROM clinic.{}").format(
                sql.Identifier(table_name)
            ))
            result = cur.fetchone()
            return result['count'] if result else 0

    def close_all(self):
        """Закрывает все соединения в пуле"""
        if self._pool:
            self._pool.closeall()
            logger.info("Все соединения с базой данных закрыты")
            self._pool = None

    def get_status(self) -> Dict[str, Any]:
        """Возвращает статус подключения"""
        try:
            with self.get_cursor() as cur:
                cur.execute("""
                    SELECT 
                        count(*) as active_connections,
                        (SELECT count(*) FROM clinic.patients) as patients_count,
                        (SELECT count(*) FROM clinic.users) as users_count,
                        (SELECT count(*) FROM clinic.appointments WHERE appointment_date::date = CURRENT_DATE) as today_appointments
                    FROM pg_stat_activity 
                    WHERE datname = current_database()
                """)
                stats = dict(cur.fetchone())

                return {
                    'connected': True,
                    **stats
                }
        except Exception as e:
            return {
                'connected': False,
                'error': str(e)
            }