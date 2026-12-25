# NightLens

**Experimental Analytics and Commercial Decision Intelligence for Quick Commerce**

NightLens turns the Night Owl delivery launch data into a reproducible business decision. It cleans mixed IST/UTC event data, builds store-hour economics, estimates the randomized free-delivery offer by intention-to-treat, and distinguishes observed evidence from scenario assumptions.

## Executive decision

**Do not scale the observed night operation or a blanket free-delivery offer.** Post-launch night operations lost **INR 714,893** after variable costs, refund-margin reversal, and all enabled store-night costs. Across all **42,000 randomized customers**, the covariate-adjusted fully loaded ITT effect of free delivery was **INR -7.23** (95% CI: **INR -12.53 to INR -1.93**); the capacity-aligned eligible sensitivity was **INR -8.92** (95% CI: **INR -15.92 to INR -1.92**). A constrained store-hour pilot should demonstrate contribution improvement before any expansion.

| Decision question | Answer |
|---|---|
| Is night delivery commercially viable in the observed window? | No - observed night CM is negative. |
| Did free delivery increase night demand? | Yes - +0.0966 night orders per randomized customer (95% CI: +0.0670 to +0.1262). |
| Did the offer create margin? | No - the adjusted fully loaded ITT interval is entirely below zero. |
| Was daytime displacement detected? | No detected evidence in this offer experiment (day-order p=0.815). |

## Deliverables

- End-to-end analysis notebook: [`analysis/night_owl_analysis.ipynb`](analysis/night_owl_analysis.ipynb)
- Live dashboard entry point: [`app/streamlit_app.py`](app/streamlit_app.py)
- Competition-ready report PDF: [`output/pdf/NightLens_Competition_Report.pdf`](output/pdf/NightLens_Competition_Report.pdf)
- Twelve verified answers: [`reports/12_business_questions.md`](reports/12_business_questions.md)
- Individual executable queries and runner: [`sql/README.md`](sql/README.md)
- CFO decision memo: [`docs/CFO_MEMO.md`](docs/CFO_MEMO.md)
- Methods, assumptions, and limitations: [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md)
- AI-assistance disclosure: [`docs/AI_ASSISTANCE.md`](docs/AI_ASSISTANCE.md)

## Reproduce the analysis

Prerequisites: Python 3.11+ and the packages in `requirements.txt`.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
make all
python -m analysis.render_report
streamlit run app/streamlit_app.py
```

On Windows without `make`, run the modules in this order:

```powershell
python -m src.clean
python -m src.build_marts
python -m analysis.economics
python -m analysis.experiment
python -m analysis.launch_did
python -m unittest tests.test_metrics
python -m sql.run_answers
python -m analysis.render_report
```

The app rebuilds its ignored derived marts when it first runs on a clean deployment. The provided raw `dataset/` is intentionally versioned; derived `data/processed/` files are regenerated.

## Method at a glance

1. **Clean deterministically.** The pipeline removes tests, collapses source-mirror duplicate events by `order_id + status`, standardizes city aliases, interprets Z timestamps as UTC, and converts all timestamps to IST.
2. **Measure fully loaded economics.** Night stores receive the supplied INR 2,300 cost for every enabled calendar night, including zero-order nights. Store-hour P&L reports orders per store-hour, not rider-hour; rider working hours are unavailable.
3. **Separate causal questions.** The free-delivery evaluation is assignment-based ITT for customers whose pre-launch modal home store was night-enabled. The launch DiD is exploratory, with store and week fixed effects and a wild-cluster diagnostic.
4. **Make assumptions visible.** The simulator labels demand response, fee changes, and cost reductions as inputs. It is not an observed or causal result.

## Tests

`tests/test_metrics.py` protects critical cleaning and accounting invariants:

- known raw, duplicate, UTC, and delivered-order counts;
- a single clean delivered event per order and no remaining test records;
- refund-parent reconciliation;
- all enabled store-night costs, including zero-order nights; and
- unique experiment assignments.
- reproduced all-assigned randomized ITT, conversion, AOV, and weekly novelty outputs.

Run them with:

```powershell
python -m unittest tests.test_metrics
```

## Streamlit Community Cloud

**Live dashboard:** [NightLens on Streamlit Community Cloud](https://nightlens-md6ydjvbrs9xjshhs6qjaa.streamlit.app/). It is public and searchable, deployed from `main` with `app/streamlit_app.py` as the entry point. The app uses Python 3.12 for compatibility with the pinned scientific packages. On a clean deployment, it builds the reproducible derived marts from `dataset/`. See [`docs/SUBMISSION_CHECKLIST.md`](docs/SUBMISSION_CHECKLIST.md) for the final link checks.

## Data and scope notes

This repository contains a competition dataset and its analysis only. The operational result is observed for the supplied window; the launch DiD is exploratory rather than proof of causality because stores were not randomized. See the methodology document for all limitations and interpretation guardrails.
