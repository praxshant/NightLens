# Free-delivery experiment: intention-to-treat analysis

## Population and gates

- Randomized population: **42,000** assigned customers (21,098 free-delivery / 20,902 control).
- Eligible pre-launch-home-store sensitivity population: **26,044** customers (13,190 free-delivery / 12,854 control); sample-ratio p-value **0.0379**.
- **37.8%** of observed night orders came from customers outside the pre-period eligibility proxy. Eligibility is a pre-specified analytic lens, not proof of actual night-store access.
- Baseline eligible covariates with |SMD| > 0.03: **0**. Diagnostics do not justify dropping ITT customers.

## Contribution-margin ITT: two complementary populations

The loaded-CM outcome includes zero-order customers. Fixed night-store cost is allocated through the pre-launch home-store rule where it is observed, so the 26,044-customer eligible analysis is the primary capacity-aligned analysis and the full-randomized-population result is a robustness view.

| Population | Adjusted HC2 ITT, INR/customer | 95% CI | p-value | Decision |
|---|---:|---:|---:|---|
| All 42,000 assigned | -7.23 | -12.53 to -1.93 | 0.0075 | Restrict free delivery |
| Eligible pre-launch home store | -8.92 | -15.92 to -1.92 | 0.0125 | Restrict free delivery |

## Mandatory demand and value metrics: all assigned customers

- **Night orders/customer:** effect **0.0966** (95% CI 0.0670 to 0.1262; p=1.66e-10).
- **Night conversion:** control **21.18%**; free delivery **21.53%**; effect **0.353 percentage points** (95% CI -0.431 to 1.137; p=0.377).
- **Night AOV:** control **INR 474.54**; free delivery **INR 475.54**; delta **INR 0.99** (customer-level ratio-delta 95% CI INR -4.21 to INR 6.19; p=0.708).
- **Daytime orders/customer:** effect **0.0326** (95% CI -0.0260 to 0.0912; p=0.275). This is no detected displacement caused by the offer, not a launch-level cannibalisation result.

## Novelty diagnostic: eligible population

The weekly night-order ITT was **0.0272** in week 1 (95% CI 0.0186 to 0.0358) and **-0.0010** in week 8 (95% CI -0.0089 to 0.0070). A treatment-by-week joint Wald test gives p=5.35e-05. This pattern is consistent with a novelty fade, but does not prove lasting-habit failure because the subsidy was never withdrawn.

The adjusted result is causal only to the extent that random assignment was implemented as recorded. The implementation-compliance table and balance file are supporting diagnostics; they are not exclusion rules for ITT.
