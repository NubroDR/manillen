"""Divide the players of a playday over tables of four (Fase 8).

Goal, compared lexicographically (lower is better):

1. the highest number of earlier games together of any two table-mates;
2. how many table-mate pairs reach that number;
3. how often the players at a table with a reserve already sat at one
   (so reserve tables rotate fairly);
4. the sum of squared counts over all table-mate pairs (spreads repeats).

Pairs with a reserve never count. Every table has at most one reserve.

Search: from several shuffled starting tables, swap two players of different
tables while that improves the goal (local search). A swap only changes the
pairs of the two players involved, so its effect is computed incrementally on
player numbers instead of names. The starting shuffles use a private
``random.Random`` seeded from the players, so the same players and history
always give the same proposals.
"""

import hashlib
import itertools as it
import random
from collections import Counter

from manillen_core.reference_helpers import is_reserve_reference

TABLE_SIZE = 4


class AllocationError(ValueError):
    """No valid division exists for these players (shown to the user)."""


def check_player_count(players):
    """Raise when reserves cannot be spread with at most one per table."""
    real = [p for p in players if not is_reserve_reference(p)]
    reserves = len(players) - len(real)
    tables = len(players) // TABLE_SIZE
    if len(players) % TABLE_SIZE:
        raise AllocationError("Het aantal plaatsen moet een veelvoud van 4 zijn.")
    if reserves > tables:
        raise AllocationError(
            f"Met {len(real)} speler{'s' if len(real) != 1 else ''} is er per tafel "
            "meer dan één reserve nodig. Kies 3, 4 of minstens 6 spelers."
        )


class _Search:
    """Local search on player numbers with incrementally kept goal values."""

    def __init__(self, players, pair_counts, reserve_load):
        self.players = players
        n = len(players)
        self.reserve = [is_reserve_reference(p) for p in players]
        self.load = [0 if self.reserve[i] else reserve_load.get(p, 0) for i, p in enumerate(players)]
        # Count matrix; pairs with a reserve are marked with None (never counted).
        self.count = [[0] * n for _ in range(n)]
        for i, a in enumerate(players):
            for j, b in enumerate(players):
                if i == j:
                    continue
                if self.reserve[i] or self.reserve[j]:
                    self.count[i][j] = None
                else:
                    self.count[i][j] = pair_counts.get((a, b) if a < b else (b, a), 0)

    def _start(self, tables):
        self.tables = tables
        self.histogram = Counter()
        self.squares = 0
        self.reserve_cost = 0
        for table in tables:
            for a, b in it.combinations(table, 2):
                c = self.count[a][b]
                if c is not None:
                    self.histogram[c] += 1
                    self.squares += c * c
            if any(self.reserve[p] for p in table):
                self.reserve_cost += sum(self.load[p] for p in table)

    def goal(self):
        highest = max(self.histogram) if self.histogram else 0
        return (highest, self.histogram[highest] if self.histogram else 0, self.reserve_cost, self.squares)

    def _delta(self, x, y, rest_x, rest_y):
        """Pair-count changes when x (with rest_x) and y (with rest_y) trade places."""
        removed, added = [], []
        cx, cy = self.count[x], self.count[y]
        for p in rest_x:
            if cx[p] is not None:
                removed.append(cx[p])
            if cy[p] is not None:
                added.append(cy[p])
        for p in rest_y:
            if cy[p] is not None:
                removed.append(cy[p])
            if cx[p] is not None:
                added.append(cx[p])
        return removed, added

    def _apply(self, removed, added):
        histogram = self.histogram
        for c in removed:
            histogram[c] -= 1
            if not histogram[c]:
                del histogram[c]
            self.squares -= c * c
        for c in added:
            histogram[c] += 1
            self.squares += c * c

    def improve(self):
        current = self.goal()
        tables = self.tables
        reserve, load = self.reserve, self.load
        improved = True
        while improved:
            improved = False
            for ta, tb in it.combinations(range(len(tables)), 2):
                table_a, table_b = tables[ta], tables[tb]
                for ia in range(TABLE_SIZE):
                    for ib in range(TABLE_SIZE):
                        x, y = table_a[ia], table_b[ib]
                        if reserve[x] and reserve[y]:
                            continue
                        rest_a = [p for i, p in enumerate(table_a) if i != ia]
                        rest_b = [p for i, p in enumerate(table_b) if i != ib]
                        a_has = any(reserve[p] for p in rest_a)
                        b_has = any(reserve[p] for p in rest_b)
                        if (reserve[x] and b_has) or (reserve[y] and a_has):
                            continue
                        # Reserve cost before/after for these two tables.
                        before = (
                            (sum(load[p] for p in table_a) if a_has or reserve[x] else 0)
                            + (sum(load[p] for p in table_b) if b_has or reserve[y] else 0)
                        )
                        load_rest_a = sum(load[p] for p in rest_a)
                        load_rest_b = sum(load[p] for p in rest_b)
                        after = (
                            (load_rest_a + load[y] if a_has or reserve[y] else 0)
                            + (load_rest_b + load[x] if b_has or reserve[x] else 0)
                        )
                        removed, added = self._delta(x, y, rest_a, rest_b)
                        self._apply(removed, added)
                        self.reserve_cost += after - before
                        candidate = self.goal()
                        if candidate < current:
                            current = candidate
                            table_a[ia], table_b[ib] = y, x
                            improved = True
                        else:
                            self._apply(added, removed)
                            self.reserve_cost -= after - before
        return current


