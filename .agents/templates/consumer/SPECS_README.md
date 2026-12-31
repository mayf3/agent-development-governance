# Governing Specs

Governing Specs live at stable paths:

```text
docs/specs/<SPEC_ID>.md
```

Syntax and lifecycle are governed by:

```text
.agents/protocol/SPEC_FORMAT_V0.md
.agents/protocol/SPEC_GOVERNANCE_V1.md
```

Lifecycle:

```text
proposed | accepted | superseded | withdrawn
```

`withdrawn` is terminal and reachable only from `proposed`; a withdrawn Spec keeps
its record and index row, with the reason, and carries no implementation.

Implementation progress, verification coverage, runtime state, and conformance are separate dimensions and are not written into Spec lifecycle.

At PREFLIGHT, check these conditions when reusing an existing Spec for implementation:

```text
status in implementation base = accepted
implementation_authority = contracts
requested work within active Contract scope = yes
```

Repository Spec index:

| Spec ID | Status | Kind | Scope | Supersedes |
|---|---|---|---|---|
| Add entries here | | | | |
