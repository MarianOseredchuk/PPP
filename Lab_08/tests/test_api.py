import pytest
from fastapi.testclient import TestClient


def test_health(client: TestClient) -> None:
    assert client.get("/health").json()["status"] == "ok"


def test_create_operation_returns_201(client: TestClient) -> None:
    response = client.post(
        "/operations",
        json={
            "date": "2026-09-02",
            "category": "продукти",
            "amount": "99.90",
            "type": "expense",
            "description": "Хліб",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["category"] == "Продукти"
    assert body["amount"] == "99.90"
    assert response.headers["Location"] == f"/operations/{body['id']}"


@pytest.mark.parametrize(
    "payload",
    [
        {"date": "2026-09-02", "category": "Продукти", "amount": "-5", "type": "expense"},
        {"date": "2026-09-02", "category": "Продукти", "amount": "0", "type": "expense"},
        {"date": "2026-09-02", "category": "Продукти", "amount": "10", "type": "transfer"},
        {"date": "2026-02-30", "category": "Продукти", "amount": "10", "type": "expense"},
        {"date": "1990-01-01", "category": "Продукти", "amount": "10", "type": "expense"},
        {"date": "2026-09-02", "category": "  ", "amount": "10", "type": "expense"},
        {"date": "2026-09-02", "amount": "10", "type": "expense"},
    ],
    ids=["negative", "zero", "bad-type", "bad-date", "old-date", "blank-category", "missing-category"],
)
def test_validation_returns_422(client: TestClient, payload: dict[str, str]) -> None:
    assert client.post("/operations", json=payload).status_code == 422


def test_get_by_id_and_404(seeded: TestClient) -> None:
    assert seeded.get("/operations/2").json()["description"] == "АТБ"
    response = seeded.get("/operations/999")
    assert response.status_code == 404
    assert response.json() == {"error": "not_found", "detail": "FinancialOperation with id=999 not found"}


def test_list_with_query_parameters(seeded: TestClient) -> None:
    page = seeded.get("/operations", params={"type": "expense", "sort": "amount", "limit": 2}).json()
    assert page["total"] == 3
    assert [item["amount"] for item in page["items"]] == ["2499.50", "1500.50"]
    october = seeded.get("/operations", params={"start": "2026-10-01", "end": "2026-10-31"}).json()
    assert october["total"] == 2
    assert seeded.get("/operations", params={"limit": 0}).status_code == 422


def test_patch_operation(seeded: TestClient) -> None:
    response = seeded.patch("/operations/3", json={"amount": "450", "description": "таксі"})
    assert response.status_code == 200
    assert (response.json()["amount"], response.json()["description"]) == ("450.00", "таксі")
    assert seeded.patch("/operations/99", json={"amount": "1"}).status_code == 404
    assert seeded.patch("/operations/3", json={"amount": "-1"}).status_code == 422


def test_delete_operation(seeded: TestClient) -> None:
    assert seeded.delete("/operations/1").status_code == 204
    assert seeded.get("/operations/1").status_code == 404
    assert seeded.delete("/operations/1").status_code == 404


def test_statistics_endpoints(seeded: TestClient) -> None:
    assert seeded.get("/statistics/income").json()["amount"] == "20000.00"
    assert seeded.get("/statistics/expenses").json()["amount"] == "4400.00"
    assert seeded.get("/statistics/balance").json()["amount"] == "15600.00"
    september = seeded.get("/statistics/balance", params={"start": "2026-09-01", "end": "2026-09-30"}).json()
    assert september["amount"] == "8099.50"


def test_category_and_monthly_statistics(seeded: TestClient) -> None:
    categories = seeded.get("/statistics/categories").json()
    assert categories[0] == {"category": "Продукти", "total": "4000.00", "count": 2, "share_percent": 90.91}
    monthly = seeded.get("/statistics/monthly").json()
    assert [m["month"] for m in monthly] == ["2026-09", "2026-10"]
    assert monthly[1]["balance"] == "7500.50"


def test_async_summary_endpoint(seeded: TestClient) -> None:
    summary = seeded.get("/statistics/summary").json()
    assert (summary["income"], summary["expenses"], summary["balance"]) == ("20000.00", "4400.00", "15600.00")
    assert len(summary["categories"]) == 2 and len(summary["monthly"]) == 2


def test_categories_list(seeded: TestClient) -> None:
    assert [c["name"] for c in seeded.get("/categories").json()] == ["Зарплата", "Продукти", "Транспорт"]


def test_openapi_documents_endpoints(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    for path in ("/operations", "/operations/{operation_id}", "/statistics/monthly", "/statistics/categories"):
        assert path in paths
