# Store-hour profitability and break-even analysis

## Observed night operation

- Observed night contribution margin: **INR -714,893.05** across **29,343** orders.
- Observed order density: **8.19 orders per enabled store-hour**.
- Break-even density: **12.54 orders per enabled store-hour**.
- Gap: **4.35 additional orders per store-hour**, holding variable margin constant.

At the observed mix, the operation would need either a **INR 24.36** delivery-fee increase per night order or a directional **INR 110.74** AOV increase per night order to reach break-even. The latter assumes each extra rupee of basket value earns the supplied 22% product margin and does not change demand.

## Decision-safe interpretation

`break_even_store_hour.csv` measures **orders per store-hour**, never rider-hour; rider shift hours and utilization are not in the data. Fixed cost is allocated evenly across 00:00-03:59 only as an explicit reporting assumption. It does not imply that closing a single hour saves a quarter of the nightly store cost. The simulator must label fee, elasticity, redistribution, and cost-saving inputs as assumptions.
