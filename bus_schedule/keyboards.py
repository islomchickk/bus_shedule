from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def routes_keyboard(routes: list[dict]) -> InlineKeyboardMarkup:
    buttons = []
    for r in routes:
        label = f"🚌 {r['name']} ({r['description']})"
        buttons.append(
            [InlineKeyboardButton(text=label, callback_data=f"route:{r['id']}")]
        )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def stops_keyboard(route_id: int, stops: list[dict]) -> InlineKeyboardMarkup:
    buttons = []
    for s in stops:
        label = f"{s['position']}. {s['name']}"
        buttons.append(
            [
                InlineKeyboardButton(
                    text=label, callback_data=f"stop:{route_id}:{s['id']}"
                )
            ]
        )
    buttons.append(
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="back:routes")]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def departures_keyboard(stop_id: int, route_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="5 рейсов", callback_data=f"show:{stop_id}:5"
                ),
                InlineKeyboardButton(
                    text="10 рейсов", callback_data=f"show:{stop_id}:10"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ Назад",
                    callback_data=f"back:stops:{route_id}",
                )
            ],
        ]
    )
