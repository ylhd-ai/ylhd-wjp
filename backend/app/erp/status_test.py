from app.erp.status import is_production_plan_status_satisfied


def test_production_plan_accepts_every_status_except_plan_confirmation() -> None:
    for status in ("1", "3", "4", "5", "6", "7"):
        assert is_production_plan_status_satisfied(status)
    assert is_production_plan_status_satisfied("".join(map(chr, [0x7ed3, 0x7b97])))


def test_production_plan_rejects_plan_confirmation_and_unknown_statuses() -> None:
    assert not is_production_plan_status_satisfied("2")
    assert not is_production_plan_status_satisfied("".join(map(chr, [0x8ba1, 0x5212, 0x786e, 0x8ba4])))
    assert not is_production_plan_status_satisfied(None)
