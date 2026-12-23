"""창고별 재고와 배송비를 고려한 주문 분할 모델."""

from dataclasses import dataclass
from random import Random
from typing import Iterator

PROFILES = ("balanced", "fragmented", "urgent")
METHODS = ("nearest", "greedy", "optimal")


@dataclass(frozen=True)
class Item:
    sku: str
    quantity: int


@dataclass(frozen=True)
class Order:
    items: tuple[Item, ...]
    deadline: int
    penalty_per_unit_day: int


@dataclass(frozen=True)
class Warehouse:
    code: str
    days: int
    base_fee: int
    unit_fee: int
    stock: dict[str, int]


@dataclass(frozen=True)
class Shipment:
    warehouse: str
    days: int
    items: tuple[Item, ...]
    shipping_cost: int
    delay_cost: int


@dataclass(frozen=True)
class Plan:
    method: str
    shipments: tuple[Shipment, ...]
    shipping_cost: int
    delay_cost: int
    total_cost: int
    parcels: int
    last_delivery_day: int
    late_units: int


def generate_order(seed: int = 42, profile: str = "balanced",
                   deadline: int | None = None) -> tuple[Order, tuple[Warehouse, ...]]:
    """같은 시드와 조건에서 같은 가상 주문과 재고를 생성한다."""
    if profile not in PROFILES:
        raise ValueError("알 수 없는 시나리오입니다.")
    if deadline is not None and (type(deadline) is not int or deadline < 1):
        raise ValueError("약속 배송일은 1 이상의 정수여야 합니다.")
    rng = Random(seed)
    count = rng.randint(5, 8)
    items = tuple(Item(f"SKU-{i + 1:02d}", rng.randint(1, 3)) for i in range(count))
    stocks: list[dict[str, int]] = [{} for _ in range(4)]
    for item in items:
        if profile == "fragmented":
            amounts = [rng.choice((0, 0, 1, 2)) for _ in stocks]
        else:
            amounts = [rng.randint(0, 5) for _ in stocks]
        shortage = item.quantity - sum(amounts)
        if shortage > 0:
            amounts[rng.randrange(len(stocks))] += shortage
        for stock, amount in zip(stocks, amounts):
            stock[item.sku] = amount
    warehouses = tuple(
        Warehouse(
            code=f"W{i + 1}",
            days=days + rng.choice((0, 0, 1)),
            base_fee=fee + rng.randint(-3, 3) * 100,
            unit_fee=unit + rng.randint(0, 5) * 10,
            stock=stocks[i],
        )
        for i, (days, fee, unit) in enumerate(
            ((1, 5200, 300), (2, 4100, 240), (3, 3300, 200), (4, 2500, 160))
        )
    )
    default_deadline = 2 if profile == "urgent" else 3
    return Order(items, deadline or default_deadline, 1600), warehouses


def _validate(order: Order, warehouses: tuple[Warehouse, ...]) -> None:
    if not warehouses or not order.items or order.deadline < 1 or order.penalty_per_unit_day < 0:
        raise ValueError("주문과 창고, 배송 조건을 확인하세요.")
    if len({w.code for w in warehouses}) != len(warehouses):
        raise ValueError("창고 코드는 중복될 수 없습니다.")
    if len({i.sku for i in order.items}) != len(order.items):
        raise ValueError("상품 코드는 중복될 수 없습니다.")
    if any(w.days < 1 or w.base_fee < 0 or w.unit_fee < 0 or
           any(type(n) is not int or n < 0 for n in w.stock.values()) for w in warehouses):
        raise ValueError("창고 조건과 재고는 유효한 음이 아닌 값이어야 합니다.")
    for item in order.items:
        if type(item.quantity) is not int or item.quantity < 1:
            raise ValueError("상품 수량은 양의 정수여야 합니다.")
        if sum(w.stock.get(item.sku, 0) for w in warehouses) < item.quantity:
            raise ValueError(f"{item.sku}의 전체 재고가 부족합니다.")


def _unit_cost(order: Order, warehouse: Warehouse) -> int:
    return warehouse.unit_fee + max(0, warehouse.days - order.deadline) * order.penalty_per_unit_day


