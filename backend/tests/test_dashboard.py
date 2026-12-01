"""
Stage 5 — Dashboard and Financial Reports tests.

Covers: dashboard overview, monthly summary, spending trends, category
breakdowns, free-tier restrictions, prior-month comparisons, budget
integration, and cross-user data isolation.
"""
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

_EMAIL = "user@example.com"
_EMAIL2 = "other@example.com"
_PASSWORD = "SecureP@ss1"
_TODAY = date.today()
_YEAR = _TODAY.year
_MONTH = _TODAY.month


# ---------------------------------------------------------------------------
# Shared helpers (duplicated minimally to keep the test file self-contained)
# ---------------------------------------------------------------------------


def _get_category(client: TestClient, headers: dict, name: str, type_: str) -> str:
    resp = client.get("/api/v1/transactions/categories", headers=headers)
    assert resp.status_code == 200
    for cat in resp.json():
        if cat["name"] == name and cat["type"] == type_:
            return cat["id"]
    raise ValueError(f"Category {name!r}/{type_!r} not found")


def _create_account(client: TestClient, headers: dict, name: str = "Main",
                    opening: int = 100_000_00) -> str:
    resp = client.post(
        "/api/v1/accounts",
        json={"name": name, "type": "bank_account", "currency": "PKR",
              "balance_paisa": opening, "opening_balance_paisa": opening},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def _create_expense(client, headers, account_id, category_id,
                    tx_date, amount) -> dict:
    resp = client.post(
        "/api/v1/transactions",
        json={"account_id": account_id, "category_id": category_id,
              "date": tx_date.isoformat(), "type": "expense",
              "amount_paisa": amount},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _create_income(client, headers, account_id, category_id, tx_date, amount) -> dict:
    resp = client.post(
        "/api/v1/transactions",
        json={"account_id": account_id, "category_id": category_id,
              "date": tx_date.isoformat(), "type": "income",
              "amount_paisa": amount},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _create_budget(client, headers, category_id, year, month, limit) -> dict:
    resp = client.post(
        "/api/v1/budgets",
        json={"category_id": category_id, "period_year": year,
              "period_month": month, "limit_paisa": limit},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


# ---------------------------------------------------------------------------
# Second user fixture
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def auth_headers2(client: TestClient, db_session: Session) -> dict:
    client.post("/api/v1/auth/register",
                json={"email": _EMAIL2, "password": _PASSWORD})
    from app.models.user import User
    u = db_session.query(User).filter(User.email == _EMAIL2).first()
    u.is_email_verified = True
    u.email_verification_token_hash = None
    u.email_verification_expires_at = None
    db_session.commit()
    resp = client.post("/api/v1/auth/login",
                       json={"email": _EMAIL2, "password": _PASSWORD})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


# ---------------------------------------------------------------------------
# TestDashboardBasic
# ---------------------------------------------------------------------------


class TestDashboardBasic:
    def test_requires_auth(self, client: TestClient):
        resp = client.get("/api/v1/dashboard")
        assert resp.status_code == 401

    def test_empty_dashboard_new_user(self, client: TestClient, auth_headers: dict):
        resp = client.get("/api/v1/dashboard", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["accounts"] == []
        assert data["total_balance_paisa"] == 0
        assert data["current_month"]["income_paisa"] == 0
        assert data["current_month"]["expenses_paisa"] == 0
        assert data["current_month"]["net_paisa"] == 0
        assert data["budgets"] == []
        assert data["recent_transactions"] == []
        assert data["unread_notification_count"] == 0

    def test_dashboard_shows_accounts_with_balances(
        self, client: TestClient, auth_headers: dict
    ):
        _create_account(client, auth_headers, "Checking", opening=50_000_00)
        _create_account(client, auth_headers, "Savings", opening=200_000_00)
        resp = client.get("/api/v1/dashboard", headers=auth_headers)
        data = resp.json()
        assert len(data["accounts"]) == 2
        names = {a["name"] for a in data["accounts"]}
        assert "Checking" in names
        assert "Savings" in names

    def test_total_balance_sums_all_accounts(
        self, client: TestClient, auth_headers: dict
    ):
        _create_account(client, auth_headers, "A1", opening=100_000)
        _create_account(client, auth_headers, "A2", opening=200_000)
        resp = client.get("/api/v1/dashboard", headers=auth_headers)
        assert resp.json()["total_balance_paisa"] == 300_000

    def test_current_month_income_total(
        self, client: TestClient, auth_headers: dict
    ):
        acc_id = _create_account(client, auth_headers)
        inc_id = _get_category(client, auth_headers, "Salary", "income")
        _create_income(client, auth_headers, acc_id, inc_id, _TODAY, 500_000)
        _create_income(client, auth_headers, acc_id, inc_id, _TODAY, 300_000)
        resp = client.get("/api/v1/dashboard", headers=auth_headers)
        assert resp.json()["current_month"]["income_paisa"] == 800_000

    def test_current_month_expense_total(
        self, client: TestClient, auth_headers: dict
    ):
        acc_id = _create_account(client, auth_headers)
        exp_id = _get_category(client, auth_headers, "Food & Groceries", "expense")
        _create_expense(client, auth_headers, acc_id, exp_id, _TODAY, 150_000)
        _create_expense(client, auth_headers, acc_id, exp_id, _TODAY, 50_000)
        resp = client.get("/api/v1/dashboard", headers=auth_headers)
        assert resp.json()["current_month"]["expenses_paisa"] == 200_000

    def test_net_cash_flow(self, client: TestClient, auth_headers: dict):
        acc_id = _create_account(client, auth_headers)
        inc_id = _get_category(client, auth_headers, "Salary", "income")
        exp_id = _get_category(client, auth_headers, "Transport", "expense")
        _create_income(client, auth_headers, acc_id, inc_id, _TODAY, 1_000_000)
        _create_expense(client, auth_headers, acc_id, exp_id, _TODAY, 300_000)
        resp = client.get("/api/v1/dashboard", headers=auth_headers)
        cm = resp.json()["current_month"]
        assert cm["net_paisa"] == 700_000

    def test_dashboard_shows_current_month_budgets(
        self, client: TestClient, auth_headers: dict
    ):
        exp_id = _get_category(client, auth_headers, "Food & Groceries", "expense")
        _create_budget(client, auth_headers, exp_id, _YEAR, _MONTH, 50_000)
        resp = client.get("/api/v1/dashboard", headers=auth_headers)
        assert len(resp.json()["budgets"]) == 1

    def test_dashboard_recent_transactions_limited(
        self, client: TestClient, auth_headers: dict
    ):
        acc_id = _create_account(client, auth_headers)
        exp_id = _get_category(client, auth_headers, "Transport", "expense")
        for _ in range(15):
            _create_expense(client, auth_headers, acc_id, exp_id, _TODAY, 1_000)
        resp = client.get("/api/v1/dashboard", headers=auth_headers)
        assert len(resp.json()["recent_transactions"]) <= 10

    def test_transfers_excluded_from_current_month_totals(
        self, client: TestClient, auth_headers: dict
    ):
        a1 = _create_account(client, auth_headers, "A1")
        a2 = _create_account(client, auth_headers, "A2")
        # Create a transfer — should NOT appear in income or expense totals
        client.post(
            "/api/v1/transactions/transfers",
            json={"from_account_id": a1, "to_account_id": a2,
                  "amount_paisa": 200_000, "date": _TODAY.isoformat()},
            headers=auth_headers,
        )
        resp = client.get("/api/v1/dashboard", headers=auth_headers)
        cm = resp.json()["current_month"]
        assert cm["income_paisa"] == 0
        assert cm["expenses_paisa"] == 0

    def test_savings_contribution_excluded_from_expenses(
        self, client: TestClient, auth_headers: dict, db_session
    ):
        from app.models.category import Category
        sc_cat = db_session.query(Category).filter(
            Category.name == "Savings Contribution"
        ).first()
        assert sc_cat is not None
        acc_id = _create_account(client, auth_headers)
        _create_expense(client, auth_headers, acc_id, str(sc_cat.id), _TODAY, 100_000)
        resp = client.get("/api/v1/dashboard", headers=auth_headers)
        # SC excluded from monthly expenses total (FC-003/FC-010)
        assert resp.json()["current_month"]["expenses_paisa"] == 0

    def test_dashboard_isolation_between_users(
        self, client: TestClient, auth_headers: dict, auth_headers2: dict
    ):
        acc_id = _create_account(client, auth_headers)
        inc_id = _get_category(client, auth_headers, "Salary", "income")
        _create_income(client, auth_headers, acc_id, inc_id, _TODAY, 500_000)

        resp2 = client.get("/api/v1/dashboard", headers=auth_headers2)
        assert resp2.json()["current_month"]["income_paisa"] == 0

    def test_unread_notification_count(
        self, client: TestClient, auth_headers: dict
    ):
        acc_id = _create_account(client, auth_headers)
        exp_id = _get_category(client, auth_headers, "Food & Groceries", "expense")
        _create_budget(client, auth_headers, exp_id, _YEAR, _MONTH, 1_000)
        _create_expense(client, auth_headers, acc_id, exp_id, _TODAY, 1_000)
        resp = client.get("/api/v1/dashboard", headers=auth_headers)
        assert resp.json()["unread_notification_count"] >= 1

    def test_balance_updated_by_transactions(
        self, client: TestClient, auth_headers: dict
    ):
        acc_id = _create_account(client, auth_headers, opening=100_000)
        inc_id = _get_category(client, auth_headers, "Salary", "income")
        exp_id = _get_category(client, auth_headers, "Food & Groceries", "expense")
        _create_income(client, auth_headers, acc_id, inc_id, _TODAY, 50_000)
        _create_expense(client, auth_headers, acc_id, exp_id, _TODAY, 20_000)
        resp = client.get("/api/v1/dashboard", headers=auth_headers)
        # balance = 100_000 (opening) + 50_000 (income) - 20_000 (expense)
        assert resp.json()["total_balance_paisa"] == 130_000


# ---------------------------------------------------------------------------
# TestMonthlySummary
# ---------------------------------------------------------------------------


class TestMonthlySummary:
    def test_requires_auth(self, client: TestClient):
        resp = client.get("/api/v1/reports/monthly-summary")
        assert resp.status_code == 401

    def test_empty_month(self, client: TestClient, auth_headers: dict):
        # Use prior month — within free-tier window and has no transactions
        empty_year = _YEAR if _MONTH > 1 else _YEAR - 1
        empty_month = _MONTH - 1 if _MONTH > 1 else 12
        resp = client.get(
            f"/api/v1/reports/monthly-summary?year={empty_year}&month={empty_month}",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_income_paisa"] == 0
        assert data["total_expenses_paisa"] == 0
        assert data["net_paisa"] == 0
        assert data["top_categories"] == []
        assert data["all_category_chart_data"] == []

    def test_income_expense_net(self, client: TestClient, auth_headers: dict):
        acc_id = _create_account(client, auth_headers)
        inc_id = _get_category(client, auth_headers, "Salary", "income")
        exp_id = _get_category(client, auth_headers, "Transport", "expense")
        _create_income(client, auth_headers, acc_id, inc_id, _TODAY, 1_200_000)
        _create_expense(client, auth_headers, acc_id, exp_id, _TODAY, 400_000)
        resp = client.get("/api/v1/reports/monthly-summary", headers=auth_headers)
        data = resp.json()
        assert data["total_income_paisa"] == 1_200_000
        assert data["total_expenses_paisa"] == 400_000
        assert data["net_paisa"] == 800_000

    def test_top_categories_max_five(self, client: TestClient, auth_headers: dict):
        acc_id = _create_account(client, auth_headers)
        cat_names = ["Food & Groceries", "Transport", "Utilities",
                     "Healthcare", "Education", "Clothing & Apparel"]
        for i, name in enumerate(cat_names):
            cat_id = _get_category(client, auth_headers, name, "expense")
            _create_expense(client, auth_headers, acc_id, cat_id, _TODAY,
                            (len(cat_names) - i) * 10_000)
        resp = client.get("/api/v1/reports/monthly-summary", headers=auth_headers)
        data = resp.json()
        assert len(data["top_categories"]) == 5
        assert len(data["all_category_chart_data"]) == 6

    def test_top_categories_sorted_by_amount_desc(
        self, client: TestClient, auth_headers: dict
    ):
        acc_id = _create_account(client, auth_headers)
        food_id = _get_category(client, auth_headers, "Food & Groceries", "expense")
        trans_id = _get_category(client, auth_headers, "Transport", "expense")
        _create_expense(client, auth_headers, acc_id, food_id, _TODAY, 50_000)
        _create_expense(client, auth_headers, acc_id, trans_id, _TODAY, 100_000)
        resp = client.get("/api/v1/reports/monthly-summary", headers=auth_headers)
        cats = resp.json()["top_categories"]
        assert cats[0]["category_name"] == "Transport"
        assert cats[1]["category_name"] == "Food & Groceries"

    def test_category_percentages_of_total(
        self, client: TestClient, auth_headers: dict
    ):
        acc_id = _create_account(client, auth_headers)
        food_id = _get_category(client, auth_headers, "Food & Groceries", "expense")
        trans_id = _get_category(client, auth_headers, "Transport", "expense")
        _create_expense(client, auth_headers, acc_id, food_id, _TODAY, 30_000)
        _create_expense(client, auth_headers, acc_id, trans_id, _TODAY, 70_000)
        resp = client.get("/api/v1/reports/monthly-summary", headers=auth_headers)
        cats = {c["category_name"]: c for c in resp.json()["top_categories"]}
        # Transport is 70% of 100,000
        assert cats["Transport"]["percentage"] == pytest.approx(70.0, abs=0.2)
        # Food is 30%
        assert cats["Food & Groceries"]["percentage"] == pytest.approx(30.0, abs=0.2)

    def test_transfers_excluded_from_summary(
        self, client: TestClient, auth_headers: dict
    ):
        a1 = _create_account(client, auth_headers, "A1")
        a2 = _create_account(client, auth_headers, "A2")
        client.post(
            "/api/v1/transactions/transfers",
            json={"from_account_id": a1, "to_account_id": a2,
                  "amount_paisa": 500_000, "date": _TODAY.isoformat()},
            headers=auth_headers,
        )
        resp = client.get("/api/v1/reports/monthly-summary", headers=auth_headers)
        data = resp.json()
        assert data["total_income_paisa"] == 0
        assert data["total_expenses_paisa"] == 0

    def test_savings_contribution_excluded(
        self, client: TestClient, auth_headers: dict, db_session
    ):
        from app.models.category import Category
        sc_cat = db_session.query(Category).filter(
            Category.name == "Savings Contribution"
        ).first()
        assert sc_cat is not None
        acc_id = _create_account(client, auth_headers)
        food_id = _get_category(client, auth_headers, "Food & Groceries", "expense")
        _create_expense(client, auth_headers, acc_id, str(sc_cat.id), _TODAY, 200_000)
        _create_expense(client, auth_headers, acc_id, food_id, _TODAY, 50_000)
        resp = client.get("/api/v1/reports/monthly-summary", headers=auth_headers)
        data = resp.json()
        # Only food should be in expenses; SC excluded
        assert data["total_expenses_paisa"] == 50_000
        sc_in_cats = any(c["category_name"] == "Savings Contribution"
                         for c in data["all_category_chart_data"])
        assert not sc_in_cats

    def test_prior_month_comparison_present(
        self, client: TestClient, auth_headers: dict
    ):
        acc_id = _create_account(client, auth_headers)
        exp_id = _get_category(client, auth_headers, "Transport", "expense")
        # Create expense in prior month
        prior_year = _YEAR if _MONTH > 1 else _YEAR - 1
        prior_month = _MONTH - 1 if _MONTH > 1 else 12
        import calendar as _cal
        last_day = _cal.monthrange(prior_year, prior_month)[1]
        prior_date = date(prior_year, prior_month, last_day)
        _create_expense(client, auth_headers, acc_id, exp_id, prior_date, 100_000)
        # Current month expense
        _create_expense(client, auth_headers, acc_id, exp_id, _TODAY, 150_000)
        resp = client.get("/api/v1/reports/monthly-summary", headers=auth_headers)
        cmp = resp.json()["prior_month_comparison"]
        assert cmp is not None
        assert cmp["prior_expenses_paisa"] == 100_000
        assert cmp["current_expenses_paisa"] == 150_000
        assert cmp["change_paisa"] == 50_000
        # (150000 - 100000) / 100000 * 100 = 50.0
        assert cmp["change_pct"] == pytest.approx(50.0, abs=0.2)

    def test_prior_month_zero_no_pct(
        self, client: TestClient, auth_headers: dict
    ):
        acc_id = _create_account(client, auth_headers)
        exp_id = _get_category(client, auth_headers, "Transport", "expense")
        _create_expense(client, auth_headers, acc_id, exp_id, _TODAY, 100_000)
        resp = client.get("/api/v1/reports/monthly-summary", headers=auth_headers)
        cmp = resp.json()["prior_month_comparison"]
        # prior is 0 → change_pct is null (FC-008)
        assert cmp is not None
        assert cmp["prior_expenses_paisa"] == 0
        assert cmp["change_pct"] is None

    def test_no_prior_comparison_when_both_zero(
        self, client: TestClient, auth_headers: dict
    ):
        # Current month with no transactions → both current and prior are 0 → no comparison
        resp = client.get("/api/v1/reports/monthly-summary", headers=auth_headers)
        assert resp.status_code == 200
        # Both months empty → no comparison
        assert resp.json()["prior_month_comparison"] is None

    def test_month_boundary_isolation(self, client: TestClient, auth_headers: dict):
        """Transactions in different months must not bleed into each other."""
        acc_id = _create_account(client, auth_headers)
        exp_id = _get_category(client, auth_headers, "Food & Groceries", "expense")
        # Expense in prior month
        prior_year = _YEAR if _MONTH > 1 else _YEAR - 1
        prior_month = _MONTH - 1 if _MONTH > 1 else 12
        import calendar as _cal
        last_day = _cal.monthrange(prior_year, prior_month)[1]
        _create_expense(client, auth_headers, acc_id, exp_id,
                        date(prior_year, prior_month, last_day), 999_000)
        resp = client.get("/api/v1/reports/monthly-summary", headers=auth_headers)
        # Current month should show 0
        assert resp.json()["total_expenses_paisa"] == 0

    def test_summary_isolation_between_users(
        self, client: TestClient, auth_headers: dict, auth_headers2: dict
    ):
        acc_id = _create_account(client, auth_headers)
        inc_id = _get_category(client, auth_headers, "Salary", "income")
        _create_income(client, auth_headers, acc_id, inc_id, _TODAY, 500_000)

        resp2 = client.get("/api/v1/reports/monthly-summary", headers=auth_headers2)
        assert resp2.json()["total_income_paisa"] == 0

    def test_free_tier_6_month_restriction(
        self, client: TestClient, auth_headers: dict
    ):
        # 7 months ago should be blocked for free tier
        from app.services.dashboard import _n_months_ago
        old_year, old_month = _n_months_ago(_TODAY, 6)
        resp = client.get(
            f"/api/v1/reports/monthly-summary?year={old_year}&month={old_month}",
            headers=auth_headers,
        )
        assert resp.status_code == 403

    def test_free_tier_current_month_allowed(
        self, client: TestClient, auth_headers: dict
    ):
        resp = client.get("/api/v1/reports/monthly-summary", headers=auth_headers)
        assert resp.status_code == 200

    def test_pro_tier_no_month_restriction(
        self, client: TestClient, auth_headers: dict, db_session: Session
    ):
        from app.models.user import User
        user = db_session.query(User).filter(User.email == _EMAIL).first()
        user.tier = "pro"
        db_session.commit()
        # 2 years ago — allowed for pro
        resp = client.get(
            f"/api/v1/reports/monthly-summary?year={_YEAR - 2}&month={_MONTH}",
            headers=auth_headers,
        )
        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# TestSpendingTrends
# ---------------------------------------------------------------------------


class TestSpendingTrends:
    def test_requires_auth(self, client: TestClient):
        resp = client.get("/api/v1/reports/spending-trends")
        assert resp.status_code == 401

    def test_default_six_months(self, client: TestClient, auth_headers: dict):
        resp = client.get("/api/v1/reports/spending-trends", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["months"]) == 6

    def test_custom_months_count(self, client: TestClient, auth_headers: dict):
        resp = client.get("/api/v1/reports/spending-trends?months=3",
                          headers=auth_headers)
        assert resp.status_code == 200
        assert len(resp.json()["months"]) == 3

    def test_months_in_chronological_order(
        self, client: TestClient, auth_headers: dict
    ):
        resp = client.get("/api/v1/reports/spending-trends?months=6",
                          headers=auth_headers)
        months = resp.json()["months"]
        dates = [(m["year"], m["month"]) for m in months]
        assert dates == sorted(dates)

    def test_current_month_is_last(self, client: TestClient, auth_headers: dict):
        resp = client.get("/api/v1/reports/spending-trends?months=3",
                          headers=auth_headers)
        last = resp.json()["months"][-1]
        assert last["year"] == _YEAR
        assert last["month"] == _MONTH

    def test_trend_includes_expenses(self, client: TestClient, auth_headers: dict):
        acc_id = _create_account(client, auth_headers)
        exp_id = _get_category(client, auth_headers, "Transport", "expense")
        _create_expense(client, auth_headers, acc_id, exp_id, _TODAY, 75_000)
        resp = client.get("/api/v1/reports/spending-trends?months=1",
                          headers=auth_headers)
        assert resp.json()["months"][0]["expenses_paisa"] == 75_000

    def test_trend_includes_income(self, client: TestClient, auth_headers: dict):
        acc_id = _create_account(client, auth_headers)
        inc_id = _get_category(client, auth_headers, "Salary", "income")
        _create_income(client, auth_headers, acc_id, inc_id, _TODAY, 200_000)
        resp = client.get("/api/v1/reports/spending-trends?months=1",
                          headers=auth_headers)
        assert resp.json()["months"][0]["income_paisa"] == 200_000

    def test_free_tier_capped_at_six_months(
        self, client: TestClient, auth_headers: dict
    ):
        resp = client.get("/api/v1/reports/spending-trends?months=12",
                          headers=auth_headers)
        assert resp.status_code == 200
        # Free tier capped at 6 months
        assert len(resp.json()["months"]) == 6

    def test_pro_tier_up_to_12_months(
        self, client: TestClient, auth_headers: dict, db_session: Session
    ):
        from app.models.user import User
        user = db_session.query(User).filter(User.email == _EMAIL).first()
        user.tier = "pro"
        db_session.commit()
        resp = client.get("/api/v1/reports/spending-trends?months=12",
                          headers=auth_headers)
        assert len(resp.json()["months"]) == 12

    def test_transfers_excluded_from_trends(
        self, client: TestClient, auth_headers: dict
    ):
        a1 = _create_account(client, auth_headers, "A1")
        a2 = _create_account(client, auth_headers, "A2")
        client.post(
            "/api/v1/transactions/transfers",
            json={"from_account_id": a1, "to_account_id": a2,
                  "amount_paisa": 300_000, "date": _TODAY.isoformat()},
            headers=auth_headers,
        )
        resp = client.get("/api/v1/reports/spending-trends?months=1",
                          headers=auth_headers)
        m = resp.json()["months"][0]
        assert m["income_paisa"] == 0
        assert m["expenses_paisa"] == 0

    def test_trends_isolation_between_users(
        self, client: TestClient, auth_headers: dict, auth_headers2: dict
    ):
        acc_id = _create_account(client, auth_headers)
        inc_id = _get_category(client, auth_headers, "Salary", "income")
        _create_income(client, auth_headers, acc_id, inc_id, _TODAY, 500_000)

        resp2 = client.get("/api/v1/reports/spending-trends?months=1",
                           headers=auth_headers2)
        assert resp2.json()["months"][0]["income_paisa"] == 0


# ---------------------------------------------------------------------------
# TestConsistency (FC-012)
# ---------------------------------------------------------------------------


class TestConsistency:
    def test_dashboard_and_summary_totals_match(
        self, client: TestClient, auth_headers: dict
    ):
        """FC-012: same filter → same totals in dashboard and monthly summary."""
        acc_id = _create_account(client, auth_headers)
        inc_id = _get_category(client, auth_headers, "Salary", "income")
        exp_id = _get_category(client, auth_headers, "Food & Groceries", "expense")
        _create_income(client, auth_headers, acc_id, inc_id, _TODAY, 800_000)
        _create_expense(client, auth_headers, acc_id, exp_id, _TODAY, 250_000)

        dash = client.get("/api/v1/dashboard", headers=auth_headers).json()
        summ = client.get("/api/v1/reports/monthly-summary",
                          headers=auth_headers).json()

        assert dash["current_month"]["income_paisa"] == summ["total_income_paisa"]
        assert dash["current_month"]["expenses_paisa"] == summ["total_expenses_paisa"]
        assert dash["current_month"]["net_paisa"] == summ["net_paisa"]

    def test_dashboard_and_trends_match_current_month(
        self, client: TestClient, auth_headers: dict
    ):
        acc_id = _create_account(client, auth_headers)
        exp_id = _get_category(client, auth_headers, "Transport", "expense")
        _create_expense(client, auth_headers, acc_id, exp_id, _TODAY, 120_000)

        dash = client.get("/api/v1/dashboard", headers=auth_headers).json()
        trends = client.get("/api/v1/reports/spending-trends?months=1",
                            headers=auth_headers).json()

        assert dash["current_month"]["expenses_paisa"] == \
               trends["months"][-1]["expenses_paisa"]

    def test_budget_progress_in_dashboard_matches_budget_endpoint(
        self, client: TestClient, auth_headers: dict
    ):
        acc_id = _create_account(client, auth_headers)
        exp_id = _get_category(client, auth_headers, "Food & Groceries", "expense")
        _create_budget(client, auth_headers, exp_id, _YEAR, _MONTH, 100_000)
        _create_expense(client, auth_headers, acc_id, exp_id, _TODAY, 40_000)

        dash = client.get("/api/v1/dashboard", headers=auth_headers).json()
        budget_ep = client.get("/api/v1/budgets", headers=auth_headers).json()

        dash_budget = next(b for b in dash["budgets"]
                           if b["category"]["name"] == "Food & Groceries")
        ep_budget = next(b for b in budget_ep
                         if b["category"]["name"] == "Food & Groceries")

        assert dash_budget["spent_paisa"] == ep_budget["spent_paisa"]
        assert dash_budget["remaining_paisa"] == ep_budget["remaining_paisa"]
