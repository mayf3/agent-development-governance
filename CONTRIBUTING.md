# Contributing

This repository publishes governance rules that other repositories may vendor as local authority. Changes therefore require more discipline than ordinary documentation edits.

## Before changing normative content

1. Read `AGENTS.md`, `.agents/README.md`, and `.agents/local/README.md`.
2. Run the Spec-governance Skill in `PREFLIGHT` mode.
3. Identify whether the work is `REUSE`, `AMEND`, `SUPERSEDE`, or `NEW`.
4. Do not mix a normative governance change with unrelated tooling or product work.

The bootstrap Spec is `superseded`. [Governance V1](docs/specs/AGENT_DEVELOPMENT_GOVERNANCE_V1.md) is accepted on `main`. See the [Spec index](docs/specs/README.md) for lifecycle status and [current status](README.md#current-status) for stable publication, working candidate and implementation progress.

## Pull request boundaries

A normative governance PR should:

- state the exact authority and stable IDs it changes;
- preserve accepted Decision and Contract meaning under existing IDs;
- use new stable IDs for strictly additive accepted amendments;
- use a new Spec and whole-Spec supersession when existing meaning changes;
- include an independent semantic review bound to exact commits;
- leave product-specific rules in the consuming repository.

Tooling PRs must state whether they affect only distribution integrity or also change governance semantics. Passing tests does not substitute for semantic review.

## Validation

Use a clean checkout on macOS or Linux with Git 2.43+, Bash and Python
3.12 (the CI version). Keep the environment and bytecode outside the
checkout. For complete model checks, have Lean 4.19.0 or 4.36.0 available
through elan or on PATH. CI verifies the digest of the Linux 4.36.0 archive.
No Mathlib is needed.

```bash
envdir="$(mktemp -d)"
python3.12 -m venv "$envdir/venv"
source "$envdir/venv/bin/activate"
python3 -m pip install jsonschema==4.26.0
python3 -B tools/build_manifest.py --check
python3 -ISB .agents/tools/check_repository_scope.py . --require-scope
python3 -ISB .agents/tools/check_repository_boundary.py . --require-boundary
python3 -B -m unittest discover -s tests -v
PYTHONPYCACHEPREFIX="$envdir/cache" python3 -m py_compile tools/*.py .agents/tools/*.py tests/*.py
bash -n tools/publish_bootstrap.sh
git diff --check
```

Expect a current manifest, two OK checks and passing tests. Inspect skips.
Without Lean the model tests skip locally. A run with skips cannot establish
those proofs. The boundary check reads the actual filesystem, including
untracked files. If desktop metadata interferes, repeat in a fresh Git
checkout. Preserve the original files and the required scan coverage.
Older pins containing the historical adapter also need PyYAML 6.0.3.

If distributed inputs changed, regenerate the manifest with `python3 tools/build_manifest.py` and review the diff before committing. After committing, run `python3 tools/replay_consumers.py` from a full clone for clean-checkout vendor round trips at the exact `HEAD`. The [delivery preview](docs/guides/DELIVERY_REPLAY.md) explains the synthetic inputs and how to check a PR combination.

## Release discipline

- Draft versions use a prerelease suffix.
- Stable tags are immutable.
- A changed governance meaning receives a new release version.
- Release notes identify normative changes separately from tooling or editorial changes.
- Stable publication requires the exact-Head review, authorized acceptance and release checks in the versioning policy.

See `docs/releases/VERSIONING.md`.

## Feedback and examples

Use the repository's [pull requests](https://github.com/mayf3/agent-development-governance/pulls)
for changes and [issues](https://github.com/mayf3/agent-development-governance/issues)
for public, reproducible feedback. Include a minimal synthetic example and the
expected and actual outcomes. Keep personal data, private paths and restricted
artifacts out of Git history, attachments and reports. A public issue or pull
request is unsuitable for confidential reports. No private reporting channel
or response deadline is promised here. Use only a channel confirmed by the
maintainer for the material in question.

## Checking a pull request

The [trusted comparison](.github/workflows/trusted.yml) starts from main
after the PR's verify workflow completes. It resolves the exact head to an
open PR against main, reads the merge tree as data and checks its ordered
parents against both the pinned commits and the live refs. A separate job reports
`trusted-repository` on the PR head. Candidate tests run as
`distribution-integrity` with read-only permissions. Check both results and
the actual branch settings. A skipped, missing or stale comparison cannot
supply merge evidence. Refresh a stale branch against main and recheck
affected changes. Do not substitute a green push job for a PR comparison.

To reproduce in a clean full clone, check out the exact base with the
candidate and GitHub integration objects already fetched. Run
`bash .github/trusted-check.sh "$BASE" "$HEAD_SHA" "$MERGE_SHA"`.
The local check verifies both parents, scope and boundary. The PR workflow
also checks live refs. A policy or workflow change still needs independent
review of its effect on the next merge.
