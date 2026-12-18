"""
Обработчики команд Telegram-бота

Команды: /start, /help, /random, /search, /settings, /stats
Настройки пользователя хранятся в SQLite через SettingsDB
"""
import asyncio
import html

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from settings_db import ALLOWED_COUNTS, ALLOWED_ORIENTATIONS
from unsplash_api import (
    UnsplashAuthError,
    UnsplashError,
    UnsplashNotFoundError,
    UnsplashRateLimitError,
    get_random_photo,
    search_photos,
)

ORIENTATION_LABELS = {
    "any": "Любая",
    "landscape": "Пейзаж",
    "portrait": "Портрет",
    "squarish": "Квадрат",
}


def _format_caption(photo):
    """Формирует подпись к фотографии в HTML"""
    author = html.escape(photo.get("author", "Неизвестно"))
    description = html.escape(photo.get("description", "Без описания"))
    page_url = photo.get("page_url", "")
    lines = [
        f"📷 Автор: {author}",
        f"Описание: {description}",
    ]
    if page_url:
        lines.append(f'🔗 <a href="{html.escape(page_url)}">Открыть на Unsplash</a>')
    return "\n".join(lines)


def _settings_keyboard():
    """Создаёт inline-клавиатуру настроек"""
    orient_row = [
        InlineKeyboardButton("Портрет", callback_data="orient:portrait"),
        InlineKeyboardButton("Пейзаж", callback_data="orient:landscape"),
        InlineKeyboardButton("Любая", callback_data="orient:any"),
    ]
    count_row = [
        InlineKeyboardButton("1 фото", callback_data="count:1"),
        InlineKeyboardButton("3 фото", callback_data="count:3"),
        InlineKeyboardButton("5 фото", callback_data="count:5"),
    ]
    last_row = [
        InlineKeyboardButton("Статистика", callback_data="stats"),
        InlineKeyboardButton("Закрыть", callback_data="close"),
    ]
    return InlineKeyboardMarkup([orient_row, count_row, last_row])