def _plan(method: str, order: Order, warehouses: tuple[Warehouse, ...],
          allocation: tuple[tuple[int, ...], ...]) -> Plan:
    shipments = []
    for index, warehouse in enumerate(warehouses):
        items = tuple(Item(item.sku, allocation[j][index])
                      for j, item in enumerate(order.items) if allocation[j][index])
        if not items:
            continue
        units = sum(item.quantity for item in items)
        shipping = warehouse.base_fee + warehouse.unit_fee * units
        delay = max(0, warehouse.days - order.deadline) * order.penalty_per_unit_day * units
        shipments.append(Shipment(warehouse.code, warehouse.days, items, shipping, delay))
    shipping = sum(s.shipping_cost for s in shipments)
    delay = sum(s.delay_cost for s in shipments)
    return Plan(
        method, tuple(shipments), shipping, delay, shipping + delay, len(shipments),
        max(s.days for s in shipments),
        sum(sum(i.quantity for i in s.items) for s in shipments if s.days > order.deadline),
    )


def nearest(order: Order, warehouses: tuple[Warehouse, ...]) -> Plan:
    """도착이 빠른 창고부터 SKU별 재고를 배정한다."""
    _validate(order, warehouses)
    priority = sorted(range(len(warehouses)), key=lambda i: (
        warehouses[i].days, warehouses[i].base_fee + warehouses[i].unit_fee, warehouses[i].code
    ))
    allocation = []
    for item in order.items:
        row = [0] * len(warehouses)
        remaining = item.quantity
        for index in priority:
            take = min(remaining, warehouses[index].stock.get(item.sku, 0))
            row[index] = take
            remaining -= take
        allocation.append(tuple(row))
    return _plan("nearest", order, warehouses, tuple(allocation))


def greedy(order: Order, warehouses: tuple[Warehouse, ...]) -> Plan:
    """각 상품 1개를 추가할 때 발생하는 비용이 가장 작은 창고를 선택한다."""
    _validate(order, warehouses)
    opened: set[int] = set()
    allocation = []
    for item in order.items:
        row = [0] * len(warehouses)
        for _ in range(item.quantity):
            available = [i for i, w in enumerate(warehouses) if row[i] < w.stock.get(item.sku, 0)]
            index = min(available, key=lambda i: (
                _unit_cost(order, warehouses[i]) + (0 if i in opened else warehouses[i].base_fee),
                warehouses[i].days, warehouses[i].code,
            ))
            row[index] += 1
            opened.add(index)
        allocation.append(tuple(row))
    return _plan("greedy", order, warehouses, tuple(allocation))


def _distributions(quantity: int, limits: tuple[int, ...]) -> Iterator[tuple[int, ...]]:
    """수량을 창고별 재고 한도 안에서 배분하는 모든 경우를 생성한다."""
    if len(limits) == 1:
        if quantity <= limits[0]:
            yield (quantity,)
        return
    for take in range(min(quantity, limits[0]) + 1):
        for tail in _distributions(quantity - take, limits[1:]):
            yield (take,) + tail


def optimal(order: Order, warehouses: tuple[Warehouse, ...]) -> Plan:
    """열린 창고 집합을 상태로 하는 동적 계획법으로 최소 비용을 찾는다."""
    _validate(order, warehouses)
    if len(warehouses) > 12:
        raise ValueError("이 예제의 정확 최적화는 창고 12개까지 지원합니다.")
    # mask -> (누적 비용, SKU별 창고 배분)
    states: dict[int, tuple[int, tuple[tuple[int, ...], ...]]] = {0: (0, ())}
    unit_costs = tuple(_unit_cost(order, w) for w in warehouses)
    for item in order.items:
        limits = tuple(w.stock.get(item.sku, 0) for w in warehouses)
        choices = tuple(_distributions(item.quantity, limits))
        next_states: dict[int, tuple[int, tuple[tuple[int, ...], ...]]] = {}
        for mask, (cost, history) in states.items():
            for row in choices:
                new_mask, increment = mask, 0
                for index, quantity in enumerate(row):
                    if quantity:
                        increment += quantity * unit_costs[index]
                        if not mask & (1 << index):
                            increment += warehouses[index].base_fee
                        new_mask |= 1 << index
                candidate = (cost + increment, history + (row,))
                if new_mask not in next_states or candidate < next_states[new_mask]:
                    next_states[new_mask] = candidate
        states = next_states
    _, (_, allocation) = min(states.items(), key=lambda pair: (pair[1][0], pair[0].bit_count(), pair[1][1]))
    return _plan("optimal", order, warehouses, allocation)


def compare(order: Order, warehouses: tuple[Warehouse, ...]) -> tuple[Plan, ...]:
    return tuple(method(order, warehouses) for method in (nearest, greedy, optimal))
