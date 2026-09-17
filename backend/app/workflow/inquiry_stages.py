"""The confirmed six-phase order-flow stage catalogue.

ERP-backed states intentionally stay local placeholders in the first rollout.
Their codes and status source are stable so a later ERP adapter can update the
same stages without changing existing orders or their history.
"""
from dataclasses import dataclass


INQUIRY_START = "inquiry_start"
BOM_SUPPLEMENT = "bom_supplement"
FINANCE_REFERENCE_PRICE = "finance_reference_price"
FINAL_PRICE_CONFIRM = "final_price_confirm"
PRODUCT_DRAWING = "product_drawing"
CONTRACT_CONFIRM = "contract_confirm"
CUSTOMER_ORDER = "customer_order"
PROJECT_FORM_SUBMIT = "project_form_submit"
PROJECT_FORM_SUPPLEMENT = "project_form_supplement"
PRODUCT_BOM_CREATED = "product_bom_created"
PROJECT_MATERIALS_COMPLETE = "project_materials_complete"
ERP_ORDER_SUBMITTED = "erp_order_submitted"
ERP_ORDER_REVIEWED = "erp_order_reviewed"
PMC_CALCULATION_COMPLETE = "pmc_calculation_complete"
PLAN_ORDER_APPROVED = "plan_order_approved"
SUPPLY_ORDERS_RELEASED = "supply_orders_released"
MATERIAL_KITTING_CONFIRMED = "material_kitting_confirmed"
PMC_PRODUCTION_PLAN_RELEASED = "pmc_production_plan_released"
MATERIAL_PICKING = "material_picking"
PRODUCT_MANUFACTURING = "product_manufacturing"
WIP_INSPECTION = "wip_inspection"
FQC_SAMPLING = "fqc_sampling"
INNER_PACKAGING = "inner_packaging"
FINISHED_GOODS_STORED = "finished_goods_stored"
OUTER_PACKAGING = "outer_packaging"
SHIPMENT_APPLICATION = "shipment_application"
SHIPMENT_FINANCE_REVIEW = "shipment_finance_review"
OQC_SAMPLING = "oqc_sampling"
FINISHED_GOODS_SHIPPED = "finished_goods_shipped"
CASE_CLOSED = "case_closed"

# Backward-compatible names used by existing modules and historical records.
ERP_ORDER = ERP_ORDER_SUBMITTED
ORDER_REVIEW = ERP_ORDER_REVIEWED
PURCHASE_REQUEST = SUPPLY_ORDERS_RELEASED
SHIPMENT_REQUEST = SHIPMENT_APPLICATION
DRAWING_EMAIL_UPLOAD = PRODUCT_DRAWING
DRAWING_CONFIRM = PRODUCT_DRAWING
CONTRACT_UPLOAD = CONTRACT_CONFIRM
RD_MATERIAL_CONFIRM = PROJECT_MATERIALS_COMPLETE


@dataclass(frozen=True)
class StageDefinition:
    code: str
    label: str
    parent_node_id: int
    next_code: str | None
    status_source: str = "manual"  # manual | erp_placeholder | system
    allows_material_files: bool = False
    allow_local_completion: bool = True
    allow_skip: bool = False
    project_no_required: bool = False

    @property
    def is_approval(self) -> bool:
        """Kept for legacy callers; new order flow contains no approval stages."""
        return False


