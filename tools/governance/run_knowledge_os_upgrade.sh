#!/usr/bin/env bash
# Smoothly initialize KnowledgeOS Vault, ingest 2026-12-20 sanitized engineering
# evidence records, and non-destructively migrate legacy llm-wiki raw sources.
#
# All records enter as `--access local` Candidates awaiting human `knowledge-os approve`.
# Zero auto-approval, zero secrets, zero modification to legacy llm-wiki files.

set -euo pipefail

KOS_REPO="/Users/yanfenma/workspace/project/knowledgeOS"
VAULT_DIR="/Users/yanfenma/workspace/project/knowledge-vault"
STATE_DIR="/Users/yanfenma/workspace/project/.knowledge-os-state"
SEED_DIR="/Users/yanfenma/workspace/project/artifacts/knowledge-os-seed-20261220"
LLM_WIKI_RAW="/Users/yanfenma/workspace/project/llm-wiki/raw"

cd "$KOS_REPO"

echo "=== 1. Ensure Vault & Run KnowledgeOS Doctor ==="
uv run --locked python scripts/setup_vault.py --vault "$VAULT_DIR"
uv run --locked knowledge-os --vault "$VAULT_DIR" --state "$STATE_DIR" doctor

echo "=== 2. Ingest 2026-12-20 Sanitized Engineering Evidence (technology / local) ==="
for src in "$SEED_DIR"/2026-12-20-*.md; do
  if [ -f "$src" ]; then
    echo "Ingesting: $(basename "$src")"
    uv run --locked knowledge-os --vault "$VAULT_DIR" --state "$STATE_DIR" \
      ingest --domain technology --project multi-agent-governance --access local "$src"
  fi
done

echo "=== 3. Non-Destructively Migrate Legacy llm-wiki Raw Sources (local) ==="
for src in \
  "$LLM_WIKI_RAW/daily-thoughts/dt-2026-08-05.md" \
  "$LLM_WIKI_RAW/daily-thoughts/dt-2026-08-07.md" \
  "$LLM_WIKI_RAW/sources/2026-05-02-karpathy-llm-wiki.md"; do
  if [ -f "$src" ]; then
    echo "Migrating legacy raw source: $(basename "$src")"
    uv run --locked knowledge-os --vault "$VAULT_DIR" --state "$STATE_DIR" \
      ingest --domain personal --project llm-wiki-migration --access local "$src"
  fi
done

echo "=== 4. Done! Next Steps ==="
echo "1. Open $VAULT_DIR in Obsidian to inspect 08-AI-Generated/ candidates."
echo "2. Approve verified candidates:"
echo "   cd $KOS_REPO && uv run --locked knowledge-os --vault $VAULT_DIR --state $STATE_DIR approve --domain technology <CANDIDATE-ID> --reviewer 'owner'"
echo "3. Compile 09-Wiki derived pages:"
echo "   cd $KOS_REPO && uv run --locked knowledge-os --vault $VAULT_DIR --state $STATE_DIR wiki sync --domain technology"
