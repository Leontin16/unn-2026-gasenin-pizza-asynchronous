"""Каталог заказа: пиццы, размеры, напитки и тексты шагов."""

PIZZAS = {
    "margherita": "Маргарита",
    "pepperoni": "Пепперони",
    "four_cheese": "Четыре сыра",
    "hawaiian": "Гавайская",
    "napoletano": "Наполетана",
}
SIZES = {
    "small": "Маленькая",
    "medium": "Средняя",
    "large": "Большая",
}
DRINKS = {
    "juice": "Сок",
    "mors": "Морс",
    "tea": "Чай",
    "cola": "Кола",
    "none": "Без напитка",
}

PIZZA_MENU_TEXT = "Выберите пиццу:"
SIZE_MENU_TEXT = "Теперь выберите размер:"
DRINK_MENU_TEXT = "Выберите напиток:"
UNKNOWN_BUTTON_TEXT = "Не понял кнопку. Нажмите /start, чтобы собрать заказ заново."
UNKNOWN_TEXT_HINT = "Я понимаю только команду /start — она открывает меню пиццы."


def keyboard(options):
    """Инлайн-клавиатура: подписи кнопок — конечные названия, callback_data — из каталога."""
    return {
        "inline_keyboard": [
            [{"text": label, "callback_data": code}] for code, label in options.items()
        ]
    }


def summary_text(order):
    """Итог словами с кнопок; для напитка none — подпись этой кнопки."""
    parts = [PIZZAS[order["pizza"]], SIZES[order["size"]], DRINKS[order["drink"]]]
    return "Ваш заказ: " + ", ".join(parts) + ". Спасибо!"
