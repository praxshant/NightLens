# AI assistance disclosure

AI tooling supported the first drafts of repository structure, cleaning and analysis code, dashboard copy, and report documentation. It was also used to propose implementation checks and to translate the project's analytical specification into tests and executable queries. It did not supply an external data source or replace calculation from the provided dataset.

The project owner and reproducible pipeline corrected and validated material issues rather than accepting AI output as fact:

- An early wild-cluster bootstrap implementation could report a zero p-value. It was corrected to the finite-sample estimate `(exceedances + 1) / (draws + 1)`.
- The earlier report emphasised only the pre-launch home-store eligible cohort. The final analysis adds the complete randomized population, and clearly labels the eligible result as a capacity-aligned sensitivity rather than proof of customer access.
- The final experiment module adds the previously missing all-assigned conversion and customer-level night-AOV tests, confidence intervals, and novelty evidence.
- The report differentiates Q6's prescribed pre-refund formula from the refund-adjusted, fully loaded commercial decision metric; the two are not presented as interchangeable.

All reported figures are regenerated from the supplied data by versioned Python modules, individual SQL queries, and regression checks. The project owner retains responsibility for reviewing the code, verifying the public links in a private browser session, and making the competition declaration accurately.
