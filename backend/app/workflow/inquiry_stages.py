"""Definitions for non-approval inquiry material stages."""
from dataclasses import dataclass


INQUIRY_START = "inquiry_start"
BOM_SUPPLEMENT = "bom_supplement"
FINANCE_REFERENCE_PRICE = "finance_reference_price"
FINAL_PRICE_CONFIRM = "final_price_confirm"
DRAWING_EMAIL_UPLOAD = "drawing_email_upload"
DRAWING_CONFIRM = "drawing_confirm"
CONTRACT_UPLOAD = "contract_upload"
CUSTOMER_ORDER = "customer_order"
PROJECT_FORM_SUBMIT = "project_form_submit"
PROJECT_FORM_SUPPLEMENT = "project_form_supplement"
RD_MATERIAL_CONFIRM = "rd_material_confirm"
ERP_ORDER = "erp_order"
ORDER_REVIEW = "order_review"
PURCHASE_REQUEST = "purchase_request"
SHIPMENT_REQUEST = "shipment_request"
SHIPMENT_FINANCE_REVIEW = "shipment_finance_review"


@dataclass(frozen=True)
class StageDefinition:
    code: str
    label: str
    parent_node_id: int
    next_code: str | None
    is_approval: bool = False
    project_no_required: bool = False


STAGES = (
    StageDefinition(INQUIRY_START, "询案发起", 1, BOM_SUPPLEMENT),
    StageDefinition(BOM_SUPPLEMENT, "报价BOM补充", 1, FINANCE_REFERENCE_PRICE),
    StageDefinition(FINANCE_REFERENCE_PRICE, "财务已给出参考价", 1, FINAL_PRICE_CONFIRM),
    StageDefinition(FINAL_PRICE_CONFIRM, "客户已确认价格", 1, DRAWING_EMAIL_UPLOAD),
    StageDefinition(DRAWING_EMAIL_UPLOAD, "出图邮件上传", 1, DRAWING_CONFIRM),
    StageDefinition(DRAWING_CONFIRM, "确认出图", 1, CONTRACT_UPLOAD),
    StageDefinition(CONTRACT_UPLOAD, "合同上传", 1, CUSTOMER_ORDER),
    StageDefinition(CUSTOMER_ORDER, "客户下单", 1, PROJECT_FORM_SUBMIT, is_approval=True),
    StageDefinition(PROJECT_FORM_SUBMIT, "立项单提交", 2, PROJECT_FORM_SUPPLEMENT),
    StageDefinition(PROJECT_FORM_SUPPLEMENT, "补充立项单", 2, RD_MATERIAL_CONFIRM, project_no_required=True),
    StageDefinition(RD_MATERIAL_CONFIRM, "研发资料确认", 2, ERP_ORDER),
    StageDefinition(ERP_ORDER, "下ERP订单", 2, ORDER_REVIEW, is_approval=True),
    StageDefinition(ORDER_REVIEW, "订单评审", 3, PURCHASE_REQUEST, is_approval=True),
    StageDefinition(PURCHASE_REQUEST, "采购订单申请", 4, SHIPMENT_REQUEST, is_approval=True),
    StageDefinition(SHIPMENT_REQUEST, "出货申请", 5, SHIPMENT_FINANCE_REVIEW, is_approval=True),
    StageDefinition(SHIPMENT_FINANCE_REVIEW, "出货财务复核", 6, None, is_approval=True),
)
STAGE_BY_CODE = {stage.code: stage for stage in STAGES}


def get_stage(code: str | None) -> StageDefinition | None:
    return STAGE_BY_CODE.get(code or "")


def get_previous_material_stage(code: str | None) -> StageDefinition | None:
    """Return the immediately preceding material stage in the same major node."""
    stage = get_stage(code)
    if stage is None or stage.is_approval:
        return None
    for candidate in STAGES:
        if (
            candidate.next_code == stage.code
            and candidate.code != INQUIRY_START
            and not candidate.is_approval
            and candidate.parent_node_id == stage.parent_node_id
        ):
            return candidate
    return None