def _settings_text(orientation, count):
    """Текст для сообщения настроек"""
    label = ORIENTATION_LABELS.get(orientation, orientation)
    return (
        "Настройки:\n"
        f"Ориентация: {label}\n"
        f"Количество: {count}\n\n"
        "Выберите параметр кнопкой ниже"
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /start"""
    text = (
        "Привет! Я бот для поиска фотографий.\n\n"
        "/random — случайное фото\n"
        "/search <слово> — поиск по ключевым словам\n"
        "/settings — настройки\n"
        "/stats — статистика\n"
        "/help — справка"
    )
    await update.message.reply_text(text)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /help"""
    text = (
        "Как пользоваться ботом:\n"
        "1. /random — пришлёт случайное фото\n"
        "2. /search котики — найдёт фото по запросу\n"
        "3. /settings — выбери ориентацию и количество фото\n"
        "4. /stats — покажет статистику запросов"
    )
    await update.message.reply_text(text)


async def random_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /random"""
    db = context.application.bot_data["db"]
    key = context.application.bot_data["unsplash_key"]
    user_id = update.effective_user.id

    orientation, _count = await asyncio.to_thread(db.get_settings, user_id)

    try:
        photo = await asyncio.to_thread(
            get_random_photo, key, orientation
        )
    except UnsplashRateLimitError as error:
        await update.message.reply_text(str(error))
        return
    except UnsplashAuthError as error:
        await update.message.reply_text(str(error))
        return
    except UnsplashError as error:
        await update.message.reply_text(f"Не удалось получить фото: {error}")
        return

    caption = _format_caption(photo)
    try:
        await update.message.reply_photo(
            photo=photo["url"],
            caption=caption,
            parse_mode=ParseMode.HTML,
        )
    except Exception:
        await update.message.reply_text(
            f"Не удалось отправить изображение\n"
            f"Ссылка: {photo['url']}\n{caption}",
            parse_mode=ParseMode.HTML,
        )

    await asyncio.to_thread(db.add_history, user_id, "random")


async def search_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /search <запрос>"""
    db = context.application.bot_data["db"]
    key = context.application.bot_data["unsplash_key"]
    user_id = update.effective_user.id

    query = " ".join(context.args).strip()
    if not query:
        await update.message.reply_text(
            "Укажите запрос: /search котики"
        )
        return

    orientation, count = await asyncio.to_thread(
        db.get_settings, user_id
    )

    try:
        photos = await asyncio.to_thread(
            search_photos, key, query, count, orientation
        )
    except UnsplashNotFoundError as error:
        await update.message.reply_text(str(error))
        return
    except UnsplashRateLimitError as error:
        await update.message.reply_text(str(error))
        return
    except UnsplashAuthError as error:
        await update.message.reply_text(str(error))
        return
    except UnsplashError as error:
        await update.message.reply_text(
            f"Не удалось выполнить поиск: {error}"
        )
        return

    await update.message.reply_text(
        f"Нашёл {len(photos)} фото по запросу «{query}»:"
    )

    for photo in photos:
        caption = _format_caption(photo)
        try:
            await update.message.reply_photo(
                photo=photo["url"],
                caption=caption,
                parse_mode=ParseMode.HTML,
            )
        except Exception:
            await update.message.reply_text(
                f"Ссылка: {photo['url']}\n{caption}",
                parse_mode=ParseMode.HTML,
            )

    await asyncio.to_thread(
        db.add_history, user_id, "search", query
    )


async def settings_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /settings."""
    db = context.application.bot_data["db"]
    user_id = update.effective_user.id

    orientation, count = await asyncio.to_thread(
        db.get_settings, user_id
    )
    text = _settings_text(orientation, count)
    await update.message.reply_text(
        text, reply_markup=_settings_keyboard()
    )


async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /stats"""
    db = context.application.bot_data["db"]
    user_id = update.effective_user.id

    stats = await asyncio.to_thread(db.get_stats, user_id)
    lines = [
        "Статистика:",
        f"Всего запросов: {stats['total']}",
        f"Случайных: {stats['random']}",
        f"Поисков: {stats['search']}",
    ]
    if stats["top_queries"]:
        lines.append("Топ запросов:")
        for query, cnt in stats["top_queries"]:
            lines.append(f"• {query} — {cnt}")
    else:
        lines.append("Топ запросов: пока пусто")

    await update.message.reply_text("\n".join(lines))


async def settings_callback(
    update: Update, context: ContextTypes.DEFAULT_TYPE
):
    """Обработка нажатий inline-кнопок настроек"""
    query = update.callback_query
    await query.answer()

    data = query.data or ""
    db = context.application.bot_data["db"]
    user_id = update.effective_user.id

    if data == "close":
        await query.edit_message_text("Настройки закрыты")
        return

    if data == "stats":
        stats = await asyncio.to_thread(db.get_stats, user_id)
        lines = [
            "Статистика:",
            f"Всего запросов: {stats['total']}",
            f"Случайных: {stats['random']}",
            f"Поисков: {stats['search']}",
        ]
        if stats["top_queries"]:
            lines.append("Топ запросов:")
            for q, c in stats["top_queries"]:
                lines.append(f"• {q} — {c}")
        await query.edit_message_text("\n".join(lines))
        return

    if data.startswith("orient:"):
        orientation = data.split(":", 1)[1]
        if orientation not in ALLOWED_ORIENTATIONS:
            await query.edit_message_text("Недопустимая ориентация")
            return
        await asyncio.to_thread(
            db.set_orientation, user_id, orientation
        )

    elif data.startswith("count:"):
        try:
            count = int(data.split(":", 1)[1])
        except ValueError:
            await query.edit_message_text("Недопустимое количество")
            return
        if count not in ALLOWED_COUNTS:
            await query.edit_message_text("Недопустимое количество")
            return
        await asyncio.to_thread(db.set_count, user_id, count)

    orientation, count = await asyncio.to_thread(
        db.get_settings, user_id
    )
    await query.edit_message_text(
        _settings_text(orientation, count),
        reply_markup=_settings_keyboard(),
    )


async def unknown_command(
    update: Update, context: ContextTypes.DEFAULT_TYPE
):
    """Ответ на неизвестную команду"""
    await update.message.reply_text(
        "Неизвестная команда. Используйте /help"
    )


async def error_handler(
    update: object, context: ContextTypes.DEFAULT_TYPE
):
    """Глобальный обработчик ошибок"""
    print(f"Ошибка при обработке обновления: {context.error}")
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "Произошла ошибка. Попробуйте ещё раз"
            )
        except Exception:
            pass