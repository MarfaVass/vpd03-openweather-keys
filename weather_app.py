# -*- coding: utf-8 -*-
"""Погода по городу или координатам через OpenWeather API (урок VPd03 «Авторизация и ключи»).

Ключ хранится в файле .env и подгружается через python-dotenv -
в коде ни одного символа ключа, поэтому файл можно публиковать.

Запуск:  python weather_app.py
"""

import json
import os
import sys
import time
from datetime import datetime, timedelta

import requests
from dotenv import load_dotenv

# --- Секреты -------------------------------------------------------------

load_dotenv()  # читает .env рядом с файлом и кладёт переменные в окружение
API_KEY = os.getenv("API_KEY")  # глобально - чтобы работали все функции

if not API_KEY:
    sys.exit(
        "\n[!] Нет API-ключа.\n"
        "    Впиши ключ OpenWeather в файл .env в строке API_KEY=...\n"
        "    (My API keys: https://home.openweathermap.org/api_keys)\n"
        "    Новые ключи активируются через несколько минут - подожди и запусти снова."
    )

# --- Константы ------------------------------------------------------------

GEO_URL = "https://api.openweathermap.org/geo/1.0/direct"
WEATHER_URL = "https://api.openweathermap.org/data/2.5/weather"
CACHE_FILE = "weather_cache.json"
CACHE_TTL = 3 * 60 * 60  # кэш считается свежим 3 часа
RETRY_PAUSES = (1, 2, 4)  # секунды между повторами (экспоненциально)
RETRY_STATUSES = {429, 500, 502, 503, 504}  # статусы, при которых есть смысл повторить


# --- HTTP с ретраями -------------------------------------------------------


def _get_json(url: str, params: dict, what: str):
    """GET-запрос с повторами (429/временная сеть) и понятными сообщениями об ошибках.

    what - что запрашивали, для текста ошибок ('геокодинг', 'погода').
    Возвращает dict (или список) JSON либо None при неустранимой ошибке.
    """
    for attempt, pause in enumerate((0,) + RETRY_PAUSES):
        if pause:
            print(f"    Повтор {attempt}/{len(RETRY_PAUSES)} через {pause} с...")
            time.sleep(pause)
        try:
            response = requests.get(url, params=params, timeout=10)
        except requests.RequestException:
            print(f"[!] Сеть недоступна ({what})")
            return None

        if response.status_code == 200:
            return response.json()

        if response.status_code in RETRY_STATUSES and attempt < len(RETRY_PAUSES):
            print(f"[?] Сервер ответил {response.status_code} - попробуем ещё раз")
            continue

        if response.status_code == 401:
            print(
                f"[!] {what}: невалидный API-ключ.\n"
                "    Проверь API_KEY в файле .env.\n"
                "    Новые ключи OpenWeather активируются НЕ сразу - подожди минут 10-20."
            )
        elif response.status_code == 429:
            print(f"[!] {what}: превышен лимит запросов (429). Попробуй позже.")
        elif response.status_code == 404:
            print(f"[!] {what}: такой запрос не найден (404).")
        else:
            print(f"[!] {what}: сервер ответил ошибкой {response.status_code}.")
        return None

    print(f"[!] {what}: не удалось получить ответ после {len(RETRY_PAUSES)} повторов.")
    return None


# --- API функции -----------------------------------------------------------


def get_coordinates(city: str) -> tuple[float, float] | None:
    """Геокодинг OpenWeather: название города -> (,lat, lon).

    limit=1 - API сам отдаёт самый популярный город первым.
    Возвращает None, если город не найден или запрос не удался.
    """
    params = {
        "q": city,
        "limit": 1,
        "lang": "ru",
        "appid": API_KEY,
    }
    result = _get_json(GEO_URL, params, "геокодинг")
    if result is None:
        return None
    if not result:
        print(f"[!] Город не найден: {city}")
        return None
    # Ответ - массив объектов; берём первый (самый популярный город)
    first = result[0]
    return first["lat"], first["lon"]


