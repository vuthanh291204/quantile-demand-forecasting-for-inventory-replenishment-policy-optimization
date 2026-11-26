"""Print a hand-checkable example of the daily fixed reorder point policy.

Run: python -m src.simulation.fixed_reorder_demo
All quantities are invented to verify the policy, not calibrated M5 settings.
"""

from src.simulation.inventory import simulate_inventory
from src.simulation.policies import FixedReorderPolicy


def main() -> None:
    demand = [3, 4, 2, 7, 3]
    policy = FixedReorderPolicy(reorder_point=4, order_quantity=6)
    result = simulate_inventory(
        demand, initial_stock=7, lead_time_days=2, policy=policy,
    )
    daily = result.daily
    print("Synthetic example: all quantities and parameters are illustrative assumptions.")
    print("Policy: daily review, r=4, Q=6; initial stock=7, L=2, no initial orders.")
    print("Order one Q if inventory position <= r; position includes pending orders.")
    print(daily.to_string(index=False))
    print(
        f"Demand={daily['demand'].sum()}, fulfilled={daily['fulfilled'].sum()}, "
        f"lost sales={daily['lost_sales'].sum()}, ending stock={daily['closing_stock'].iloc[-1]}"
    )
    print(f"Orders by day: {daily['order_placed'].tolist()}")
    print(f"Pending orders (arrival day -> quantity): {result.pending_orders}")


if __name__ == "__main__":
    main()
