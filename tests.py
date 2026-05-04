"""
Тесты для Expense Tracker.
Запуск: python -m pytest tests.py -v
"""

import json
import os
import tempfile
import pytest
from datetime import date
from unittest.mock import patch

# Импортируем модули приложения
from expense_tracker import (
    Expense,
    ExpenseStore,
    parse_amount,
    parse_date,
    parse_date_arg,
)


# ─────────────────────────────────────────────
#  Фикстуры
# ─────────────────────────────────────────────

@pytest.fixture
def tmp_store(tmp_path, monkeypatch):
    """ExpenseStore, хранящий данные во временной директории."""
    monkeypatch.chdir(tmp_path)
    return ExpenseStore()


# ─────────────────────────────────────────────
#  parse_amount
# ─────────────────────────────────────────────

class TestParseAmount:
    def test_positive_integer(self):
        assert parse_amount("100") == 100.0

    def test_positive_float(self):
        assert parse_amount("99.99") == 99.99

    def test_comma_separator(self):
        assert parse_amount("1,50") == 1.50

    def test_leading_trailing_spaces(self):
        assert parse_amount("  250  ") == 250.0

    # негативные
    def test_zero_raises(self):
        with pytest.raises(ValueError):
            parse_amount("0")

    def test_negative_raises(self):
        with pytest.raises(ValueError):
            parse_amount("-50")

    def test_text_raises(self):
        with pytest.raises(ValueError):
            parse_amount("abc")

    def test_empty_raises(self):
        with pytest.raises(ValueError):
            parse_amount("")

    # граничные
    def test_very_small_positive(self):
        assert parse_amount("0.01") == 0.01

    def test_very_large(self):
        assert parse_amount("999999999") == 999999999.0


# ─────────────────────────────────────────────
#  parse_date
# ─────────────────────────────────────────────

class TestParseDate:
    def test_iso_format(self):
        assert parse_date("2024-03-15") == "2024-03-15"

    def test_dot_format(self):
        assert parse_date("15.03.2024") == "2024-03-15"

    def test_slash_format(self):
        assert parse_date("15/03/2024") == "2024-03-15"

    def test_spaces_stripped(self):
        assert parse_date("  2024-01-01  ") == "2024-01-01"

    # негативные
    def test_invalid_month(self):
        with pytest.raises(ValueError):
            parse_date("2024-13-01")

    def test_invalid_day(self):
        with pytest.raises(ValueError):
            parse_date("2024-02-30")

    def test_wrong_format(self):
        with pytest.raises(ValueError):
            parse_date("03-15-2024")

    def test_text_raises(self):
        with pytest.raises(ValueError):
            parse_date("today")

    # граничные
    def test_leap_day(self):
        assert parse_date("2024-02-29") == "2024-02-29"

    def test_non_leap_day_raises(self):
        with pytest.raises(ValueError):
            parse_date("2023-02-29")


# ─────────────────────────────────────────────
#  ExpenseStore — add / all
# ─────────────────────────────────────────────

class TestAddAndAll:
    def test_add_returns_expense(self, tmp_store):
        exp = tmp_store.add(100.0, "еда", "2024-01-10")
        assert isinstance(exp, Expense)
        assert exp.amount == 100.0
        assert exp.category == "еда"
        assert exp.date == "2024-01-10"

    def test_ids_increment(self, tmp_store):
        e1 = tmp_store.add(50, "транспорт", "2024-01-01")
        e2 = tmp_store.add(80, "еда", "2024-01-02")
        assert e2.id == e1.id + 1

    def test_all_returns_all(self, tmp_store):
        tmp_store.add(10, "кафе", "2024-01-01")
        tmp_store.add(20, "такси", "2024-01-02")
        assert len(tmp_store.all()) == 2

    def test_category_lowercased(self, tmp_store):
        exp = tmp_store.add(30, "ЕДА", "2024-01-01")
        assert exp.category == "еда"

    def test_description_optional(self, tmp_store):
        exp = tmp_store.add(10, "прочее", "2024-01-01")
        assert exp.description == ""

    def test_empty_store(self, tmp_store):
        assert tmp_store.all() == []


# ─────────────────────────────────────────────
#  ExpenseStore — remove
# ─────────────────────────────────────────────

