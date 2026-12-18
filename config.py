"""
Конфигурация проекта

Читает переменные окружения из файла .env
и проверяет обязательные ключи
"""
import os

from dotenv import load_dotenv


class ConfigError(Exception):
    """Ошибка конфигурации: отсутствует или пустой ключ"""


def load_config():
    """Загружает и проверяет настройки"""
    load_dotenv()

    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    unsplash_key = os.getenv("UNSPLASH_ACCESS_KEY", "").strip()

    if not token:
        raise ConfigError(
            "Не задан TELEGRAM_BOT_TOKEN в файле .env"
        )
    if not unsplash_key:
        raise ConfigError(
            "Не задан UNSPLASH_ACCESS_KEY в файле .env"
        )

    return {
        "telegram_token": token,
        "unsplash_key": unsplash_key,
    }