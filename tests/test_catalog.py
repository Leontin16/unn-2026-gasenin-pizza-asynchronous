"""Тесты каталога: клавиатуры, итог, 75 комбинаций."""

from bot.catalog import DRINKS, PIZZAS, SIZES, keyboard, summary_text


def test_keyboard_contains_all_items_with_labels_and_catalog_data():
    markup = keyboard(PIZZAS)
    rows = markup["inline_keyboard"]
    assert [row[0]["callback_data"] for row in rows] == list(PIZZAS)
    assert [row[0]["text"] for row in rows] == list(PIZZAS.values())


def test_catalog_gives_75_combinations():
    assert len(PIZZAS) == 5
    assert len(SIZES) == 3
    assert len(DRINKS) == 5
    assert len(PIZZAS) * len(SIZES) * len(DRINKS) == 75


def test_summary_contains_labels_of_chosen_buttons():
    text = summary_text({"pizza": "pepperoni", "size": "large", "drink": "cola"})
    assert "Пепперони" in text
    assert "Большая" in text
    assert "Кола" in text


def test_summary_uses_label_of_none_drink():
    text = summary_text({"pizza": "margherita", "size": "small", "drink": "none"})
    assert "Без напитка" in text