class TestRemove:
    def test_remove_existing(self, tmp_store):
        exp = tmp_store.add(100, "еда", "2024-01-01")
        assert tmp_store.remove(exp.id) is True
        assert tmp_store.all() == []

    def test_remove_non_existing(self, tmp_store):
        assert tmp_store.remove(999) is False

    def test_remove_one_of_many(self, tmp_store):
        e1 = tmp_store.add(10, "еда", "2024-01-01")
        e2 = tmp_store.add(20, "такси", "2024-01-02")
        tmp_store.remove(e1.id)
        remaining = tmp_store.all()
        assert len(remaining) == 1
        assert remaining[0].id == e2.id

    def test_double_remove_returns_false(self, tmp_store):
        exp = tmp_store.add(50, "еда", "2024-01-01")
        tmp_store.remove(exp.id)
        assert tmp_store.remove(exp.id) is False


# ─────────────────────────────────────────────
#  Фильтрация
# ─────────────────────────────────────────────

class TestFilters:
    @pytest.fixture(autouse=True)
    def populate(self, tmp_store):
        self.store = tmp_store
        tmp_store.add(100, "еда", "2024-01-05")
        tmp_store.add(200, "такси", "2024-01-10")
        tmp_store.add(50,  "еда",  "2024-02-01")
        tmp_store.add(300, "кафе", "2024-02-15")

    def test_by_category_found(self):
        result = self.store.by_category("еда")
        assert len(result) == 2
        assert all(e.category == "еда" for e in result)

    def test_by_category_case_insensitive(self):
        result = self.store.by_category("ЕДА")
        assert len(result) == 2

    def test_by_category_not_found(self):
        assert self.store.by_category("авиабилеты") == []

    def test_by_date_range(self):
        result = self.store.by_date_range(date(2024, 1, 1), date(2024, 1, 31))
        assert len(result) == 2

    def test_by_date_range_inclusive(self):
        result = self.store.by_date_range(date(2024, 1, 5), date(2024, 1, 5))
        assert len(result) == 1
        assert result[0].category == "еда"

    def test_by_category_and_date(self):
        result = self.store.by_category_and_date(
            "еда", date(2024, 1, 1), date(2024, 1, 31)
        )
        assert len(result) == 1
        assert result[0].amount == 100

    def test_date_range_inverted_returns_empty(self):
        result = self.store.by_date_range(date(2024, 12, 31), date(2024, 1, 1))
        assert result == []

    def test_total(self):
        all_exp = self.store.all()
        assert self.store.total(all_exp) == pytest.approx(650.0)

    def test_total_by_category(self):
        food = self.store.by_category("еда")
        assert self.store.total(food) == pytest.approx(150.0)

    def test_total_empty(self):
        assert self.store.total([]) == 0.0


# ─────────────────────────────────────────────
#  Персистентность JSON
# ─────────────────────────────────────────────

class TestPersistence:
    def test_save_and_reload(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        s1 = ExpenseStore()
        s1.add(123.45, "еда", "2024-06-01", "обед")
        s1.add(67.00, "такси", "2024-06-02")

        s2 = ExpenseStore()
        assert len(s2.all()) == 2
        assert s2.all()[0].amount == 123.45
        assert s2.all()[0].description == "обед"

    def test_ids_continue_after_reload(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        s1 = ExpenseStore()
        e = s1.add(10, "еда", "2024-01-01")

        s2 = ExpenseStore()
        new_e = s2.add(20, "такси", "2024-01-02")
        assert new_e.id == e.id + 1

    def test_json_file_created(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        s = ExpenseStore()
        s.add(1, "прочее", "2024-01-01")
        assert (tmp_path / "expenses.json").exists()

    def test_corrupt_json_handled(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        (tmp_path / "expenses.json").write_text("NOT JSON")
        s = ExpenseStore()          # не должен упасть
        assert s.all() == []

    def test_empty_file_creates_fresh_store(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        s = ExpenseStore()
        assert s.all() == []


# ─────────────────────────────────────────────
#  Expense.__str__
# ─────────────────────────────────────────────

class TestExpenseStr:
    def test_str_contains_date_and_amount(self):
        e = Expense(1, 100.0, "еда", "2024-01-01")
        s = str(e)
        assert "2024-01-01" in s
        assert "100.00" in s

    def test_str_contains_description(self):
        e = Expense(2, 50.0, "кафе", "2024-01-02", description="латте")
        assert "латте" in str(e)

    def test_str_no_description(self):
        e = Expense(3, 50.0, "кафе", "2024-01-03")
        assert "латте" not in str(e)
