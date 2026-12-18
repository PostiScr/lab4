"""
Работа с Unsplash API

Запросы случайного фото и поиска по ключевым словам
Все ошибки API и сети преобразуются в UnsplashError
"""
import requests

BASE_URL = "https://api.unsplash.com"
TIMEOUT = 10


class UnsplashError(Exception):
    """Базовая ошибка при работе с Unsplash API"""


class UnsplashAuthError(UnsplashError):
    """Неверный ключ доступа"""


class UnsplashRateLimitError(UnsplashError):
    """Превышен лимит запросов"""


class UnsplashNotFoundError(UnsplashError):
    """Ничего не найдено"""


def _photo_to_dict(photo):
    """Преобразует ответ API в словарь с нужными полями"""
    user = photo.get("user") or {}
    description = (
        photo.get("description")
        or photo.get("alt_description")
        or "Без описания"
    )
    return {
        "url": photo.get("urls", {}).get("regular", ""),
        "author": user.get("name", "Неизвестный автор"),
        "description": description,
        "page_url": photo.get("links", {}).get("html", ""),
    }


def _handle_response(response):
    """Проверяет статус ответа и поднимает ошибку при необходимости"""
    if response.status_code == 401:
        raise UnsplashAuthError(
            "Неверный ключ Unsplash. Проверьте UNSPLASH_ACCESS_KEY"
        )
    if response.status_code == 403:
        raise UnsplashRateLimitError(
            "Лимит запросов Unsplash исчерпан. Попробуйте позже"
        )
    if response.status_code == 404:
        raise UnsplashNotFoundError("Ничего не найдено")
    if not response.ok:
        raise UnsplashError(
            f"Ошибка Unsplash API: код {response.status_code}"
        )
    return response.json()


def get_random_photo(access_key, orientation="any"):
    """Возвращает случайное фото"""
    params = {"client_id": access_key}
    if orientation and orientation != "any":
        params["orientation"] = orientation

    try:
        response = requests.get(
            f"{BASE_URL}/photos/random", params=params, timeout=TIMEOUT
        )
    except requests.RequestException as error:
        raise UnsplashError(f"Ошибка сети: {error}") from error

    data = _handle_response(response)
    return _photo_to_dict(data)


def search_photos(access_key, query, count=1, orientation="any"):
    """Ищет фото по ключевым словам"""
    query = (query or "").strip()
    if not query:
        raise UnsplashNotFoundError("Пустой поисковый запрос")

    params = {
        "client_id": access_key,
        "query": query,
        "per_page": count,
    }
    if orientation and orientation != "any":
        params["orientation"] = orientation

    try:
        response = requests.get(
            f"{BASE_URL}/search/photos", params=params, timeout=TIMEOUT
        )
    except requests.RequestException as error:
        raise UnsplashError(f"Ошибка сети: {error}") from error

    data = _handle_response(response)
    results = data.get("results", [])
    if not results:
        raise UnsplashNotFoundError(
            f"По запросу «{query}» ничего не найдено"
        )
    return [_photo_to_dict(item) for item in results[:count]]