# Documentation homes

Every document in this repository lives in exactly one home, named by its kind in
[`.agents/local/repository-scope.json`](../.agents/local/repository-scope.json)
under the [repository scope protocol](../.agents/protocol/REPOSITORY_SCOPE_V1.md).

| Home | Kind | Holds |
|---|---|---|
| [`specs/`](specs/README.md) | authority | Accepted and proposed governing Specs and their index |
| [`changes/`](changes/) | change | Change Briefs, delivery records and stop records for one change |
| [`rationale/`](rationale/) | rationale | Design provenance of rules and models: source reviews, scenario probes, formalized mechanism specs |
| [`evidence/`](evidence/) | evidence | Sanitized, bound evidence for a named delivery |
| [`conformance/`](conformance/) | conformance | Conformance records against exact authority and implementation revisions |
| [`guides/`](guides/) | guide | Task-oriented guides for maintainers, Agents and adopting consumers |
| [`releases/`](releases/) | release | Release notes and versioning policy |
| [`bootstrap/`](bootstrap/) | archive | Historical bootstrap material, kept readable, not active |

Historical evidence stays readable without being loaded as the control plane.
