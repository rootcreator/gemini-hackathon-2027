# Demo scenarios (scripted for the 1–2 min video)

## Scenario A — Delivery operation

Prompt:
> A delivery business has 5 drivers, 3 vehicles and 40 deliveries per day.
> Each delivery takes about 30 minutes. Vehicles operate 8 hours.

Run baseline → scenario with `vehicle.capacity = 1` (or demand +20% via a
shorter interval) → compare completed deliveries, waiting time, utilization.

## Scenario B — Clinic capacity

Prompt:
> A clinic has 4 consultation rooms. Patients arrive every 10 minutes.
> Each consultation takes between 10 and 25 minutes, average 15.

Run baseline → scenario with arrival interval reduced (higher demand) →
compare queue length, waiting time, room utilization.

## Scenario C — Energy supply

Prompt:
> A microgrid has two solar sources and a battery. Demand is constant at
> 10 kW from 8am to 6pm. Source A provides 6 kW, source B provides 4 kW,
> battery capacity 20 kWh.

(Note: energy demo may use stock_flow rules — if the MVP engine can't
execute it, demonstrate with the discrete-event approximation and note the
assumption. Do NOT fake results.)

## Voice + gesture beat

Point at the `vehicle` node (gesture), say "reduce its capacity to 1",
confirm the proposed patch, rerun, show the comparison chart.
