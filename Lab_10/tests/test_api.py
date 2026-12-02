import pytest
from fastapi.testclient import TestClient


def test_create_and_get_operation(client: TestClient) -> None:
    response = client.post(
        "/operations",
        json={"date": "2026-09-02", "category": "продукти", "amount": "99.9", "type": "expense", "description": "Хліб"},
    )
    assert response.status_code == 201
    created = response.json()
    assert created["category"] == "Продукти" and created["amount"] == "99.90"
    assert client.get(f"/operations/{created['id']}").json() == created


@pytest.mark.parametrize(
    "payload",
    [
        {"date": "2026-09-02", "category": "Продукти", "amount": "0", "type": "expense"},
        {"date": "2026-09-02", "category": "Продукти", "amount": "10", "type": "other"},
        {"date": "not-a-date", "category": "Продукти", "amount": "10", "type": "expense"},
        {"date": "2026-09-02", "category": "", "amount": "10", "type": "expense"},
    ],
)
def test_invalid_payload_returns_422(client: TestClient, payload: dict[str, str]) -> None:
    assert client.post("/operations", json=payload).status_code == 422


def test_list_filter_sort_paginate(seeded: TestClient) -> None:
    page = seeded.get("/operations", params={"type": "expense", "sort": "amount", "limit": 1, "offset": 1}).json()
    assert page["total"] == 3
    assert [i["amount"] for i in page["items"]] == ["1500.50"]


def test_update_and_delete(seeded: TestClient) -> None:
    assert seeded.patch("/operations/3", json={"amount": "500"}).json()["amount"] == "500.00"
    assert seeded.delete("/operations/3").status_code == 204
    assert seeded.get("/operations/3").status_code == 404
    assert seeded.patch("/operations/3", json={"amount": "1"}).status_code == 404


def test_statistics(seeded: TestClient) -> None:
    stats = seeded.get("/statistics").json()
    assert stats == {
        "income": "20000.00",
        "expenses": "4400.00",
        "balance": "15600.00",
        "operations": 5,
        "start": None,
        "end": None,
    }
    september = seeded.get("/statistics", params={"start": "2026-09-01", "end": "2026-09-30"}).json()
    assert september["balance"] == "8099.50" and september["operations"] == 3


def test_category_and_monthly_statistics(seeded: TestClient) -> None:
    categories = seeded.get("/statistics/categories").json()
    assert categories[0] == {"category": "Продукти", "total": "4000.00", "count": 2, "share_percent": 90.91}
    monthly = seeded.get("/statistics/monthly").json()
    assert [(m["month"], m["balance"]) for m in monthly] == [("2026-09", "8099.50"), ("2026-10", "7500.50")]


def test_statistics_cache_invalidated_after_changes(seeded: TestClient) -> None:
    assert seeded.get("/statistics").json()["balance"] == "15600.00"
    seeded.post("/operations", json={"date": "2026-10-05", "category": "Розваги", "amount": "600", "type": "expense"})
    assert seeded.get("/statistics").json()["balance"] == "15000.00"
    seeded.patch("/operations/6", json={"amount": "100"})
    assert seeded.get("/statistics").json()["balance"] == "15500.00"
    seeded.delete("/operations/6")
    assert seeded.get("/statistics").json()["balance"] == "15600.00"


def test_categories_endpoint(seeded: TestClient) -> None:
    assert {c["name"] for c in seeded.get("/categories").json()} == {"Зарплата", "Продукти", "Транспорт"}


def test_openapi_and_docs_available_in_test_env(client: TestClient) -> None:
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert {"/operations", "/statistics", "/statistics/categories", "/statistics/monthly", "/health"} <= set(paths)
