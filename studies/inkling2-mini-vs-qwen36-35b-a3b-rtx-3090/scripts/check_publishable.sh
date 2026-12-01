#!/bin/sh
set -eu
cd "$(git rev-parse --show-toplevel)"
# Check human-authored source and documentation only; benchmark transcripts may
# intentionally preserve trailing spaces emitted by the evaluated models.
study=studies/inkling2-mini-vs-qwen36-35b-a3b-rtx-3090
git diff --cached --check -- "$study/README.md" "$study/RUNBOOK.md" "$study/CONTRIBUTING.md" "$study/docs" "$study/scripts" "$study/.githooks" "$study/.gitignore"