def get_weather_by_coordinates(latitude: float, longitude: float) -> dict | None:
    """Current Weather OpenWeather: (lat, lon) -> словарь с погодой.

    units=metric - температура в °C, lang=ru - описание на русском.
    """
    params = {
        "lat": latitude,
        "lon": longitude,
        "appid": API_KEY,
        "units": "metric",
        "lang": "ru",
    }
    return _get_json(WEATHER_URL, params, "погода")


def get_current_weather(city: str) -> dict | None:
    """Погода по названию города: геокодинг -> погода по координатам."""
    print(f"Получаем погоду для города: {city}")
    coordinates = get_coordinates(city)
    if coordinates is None:
        return None
    return get_weather_by_coordinates(*coordinates)


# --- Кэш --------------------------------------------------------------------


def _read_cache() -> dict | None:
    """Читает кэш, если файл есть и ему меньше 3 часов. Иначе None."""
    if not os.path.exists(CACHE_FILE):
        return None
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as file:
            cache = json.load(file)
    except (json.JSONDecodeError, OSError):
        return None
    fetched = datetime.fromisoformat(cache["fetched_at"])
    age = datetime.now() - fetched
    if age > timedelta(hours=3):
        return None
    return {
        "weather": cache["weather"],
        "city": cache["city"],
        "age_minutes": int(age.total_seconds() // 60),
    }


def _write_cache(city: str, weather: dict) -> None:
    """Сохраняет успешный ответ с метаданными (city, lat, lon, fetched_at)."""
    cache = {
        "city": city,
        "lat": weather.get("coord", {}).get("lat"),
        "lon": weather.get("coord", {}).get("lon"),
        "fetched_at": datetime.now().isoformat(),
        "weather": weather,
    }
    with open(CACHE_FILE, "w", encoding="utf-8") as file:
        json.dump(cache, file, ensure_ascii=False, indent=4)


# --- Вывод -------------------------------------------------------------------


def print_weather(weather: dict) -> None:
    """Печатает погоду одной читаемой строкой."""
    print(
        f"Погода в {weather['name']}: {weather['main']['temp']}°C, "
        f"{weather['weather'][0]['description']}"
    )


# --- CLI ----------------------------------------------------------------------


def mode_by_coordinates() -> None:
    """Режим 2: пользователь вводит широту и долготу."""
    raw = input("Введите координаты через запятую (пример: 55.7558, 37.6173): ").strip()
    try:
        latitude, longitude = (float(part.strip()) for part in raw.split(","))
    except ValueError:
        print("[!] Не понял координаты. Нужно два числа через запятую.")
        return
    weather = get_weather_by_coordinates(latitude, longitude)
    if weather:
        print_weather(weather)
        _write_cache(weather.get("name", "?"), weather)


def mode_by_city() -> None:
    """Режим 1: пользователь вводит название города."""
    weather = get_current_weather(input("Введите город: ").strip())
    if weather:
        print_weather(weather)
        _write_cache(weather.get("name", "?"), weather)


def offer_cache() -> None:
    """Предлагает свежий (<3 часов) кэш, когда сеть ответила ошибкой."""
    cache = _read_cache()
    if not cache:
        print("[i] Свежего кэша нет - покажу данные, как он появится.")
        return
    answer = input(
        f"Есть кэш по '{cache['city']}' ({cache['age_minutes']} мин назад). "
        "Вывести его? (да/нет): "
    ).strip().lower()
    if answer in {"да", "д", "y", "yes"}:
        print_weather(cache["weather"])


def main() -> None:
    """Меню: 1 - по городу, 2 - по координатам, 0 - выход."""
    print("=" * 50)
    print("Погода (OpenWeather, урок VPd03)")
    print("=" * 50)
    while True:
        print("\n  1 - погода по городу\n  2 - погода по координатам\n  0 - выход")
        choice = input("Выбор: ").strip()
        if choice == "0":
            print("Пока!")
            break
        elif choice == "1":
            mode_by_city()
        elif choice == "2":
            mode_by_coordinates()
        else:
            print("[!] Нет такого пункта меню.")


if __name__ == "__main__":
    main()
