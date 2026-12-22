# -*- coding: utf-8 -*-
"""Мини-приложение: поиск координат по названию города (урок VPd03).

Отдельный сценарий поверх геокодинга OpenWeather: вводишь название -
получаешь широту и долготу. Логика запроса переиспользуется из
weather_app.get_coordinates(), ничего не дублируется.

Запуск:  python geocode.py
"""

from weather_app import get_coordinates


def main() -> None:
    """Интерактивный перебор городов: город -> (lat, lon)."""
    print("=" * 50)
    print("Поиск координат (OpenWeather Geocoding)")
    print("Пустая строка - выход")
    print("=" * 50)
    while True:
        try:
            city = input("\nГород: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nПока!")
            break
        if not city:
            print("Пока!")
            break
        coordinates = get_coordinates(city)
        if coordinates is None:
            continue
        latitude, longitude = coordinates
        print(f"{city}: {latitude:.4f}, {longitude:.4f}")


if __name__ == "__main__":
    main()
