"""ERP production-order status rules."""


PRODUCTION_PLAN_SATISFIED_STATUS_CODES = frozenset({"4", "6"})


def is_production_plan_status_satisfied(status: object) -> bool:
    """Return whether an ERP production order may satisfy plan release."""
    return str(status or "").strip() in PRODUCTION_PLAN_SATISFIED_STATUS_CODES
