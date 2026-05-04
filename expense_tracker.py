#!/usr/bin/env python3
"""
Expense Tracker — консольное приложение для управления расходами.
Автор: Ivan Petrov
"""

import json
import os
from datetime import datetime, date
from collections import deque
from dataclasses import dataclass, asdict
from typing import List, Optional


# ─────────────────────────────────────────────
#  Модель данных
# ─────────────────────────────────────────────

@dataclass
class Expense:
    """Одна запись о расходе."""
    id: int
    amount: float
    category: str
    date: str          # ISO-формат YYYY-MM-DD
    description: str = ""

    def date_obj(self) -> date:
        return datetime.strptime(self.date, "%Y-%m-%d").date()

    def __str__(self) -> str:
        desc = f" | {self.description}" if self.description else ""
        return (
            f"[{self.id:>4}] {self.date}  {self.category:<15} "
            f"{self.amount:>10.2f} руб.{desc}"
        )


# ─────────────────────────────────────────────
#  Хранилище
# ─────────────────────────────────────────────

class ExpenseStore:
    """
    Хранилище расходов.
    Основная структура — список (list) для O(1) доступа по индексу.
    История операций — deque (очередь) с ограниченной длиной для undo-лога.
    """

    DATA_FILE = "expenses.json"
    UNDO_LIMIT = 50

    def __init__(self):
        self._expenses: List[Expense] = []
        self._history: deque = deque(maxlen=self.UNDO_LIMIT)
        self._next_id: int = 1
        self.load()

    # ── CRUD ───────────────────────────────────

    def add(self, amount: float, category: str,
            expense_date: str, description: str = "") -> Expense:
        """Добавить расход, вернуть созданный объект."""
        exp = Expense(
            id=self._next_id,
            amount=amount,
            category=category.strip().lower(),
            date=expense_date,
            description=description.strip(),
        )
        self._expenses.append(exp)
        self._history.append(("add", exp.id))
        self._next_id += 1
        self.save()
        return exp

    def remove(self, expense_id: int) -> bool:
        """Удалить запись по ID. Возвращает True при успехе."""
        for i, exp in enumerate(self._expenses):
            if exp.id == expense_id:
                removed = self._expenses.pop(i)
                self._history.append(("remove", removed))
                self.save()
                return True
        return False

    def all(self) -> List[Expense]:
        return list(self._expenses)

    # ── Фильтрация ─────────────────────────────

    def by_category(self, category: str) -> List[Expense]:
        cat = category.strip().lower()
        return [e for e in self._expenses if e.category == cat]

    def by_date_range(self, from_date: date, to_date: date) -> List[Expense]:
        return [
            e for e in self._expenses
            if from_date <= e.date_obj() <= to_date
        ]

    def by_category_and_date(self, category: str,
                             from_date: date, to_date: date) -> List[Expense]:
        cat = category.strip().lower()
        return [
            e for e in self._expenses
            if e.category == cat and from_date <= e.date_obj() <= to_date
        ]

    # ── Агрегация ──────────────────────────────

    def total(self, expenses: Optional[List[Expense]] = None) -> float:
        src = expenses if expenses is not None else self._expenses
        return sum(e.amount for e in src)

    def categories(self) -> List[str]:
        return sorted({e.category for e in self._expenses})

    # ── Персистентность ────────────────────────

    def save(self) -> None:
        data = {
            "next_id": self._next_id,
            "expenses": [asdict(e) for e in self._expenses],
        }
        with open(self.DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def load(self) -> None:
        if not os.path.exists(self.DATA_FILE):
            return
        try:
            with open(self.DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._next_id = data.get("next_id", 1)
            self._expenses = [Expense(**e) for e in data.get("expenses", [])]
        except (json.JSONDecodeError, KeyError, TypeError) as exc:
            print(f"⚠  Ошибка чтения {self.DATA_FILE}: {exc}. Начинаем чисто.")
            self._expenses = []
            self._next_id = 1


# ─────────────────────────────────────────────
#  Валидация ввода
# ─────────────────────────────────────────────

def parse_amount(raw: str) -> float:
    """Распарсить сумму; выбросить ValueError при невалидном вводе."""
    raw = raw.replace(",", ".").strip()
    value = float(raw)
    if value <= 0:
        raise ValueError("Сумма должна быть положительной.")
    return round(value, 2)


def parse_date(raw: str) -> str:
    """Привести строку к формату YYYY-MM-DD; выбросить ValueError иначе."""
    raw = raw.strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(raw, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    raise ValueError(
        f"Неверный формат даты '{raw}'. Используйте YYYY-MM-DD или DD.MM.YYYY."
    )


def parse_date_arg(raw: str) -> date:
    return datetime.strptime(parse_date(raw), "%Y-%m-%d").date()


# ─────────────────────────────────────────────
#  Вспомогательный вывод
# ─────────────────────────────────────────────

SEPARATOR = "─" * 65


def print_expenses(expenses: List[Expense], title: str = "") -> None:
    if title:
        print(f"\n{title}")
    print(SEPARATOR)
    if not expenses:
        print("  (нет записей)")
    else:
        header = f"{'ID':>6}  {'Дата':<12} {'Категория':<15} {'Сумма':>12}  Описание"
        print(header)
        print(SEPARATOR)
        for exp in expenses:
            print(exp)
    print(SEPARATOR)


def print_total(expenses: List[Expense], label: str = "Итого") -> None:
    total = sum(e.amount for e in expenses)
    print(f"  {label}: {total:,.2f} руб.\n")


# ─────────────────────────────────────────────
#  Команды CLI
# ─────────────────────────────────────────────

def cmd_add(store: ExpenseStore) -> None:
    print("\n── Добавить расход ──")
    try:
        raw_amount = input("  Сумма: ").strip()
        amount = parse_amount(raw_amount)

        category = input("  Категория (еда/транспорт/...): ").strip()
        if not category:
            raise ValueError("Категория не может быть пустой.")

        raw_date = input("  Дата [Enter = сегодня]: ").strip()
        expense_date = parse_date(raw_date) if raw_date else date.today().strftime("%Y-%m-%d")

        description = input("  Описание (необязательно): ").strip()

        exp = store.add(amount, category, expense_date, description)
        print(f"\n✓ Добавлено: {exp}")
    except ValueError as e:
        print(f"\n✗ Ошибка: {e}")


def cmd_list(store: ExpenseStore) -> None:
    expenses = store.all()
    print_expenses(expenses, "Все расходы")
    print_total(expenses)


def cmd_remove(store: ExpenseStore) -> None:
    print("\n── Удалить расход ──")
    try:
        raw_id = input("  ID записи: ").strip()
        expense_id = int(raw_id)
        if expense_id <= 0:
            raise ValueError("ID должен быть положительным числом.")
        if store.remove(expense_id):
            print(f"✓ Запись #{expense_id} удалена.")
        else:
            print(f"✗ Запись с ID={expense_id} не найдена.")
    except ValueError as e:
        print(f"✗ Ошибка: {e}")


def cmd_filter(store: ExpenseStore) -> None:
    print("\n── Фильтрация ──")
    print("  1. По категории")
    print("  2. По диапазону дат")
    print("  3. По категории + диапазону дат")
    choice = input("  Выбор: ").strip()

    try:
        if choice == "1":
            cat = input("  Категория: ").strip()
            if not cat:
                raise ValueError("Введите категорию.")
            result = store.by_category(cat)
            print_expenses(result, f'Расходы | категория="{cat}"')
            print_total(result)

        elif choice == "2":
            from_d = parse_date_arg(input("  С даты (DD.MM.YYYY): "))
            to_d   = parse_date_arg(input("  По дату (DD.MM.YYYY): "))
            if from_d > to_d:
                raise ValueError("Начальная дата позже конечной.")
            result = store.by_date_range(from_d, to_d)
            print_expenses(result, f"Расходы | {from_d} — {to_d}")
            print_total(result)

        elif choice == "3":
            cat    = input("  Категория: ").strip()
            from_d = parse_date_arg(input("  С даты (DD.MM.YYYY): "))
            to_d   = parse_date_arg(input("  По дату (DD.MM.YYYY): "))
            if from_d > to_d:
                raise ValueError("Начальная дата позже конечной.")
            result = store.by_category_and_date(cat, from_d, to_d)
            print_expenses(result, f'Расходы | "{cat}" | {from_d} — {to_d}')
            print_total(result)

        else:
            print("✗ Неверный выбор.")
    except ValueError as e:
        print(f"✗ Ошибка: {e}")


def cmd_summary(store: ExpenseStore) -> None:
    print("\n── Сводка по категориям ──")
    print(SEPARATOR)
    categories = store.categories()
    if not categories:
        print("  (нет данных)")
        print(SEPARATOR)
        return
    grand = 0.0
    for cat in categories:
        exps = store.by_category(cat)
        total = store.total(exps)
        grand += total
        print(f"  {cat:<20} {total:>12,.2f} руб.  ({len(exps)} зап.)")
    print(SEPARATOR)
    print(f"  {'ВСЕГО':<20} {grand:>12,.2f} руб.\n")


def show_menu() -> None:
    print(f"\n{'═'*40}")
    print("   💰  EXPENSE TRACKER")
    print(f"{'═'*40}")
    print("  1. Добавить расход")
    print("  2. Показать все расходы")
    print("  3. Удалить расход")
    print("  4. Фильтрация")
    print("  5. Сводка по категориям")
    print("  0. Выход")
    print(f"{'─'*40}")


# ─────────────────────────────────────────────
#  Точка входа
# ─────────────────────────────────────────────

def main() -> None:
    store = ExpenseStore()
    print("Данные загружены.")

    handlers = {
        "1": cmd_add,
        "2": cmd_list,
        "3": cmd_remove,
        "4": cmd_filter,
        "5": cmd_summary,
    }

    while True:
        show_menu()
        choice = input("  Выбор: ").strip()
        if choice == "0":
            print("До свидания!")
            break
        handler = handlers.get(choice)
        if handler:
            handler(store)
        else:
            print("✗ Неверный пункт меню.")


if __name__ == "__main__":
    main()
