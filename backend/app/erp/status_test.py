from app.erp.status import is_production_plan_status_satisfied


def test_production_plan_accepts_started_or_closed_statuses() -> None:
    assert is_production_plan_status_satisfied("4")
    assert is_production_plan_status_satisfied("6")


def test_production_plan_rejects_other_statuses() -> None:
    assert not is_production_plan_status_satisfied("3")
    assert not is_production_plan_status_satisfied("7")
    assert not is_production_plan_status_satisfied(None)
