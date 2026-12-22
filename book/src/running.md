# Running the project

```bash
pip install -r requirements.txt
python -m gda.pipeline          # builds bronze, silver, gold and runs the quality checks
python -m pytest                # tests, no API calls
python ask.py --plan examples/revenue_by_region_2025.json      # saved plan, no API call
```

To ask questions in plain language you need Claude API access:

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
python ask.py "¿Cuántas unidades vendimos en Jalisco el año pasado?"
python ask.py --role regional_manager_norte "Top 5 states by volume last quarter" --show-sql
```

## Building this book

The metric catalog, quality rules and role tables are generated from `config/`, so the book cannot drift from what the code enforces.

```bash
python book/generate.py         # writes book/src/generated/*.md from config/
mdbook build book               # writes the site to book/build
mdbook serve book --open        # local preview with live reload
```
