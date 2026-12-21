# Development dependency security

This is infrastructure maintenance, not scientific validation or a security
certification. Both the production and full dependency trees are audited in CI.

The original 15 npm warning entries represented three underlying advisories.
Two published fixes remain pinned:

- `fflate` 0.7.5 replaces 0.7.3, fixing
  [malformed ZIP64 archive handling](https://github.com/advisories/GHSA-px8p-9vwx-vf98).
  The override stays within the existing 0.7 release line used by font/OG tooling.
- Only `@esbuild-kit/core-utils`'s old esbuild is overridden to 0.25.12, matching
  Drizzle Kit's already installed supported release line and fixing the
  [development server CORS issue](https://github.com/advisories/GHSA-67mh-4wv8-2f99).
  Other esbuild consumers retain their own versions.

The Cloudflare Vite plugin and Miniflare pin older `ws` releases. Both use
scoped overrides to 8.23.1 for [GHSA-37g9-w4hg-h9qr](https://github.com/advisories/GHSA-37g9-w4hg-h9qr).
Recheck both dependency paths with `npm ls ws` when upgrading the toolchain
and retire the overrides once the parent packages ship fixed versions.

## Local braces guard and withdrawn advisory

GitHub withdrew [GHSA-vfj7-8cjw-p6xm](https://github.com/advisories/GHSA-vfj7-8cjw-p6xm)
on 2026-10-23. This accounts for the disappearance of eight related audit
entries, not a change in the installed `braces` 3.0.3 parser. The local depth
limit remains a robustness precaution, independent of the audit result.

`scripts/guard-braces.mjs` adds a local parser guard before creating a nested AST
node. It rejects brace **and parenthesis** nesting beyond 100 with a controlled
`SyntaxError`, before recursive compilation, expansion or invalid-input cleanup.
The normal parser still handles escaping, quoted literals and character classes.
This does not make arbitrary regular expressions or expansion sizes safe. The
tools must only process trusted project configuration; do not expose them as a
service for untrusted glob patterns or accept caller-supplied AST objects.

The installer verifies the entire upstream parser's SHA-256 and exact package
version before changing it, handles every locked copy, and is idempotent. Unknown
source bytes or a changed version fail closed for manual review. It preserves
the upstream MIT licence, package identity and version. Only installed
`node_modules` is patched; no third-party source is vendored or relicensed.

`npm run security:audit` now requires a successful full npm audit with zero
findings and verifies every installed guard. There are no advisory exceptions.
A clean audit reflects the registry's current data, not proof of safety.

## Installation, checks and retirement

Use `npm ci`, which runs the guarded postinstall. If lifecycle scripts are
disabled, run `npm run postinstall` explicitly. `npm run security:verify`, and
the development/build/lint pre-hooks, reject missing or modified guards.

Run `npm run security:audit`, typecheck, lint and `npm test`. Regression coverage
includes normal glob expansion and matching, deep patterns, guard integrity,
audit rejection, ZIP round-trips/malformed ZIP64 input, font/OG rendering,
Drizzle schema generation and the old loader's esbuild transform interface.
Potentially hanging input tests run in bounded child processes.

When upstream publishes a fixed release, review its change, upgrade the lock,
remove the local parser patch and retain regression tests.
Do not delete the current guard merely
to silence an installer error after a dependency update. Revisit the scoped
esbuild and fflate overrides when their parents adopt fixed versions themselves.
