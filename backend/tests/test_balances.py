from decimal import Decimal

import pytest

from app.services.balances import compute_participant_owes, money, net_friend_balances


def test_person_item_and_equal_item_with_tax():
    # Juice $5 → User A; Main $30 shared by A,B,C; Tax $6 shared by all
    owes = compute_participant_owes(
        [1, 2, 3],
        [
            {"amount": Decimal("5.00"), "split": "person", "assigned_user_id": 1},
            {"amount": Decimal("30.00"), "split": "equal"},
        ],
        Decimal("6.00"),
    )
    assert owes[1] == Decimal("17.00")  # 5 + 10 + 2
    assert owes[2] == Decimal("12.00")  # 0 + 10 + 2
    assert owes[3] == Decimal("12.00")
    assert sum(owes.values()) == Decimal("41.00")


def test_equal_rounding():
    owes = compute_participant_owes(
        [1, 2, 3],
        [{"amount": Decimal("10.00"), "split": "equal"}],
        Decimal("0"),
    )
    assert sum(owes.values()) == Decimal("10.00")


def test_net_settlement_clears_debt():
    expense_edges = [(2, 1, Decimal("50.00"))]  # 2 owes 1
    settlements = [(2, 1, Decimal("50.00"))]  # 2 pays 1
    nets = net_friend_balances(expense_edges, settlements)
    assert nets == {}


def test_net_partial_settlement():
    expense_edges = [(2, 1, Decimal("50.00"))]
    settlements = [(2, 1, Decimal("20.00"))]
    nets = net_friend_balances(expense_edges, settlements)
    assert nets[(2, 1)] == Decimal("30.00")
