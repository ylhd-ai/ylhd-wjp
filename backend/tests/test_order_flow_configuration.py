"""Regression tests for the order-flow stage catalogue."""
import unittest

from app.workflow.inquiry_stages import (
    ERP_ORDER_REVIEWED,
    ERP_ORDER_SUBMITTED,
    PMC_CALCULATION_COMPLETE,
    STAGES,
    get_stage,
)
from app.workflow.level_models import OrderStageConfig


class OrderFlowConfigurationTest(unittest.TestCase):
    def test_stage_catalogue_contains_the_confirmed_six_phase_flow(self):
        self.assertEqual(30, len(STAGES))
        self.assertEqual(
            [1, 2, 3, 4, 5, 6],
            sorted({stage.parent_node_id for stage in STAGES}),
        )
        self.assertEqual("inquiry_start", STAGES[0].code)
        self.assertEqual("case_closed", STAGES[-1].code)
        self.assertIsNone(STAGES[-1].next_code)

    def test_erp_stages_are_explicit_local_placeholders_until_real_erp_is_connected(self):
        submitted = get_stage(ERP_ORDER_SUBMITTED)
        reviewed = get_stage(ERP_ORDER_REVIEWED)
        calculation = get_stage(PMC_CALCULATION_COMPLETE)

        self.assertTrue(submitted.allow_local_completion)
        self.assertEqual("erp_placeholder", reviewed.status_source)
        self.assertEqual("erp_placeholder", calculation.status_source)
        self.assertTrue(calculation.allow_skip)

    def test_only_the_pre_erp_stages_allow_shared_material_operations(self):
        self.assertTrue(get_stage("project_materials_complete").allows_material_files)
        self.assertFalse(get_stage(ERP_ORDER_SUBMITTED).allows_material_files)

    def test_stage_configuration_defaults_to_any_assignee_and_has_no_jump_targets(self):
        config = OrderStageConfig(stage_code="bom_supplement")
        self.assertEqual("any", config.completion_mode)
        self.assertEqual("", config.allowed_return_stage_codes)
        self.assertEqual("", config.allowed_skip_stage_codes)
