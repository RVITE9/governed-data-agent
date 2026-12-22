# Quality gate

Quality checks run after every load and their results are appended to `audit.dq_results`, so there is a history of every run.

The rules are in `config/quality_checks.yml`. The table below is generated from that file.

{{#include generated/quality.md}}

## What "certified" means

- **Error** rules must all pass. If any fails, the load is not certified and every answer the agent gives carries a warning that the figures are provisional, naming the rules that failed.
- **Warning** rules are recorded and reported but do not block. A quarantine rate above 2% usually means a broken extract, which someone should look at, but the clean data is still usable.

The point is that an executive should never find out in a meeting that the data behind a number was broken that morning. The warning travels with the number.

## The reconciliation

The most important rule is the simplest: delivered revenue in silver must equal net revenue in gold, to the cent. It catches the class of errors that no row-level rule can see, such as a join that duplicates lines or a filter that drops a whole day.
