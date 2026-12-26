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
All four work packages integrated. Exact source acceptance pins:
- Template Astro: `c4cc744ea6685514cbbd4a95fa104bc81fd6b9e7`
- Template PHP: `b73c1563407d73a666f141227d97892d41fe5da1`
- Actions source contract commit: `f83a6e213ffb21baae466cc1bdb6f1f037f5d164`
- Original Visual Builder browser fixture dependency correction: `6fe3501f29c89d88f37363d01677400d8163ef6b`

Final offline verification (7/7 success, no production operations):
- [ESC port - template-mini-staging-ci (NO PRODUCTION)](https://github.com/ngocnhanvo/template-actions/actions/runs/51916115553): PASS
- [ESC port - template-source-regression (NO PRODUCTION)](https://github.com/ngocnhanvo/template-actions/actions/runs/51916115585): PASS
- [ESC port feature fixtures (NO PRODUCTION)](https://github.com/ngocnhanvo/template-actions/actions/runs/51916115546): PASS
- [ESC port - template-wordpress-sitemap-ci (NO PRODUCTION)](https://github.com/ngocnhanvo/template-actions/actions/runs/51916115538): PASS
- [ESC port - template-chatbox-ci (NO PRODUCTION)](https://github.com/ngocnhanvo/template-actions/actions/runs/51916115544): PASS
- [ESC port - template-deploy-contract-ci (NO PRODUCTION)](https://github.com/ngocnhanvo/template-actions/actions/runs/51916115543): PASS
- [ESC port - template-visual-builder-ci (NO PRODUCTION)](https://github.com/ngocnhanvo/template-actions/actions/runs/51916413085): PASS
- Astro: 51 Vitest files / 293 tests plus 9 Node-native tests, all passed.
- Fake provider: 20 sequential and 20 simultaneous requests share one successful two-stage Agent turn per exact message; zero real provider calls. Locale/prompt/RAG, spam/context, quota and UUID partition tests pass.
- Visual Builder: actual PHP callbacks + synthetic Chromium save and readback, row-only refresh, nested delete isolation, column identities, 24 local entrypoint includes and seasonal fixtures passed.
- Live Build: nested dependency/guards, exact revision and epoch, signed staging/overlay, SEO and product/post/page fixtures, timer and existing Full Build transport verified offline.
- Standalone source and portable deployment allowlist updated. No FTP, deployment dispatch, real LLM calls, production data writes or live-site acceptance.

## Operator prerequisites (when the site is available)
- Provision a unique strong `ESC_SESSION_SECRET` **in the Template Node runtime environment**, separate from Vite/build inputs. Missing or invalid runtime key fails closed. Legacy unsigned cookies are intentionally invalid.
- Keep project-owned LLM keys and provider priorities in Template settings; no credentials copied. CAPTCHA/proxy-IP trust remains opt-in until verified.
- Live Build is disabled by default. With deployment path restored, provision the private work spool, tenant settings/signing and validate Page/Product/Post/ESC Table publication before enabling. The seasonal scheduler and independent clone renderer likewise require tenant-specific verified adapters; do not enable automatically.
- Manual PHP release has a fixed allowlist for reusable changed runtime files, validates destination identity/paths, hash/readback and rollback; no release invoked during this port. If the production site is repaired, perform real-site acceptance before enabling the features.
- Source branches can be promoted without triggering production; retain isolated integration branch and exact CI history for rollback/reference. One-time CI workflow files are removed from the default branch; manual source QA remains available via `template-feature-fixtures-ci.yml`.
