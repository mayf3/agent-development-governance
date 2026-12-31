# Can a revised checker establish more?

The old checker could admit three lines `{}`, `!`, `{}`. Its observation
(first, last and length) coincides with a valid three-line file. No rule
using only that observation can distinguish them. Read the missing evidence.

This exercise holds the question fixed. Can we admit the *observed file*
as a nonempty sequence of valid records? An empty file offers no witness.
The new rule withholds admission as UNKNOWN. A malformed record is a FAIL.
Neither result proves rotation or the behavior of the writer.

## Why the change qualifies

[The protocol](../../.agents/protocol/MODEL_CODE_CONFORMANCE_V1.md#15-comparing-revisions-of-a-decision-rule)
distinguishes strict gain from completeness. [Jsonl.lean](Jsonl.lean)
proves both for arbitrary lists of line-validity bits. All required records
remain admissible. A bad interior record witnesses strict improvement
independently of the empty-file policy. Counting blocked inputs alone could
reward an unusable checker. The independent positive obligation prevents that.

[The implementation replay](replay.py) writes only temporary synthetic
files using the alphabet `{}\n` and `!\n`. It checks 511 files of lengths
0 through 8 against the baseline function in its Git snapshot, the frozen reader and the
executable Lean definitions. The corpus includes 8 valid files, 120 files
with a hidden interior error, and one empty input. It checks unchanged file
bytes, exact failure location and evidence scope. It does not observe other
system effects. The terminal success digest covers the observed bytes only.
Verify that digest and file generation again at use time. Inspect changed
files anew. Do not infer atomic snapshots from metadata.

## Reproduce in reviewed local checkouts

Use a full governance history including `8decdd6ff53693d69bfc84b23f9dfb632eea9c28`.
Set `P` to a clean primitives checkout at the model commit below. The Lean
version for these two examples is 4.19.0. Work in a fresh directory `OUT`.
Review both revisions before executing code. The replay runs the baseline
checker as committed at that revision and the frozen reader
[jsonl_reader.py](jsonl_reader.py), extracted from this repository's platform
checker at `80c6c96fcdfebbbd249f5aad9690726cc2279182` before the platform body moved to `mayf3/agent-control`.
It never runs service entry points.

```sh
G=$(git rev-parse HEAD)
M=a4aaf7d5c24ba922e2d2a54d77c14f620111ba50
S=91a436862967b858b3a822ea321aa420ef0b3284
test "$(git -C "$P" rev-parse HEAD)" = "$M" || exit 1
OUT=$(mktemp -d)
python3 -IB tests/test_rule_evolution.py -v
python3 -IB examples/rule-evolution/replay.py --implementation-revision "$G" \
  --model-repo "$P" --output "$OUT/jsonl"
```

Rebuild the table and kernel receipts separately in the primitives checkout.
Use its local assurance/README.md
or an equivalent local snapshot. Verification requires the pinned Plausible
dependency, which can be supplied via `--plausible-cache`.

```sh
(cd "$P" && python3 -IB assurance/export_rule_table.py --output "$OUT/table.json" &&
 python3 -B assurance/verify.py --receipt "$OUT/kernel.json")
```

Obtain `KERNEL_SHA256` from that trusted run and confirm the export digest
against the reviewed table below. Freeze the expected implementation
revision, spec reference and profile digest outside the candidate as well.
The example pins identify this fixture. They do not authenticate a checkout.

```sh
python3 -IB tools/check_rule_evolution.py \
  --model-revision "$M" --implementation-revision "$G" --spec-revision "$S" \
  --profile-sha256 2a2f7627da8faa17696d67467bb4466e530ee864e45d360196dd8ed3415ca238 \
  --table "$OUT/table.json" \
  --table-sha256 dc6afa8718fa1f532c01d125ca5db4d4b5fdc77edc1d8bcb776c664d5455c210 \
  --kernel-receipt "$OUT/kernel.json" --kernel-sha256 "$KERNEL_SHA256" \
  --output "$OUT/binding"
```

- [profile.json](profile.json) freezes eleven exact Lean statements, their
  symbols and a model revision. Each needs both substitution controls.
  [table.json](table.json) is the reproducible export used by offline tests.
- The aggregate pairs the kernel proof of `fold_exact` with the implementation
  comparison on the initial state, all 512 transitions and 32 terminal
  observations. This finite part includes unreachable states. See `check.json`,
  `conformance.json` and `adapter.json`. The tool also checks 69,905 abstract
  lists through length four and 22,620 nonempty decision sequences encoded
  in JSON with distinct fixture IDs, empty effects and unmeasured costs.
  The runtime repeats the decision check using sets on the original inputs.
- For evidence transfer, use protocol section 14 with `rule-evolution.fold-exact`
  for both requirements. Its statement digest is
  `196c4f39f5785a1e4c194321719114bef794c17686a1fd6a2eeed8d16a7ce186`.
  Use the reviewed governance commit for mapping, verifier, implementation
  and adapter, `S` for spec, and independent digests of all three receipts.
  Preserve the scoped verdict. The kernel did not verify Python, Lean code
  generation, the OS, the exporter, the file parser or deployment.

## Progress and limits

The separate progress model (`RuleEvolutionProgress.lean`, with its test) moved to
`mayf3/agent-control` under `formal/` together with the platform lifecycle model it
imports; this repository keeps the model of its own scope protocol only. It uses
Lean 4.37.1. Run `python3 -IB tests/test_rule_evolution_progress.py -v` there with
that toolchain installed. A skip supplies no proof. A takeover can undo a progress step
forever. Given complete ticks, an enforced service window W, initial rank r,
persistent takeover budget B and authentic handoff acknowledgements, remaining
work decreases. Exit or acknowledged transfer occurs within (2B + r)W ticks.
Cancellation counts as terminal. Transfer ends the current custodian's turn.
Neither guarantees original task success or wall-clock latency.

Keep product authority, cost limits and observation coverage in the consuming
project. A stronger contract requires its own comparison and acceptance.
No example changes a consumer configuration or authorizes a rollout.
