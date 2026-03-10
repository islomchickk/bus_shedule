from typing import List, Optional

import aiosqlite
from config import DB_PATH

CREATE_TABLES = """
CREATE TABLE IF NOT EXISTS routes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    direction TEXT NOT NULL,
    description TEXT,
    url TEXT NOT NULL,
    UNIQUE(name, direction)
);

CREATE TABLE IF NOT EXISTS stops (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    route_id INTEGER NOT NULL REFERENCES routes(id),
    position INTEGER NOT NULL,
    name TEXT NOT NULL,
    UNIQUE(route_id, position)
);

CREATE TABLE IF NOT EXISTS departures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    stop_id INTEGER NOT NULL REFERENCES stops(id),
    day_of_week INTEGER NOT NULL,
    time TEXT NOT NULL,
    UNIQUE(stop_id, day_of_week, time)
);
"""


async def get_db() -> aiosqlite.Connection:
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA foreign_keys = ON")
    return db


async def init_db():
    db = await get_db()
    try:
        await db.executescript(CREATE_TABLES)
        await db.commit()
    finally:
        await db.close()


async def upsert_route(name: str, direction: str, description: str, url: str) -> int:
    db = await get_db()
    try:
        await db.execute(
            "INSERT OR IGNORE INTO routes (name, direction, description, url) "
            "VALUES (?, ?, ?, ?)",
            (name, direction, description, url),
        )
        await db.commit()
        cursor = await db.execute(
            "SELECT id FROM routes WHERE name = ? AND direction = ?",
            (name, direction),
        )
        row = await cursor.fetchone()
        return row["id"]
    finally:
        await db.close()


async def clear_route_data(route_id: int):
    """Удаляет остановки и расписание маршрута перед обновлением."""
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT id FROM stops WHERE route_id = ?", (route_id,)
        )
        stop_ids = [row["id"] for row in await cursor.fetchall()]
        if stop_ids:
            placeholders = ",".join("?" * len(stop_ids))
            await db.execute(
                f"DELETE FROM departures WHERE stop_id IN ({placeholders})",
                stop_ids,
            )
        await db.execute("DELETE FROM stops WHERE route_id = ?", (route_id,))
        await db.commit()
    finally:
        await db.close()


async def insert_stop(route_id: int, position: int, name: str) -> int:
    db = await get_db()
    try:
        cursor = await db.execute(
            "INSERT INTO stops (route_id, position, name) VALUES (?, ?, ?)",
            (route_id, position, name),
        )
        await db.commit()
        return cursor.lastrowid
    finally:
        await db.close()


async def insert_departures(stop_id: int, day_of_week: int, times: List[str]):
    db = await get_db()
    try:
        await db.executemany(
            "INSERT OR IGNORE INTO departures (stop_id, day_of_week, time) "
            "VALUES (?, ?, ?)",
            [(stop_id, day_of_week, t) for t in times],
        )
        await db.commit()
    finally:
        await db.close()


async def get_routes() -> List[dict]:
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT id, name, direction, description, url FROM routes ORDER BY name, direction"
        )
        return [dict(row) for row in await cursor.fetchall()]
    finally:
        await db.close()


async def get_stops(route_id: int) -> List[dict]:
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT id, position, name FROM stops WHERE route_id = ? ORDER BY position",
            (route_id,),
        )
        return [dict(row) for row in await cursor.fetchall()]
    finally:
        await db.close()


async def get_next_departures(
    stop_id: int, day_of_week: int, current_time: str, count: int = 3
) -> List[str]:
    """Возвращает count ближайших рейсов от current_time (HH:MM)."""
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT time FROM departures "
            "WHERE stop_id = ? AND day_of_week = ? AND time > ? "
            "ORDER BY time LIMIT ?",
            (stop_id, day_of_week, current_time, count),
        )
        return [row["time"] for row in await cursor.fetchall()]
    finally:
        await db.close()


async def get_first_departure(stop_id: int, day_of_week: int) -> Optional[str]:
    """Первый рейс дня."""
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT time FROM departures "
            "WHERE stop_id = ? AND day_of_week = ? "
            "ORDER BY time LIMIT 1",
            (stop_id, day_of_week),
        )
        row = await cursor.fetchone()
        return row["time"] if row else None
    finally:
        await db.close()


async def get_stop_name(stop_id: int) -> Optional[str]:
    db = await get_db()
    try:
        cursor = await db.execute("SELECT name FROM stops WHERE id = ?", (stop_id,))
        row = await cursor.fetchone()
        return row["name"] if row else None
    finally:
        await db.close()


async def get_route_by_stop(stop_id: int) -> Optional[dict]:
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT r.id, r.name, r.direction, r.description "
            "FROM routes r JOIN stops s ON s.route_id = r.id "
            "WHERE s.id = ?",
            (stop_id,),
        )
        row = await cursor.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()
