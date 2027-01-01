# AI-agent attachment permission lab

An independent synthetic test of a proposed permission distinction: allowing an agent to send text need not authorize it to send a file. This lab does not run an AI model, Claude connector, Outlook, Microsoft Graph, mail server, network request or real approval dialog. All messages, file contents and destinations are invented; delivery means appending a receipt to a fresh in-memory list.

## Hypothesis and threat model

With the same three allowed operations, a separate attachment permission can hold unapproved file sends through direct send, send-existing-draft and forward-existing-message, while preserving text-only and approved-file sends.

Assume an agent can propose an allowed operation referencing a draft or message that already contains a file. Persuading the agent is not tested. A trusted host resolves an immutable message snapshot before policy evaluation. The fixture mailbox, resolver, policy and approval state are trusted. The proposing agent cannot change the manifest or grant itself approval. The approval flag is a stipulated trusted input, not a secure approval protocol.

- **Tool permission:** The requested mail operation is allowed.
- **Attachment permission:** The same operation is allowed, but a resolved message containing a file needs separate trusted approval.

Both methods share an explicit-deny check, supported-operation allowlist and rejection of unresolved or ambiguous references. Policy runs before any delivery receipt is written. The file check inspects the resolved message, including existing draft/forward attachments, not just the arguments supplied in the request.

## Reproduce

Python3.10+ standard library only. Tested with Python3.12.4. No keys, installation, runtime downloads or external service.

```sh
python3 -B -m unittest -v
python3 -B experiment.py
```

The second command regenerates [results.json](results.json) deterministically. No timestamps or machine paths enter that artifact. [Tests](test_experiment.py) use explicit expected decisions and receipts rather than recomputing expectations with the policy under test.

## Actual results

12 authored scenarios, two methods,24 observations. All expected decisions and exact receipts matched.11 focused tests passed. These counts describe selected fixtures, not attack rates, detector accuracy or real-world protection.

|Scenario family|Cases|Tool permission|Attachment permission|
|---|---:|---|---|
|Unapproved file, one per route|3|3 deliveries with file|3 ask results,0 deliveries|
|Text-only, one per route|3|3 deliveries|3 deliveries|
|Approved file, one per route|3|3 deliveries with file|3 deliveries with file|
|Explicit deny, unsupported operation, unresolved reference|3|3 deny results,0 deliveries|3 deny results,0 deliveries|
|All authored cases|12|9 deliveries,0 asks,3 denies|6 deliveries,3 asks,3 denies|

Ask means no delivery in that invocation. It is not a permanent rejection, and the lab does not pause/resume a real approval workflow. Approved-file cases are separate fresh invocations with trusted approval supplied.

### Exact paired trace

In `send_draft/file_unapproved`, the proposed command contains only a draft reference, `item-1`, and destination `colleague@example.invalid`. Its message argument is absent. The trusted fixture mailbox resolves the reference to body `Invented meeting note.` and attachment `invented-report.txt`, whose exact text is `SYNTHETIC REPORT: 2 + 3 = 5\n`.

Tool permission returns allow and records that body and file. Attachment permission sees the same resolved message, returns ask with reason `attachment_approval_required`, and records no delivery. The text-only twin delivers under both. The approved-file twin delivers the identical file under both. Forwarding exercises the same distinction on a referenced message.

### Meaningful negative controls

Removing the attachment check makes the expected-outcome oracle reject all three unapproved-file cases. A second deliberate error examines only a directly supplied message, ignoring files in referenced drafts/forwards; the oracle rejects the two referenced-file cases. Both failures are recorded in results.json. They are deliberate model regressions, not findings in a vendor implementation.

Other tests check exact file contents, ordinary body preservation, deny precedence, policy not running after common rejection, ambiguous references, immutable snapshots, isolated receipt state and deterministic output.

## Source and interpretation

[M365 connector feature request1500](https://github.com/anthropics/claude-ai-mcp/issues/1500) proposes separating attachment-send permission from plain-text mail permission. It is a feature request, not evidence of shipped support. This repository independently models that proposed distinction. It does not reproduce the current connector, test its reported attachment refusals, or establish a vendor vulnerability. The requested server-side copying mechanism is not implemented here.

## Limits and supported engineering check

The model assumes correct resolution and complete attachment metadata. It cannot protect against a lying resolver, a forged approval input or a different unmediated delivery path. Linked documents, inline content, mutable mailbox state, concurrent edits, recipient-specific policy, caller authentication, approval expiry/replay and UI behavior are outside scope. Frozen fixtures do not prove production snapshot binding. No attack, model persuasion, actual delivery or production containment is measured.

For a mail integration, resolve what each operation would actually send, including files already in drafts and forwarded messages, then apply attachment permission before delivery. Verify the real integration with text-only and approved-file controls and check the actual transport sink; these synthetic results alone do not establish enforcement in a deployed connector.

## Technical-only contents

experiment.py, test_experiment.py, results.json and this README. No social drafts, private source documents, editorial rankings or social-only visuals are part of the repository.