def _starting_tables(search, rng):
    """Shuffled tables (player numbers) with every reserve at a different table."""
    n = len(search.players)
    reserves = [i for i in range(n) if search.reserve[i]]
    real = [i for i in range(n) if not search.reserve[i]]
    rng.shuffle(real)
    tables = [[] for _ in range(n // TABLE_SIZE)]
    order = list(range(len(tables)))
    rng.shuffle(order)
    for reserve, index in zip(reserves, order):
        tables[index].append(reserve)
    for table in tables:
        while len(table) < TABLE_SIZE:
            table.append(real.pop())
    return tables


def allocate_tables(players, pair_counts, reserve_load=None, max_configs=5, restarts=24):
    """Return up to ``max_configs`` divisions as ``(goal, tables)``, best first.

    ``players`` includes the reserve labels; ``pair_counts`` maps sorted name
    pairs to how often they sat together; ``reserve_load`` maps names to how
    often they sat at a table with a reserve.
    """
    players = sorted(players)
    check_player_count(players)
    if not players:
        return []
    seed = int(hashlib.sha256("|".join(players).encode("utf-8")).hexdigest()[:16], 16)
    rng = random.Random(seed)
    search = _Search(players, pair_counts, reserve_load or {})
    found = {}
    for _ in range(restarts):
        search._start(_starting_tables(search, rng))
        goal = search.improve()
        tables = tuple(sorted(tuple(sorted(players[p] for p in table)) for table in search.tables))
        if tables not in found or goal < found[tables]:
            found[tables] = goal
    ranked = sorted(found.items(), key=lambda item: (item[1], item[0]))
    return [(goal, [list(table) for table in tables]) for tables, goal in ranked[:max_configs]]


def goal_of(tables, pair_counts, reserve_load=None):
    """The goal tuple of a given division (for comparisons and tests)."""
    players = [p for table in tables for p in table]
    search = _Search(players, pair_counts, reserve_load or {})
    index = {p: i for i, p in enumerate(players)}
    search._start([[index[p] for p in table] for table in tables])
    return search.goal()


def reserve_load_from_history(records):
    """How often each player sat at a table with a reserve, from history rows."""
    load = Counter()
    for record in records:
        names = record["Players"]
        if any(is_reserve_reference(name) for name in names):
            for name in names:
                if name and not is_reserve_reference(name):
                    load[name] += 1
    return dict(load)
