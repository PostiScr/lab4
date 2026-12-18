"""
Хранилище настроек и истории запросов в SQLite

Таблицы:
- settings: настройки пользователя (ориентация, количество)
- history: история запросов (random/search, запрос, время)
"""
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path("bot_data.sqlite3")

DEFAULT_ORIENTATION = "any"
DEFAULT_COUNT = 1

ALLOWED_ORIENTATIONS = ("any", "landscape", "portrait", "squarish")
ALLOWED_COUNTS = (1, 3, 5)


class SettingsDB:
    """Обёртка над SQLite для настроек и истории"""

    def __init__(self, db_path=DB_PATH):
        """Открывает соединение и создаёт таблицы"""
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self):
        """Создаёт таблицы, если их нет"""
        cursor = self.conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                user_id INTEGER PRIMARY KEY,
                orientation TEXT NOT NULL DEFAULT 'any',
                count INTEGER NOT NULL DEFAULT 1
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                kind TEXT NOT NULL,
                query TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        self.conn.commit()

    def get_settings(self, user_id):
        """Возвращает настройки пользователя

        Если записи нет, создаёт со значениями по умолчанию
        """
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT orientation, count FROM settings WHERE user_id = ?",
            (user_id,),
        )
        row = cursor.fetchone()
        if row is None:
            cursor.execute(
                "INSERT INTO settings (user_id, orientation, count) "
                "VALUES (?, ?, ?)",
                (user_id, DEFAULT_ORIENTATION, DEFAULT_COUNT),
            )
            self.conn.commit()
            return DEFAULT_ORIENTATION, DEFAULT_COUNT
        return row["orientation"], row["count"]

    def set_orientation(self, user_id, orientation):
        """Сохраняет ориентацию"""
        if orientation not in ALLOWED_ORIENTATIONS:
            raise ValueError(
                f"Недопустимая ориентация: {orientation}"
            )
        self.get_settings(user_id)  # гарантируем наличие записи
        self.conn.execute(
            "UPDATE settings SET orientation = ? WHERE user_id = ?",
            (orientation, user_id),
        )
        self.conn.commit()

    def set_count(self, user_id, count):
        """Сохраняет количество фотографий"""
        if count not in ALLOWED_COUNTS:
            raise ValueError(f"Недопустимое количество: {count}")
        self.get_settings(user_id)
        self.conn.execute(
            "UPDATE settings SET count = ? WHERE user_id = ?",
            (count, user_id),
        )
        self.conn.commit()

    def add_history(self, user_id, kind, query=None):
        """Добавляет запись в историю"""
        self.conn.execute(
            "INSERT INTO history (user_id, kind, query, created_at) "
            "VALUES (?, ?, ?, ?)",
            (user_id, kind, query, datetime.utcnow().isoformat()),
        )
        self.conn.commit()

    def get_stats(self, user_id):
        """Возвращает статистику пользователя"""
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT COUNT(*) AS total FROM history WHERE user_id = ?",
            (user_id,),
        )
        total = cursor.fetchone()["total"]

        cursor.execute(
            "SELECT COUNT(*) AS c FROM history "
            "WHERE user_id = ? AND kind = 'random'",
            (user_id,),
        )
        random_count = cursor.fetchone()["c"]

        cursor.execute(
            "SELECT COUNT(*) AS c FROM history "
            "WHERE user_id = ? AND kind = 'search'",
            (user_id,),
        )
        search_count = cursor.fetchone()["c"]

        cursor.execute(
            "SELECT query, COUNT(*) AS c FROM history "
            "WHERE user_id = ? AND kind = 'search' "
            "GROUP BY query ORDER BY c DESC LIMIT 3",
            (user_id,),
        )
        top = [(row["query"], row["c"]) for row in cursor.fetchall()]

        return {
            "total": total,
            "random": random_count,
            "search": search_count,
            "top_queries": top,
        }

    def close(self):
        """Закрывает соединение"""
        self.conn.close()