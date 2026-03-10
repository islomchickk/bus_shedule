"""Парсер расписания с kudikina.ru."""

from __future__ import annotations

import asyncio
import logging
import re

import aiohttp
from bs4 import BeautifulSoup

import db

logger = logging.getLogger(__name__)

# На сайте d=0 — воскресенье, d=1 — понедельник, ..., d=6 — суббота
# В нашей БД: 1=Пн, 2=Вт ... 7=Вс
SITE_DAY_MAP = {
    1: 1,  # d=1 (Пн) → day_of_week=1
    2: 2,  # d=2 (Вт) → day_of_week=2
    3: 3,
    4: 4,
    5: 5,
    6: 6,  # d=6 (Сб) → day_of_week=6
    0: 7,  # d=0 (Вс) → day_of_week=7
}


async def fetch_page(session: aiohttp.ClientSession, url: str) -> str:
    async with session.get(url, timeout=aiohttp.ClientTimeout(total=30)) as resp:
        resp.raise_for_status()
        return await resp.text()


def parse_schedule_page(html: str) -> list[dict]:
    """
    Парсит HTML страницы расписания.
    Возвращает список: [{"position": 1, "name": "...", "times": ["05:23", ...]}, ...]
    """
    soup = BeautifulSoup(html, "lxml")
    bus_stops_div = soup.find("div", class_="bus-stops")
    if not bus_stops_div:
        logger.warning("Не найден блок bus-stops")
        return []

    results = []
    rows = bus_stops_div.find_all("div", class_="row")

    for row in rows:
        stop_div = row.find("div", class_="bus-stop")
        if not stop_div:
            continue

        link = stop_div.find("a")
        if not link:
            continue

        raw_name = link.get_text(strip=True)
        # Убираем номер: "1) Метро Саларьево · 3B" → "Метро Саларьево · 3B"
        match = re.match(r"(\d+)\)\s*(.*)", raw_name)
        if match:
            position = int(match.group(1))
            name = match.group(2)
        else:
            continue

        times_div = row.find("div", class_="stop-times")
        times = []
        if times_div:
            for span in times_div.find_all("span"):
                if "show-all" in span.get("class", []):
                    continue
                text = span.get_text(strip=True)
                if re.match(r"\d{2}:\d{2}", text):
                    times.append(text)

        results.append({"position": position, "name": name, "times": times})

    return results


async def parse_route(route_info: dict):
    """
    Парсит все дни недели для маршрута и сохраняет в БД.
    route_info: {"name", "direction", "description", "url"}
    """
    route_id = await db.upsert_route(
        route_info["name"],
        route_info["direction"],
        route_info["description"],
        route_info["url"],
    )

    await db.clear_route_data(route_id)

    base_url = route_info["url"]
    stop_id_map: dict[int, int] = {}  # position → stop_id в БД

    async with aiohttp.ClientSession() as session:
        # d=1..6,0 — Пн..Сб,Вс
        for site_day in [1, 2, 3, 4, 5, 6, 0]:
            day_of_week = SITE_DAY_MAP[site_day]
            url = f"{base_url}?d={site_day}"
            logger.info("Парсинг %s (день %d)", url, day_of_week)

            try:
                html = await fetch_page(session, url)
            except Exception:
                logger.exception("Ошибка загрузки %s", url)
                continue

            stops = parse_schedule_page(html)

            for stop in stops:
                pos = stop["position"]

                # Создаём остановку только при первом дне
                if pos not in stop_id_map:
                    stop_id = await db.insert_stop(route_id, pos, stop["name"])
                    stop_id_map[pos] = stop_id

                await db.insert_departures(
                    stop_id_map[pos], day_of_week, stop["times"]
                )

            # Небольшая пауза между запросами
            await asyncio.sleep(0.5)

    logger.info(
        "Маршрут %s/%s: загружено %d остановок",
        route_info["name"],
        route_info["direction"],
        len(stop_id_map),
    )


async def parse_all_routes(routes: list[dict]):
    """Парсит все маршруты из списка."""
    for route in routes:
        await parse_route(route)
