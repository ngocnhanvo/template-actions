# ESC → Template source-port checkpoint — 2026-12-26

## Scope (approved)
Transfer reusable ESC.vn updates to Template Astro, PHP and Actions. Preserve project-owned configuration, behavior, source data, SEO image basenames, existing theme identity, optional module packaging and deployment transport. Never copy another tenant's API keys, secret values, customer data, site-specific content or deployment endpoints.

**Production testing and deployment are explicitly excluded**: template.thegioihosting.io.vn is unavailable. Use offline fixtures, static checks and GitHub Actions on isolated source branches; no live calls, FTP, release dispatch, production database updates or real LLM requests.

## Baselines
| Component | Template base | ESC reference |
| --- | --- | --- |
| Astro | c9dfd9c7545786649186b46aee789a0e8c15d0c9 | bc7bc37413a9aa9372a991115fba29a5069e0a0e |
| PHP | 4cf3039310d933ebf5d5faeb12820a30712d7045 | 7008b8818924eeb983dc76a01cdc30cf57f519c1 |
| Actions | 6824e9c45b78826fc0c6c29cb7d8e030f94316f1 | 2c3a768eeef928138258329c0e80dfcb0f749e03 |

## Work packages
- Security: signed session validation (expiry, tenant/customer access, fail closed), authenticated/tenant-origin write guards, WordPress HTTP/image/author/XML-RPC protections, release allowlist and obsolete entrypoint audit.
- Live Build: existing Page edits / Product / Post / ESC Table dependency, nested mounts, event-order and Full Build fencing, signed scoped publication, rollback, exact ACK/CAS, image names, stale status and independent timer, safe transport diagnostics. No automatic enabling or release.
- Builder: stable column metadata ID and input types, row 2 label fallback, WP Editor, compact labels, checkbox sizing, exact red delete mark and bottom-right confirmation, item AJAX, nested ownership, visibility, language and edit form, preview CSS and right pane.
- ESC AI: independent Planner/Response configuration, tenant-local branding/locale/LLM, logged two-stage harness, safe exact-response caching and spam/limits, streaming UI and admin history. No provider credentials or real calls.
- Reusable seasonal profiles and regression checks, without ESC-specific artwork/content.

## Integration
Feature branches `port/esc-{security,live,builder,ai}-20261226` are separate from integration branch `port/esc-integrated-20261226` in each repository. Each change will be diff-reviewed; overlapping paths require explicit reconciliation. Run source regression, PHP/JS syntax, offline Mini/Live fixtures, signed deployment transport contracts, WordPress sitemap source, synthetic Chromium Builder and chatbox contracts and new feature-specific tests on the exact integrated SHAs. Only fast-forward source branches after verification; do not dispatch production or deploy. Sync Astro github branch if its current HEAD is an ancestor. Clearly report any unverified test/feature.

## Current checkpoint
Integration branches created from exact baselines. The four implementation work packages are in progress; no default refs or production altered.
