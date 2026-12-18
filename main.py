"""
Точка входа Telegram-бота.

Загружает конфигурацию, создаёт базу настроек,
регистрирует обработчики и запускает polling
"""
from telegram import Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    filters,
)

from config import ConfigError, load_config
from handlers import (
    error_handler,
    help_command,
    random_photo,
    search_command,
    settings_callback,
    settings_command,
    start,
    stats_command,
    unknown_command,
)
from settings_db import SettingsDB


def build_application(token, unsplash_key):
    """Создаёт и настраивает приложение бота"""
    application = Application.builder().token(token).build()

    db = SettingsDB()
    application.bot_data["db"] = db
    application.bot_data["unsplash_key"] = unsplash_key

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("random", random_photo))
    application.add_handler(CommandHandler("search", search_command))
    application.add_handler(CommandHandler("settings", settings_command))
    application.add_handler(CommandHandler("stats", stats_command))
    application.add_handler(
        CallbackQueryHandler(settings_callback)
    )
    application.add_handler(
        MessageHandler(
            filters.COMMAND & ~filters.Regex(r"^/(start|help|random|search|settings|stats)"),
            unknown_command,
        )
    )
    application.add_error_handler(error_handler)
    return application


def main():
    """Запуск бота"""
    try:
        config = load_config()
    except ConfigError as error:
        print(f"Ошибка конфигурации: {error}")
        return

    application = build_application(
        config["telegram_token"], config["unsplash_key"]
    )
    print("Бот запущен. Нажмите Ctrl+C для остановки")
    try:
        application.run_polling(allowed_updates=Update.ALL_TYPES)
    except KeyboardInterrupt:
        print("Бот остановлен пользователем")
    finally:
        db = application.bot_data.get("db")
        if db is not None:
            db.close()


if __name__ == "__main__":
    main()