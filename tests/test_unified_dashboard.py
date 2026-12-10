import json
from contextlib import closing
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from scripts.rag_library import build_index, connect_readonly
from src.prediction import compute_survival_and_growth, predict_distress
from src.rag_chat.app import create_app
from src.rag_chat.settings import Settings


@pytest.fixture(scope="module")
def database(tmp_path_factory):
    file = tmp_path_factory.mktemp("unified-dash") / "source.sqlite"
    build_index(file)
    return file


class FakeLibrary:
    def __init__(self, database):
        self.database = database
        with closing(connect_readonly(database)) as db:
            self.by_id = {
                identifier: json.loads(payload)
                for identifier, payload in db.execute(
                    "SELECT id, payload FROM evidence WHERE id IN (?, ?)",
                    ("eg-oecd-entrepreneurship-environment-2025", "eg-cbe-exchange"),
                )
            }

    def search(self, question, country, **kwargs):
        return [self.by_id["eg-oecd-entrepreneurship-environment-2025"]]


def make_client(database):
    def provider(request):
        return httpx.Response(
            200,
            json={
                "candidates": [{
                    "finishReason": "STOP",
                    "content": {"parts": [{"text": json.dumps({
                        "status": "answered",
                        "blocks": [{"text": "تواجه الشركات الناشئة في مصر تكلفة التزام وتحديات تمويلية.", "citations": [1]}],
                        "limitations": "المراجعة تصف بيئة الأعمال العامة في مصر.",
                    })}]},
                }]
            },
        )

    app = create_app(
        settings=Settings(api_key="unit-test-key"),
        retriever=FakeLibrary(database),
        transport=httpx.MockTransport(provider),
    )
    return TestClient(app, base_url="http://localhost")


def test_prediction_engine_handles_missing_and_manual_inputs():
    empty = predict_distress({})
    assert empty["available"] is False

    pred = predict_distress({
        "sales": 1_200_000,
        "net_profit": 150_000,
        "gross_profit": 450_000,
        "ebit": 200_000,
        "total_assets": 900_000,
        "current_assets": 500_000,
        "total_liabilities": 350_000,
        "short_term_liabilities": 200_000,
        "equity": 550_000,
        "cash_balance": 180_000,
        "inventory": 100_000,
        "receivables": 140_000,
        "total_costs": 1_000_000,
        "interest_expense": 20_000,
    })
    assert pred["available"] is True
    assert 0 <= pred["probability_pct"] <= 100
    assert pred["computed_features"] >= 30
    assert len(pred["top_drivers"]) == 8

    sg = compute_survival_and_growth(None, {"current_assets": 500_000, "short_term_liabilities": 200_000, "sales": 1_200_000, "net_profit": 150_000})
    assert sg["survival"]["available"] is True
    assert sg["growth"]["available"] is True


def test_market_books_filter_returns_open_book_sources(database):
    client = make_client(database)
    with client:
        response = client.get("/api/market", params={"category": "books", "limit": 18})

    assert response.status_code == 200
    cards = response.json()["cards"]
    assert cards
    assert all(card["publication_type"] in {"Open textbook", "Book", "Handbook"} for card in cards)
    assert all(card["source"] for card in cards)


def test_unified_routes_samples_overview_simulate_market_and_fusion(database):
    client = make_client(database)
    with client:
        for route in ("/", "/dashboard", "/chat", "/simulator", "/market", "/profile"):
            res = client.get(route)
            assert res.status_code == 200
            assert "FinChat" in res.text
            assert "/assets/dashboard.js" in res.text

        assert client.get("/assets/dashboard.css").status_code == 200
        assert client.get("/assets/dashboard.js").status_code == 200

        samples = client.get("/api/samples").json()["samples"]
        assert {s["id"] for s in samples} == {"company_a", "company_b", "company_c"}

        loaded = client.post("/api/samples/load", json={"sample_id": "company_c"})
        assert loaded.status_code == 200
        sim_book = loaded.json()["simulation"]
        assert len(sim_book["months"]) == 24
        assert len(sim_book["statements"]) >= 1

        overview = client.post("/api/dashboard/overview", json={"simulation": sim_book})
        assert overview.status_code == 200
        ov = overview.json()
        assert ov["prediction"]["available"] is True
        assert ov["prediction"]["risk_level"] in {"moderate", "elevated", "high"}
        assert ov["survival"]["available"] is True
        assert ov["growth"]["available"] is True
        assert ov["cashflow"]["available"] is True
        assert len(ov["ratios"]) > 5
        assert ov["period"]["matches"] is True
        assert ov["statement_summary"]["period_end"].startswith(str(ov["cashflow"]["year"]))
        assert ov["cashflow"]["status"] in {"covered", "below_floor", "deficit"}

        first_forecast_month = next(m["month"] for m in sim_book["months"] if m["basis"] == "forecast")
        sim = client.post(
            "/api/simulate",
            json={
                "simulation": sim_book,
                "operations": [
                    {"kind": "adjustment", "month": first_forecast_month, "line": "marketing", "percent": -20, "recurring": True}
                ],
            },
        )
        assert sim.status_code == 200
        sim_body = sim.json()
        assert sim_body["summary"]["ending_delta"] > 0
        assert sim_body["risk_comparison"] is not None

        market = client.get("/api/market", params={"q": "تضخم", "category": "egypt"})
        assert market.status_code == 200
        assert "cards" in market.json()

        fused = client.post(
            "/api/chat",
            json={
                "question": "حلل مخاطر شركتي بـ SHAP وقارنها ببيئة السوق في مصر",
                "simulation": sim_book,
            },
        )
        assert fused.status_code == 200
        fused_body = fused.json()
        assert fused_body["route"] == "prediction_and_retrieval"
        assert fused_body["prediction_result"]["prediction"]["available"] is True
        assert len(fused_body["sources"]) >= 1
