import itertools
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from parcelsplit.model import Item, Order, Warehouse, compare, generate_order, greedy, optimal
from parcelsplit.report import benchmark, write_demo


class ModelTests(unittest.TestCase):
    def test_seed_is_repeatable(self):
        self.assertEqual(generate_order(42, "fragmented"), generate_order(42, "fragmented"))
        self.assertNotEqual(generate_order(42), generate_order(43))

    def test_all_plans_respect_stock_and_costs(self):
        for seed in range(10):
            for profile in ("balanced", "fragmented", "urgent"):
                order, warehouses = generate_order(seed, profile)
                by_code = {w.code: w for w in warehouses}
                plans = compare(order, warehouses)
                for plan in plans:
                    delivered = {item.sku: 0 for item in order.items}
                    self.assertEqual(plan.parcels, len(plan.shipments))
                    self.assertEqual(len({s.warehouse for s in plan.shipments}), plan.parcels)
                    for shipment in plan.shipments:
                        warehouse = by_code[shipment.warehouse]
                        units = 0
                        for item in shipment.items:
                            self.assertLessEqual(item.quantity, warehouse.stock[item.sku])
                            delivered[item.sku] += item.quantity
                            units += item.quantity
                        self.assertEqual(shipment.shipping_cost, warehouse.base_fee + warehouse.unit_fee * units)
                        self.assertEqual(shipment.delay_cost,
                                         max(0, warehouse.days - order.deadline) * order.penalty_per_unit_day * units)
                    self.assertEqual(delivered, {i.sku: i.quantity for i in order.items})
                    self.assertEqual(plan.total_cost, plan.shipping_cost + plan.delay_cost)
                    self.assertLessEqual(plans[-1].total_cost, plan.total_cost)

    def test_exact_matches_independent_exhaustive_search(self):
        order = Order((Item("A", 2), Item("B", 2)), deadline=2, penalty_per_unit_day=7)
        warehouses = (
            Warehouse("X", 1, 10, 3, {"A": 2, "B": 1}),
            Warehouse("Y", 3, 5, 2, {"A": 1, "B": 2}),
            Warehouse("Z", 2, 8, 1, {"A": 2, "B": 2}),
        )
        units = ["A", "A", "B", "B"]
        costs = []
        for assignment in itertools.product(range(3), repeat=len(units)):
            used = {(index, sku): 0 for index in range(3) for sku in ("A", "B")}
            for index, sku in zip(assignment, units):
                used[index, sku] += 1
            if any(n > warehouses[index].stock[sku] for (index, sku), n in used.items()):
                continue
            fixed = sum(warehouses[index].base_fee for index in set(assignment))
            variable = sum(warehouses[index].unit_fee +
                           max(0, warehouses[index].days - order.deadline) * order.penalty_per_unit_day
                           for index in assignment)
            costs.append(fixed + variable)
        self.assertEqual(optimal(order, warehouses).total_cost, min(costs))

    def test_greedy_can_miss_global_optimum(self):
        order = Order((Item("A", 3),), deadline=2, penalty_per_unit_day=0)
        warehouses = (
            Warehouse("X", 1, 10, 0, {"A": 3}),
            Warehouse("Y", 1, 6, 2, {"A": 3}),
        )
        self.assertEqual(greedy(order, warehouses).total_cost, 12)
        self.assertEqual(optimal(order, warehouses).total_cost, 10)

    def test_delay_cost_and_shortage(self):
        order = Order((Item("A", 2),), deadline=2, penalty_per_unit_day=100)
        warehouse = Warehouse("X", 5, 100, 10, {"A": 2})
        plan = optimal(order, (warehouse,))
        self.assertEqual((plan.shipping_cost, plan.delay_cost, plan.total_cost), (120, 600, 720))
        self.assertEqual(plan.late_units, 2)
        with self.assertRaises(ValueError):
            optimal(order, (Warehouse("X", 1, 0, 0, {"A": 1}),))

    def test_benchmark_and_demo_are_reproducible(self):
        rows, summary = benchmark(2, 100)
        self.assertEqual(len(rows), 18)
        self.assertEqual(len(summary), 9)
        self.assertTrue(all(row["gap_cost"] >= 0 for row in rows))
        self.assertTrue(all(row["gap_cost"] == 0 for row in rows if row["method"] == "optimal"))
        with TemporaryDirectory() as directory:
            path = Path(directory) / "demo.js"
            write_demo(path, 1)
            first = path.read_text(encoding="utf-8")
            write_demo(path, 1)
            self.assertEqual(first, path.read_text(encoding="utf-8"))
            self.assertIn('"balanced:42:1"', first)


if __name__ == "__main__":
    unittest.main()
