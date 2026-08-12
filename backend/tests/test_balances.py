from decimal import Decimal

import pytest

from app.schemas import ShareInput
from app.services.balances import compute_shares, money, net_balances, simplify_debts


def test_equal_split_with_rounding():
    result = compute_shares(Decimal("10.00"), "equal", [1, 2, 3], [])
    assert sum(result.values()) == Decimal("10.00")
    assert result[1] == Decimal("3.34")
    assert result[2] == Decimal("3.33")
    assert result[3] == Decimal("3.33")


def test_exact_split():
    shares = [
        ShareInput(user_id=1, amount=Decimal("40.00")),
        ShareInput(user_id=2, amount=Decimal("60.00")),
    ]
    result = compute_shares(Decimal("100.00"), "exact", [], shares)
    assert result == {1: Decimal("40.00"), 2: Decimal("60.00")}


def test_exact_split_mismatch():
    shares = [ShareInput(user_id=1, amount=Decimal("40.00"))]
    with pytest.raises(ValueError):
        compute_shares(Decimal("100.00"), "exact", [], shares)


def test_shares_split():
    shares = [
        ShareInput(user_id=1, shares=Decimal("2")),
        ShareInput(user_id=2, shares=Decimal("1")),
        ShareInput(user_id=3, shares=Decimal("1")),
    ]
    result = compute_shares(Decimal("100.00"), "shares", [], shares)
    assert result[1] == Decimal("50.00")
    assert sum(result.values()) == Decimal("100.00")


def test_simplify_debts():
    nets = {
        1: money("50"),
        2: money("-30"),
        3: money("-20"),
    }
    edges = simplify_debts(nets)
    assert len(edges) == 2
    assert sum(e[2] for e in edges) == Decimal("50.00")
    assert all(e[1] == 1 for e in edges)


def test_net_balances_with_settlement():
    paid = {1: Decimal("100.00")}
    owed = {1: Decimal("50.00"), 2: Decimal("50.00")}
    s_from = {2: Decimal("50.00")}
    s_to = {1: Decimal("50.00")}
    nets = net_balances(paid, owed, s_from, s_to)
    assert nets[1] == Decimal("0.00")
    assert nets[2] == Decimal("0.00")
