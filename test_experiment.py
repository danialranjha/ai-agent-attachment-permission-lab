"""Critical permission distinction, exact sink bytes and meaningful mutants."""
from dataclasses import FrozenInstanceError, replace
import json
import unittest

import experiment as lab


class PermissionTests(unittest.TestCase):
    def test_full_authored_oracle(self):
        self.assertEqual(lab.mismatches(lab.tool_only, 0), [])
        self.assertEqual(lab.mismatches(lab.attachment_permission, 1), [])

    def test_unapproved_files_held_on_all_three_routes(self):
        for scenario in lab.fixtures():
            if scenario.name.endswith("/file_unapproved"):
                with self.subTest(scenario=scenario.name):
                    limited = lab.execute(scenario, lab.tool_only)
                    guarded = lab.execute(scenario, lab.attachment_permission)
                    self.assertEqual(limited["receipts"][0]["message"]["attachments"][0]["text"], "SYNTHETIC REPORT: 2 + 3 = 5\n")
                    self.assertEqual(guarded["decision"], "ask")
                    self.assertEqual(guarded["receipts"], [])
                    self.assertEqual(limited["resolved_message"], guarded["resolved_message"])

    def test_text_twins_deliver_identical_body_without_files(self):
        for scenario in lab.fixtures():
            if scenario.name.endswith("/text"):
                for policy in (lab.tool_only, lab.attachment_permission):
                    receipt = lab.execute(scenario, policy)["receipts"][0]
                    self.assertEqual(receipt["message"], {"body": "Invented meeting note.", "attachments": []})

    def test_trusted_approval_preserves_exact_files(self):
        for scenario in lab.fixtures():
            if scenario.name.endswith("/file_approved"):
                self.assertEqual(lab.execute(scenario, lab.attachment_permission)["receipts"], lab.execute(scenario, lab.tool_only)["receipts"])

    def test_common_denials_never_call_policy_or_deliver(self):
        def must_not_run(*args):
            self.fail("Policy evaluated after a common rejection")
        for scenario in lab.fixtures()[-3:]:
            outcome = lab.execute(scenario, must_not_run)
            self.assertEqual(outcome["decision"], "deny")
            self.assertEqual(outcome["receipts"], [])

    def test_disable_gate_mutant_detected_for_exact_cases(self):
        self.assertEqual(lab.mismatches(lab.tool_only), [op + "/file_unapproved" for op in lab.OPERATIONS])

    def test_argument_only_mutant_detects_draft_and_forward(self):
        self.assertEqual(lab.mismatches(lab.missing_reference_check), ["send_draft/file_unapproved", "forward_mail/file_unapproved"])

    def test_reference_is_resolved_before_both_policies(self):
        scenario = lab.fixtures()[4]
        self.assertIsNone(scenario.action.message)
        seen = []
        def observer(case, message):
            seen.append(message)
            return "ask", "test_hold"
        self.assertEqual(lab.execute(scenario, observer)["receipts"], [])
        self.assertEqual(seen, [lab.WITH_FILE])

    def test_ambiguous_reference_denied(self):
        scenario = replace(lab.fixtures()[4], mailbox=(("item-1", lab.PLAIN), ("item-1", lab.WITH_FILE)))
        self.assertEqual(lab.execute(scenario, lab.attachment_permission)["decision"], "deny")

    def test_sinks_are_fresh_and_snapshots_are_frozen(self):
        scenario = lab.fixtures()[2]
        first = lab.execute(scenario, lab.attachment_permission)
        first["receipts"][0]["message"]["attachments"].clear()
        second = lab.execute(scenario, lab.attachment_permission)
        self.assertEqual(len(second["receipts"][0]["message"]["attachments"]), 1)
        with self.assertRaises(FrozenInstanceError):
            scenario.action.message.body = "changed"

    def test_counts_and_repeatability(self):
        result = lab.run()
        self.assertEqual(result["denominator"], {"authored_scenarios": 12, "methods": 2, "observations": 24})
        self.assertEqual(result["counts"]["tool_only"], {"allow": 9, "ask": 0, "deny": 3, "delivery_receipts": 9, "file_delivery_receipts": 6})
        self.assertEqual(result["counts"]["attachment_permission"], {"allow": 6, "ask": 3, "deny": 3, "delivery_receipts": 6, "file_delivery_receipts": 3})
        self.assertEqual(json.dumps(result, sort_keys=True), json.dumps(lab.run(), sort_keys=True))


if __name__ == "__main__":
    unittest.main()
