import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.tax_calculator import calculate_tax


@pytest.mark.parametrize("double,general,allowed_double,allowed_general,tax", [
    (0, 0, 0, 0, 11500),
    (20000, 40000, 34000, 30600, 6270),
    (1000, 1000, 2000, 1000, 11200),
    (0, 40000, 0, 34000, 8100),
    (17000, 30600, 34000, 30600, 6270),
])
def test_sequential_donation_caps(double, general, allowed_double, allowed_general, tax):
    result = calculate_tax(500000, "single", 0, 0, donation_double=double, donation_general=general)
    assert result["donations"]["double"]["allowed"] == allowed_double
    assert result["donations"]["general"]["allowed"] == allowed_general
    assert result["total_tax"] == tax
    assert result["total_deductions"] == 60000 + allowed_double + allowed_general


def test_zero_base_and_large_donations():
    result = calculate_tax(100000, "single", 0, 9000, donation_double=1e9, donation_general=1e9)
    assert result["net_income"] == 0
    assert result["donations"]["double"]["allowed"] == 0
    assert result["donations"]["general"]["cap"] == 0


@pytest.mark.parametrize("value", [-1, float("inf"), float("nan"), True])
def test_invalid_donation_rejected(value):
    with pytest.raises(ValueError):
        calculate_tax(500000, "single", 0, 0, donation_general=value)


def test_api_caps_after_other_deductions_and_monthly_income():
    with TestClient(app) as client:
        response = client.post("/api/calculate", json={"income":40000, "income_period":"monthly", "social_security":9000,
                                                       "donation_double":20000, "donation_general":40000})
        assert response.status_code == 200
        data = response.json()
        assert data["donations"]["base"] == 311000
        assert data["donations"]["double"]["allowed"] == 31100
        assert data["donations"]["general"]["allowed"] == 27990
        assert data["net_income"] == 251910
        assert data["total_tax"] == pytest.approx(5095.5)
        assert len(data["notes"]) == 2
        assert client.post("/api/calculate", json={"income":500000,"donation_double":-1}).status_code == 422