STAGES = (
    StageDefinition(INQUIRY_START, "询案发起", 1, BOM_SUPPLEMENT, allows_material_files=True),
    StageDefinition(BOM_SUPPLEMENT, "项目可行性评估/报价 BOM 补充", 1, FINANCE_REFERENCE_PRICE, allows_material_files=True),
    StageDefinition(FINANCE_REFERENCE_PRICE, "财务提供参考报价", 1, FINAL_PRICE_CONFIRM, allows_material_files=True),
    StageDefinition(FINAL_PRICE_CONFIRM, "客户确认报价", 1, PRODUCT_DRAWING, allows_material_files=True),
    StageDefinition(PRODUCT_DRAWING, "产品出图", 1, CONTRACT_CONFIRM, allows_material_files=True),
    StageDefinition(CONTRACT_CONFIRM, "合同确认", 1, CUSTOMER_ORDER, allows_material_files=True),
    StageDefinition(CUSTOMER_ORDER, "客户下单", 1, PROJECT_FORM_SUBMIT, allows_material_files=True),
    StageDefinition(PROJECT_FORM_SUBMIT, "提交立项单", 2, PROJECT_FORM_SUPPLEMENT, allows_material_files=True),
    StageDefinition(PROJECT_FORM_SUPPLEMENT, "补充立项单", 2, PRODUCT_BOM_CREATED, allows_material_files=True, project_no_required=True),
    StageDefinition(PRODUCT_BOM_CREATED, "产品 BOM 建立", 2, PROJECT_MATERIALS_COMPLETE, allows_material_files=True),
    StageDefinition(PROJECT_MATERIALS_COMPLETE, "产品立项资料已全部完善", 2, ERP_ORDER_SUBMITTED, allows_material_files=True),
    StageDefinition(ERP_ORDER_SUBMITTED, "已提交 ERP 订单", 3, ERP_ORDER_REVIEWED),
    StageDefinition(ERP_ORDER_REVIEWED, "ERP 订单已审核通过", 3, PMC_CALCULATION_COMPLETE, status_source="erp_placeholder"),
    StageDefinition(PMC_CALCULATION_COMPLETE, "PMC 运算完成", 3, PLAN_ORDER_APPROVED, status_source="erp_placeholder", allow_skip=True),
    StageDefinition(PLAN_ORDER_APPROVED, "审批下推计划订单完成", 3, SUPPLY_ORDERS_RELEASED),
    StageDefinition(SUPPLY_ORDERS_RELEASED, "采购/委外/自制单下发", 3, MATERIAL_KITTING_CONFIRMED, status_source="erp_placeholder"),
    StageDefinition(MATERIAL_KITTING_CONFIRMED, "物料齐套确认", 3, PMC_PRODUCTION_PLAN_RELEASED),
    StageDefinition(PMC_PRODUCTION_PLAN_RELEASED, "PMC 生产计划已下发", 3, MATERIAL_PICKING),
    StageDefinition(MATERIAL_PICKING, "物料领料", 4, PRODUCT_MANUFACTURING),
    StageDefinition(PRODUCT_MANUFACTURING, "产品制造", 4, WIP_INSPECTION),
    StageDefinition(WIP_INSPECTION, "在制品检验", 4, FQC_SAMPLING),
    StageDefinition(FQC_SAMPLING, "FQC 抽检", 4, INNER_PACKAGING),
    StageDefinition(INNER_PACKAGING, "产品内包装", 4, FINISHED_GOODS_STORED),
    StageDefinition(FINISHED_GOODS_STORED, "成品入库", 4, OUTER_PACKAGING),
    StageDefinition(OUTER_PACKAGING, "产品外包装", 4, SHIPMENT_APPLICATION),
    StageDefinition(SHIPMENT_APPLICATION, "出货申请", 5, SHIPMENT_FINANCE_REVIEW),
    StageDefinition(SHIPMENT_FINANCE_REVIEW, "出货申请财务复核", 5, OQC_SAMPLING),
    StageDefinition(OQC_SAMPLING, "OQC 抽检", 5, FINISHED_GOODS_SHIPPED),
    StageDefinition(FINISHED_GOODS_SHIPPED, "成品发货", 5, CASE_CLOSED),
    StageDefinition(CASE_CLOSED, "结案完成", 6, None, status_source="system", allow_local_completion=False),
)
STAGE_BY_CODE = {stage.code: stage for stage in STAGES}


def get_stage(code: str | None) -> StageDefinition | None:
    return STAGE_BY_CODE.get(code or "")


def get_previous_material_stage(code: str | None) -> StageDefinition | None:
    """Return the immediately preceding stage for a controlled reject."""
    stage = get_stage(code)
    if stage is None:
        return None
    for candidate in STAGES:
        if candidate.next_code == stage.code and candidate.code != INQUIRY_START:
            return candidate
    return None
