import pytest

from app.tax_calculator import calculate_tax


def test_reference_worked_example_8600_baht():
    result = calculate_tax(
        annual_income=480000,
        marital_status="single",
        children_count=0,
        other_deductions=9000,
    )
    assert result["total_tax"] == pytest.approx(8600.0)
    assert result["net_income"] == pytest.approx(311000.0)
    assert result["expense_deduction"] == pytest.approx(100000.0)


def test_zero_income_has_zero_tax():
    result = calculate_tax(annual_income=0, marital_status="single", children_count=0, other_deductions=0)
    assert result["total_tax"] == 0
    assert result["net_income"] == 0


def test_income_below_exemption_threshold_has_zero_tax():
    # net income exactly at the 150,000 exemption ceiling
    result = calculate_tax(annual_income=310000, marital_status="single", children_count=0, other_deductions=0)
    assert result["net_income"] == pytest.approx(150000.0)
    assert result["total_tax"] == 0


def test_deductions_exceeding_income_clamp_net_income_to_zero():
    result = calculate_tax(annual_income=50000, marital_status="single", children_count=0, other_deductions=0)
    assert result["net_income"] == 0
    assert result["total_tax"] == 0


def test_high_income_spans_multiple_brackets():
    result = calculate_tax(annual_income=3000000, marital_status="single", children_count=0, other_deductions=0)
    # gross 3,000,000 -> expense deduction capped at 100,000 -> after personal deduction 60,000
    # net income = 3,000,000 - 100,000 - 60,000 = 2,840,000
    assert result["net_income"] == pytest.approx(2840000.0)
    expected_tax = (
        (300000 - 150000) * 0.05
        + (500000 - 300000) * 0.10
        + (750000 - 500000) * 0.15
        + (1000000 - 750000) * 0.20
        + (2000000 - 1000000) * 0.25
        + (2840000 - 2000000) * 0.30
    )
    assert result["total_tax"] == pytest.approx(expected_tax)
    assert len(result["tax_by_bracket"]) == 6


def test_married_status_adds_spouse_deduction():
    single_result = calculate_tax(annual_income=500000, marital_status="single", children_count=0, other_deductions=0)
    married_result = calculate_tax(annual_income=500000, marital_status="married", children_count=0, other_deductions=0)
    assert married_result["net_income"] == pytest.approx(single_result["net_income"] - 60000)


def test_children_deduction_first_child_vs_additional():
    one_child = calculate_tax(annual_income=600000, marital_status="single", children_count=1, other_deductions=0)
    two_children = calculate_tax(annual_income=600000, marital_status="single", children_count=2, other_deductions=0)
    no_children = calculate_tax(annual_income=600000, marital_status="single", children_count=0, other_deductions=0)

    assert no_children["net_income"] - one_child["net_income"] == pytest.approx(30000)
    assert one_child["net_income"] - two_children["net_income"] == pytest.approx(60000)


def test_expense_deduction_is_capped_at_100000():
    result = calculate_tax(annual_income=1000000, marital_status="single", children_count=0, other_deductions=0)
    assert result["expense_deduction"] == pytest.approx(100000.0)


def test_expense_deduction_below_cap_for_low_income():
    result = calculate_tax(annual_income=100000, marital_status="single", children_count=0, other_deductions=0)
    assert result["expense_deduction"] == pytest.approx(50000.0)


def test_no_bracket_entries_have_zero_rate():
    result = calculate_tax(annual_income=1000000, marital_status="single", children_count=0, other_deductions=0)
    assert all(entry["rate"] > 0 for entry in result["tax_by_bracket"])


def test_invalid_marital_status_raises():
    with pytest.raises(ValueError):
        calculate_tax(annual_income=100000, marital_status="unknown", children_count=0, other_deductions=0)


def test_negative_income_raises():
    with pytest.raises(ValueError):
        calculate_tax(annual_income=-1, marital_status="single", children_count=0, other_deductions=0)
