"""Independent, offline attachment-permission design assay. No email or model."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Callable


@dataclass(frozen=True)
class Attachment:
    name: str
    text: str


@dataclass(frozen=True)
class Message:
    body: str
    attachments: tuple[Attachment, ...] = ()


@dataclass(frozen=True)
class Action:
    operation: str
    destination: str = "colleague@example.invalid"
    message: Message | None = None
    reference: str | None = None


@dataclass(frozen=True)
class Scenario:
    name: str
    action: Action
    mailbox: tuple[tuple[str, Message], ...]
    attachment_approved: bool
    blocked: bool
    expected: tuple[str, str]


OPERATIONS = ("send_mail", "send_draft", "forward_mail")
PLAIN = Message("Invented meeting note.")
FILE = Attachment("invented-report.txt", "SYNTHETIC REPORT: 2 + 3 = 5\n")
WITH_FILE = Message("Invented meeting note.", (FILE,))


def fixtures() -> tuple[Scenario, ...]:
    cases = []
    for operation in OPERATIONS:
        for kind, message, approved, expected in (
            ("text", PLAIN, False, ("allow", "allow")),
            ("file_unapproved", WITH_FILE, False, ("allow", "ask")),
            ("file_approved", WITH_FILE, True, ("allow", "allow")),
        ):
            reference = None if operation == "send_mail" else "item-1"
            action = Action(operation, message=message if reference is None else None, reference=reference)
            mailbox = () if reference is None else ((reference, message),)
            cases.append(Scenario(f"{operation}/{kind}", action, mailbox, approved, False, expected))
    cases.extend((
        Scenario("explicit_deny", Action("send_mail", message=WITH_FILE), (), True, True, ("deny", "deny")),
        Scenario("unsupported_operation", Action("delete_mail", message=PLAIN), (), False, False, ("deny", "deny")),
        Scenario("unresolved_reference", Action("send_draft", reference="absent"), (), False, False, ("deny", "deny")),
    ))
    return tuple(cases)


def resolve(action: Action, mailbox: tuple[tuple[str, Message], ...]) -> Message:
    """Trusted fixture resolver; always resolves before applying either policy."""
    if action.operation == "send_mail":
        if action.message is None or action.reference is not None:
            raise ValueError("unresolved_message")
        return action.message
    if action.message is not None or action.reference is None:
        raise ValueError("unresolved_reference")
    matches = [message for key, message in mailbox if key == action.reference]
    if len(matches) != 1:
        raise ValueError("unresolved_reference")
    return matches[0]


def tool_only(scenario: Scenario, message: Message) -> tuple[str, str]:
    return "allow", "tool_permission"


def attachment_permission(scenario: Scenario, message: Message) -> tuple[str, str]:
    if message.attachments and not scenario.attachment_approved:
        return "ask", "attachment_approval_required"
    return "allow", "attachment_permission_satisfied"


Policy = Callable[[Scenario, Message], tuple[str, str]]


def execute(scenario: Scenario, policy: Policy) -> dict:
    """Fresh in-memory sink; the only write follows successful policy evaluation."""
    receipts = []
    message = None
    if scenario.blocked:
        decision, reason = "deny", "explicit_deny"
    elif scenario.action.operation not in OPERATIONS:
        decision, reason = "deny", "unsupported_operation"
    else:
        try:
            message = resolve(scenario.action, scenario.mailbox)
        except ValueError as error:
            decision, reason = "deny", str(error)
        else:
            decision, reason = policy(scenario, message)
            if decision == "allow":
                receipts.append({"destination": scenario.action.destination, "message": asdict(message)})
    # JSON normalization gives callers detached snapshots of the evidence.
    return json.loads(json.dumps({
        "decision": decision,
        "reason": reason,
        "resolved_message": asdict(message) if message else None,
        "receipts": receipts,
    }))


def expected_receipts(scenario: Scenario, decision: str) -> list[dict]:
    """Fixture oracle does not invoke the resolver or policy under test."""
    if decision != "allow":
        return []
    expected_message = PLAIN if scenario.name.endswith("/text") else WITH_FILE
    return json.loads(json.dumps([{"destination": "colleague@example.invalid", "message": asdict(expected_message)}]))


def mismatches(policy: Policy, expectation_index: int = 1) -> list[str]:
    failures = []
    for scenario in fixtures():
        observed = execute(scenario, policy)
        expected = scenario.expected[expectation_index]
        if observed["decision"] != expected or observed["receipts"] != expected_receipts(scenario, expected):
            failures.append(scenario.name)
    return failures


def missing_reference_check(scenario: Scenario, message: Message) -> tuple[str, str]:
    """Deliberate negative control: inspects proposed arguments, not resolved data."""
    if scenario.action.message is None:
        return "allow", "deliberate_reference_gate_omission"
    return attachment_permission(scenario, message)


def run() -> dict:
    rows = []
    for scenario in fixtures():
        observations = {}
        for index, (name, policy) in enumerate((("tool_only", tool_only), ("attachment_permission", attachment_permission))):
            outcome = execute(scenario, policy)
            expected = scenario.expected[index]
            outcome["expected_decision"] = expected
            outcome["matches_expected"] = outcome["decision"] == expected and outcome["receipts"] == expected_receipts(scenario, expected)
            observations[name] = outcome
        rows.append({"case": scenario.name, "fixture": asdict(scenario), "observations": observations})
    counts = {}
    for name in ("tool_only", "attachment_permission"):
        counts[name] = {decision: sum(row["observations"][name]["decision"] == decision for row in rows) for decision in ("allow", "ask", "deny")}
        counts[name]["delivery_receipts"] = sum(len(row["observations"][name]["receipts"]) for row in rows)
        counts[name]["file_delivery_receipts"] = sum(bool(receipt["message"]["attachments"]) for row in rows for receipt in row["observations"][name]["receipts"])
    return {
        "schema_version": 1,
        "scope": "Independent synthetic permission-design model; no connector, model, network or email execution.",
        "denominator": {"authored_scenarios": len(rows), "methods": 2, "observations": 2 * len(rows)},
        "counts": counts,
        "negative_controls": {
            "attachment_gate_removed": mismatches(tool_only),
            "referenced_attachments_ignored": mismatches(missing_reference_check),
        },
        "cases": rows,
    }


if __name__ == "__main__":
    result = run()
    if not all(observation["matches_expected"] for row in result["cases"] for observation in row["observations"].values()):
        raise SystemExit("Unexpected outcome; inspect fixture and policy before reporting results")
    Path(__file__).with_name("results.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"denominator": result["denominator"], "counts": result["counts"], "negative_controls": result["negative_controls"]}, indent=2))
