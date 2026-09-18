"""ERP read-only integration contracts and client."""

from app.erp.contracts import PlanOrderRecord, SalesOrderCandidate, SupplyDocumentRecord
from app.erp.kingdee_client import KingdeeApiError, KingdeeClient

__all__ = [
    "KingdeeApiError",
    "KingdeeClient",
    "PlanOrderRecord",
    "SalesOrderCandidate",
    "SupplyDocumentRecord",
]
