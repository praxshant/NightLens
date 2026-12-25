# Night-launch decision: exploratory store-level DiD

## Observed operating result

Post-launch night contribution margin, after variable costs, refund-margin reversal, and every enabled store-night fixed cost, was **INR -714,893.05** across **29,343** night orders. Under the stated decision rule, night delivery was **not viable in observed window** in this observed window.

## Quasi-experimental context

The store-week DiD estimates the `night-enabled store x post-launch` difference in all-day fully loaded contribution margin with store and calendar-week fixed effects.

- Estimated difference: **INR -4,979.60 per store-week**.
- Store-clustered 95% CI: **INR -6,879.16 to INR -3,080.04**; p=2.78e-07.
- Rademacher wild-cluster bootstrap p-value (499 draws): **0.002**.

This is exploratory rather than definitive causal proof: stores were not randomized, there are only 28 store clusters, demand may redistribute between nearby stores, and Dussehra/Diwali occur in the short observation window. `launch_event_contrast.csv` provides the transparent weekly contrast for visual inspection; do not use it to assert parallel trends mechanically.
