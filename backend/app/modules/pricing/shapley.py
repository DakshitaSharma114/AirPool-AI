"""Shapley values: each player's average added cost over every order of joining.

This file knows nothing about cabs or maps. It only needs a cost function, which makes it
easy to test with simple made-up games.
"""
from collections.abc import Callable, Hashable, Sequence
from fractions import Fraction
from itertools import permutations
from math import factorial

MAX_PLAYERS = 6  # 6! = 720 orders; the product limit is 4 riders
CostFn = Callable[[frozenset], int]


def shapley_values(players: Sequence[Hashable], cost: CostFn) -> dict[Hashable, Fraction]:
    """Return each player's exact share. The shares always add up to cost(all players)."""
    if len(players) > MAX_PLAYERS:
        raise ValueError(f"at most {MAX_PLAYERS} players are supported")
    if len(set(players)) != len(players):
        raise ValueError("players must be unique")

    cache: dict[frozenset, int] = {frozenset(): 0}

    def cost_of(group: frozenset) -> int:
        if group not in cache:
            cache[group] = cost(group)
        return cache[group]

    totals = {p: Fraction(0) for p in players}
    for order in permutations(players):
        joined: frozenset = frozenset()
        for player in order:
            bigger = joined | {player}
            totals[player] += cost_of(bigger) - cost_of(joined)
            joined = bigger
    orders = factorial(len(players))
    return {p: totals[p] / orders for p in players}
