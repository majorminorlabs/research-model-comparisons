# Release checks

Before preparing a commit, enable the repository hooks:

```sh
git config core.hooksPath studies/inkling2-mini-vs-qwen36-35b-a3b-rtx-3090/.githooks
```

The commit hook checks staged whitespace and scans every staged file. The push
hook scans proposed commits and all files in their trees. The scanner checks
machine paths, private markers, personal details, credential patterns, public
keys, allocation identifiers, and network addresses. It also scans files
inside `.tar.gz` archives.

Keep raw operational records and local originals outside the public release
tree. Preserve the research inputs and results needed to reproduce the study.
Do not put model weights in Git; publish the exact upstream identity, revision,
filename, size, and hash instead.

If a factual technical detail triggers a rule, document a path-specific
exception in `scripts/reviewed-content.json` using the exact file SHA-256, rule
name, and reason. A content change invalidates that exception. Never exempt a
real secret or private credential.

The release checklist and its audit record must be complete before handing the
package to an article writer. External GitHub or site publication still
requires explicit human authorization.
