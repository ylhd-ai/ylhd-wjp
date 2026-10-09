"""ERP production-order status rules."""


PRODUCTION_PLAN_UNSATISFIED_STATUS_CODES = frozenset({"2", '计划确认'})


def is_production_plan_status_satisfied(status: object) -> bool:
    """Return whether an ERP production order may satisfy plan release."""
    normalized = str(status or "").strip()
    return bool(normalized) and normalized not in PRODUCTION_PLAN_UNSATISFIED_STATUS_CODES
