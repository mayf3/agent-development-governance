# Replay a distribution change

Use a full clone with the candidate committed. Both diagnostics below are
optional source tools. The distribution, normal CI jobs and consumer
acceptance process do not run them automatically.

## Installed behavior

```sh
python3 -B tools/build_manifest.py --check
python3 -B tools/replay_consumers.py
```

The replay reads the committed HEAD and the stable v1.1.0 commit fixed in
[the script](../../tools/replay_consumers.py). Local edits are excluded.
Four independent runs compare two versions on two synthetic inputs.

- **Empty** starts with no index. Follow the proposed workflow reference
  and the adoption authority in the installed template.
- **Proposed** starts with a stable preparation, including its local index.
  On POSIX the fixture sets the existing verification script to 0755, as
  a user might do to launch it directly. Compare `tool_permissions` and
  `mode_changes` before and after replacement. Other systems skip the
  POSIX observation.

Each arm checks the proposed lock, installed files, literal entrypoints and
rejection by the acceptance check. It compares the original Git tree with
the tree after reverting the update or verifying a no-op. Git records the
executable flag separately from file contents. Restoration of the Git tree
alone does not imply that every filesystem attribute was restored.

Read `coverage`, `status` and the per-sample classification together.
Four completed arms establish coverage. The candidate can still fail if a
permission changes. When a shared setup fails, the comparison remains
inconclusive. No input here is an actual consumer or an adoption decision.

## Integration snapshot

With Git supporting `merge-tree --write-tree`, supply full, locally
available commit IDs. Use an integration commit whose first and second
parents are the base and the candidate respectively.

```sh
python3 -B tools/check_integration.py --base "$BASE_SHA" \
  --candidate "$HEAD_SHA" --integration "$MERGE_SHA"
```

The diagnostic compares the ordered parents and recomputed tree. It
rebuilds each manifest from its listed regular Git blobs. Run the separate
manifest check for inventory completeness. A successful offline snapshot
covers these exact commits. It cannot establish current remote state.

`same_distribution` compares manifest bytes. Read `listed_mode_changes`
separately. An empty object means both verified lists have equal path and
mode maps. A null report field means comparison was unavailable. A null
side of a changed path means it was unlisted on that side. A digest match
can coexist with a changed flag. The flag observation leaves the snapshot
exit code unchanged. Check direct launch independently when required.

Optional live readback uses `--pr`, `--branch refs/heads/...` and an optional
`--required-base` defaulting to the integration base. Use only when authorized
for this repository and with network access. These separate observations
check the candidate, PR, main and merge ref. They provide no atomicity
guarantee. Exit 0 means the selected snapshot checks passed, 1 means they
were inconclusive or failed, and 2 means invalid arguments. A stale pair
requires another affected-scope assessment. No mode grants merge authority.
