# Workflow definition archives

Read-only exports of production workflow definitions from the live
PostgreSQL store (`svc_workflow_dogfood_clean`), taken before authoring the
next version. Archives exist to eliminate orphan state: every definition that
has ever governed production is committed to git with its digest.

| File | Definition | Version | Digest (prefix) | Status |
|---|---|---|---|---|
| `global-stall-governance-recovery-v1/v8-published.json` | `global-stall-governance-recovery-v1` @ domain `cdb96dbf` | v8 (`d0f29c77-0ffa-49fb-9bbd-8f8558e6fbd9`) | `6863ee3f789c…` | PUBLISHED (superseded by v9 after publication) |
| `global-stall-governance-recovery-v1/v9-workbench-first.json` | same | v9 proposal (`v9-workbench-first`) | n/a (proposal) | authored here; published only after the carrying PR merges |
| `blog-publishing/v10-published.json` | `bip_article_pipeline_v5_blog_author_202609` @ domain `f9b5682c` | v10 (`e4d53299-252b-4f92-ba56-f42e9c53a717`) | `085ec26f6a41…` | PUBLISHED — **transitional historical baseline**: its inline body/base64 passthrough upgrade is superseded by the workbench reference-mode pipeline (`mayf3/mayf3-hybrid-workbench#4` + `mayf3/dsh-agent-core#720`); future blog-domain artifacts must flow by reference through the content-addressed exchange |

Provenance, export shape and reproducibility:

- Export query: one read-only `SELECT … json_build_object(…)` per definition
  joining `workflow_definition_versions`, `workflow_definitions`,
  `workflow_node_definitions` and `workflow_transition_definitions`; no
  production writes, no schema changes.
- `v9-workbench-first.json` carries the exact Workflow Authoring API payload
  shape (`createDraftVersion` with `semanticModelVersion: 3`, then
  `replaceDraftGraph` with snake_case node/transition fields as required by
  `ReplaceDraftGraphBody`), the endpoint contract, and the governance
  DOMAIN_OWNER principal that must mint the direct token.
- The v9 proposal preserves the battle-tested v8 contracts verbatim where not
  listed in `changesFromV8`; in particular the `return_3_2` five-field
  engine-aligned submission schema is byte-identical to v8.
