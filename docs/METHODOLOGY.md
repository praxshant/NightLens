# NightLens methodology and interpretation guardrails

## Scope

NightLens answers two different business questions that must not be merged:

1. **Night delivery launch:** Is the observed late-night operation economically viable?
2. **Free-delivery offer:** What was the causal intention-to-treat effect of assignment to the fee waiver among the pre-specified eligible customer population?

The dashboard and report show the answers separately. A free-delivery response is not evidence that the night launch itself caused an outcome.

## Reproducible data pipeline

`src.clean` reads the raw dataset and preserves it unchanged. It:

- removes `is_test` events;
- collapses source-mirror events by `order_id + status`, selecting the app source when mirrored;
- leaves a delivered event and a linked refund event as distinct business events;
- standardizes the supplied city aliases;
- interprets timestamps ending in `Z` as UTC and converts them to Asia/Kolkata; and
- interprets naive timestamps as the source's stated IST timestamps.

`src.build_marts` creates reproducible clean and analytical marts. The raw data remains in `dataset/`; derived output in `data/processed/` is intentionally ignored and regenerated.

## Economics

For each delivered order, pre-refund contribution is:

```
22% * (GMV - discount) + delivery fee - rider cost by IST order hour - INR 7 packaging
```

For decision views, NightLens subtracts a refund-margin reversal of `22% * refunded GMV` and each enabled store-night's supplied fixed INR 2,300 cost. All enabled stores receive this cost for all post-launch nights, including zero-order nights. This avoids allowing sparse-store nights to disappear from the P&L.

### Store-hour reporting assumption

The source lacks rider shift start/end data, so all unit economics are **orders per store-hour**, never orders per rider-hour. To make an hourly diagnostic, the fixed nightly cost is evenly allocated over 00:00-03:59. This is a reporting allocation, not a claim that closing one hour saves 25% of nightly store cost.

## Randomized free-delivery experiment

The primary analysis is assignment-based intention-to-treat (ITT). The broad commercial result includes **all 42,000 randomized customers**. A capacity-aligned sensitivity uses customers whose modal pre-launch store is night-enabled; that home store is determined without post-treatment behavior. Zero-order assigned customers stay in every denominator. The pre-launch eligibility proxy is not proof that a customer could actually access night delivery: 37.8% of observed night orders came from outside that proxy.

Primary outcome: eight-week all-day contribution margin per eligible assigned customer after allocation of the pre-specified enabled-store nightly fixed costs to eligible customers' pre-launch home store. This intentionally evaluates the offer against the capacity cost it is expected to use.

Reported estimates:

- unadjusted difference in means with Welch confidence interval;
- covariate-adjusted OLS with pre-period CM and its treatment interaction, HC2 robust standard errors;
- a sample-ratio test and standardized mean differences for balance diagnostics; and
- delivery-fee compliance as an implementation diagnostic only, never an exclusion rule.

For the all-assigned population, the report also gives night-order frequency, night conversion (at least one night order), and customer-level night-AOV ratio-delta estimates with confidence intervals and p-values. Weekly eligible-customer effects include confidence intervals and a treatment-by-week joint Wald test. A late-period fade is evidence of a novelty pattern, not proof of habit formation or failure because the subsidy was never withdrawn.

Daytime and total order frequency are compared across assignment groups. Those estimates identify displacement attributable to the free-delivery offer, not necessarily cannibalisation caused by the night-launch decision.

## Exploratory launch DiD

The store-level difference-in-differences model estimates the interaction of night-enabled store and post-launch period, controlling for store and calendar-week fixed effects. Standard errors are clustered by store and a 499-draw Rademacher wild-cluster p-value is a small-cluster diagnostic.

This is explicitly exploratory. Store enablement was not randomized, nearby demand can redistribute, there are only 28 store clusters, and the short period overlaps seasonal events. The weekly treated-control contrast is supplied for inspection, but is not used to mechanically assert parallel trends.

## Simulator

The strategy simulator changes delivery fee, a user-entered demand response, and a user-entered nightly-cost reduction. It does not estimate elasticity or cost savings. Its output is a transparent hypothetical, not an observed result, forecast, or causal estimate.

## Known limitations

- The supplied data contains no rider working-hour or utilization measures.
- Refund reversal is included in the decision metric but kept separate from the competition's specified Q6 accounting formula.
- The customer segment view is descriptive. No heterogeneous-treatment targeting policy is recommended unless trained on a development split and evaluated on held-out customers.
- Suspicious behavioral patterns, if added later, must be review flags rather than confirmed fraud labels without independent evidence.
