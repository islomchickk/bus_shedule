import logging
from datetime import datetime

import pytz
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

import db
from config import INITIAL_ROUTES, TIMEZONE
from keyboards import departures_keyboard, routes_keyboard, stops_keyboard
from parser import parse_all_routes

router = Router()
logger = logging.getLogger(__name__)

DAY_NAMES = {
    1: "Понедельник",
    2: "Вторник",
    3: "Среда",
    4: "Четверг",
    5: "Пятница",
    6: "Суббота",
    7: "Воскресенье",
}


def now_moscow() -> datetime:
    return datetime.now(pytz.timezone(TIMEZONE))


async def _show_routes(message_or_query):
    """Показать список маршрутов."""
    routes = await db.get_routes()
    if not routes:
        text = "Маршруты ещё не загружены. Используйте /update для загрузки."
        if isinstance(message_or_query, CallbackQuery):
            await message_or_query.message.edit_text(text)
        else:
            await message_or_query.answer(text)
        return

    text = "Привет! Я покажу ближайшие рейсы автобуса.\nВыберите маршрут:"
    kb = routes_keyboard(routes)

    if isinstance(message_or_query, CallbackQuery):
        await message_or_query.message.edit_text(text, reply_markup=kb)
    else:
        await message_or_query.answer(text, reply_markup=kb)


@router.message(Command("start"))
async def cmd_start(message: Message):
    await _show_routes(message)


@router.message(Command("update"))
async def cmd_update(message: Message):
    msg = await message.answer("⏳ Обновляю расписание...")
    try:
        await parse_all_routes(INITIAL_ROUTES)
        await msg.edit_text("✅ Расписание обновлено!")
    except Exception:
        logger.exception("Ошибка обновления расписания")
        await msg.edit_text("❌ Ошибка при обновлении расписания.")


@router.callback_query(F.data == "back:routes")
async def cb_back_routes(query: CallbackQuery):
    await query.answer()
    await _show_routes(query)


@router.callback_query(F.data.startswith("route:"))
async def cb_route(query: CallbackQuery):
    await query.answer()
    route_id = int(query.data.split(":")[1])
    stops = await db.get_stops(route_id)
    if not stops:
        await query.message.edit_text("Остановки не найдены.")
        return

    routes = await db.get_routes()
    route = next((r for r in routes if r["id"] == route_id), None)
    name = route["name"] if route else "?"
    direction = route["direction"] if route else "?"

    text = f"Маршрут {name} (направление {direction})\nВыберите остановку:"
    await query.message.edit_text(text, reply_markup=stops_keyboard(route_id, stops))


@router.callback_query(F.data.startswith("back:stops:"))
async def cb_back_stops(query: CallbackQuery):
    await query.answer()
    route_id = int(query.data.split(":")[2])
    stops = await db.get_stops(route_id)
    routes = await db.get_routes()
    route = next((r for r in routes if r["id"] == route_id), None)
    name = route["name"] if route else "?"
    direction = route["direction"] if route else "?"

    text = f"Маршрут {name} (направление {direction})\nВыберите остановку:"
    await query.message.edit_text(text, reply_markup=stops_keyboard(route_id, stops))


@router.callback_query(F.data.startswith("stop:"))
async def cb_stop(query: CallbackQuery):
    await query.answer()
    parts = query.data.split(":")
    stop_id = int(parts[2])
    await _show_departures(query, stop_id, count=3)


@router.callback_query(F.data.startswith("show:"))
async def cb_show(query: CallbackQuery):
    await query.answer()
    parts = query.data.split(":")
    stop_id = int(parts[1])
    count = int(parts[2])
    await _show_departures(query, stop_id, count=count)


async def _show_departures(query: CallbackQuery, stop_id: int, count: int):
    now = now_moscow()
    day_of_week = now.isoweekday()  # 1=Пн ... 7=Вс
    current_time = now.strftime("%H:%M")
    day_name = DAY_NAMES[day_of_week]

    stop_name = await db.get_stop_name(stop_id)
    route = await db.get_route_by_stop(stop_id)
    route_name = route["name"] if route else "?"
    route_id = route["id"] if route else 0

    departures = await db.get_next_departures(stop_id, day_of_week, current_time, count)

    header = f"🚌 Автобус {route_name}\n📍 {stop_name}\n📅 {day_name}\n"

    if departures:
        lines = []
        for i, t in enumerate(departures, 1):
            h, m = map(int, t.split(":"))
            dep_minutes = h * 60 + m
            now_minutes = now.hour * 60 + now.minute
            diff = dep_minutes - now_minutes
            lines.append(f"{i}. {t} (через {diff} мин)")
        text = header + "\nБлижайшие рейсы:\n" + "\n".join(lines)
    else:
        # Рейсов на сегодня нет — показать первый рейс завтра
        next_day = day_of_week % 7 + 1
        first = await db.get_first_departure(stop_id, next_day)
        if first:
            text = header + f"\nНа сегодня рейсов больше нет.\nПервый рейс завтра: {first}"
        else:
            text = header + "\nНа сегодня рейсов больше нет."

    await query.message.edit_text(
        text, reply_markup=departures_keyboard(stop_id, route_id)
    )
