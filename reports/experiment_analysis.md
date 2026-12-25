# Free-delivery experiment: intention-to-treat analysis

## Population and gates

- Full randomized population: **42,000** assigned customers (21,098 free-delivery / 20,902 control); exact 50/50 sample-ratio p=0.341.
- Capacity-aligned eligible population: **26,044** customers (13,190 free-delivery / 12,854 control); exact 50/50 sample-ratio p=0.0379.
- Investigating the eligible ratio flag: city-specific treated/control counts and exact p-values are Bengaluru: 4,510 treated / 4,360 control (p=0.114); Gurugram: 2,339 treated / 2,323 control (p=0.826); Hyderabad: 2,316 treated / 2,311 control (p=0.953); Mumbai: 4,025 treated / 3,860 control (p=0.065). No city-specific test is below .05, and treatment assignment is not associated with city in this cohort (4x2 chi-square p=0.634). The modest aggregate 50/50 imbalance remains a reason to verify assignment and eligibility records, not evidence by itself that randomization failed.
- **37.8%** of observed night orders came from customers outside the pre-period eligibility proxy. Eligibility is a pre-specified analytic lens, not proof of actual night-store access.
- Baseline eligible covariates with |SMD| > 0.03: **0**. Diagnostics do not justify dropping ITT customers.

## Contribution-margin ITT

Zero-order customers remain in the denominator. The standardized HC2 model adjusts for pre-period contribution and city fixed effects. The eligible estimate is the primary capacity-aligned result. In the all-assigned outcome, fixed night-store cost is allocated only where a pre-launch eligible home store is observed, so that figure is a partial-allocation sensitivity—not fully loaded contribution for every randomized customer.

| Population | Adjusted HC2 ITT, INR/customer | 95% CI | p-value | Interpretation |
|---|---:|---:|---:|---|
| Eligible pre-launch home store | -9.31 | -16.28 to -2.33 | 0.0089 | Capacity-aligned primary |
| All 42,000 assigned | -7.45 | -12.74 to -2.16 | 0.0058 | Partial fixed-cost allocation sensitivity |

## Mandatory demand and value metrics: all assigned customers

- **Night orders/customer:** effect **0.0966** (95% CI 0.0670 to 0.1262; p=1.66e-10).
- **Night conversion:** control **21.18%**; free delivery **21.53%**; effect **0.353 percentage points** (95% CI -0.431 to 1.137; p=0.377).
- **Night AOV:** control **INR 474.54**; free delivery **INR 475.54**; delta **INR 0.99** (customer-level ratio-delta 95% CI INR -4.21 to INR 6.19; p=0.708).
- **Daytime orders/customer:** effect **0.0326** (95% CI -0.0260 to 0.0912; p=0.275). This is no detected displacement caused by the offer, not a launch-level cannibalisation result.

## Novelty diagnostic: eligible population

The weekly night-order ITT was **0.0272** in week 1 (95% CI 0.0186 to 0.0358) and **-0.0010** in week 8 (95% CI -0.0089 to 0.0070). A joint treatment-by-week Wald test with standard errors clustered by customer (26,044 customer clusters) gives p=7.63e-07. The effects vary over weeks, consistent with a novelty fade; the subsidy was never withdrawn, so this is not proof of lasting-habit failure or post-subsidy persistence.

The adjusted result is causal only to the extent that random assignment was implemented as recorded. The implementation-compliance table and balance file are supporting diagnostics; they are not exclusion rules for ITT.
