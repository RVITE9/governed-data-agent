"""Tests for the governed layer. None of them call the model."""

import shutil

import duckdb
import pytest

from gda import quality
from gda.pipeline import build
from gda.semantic import Catalog, PlanError, compile_plan


@pytest.fixture(scope="session")
def db_path(tmp_path_factory):
    path = tmp_path_factory.mktemp("wh") / "warehouse.duckdb"
    summary = build(path)
    assert summary["certified"], summary
    return path


@pytest.fixture()
def con(db_path):
    c = duckdb.connect(str(db_path), read_only=True)
    yield c
    c.close()


@pytest.fixture()
def catalog(con):
    return Catalog.load(con)


def plan(**overrides):
    base = {"decision": "answer", "metrics": ["net_revenue"], "group_by": [], "filters": [],
            "date_from": None, "date_to": None, "order_by": None, "order_direction": None,
            "limit": None, "note": ""}
    base.update(overrides)
    return base


# --- pipeline and quality -------------------------------------------------

def test_defects_are_quarantined_not_dropped(con):
    reasons = dict(con.execute(
        "SELECT rejection_reason, COUNT(*) FROM silver.quarantine GROUP BY 1").fetchall())
    assert {"missing_customer", "non_positive_quantity", "unknown_product"} <= set(reasons)


def test_duplicates_removed_in_silver(con):
    bronze_lines = con.execute("SELECT COUNT(*), COUNT(DISTINCT line_id) FROM bronze.order_lines").fetchone()
    assert bronze_lines[0] > bronze_lines[1], "the generator should include re-sent lines"
    silver = con.execute("SELECT COUNT(*) - COUNT(DISTINCT line_id) FROM silver.order_lines").fetchone()[0]
    assert silver == 0


def test_cancelled_orders_are_not_revenue(con):
    cancelled_in_gold = con.execute("""
        SELECT COUNT(*) FROM gold.fct_sales f
        JOIN silver.order_lines s USING (line_id) WHERE s.status = 'CANCELLED'
    """).fetchone()[0]
    assert cancelled_in_gold == 0


def test_bad_load_is_not_certified(db_path, tmp_path):
    broken = tmp_path / "broken.duckdb"
    shutil.copy(db_path, broken)
    c = duckdb.connect(str(broken))
    c.execute("""INSERT INTO gold.fct_sales
                 SELECT line_id || '-x', order_id, order_date, customer_id, sku, -5, 10, 0, 10
                 FROM gold.fct_sales LIMIT 1""")
    summary = quality.run(c)
    assert not summary["certified"]
    assert quality.latest_status(c)["certified"] is False
    c.close()


# --- compiler and access policies -----------------------------------------

def test_values_are_matched_ignoring_case_and_accents(catalog):
    q = compile_plan(plan(filters=[{"dimension": "state", "values": ["nuevo leon"]}]), catalog, "executive")
    assert q.applied_filters["state"] == ["Nuevo León"]


def test_unknown_value_is_rejected_not_guessed(catalog):
    with pytest.raises(PlanError, match="don't have"):
        compile_plan(plan(filters=[{"dimension": "state", "values": ["Texas"]}]), catalog, "executive")


def test_metric_outside_catalog_is_rejected(catalog):
    with pytest.raises(PlanError):
        compile_plan(plan(metrics=["profit"]), catalog, "executive")


def test_denied_metric_is_blocked_by_role(catalog):
    with pytest.raises(PlanError, match="does not have access"):
        compile_plan(plan(metrics=["discount_rate"]), catalog, "commercial_analyst")


def test_row_filter_always_applies(con, catalog):
    q = compile_plan(plan(group_by=["region"]), catalog, "regional_manager_norte")
    regions = {r[0] for r in con.execute(q.sql, q.params).fetchall()}
    assert regions == {"Norte"}


def test_plan_cannot_widen_row_filter(catalog):
    with pytest.raises(PlanError, match="can only see"):
        compile_plan(plan(filters=[{"dimension": "region", "values": ["Sur"]}]), catalog, "regional_manager_norte")


def test_filter_values_are_parameters_not_sql(catalog):
    with pytest.raises(PlanError):
        compile_plan(plan(filters=[{"dimension": "state", "values": ["x') OR 1=1 --"]}]), catalog, "executive")


def test_row_limit_is_capped(catalog):
    q = compile_plan(plan(group_by=["month"], limit=10_000), catalog, "executive")
    assert q.sql.endswith("LIMIT 50")


def test_metric_totals_match_gold(con, catalog):
    q = compile_plan(plan(metrics=["net_revenue", "volume_units"]), catalog, "executive")
    net, units = con.execute(q.sql, q.params).fetchone()
    assert float(net) == pytest.approx(float(con.execute("SELECT SUM(net_amount) FROM gold.fct_sales").fetchone()[0]))
    assert units == con.execute("SELECT SUM(quantity) FROM gold.fct_sales").fetchone()[0]
