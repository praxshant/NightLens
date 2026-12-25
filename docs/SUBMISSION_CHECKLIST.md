# Competition submission checklist

## Three immutable submission links

| Field | Value to verify before submission |
|---|---|
| Repository | `https://github.com/praxshant/NightLens` |
| Live dashboard | Create on Streamlit Community Cloud from `main` with `app/streamlit_app.py`, then paste the public `*.streamlit.app` URL here. |
| Report | `https://github.com/praxshant/NightLens/blob/main/output/pdf/NightLens_Competition_Report.pdf` |

## Before submitting

1. Confirm the repository is public and opens in an incognito window.
2. Deploy Streamlit Community Cloud using `app/streamlit_app.py`; wait for the first-run pipeline to finish and confirm the public app opens without sign-in.
3. Open the PDF link in an incognito window and verify the 12 answers, statistical findings, and CFO memo are legible.
4. Confirm [`reports/12_business_questions.md`](../reports/12_business_questions.md), the twelve files in [`sql/questions/`](../sql/questions/), and [`reports/sql_query_results.md`](../reports/sql_query_results.md) provide the answer-to-query mapping and executed outputs.
5. Review [`docs/AI_ASSISTANCE.md`](AI_ASSISTANCE.md) and make an honest declaration in the portal.
6. Complete the portal declaration only after all links work. The links are immutable after submission.

## Three-line submission description

NightLens evaluates a quick-commerce night-delivery launch and free-delivery experiment using reproducible cleaning, store-hour unit economics, ITT causal inference, and exploratory DiD.
The observed operation lost INR 714,893, and free delivery reduced fully loaded contribution by INR 7.23 per randomized customer (95% CI: -12.53 to -1.93).
It recommends a constrained, contribution-repair pilot before any scale decision.
