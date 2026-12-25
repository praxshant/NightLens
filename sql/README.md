# Executable answer queries

Each `qNN_*.sql` file answers exactly one numbered business question from
[`reports/12_business_questions.md`](../reports/12_business_questions.md).
They run against the CSV marts produced by the reproducible pipeline.

```powershell
python -m src.clean
python -m src.build_marts
python -m sql.run_answers
```

`sql.run_answers` loads the generated CSV marts and cleaning audit into an
in-memory SQLite database, executes every query in number order, and writes a
readable audit trail to `reports/sql_query_results.md`. It uses only Python's
standard-library SQLite driver plus pandas already required by the project.

The queries intentionally distinguish Q6's prescribed pre-refund accounting
formula from the refund-adjusted, fully loaded contribution metric used for
commercial decisions elsewhere in NightLens.
