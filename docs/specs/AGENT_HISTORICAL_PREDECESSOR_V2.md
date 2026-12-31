---
spec_id: AGENT_HISTORICAL_PREDECESSOR_V2
status: proposed
spec_kind: implementation
authority_level: governing_spec
implementation_authority: contracts
scope:
  - agent-development-governance
governed_by:
  - AGENT_DEVELOPMENT_GOVERNANCE_V1
external_authorities: []
supersedes:
  - AGENT_HISTORICAL_PREDECESSOR_V1
superseded_by: null
owners:
  - mayf3
---

# Historical predecessors and local ownership

## 1. Goal

Keep the shared distribution independent of a particular consumer's history.
Preserve the identity and meaning of every previously pinned revision.

## 2. Scope and non-goals

This whole successor governs the governance source, its distribution and
upgrade planner. No consumer migration, automatic deletion, historical rewrite,
release, new exception mechanism or adoption is authorized.

## 3. Authority and dependencies

Governance V1, especially CTR-GOV1-001, 002, 004, 009 and 014, governs this
change. The local layer-0 boundary reserves concrete registrations to their
owners. This replaces the entire V1 predecessor policy and no other authority.
Source acceptance must precede implementation.

## 4. Current State

STATE-HP2-001 at e514f1794b4932f3035b14a41b395dd7adaddf09, observed on
2026-12-31 at 14:16 +08 on a clean source checkout. The working distribution
contains a fixed historical check. Basis OBS-HP2-001.

## 5. Observations

OBS-HP2-001 at the coordinates of STATE-HP2-001. The source maintainer's
inspection of the distribution manifest, its builder, the registered tool
and Spec format §2.8 found one consumer's repository, original bytes'
digests and successor identities shipped to everyone. The deterministic
manifest check passed. The tool requires separate activation. No consumer
execution or consent was inferred.

OBS-HP2-002 at the same coordinates. Inspection of tools/vendor.py,
existing_vendor_errors and plan_vendor, shows that the next lock lists
only incoming files. Removing an entry from the source alone can therefore
leave an old executable outside the replacement lock.

## 6. Claims and assumptions

CLM-HP2-001 (SUPPORTED) Keeping a registration inside the shared package
couples it to an upper-layer owner even when execution is optional.
CLM-HP2-002 (SUPPORTED) An upgrade needs a disposition for a prior managed
path that leaves the inventory. Already-pinned consumers are assumed to
retain their own complete adoption history. Actual adoption is unknown.

## 7. Evidence relations

EVD-HP2-001 links OBS-HP2-001 to CLM-HP2-001, SUPPORTS. The tracked bytes
at the exact state above establish the dependency, not any runtime use.
EVD-HP2-002 links OBS-HP2-002 to CLM-HP2-002, SUPPORTS. The two inventory
loops at that same revision suffice for the possible leftover path. This
is source inspection, not evidence that a real consumer upgraded.

## 8. Decisions

DEC-HP2-001. The source owner places consumer-specific evidence, registration
and any adapter under consumer-local authority. Preserve the general
whole-authority checker and retire the dedicated distributed execution
path. Retain V1 at its historical coordinates. A switch or optional package
would still require maintaining the registration here.

DEC-HP2-002. The source owner chooses explicit local disposition before a
managed file leaves an installed inventory. Silent deletion and silently
dropping ownership both lose information.

## 9. Contracts

### CTR-HP2-001 — Shared distribution

New implementations MUST exclude the single-consumer checker, its registration
and invocation guidance from the active distribution and source execution
paths. The source MUST retain the superseded record, backlinks and a pointer
to the previous exact distribution. Generic schema and JSON checks MUST
continue rejecting replacement of a predecessor without governing identity. They MUST NOT infer that
identity from content, a hash or a local override. No single-consumer
fallback may run on error, retry or recovery.

### CTR-HP2-002 — Upgrade boundary

Before any writes the source installer MUST compare the prior managed paths
with the incoming inventory. A retired managed path still present, including
a modified file, directory or symbolic link, MUST stop the upgrade even with
the dirty-file option. It MUST NOT be deleted by the installer. After separate
consumer-authorized removal or relocation, absence of that retired path
alone MUST NOT prevent an upgrade. Still-managed inputs retain their integrity
requirements. No other missing file is excused by retirement. An installation
without a previous lock conveys no authority to change unrelated local files.

### CTR-HP2-003 — History and recovery

Existing exact pins and adoption decisions MUST remain unchanged by this
source change. A prior consumer that needs the historical check MUST retain
its approved revision until its own owner decides the replacement. New
source recovery MUST NOT re-enable the retired path. Restoring an earlier
consumer adoption requires that consumer's complete approved prior snapshot
including its lock, files and any separately retired material. It MUST NOT
alter accepted Spec history or imply new acceptance.

## 10. Acceptance

### ACC-HP2-001 — Distribution and ordinary validation

- Contracts: CTR-HP2-001, CTR-HP2-003
- Method: inspect the rebuilt inventory, shipped instructions, source entrypoints
  and fresh installation. Run normal and missing-authority transition cases.
- Environment: clean source checkout and disposable consumer, no network.
- Required evidence: exact revisions, inventory diff, checker results and
  historical pointer readback.
- Expected result: no executable registration or fallback, ordinary complete
  transitions work, missing identity still fails, old coordinates remain readable.
- Failure condition: any active binding, inferred permission or unreadable record.

### ACC-HP2-002 — Upgrade and rollback

- Contracts: CTR-HP2-002, CTR-HP2-003
- Method: exercise prior managed file present, modified, symlink and absent,
  dirty option, unrelated missing kept file, repeat, clean install and rollback.
- Environment: disposable local repositories with a fixed prior snapshot.
- Required evidence: exit codes, before and after inventory and tree identities,
  exact prior and new source revisions.
- Expected result: refusal leaves the target unchanged. Authorized local retirement
  permits the planned upgrade. Repeating the new installation cannot revive
  the executable. Full rollback restores the old tree.
- Failure condition: automatic deletion, lost accountability, unexpected
  restoration, acceptance by implication or incomplete rollback.

## 11. Alternatives and disposition

ALT-HP2-001. Retaining the specific tool as an implicit exception conflicts
with DEC-HP2-001. A parameterized escape from ordinary validation would relax
the historical identity rule. Neither is selected.

## 12. Migration, compatibility, and rollback

V1's exact prior distribution is
[090efe88](https://github.com/mayf3/agent-development-governance/tree/090efe88d918dcdc388bfac91248a25a0e151abe).
Keep implementation changes in a subsequent versioned REUSE delivery.
For a planned upgrade, compare both inventories in an isolated checkout.
The old lock plus any retained retired path is a stop state. The local owner
may keep the old pin or prepare a complete reversible transition. An interrupted
operation requires inspection and restoration of the exact pre-state before
retry. No global transaction, external installation or consumer action is claimed.

## 13. Open questions

```text
OPEN_OWNER_DECISIONS = NONE
NORMATIVE_TBD = NONE
UNRESOLVED_AUTHORITY_CONFLICT = NONE
PARTIAL_SUPERSESSION = NONE
```
