# Template Mini Build: isolate and replay before release

This is a **staging/source port**, not a publisher. Default: no WP hooks, no SSG
markers, no automatic queue, no write to any site and no change to Full Build.
Do not add the journal to the legacy production PHP release allowlist.

## Ported from ESC.vn
- ESC PHP revision/CAS journal: 20cdf52df95248b0be88b4243e86b695a9f436c9.
  Template uses a separate option; an old snapshot ACK never clears a newer save.
- Astro dependency/fragment boundaries and bounded Astro component compiler:
  10ca35e1040d0ef9c842de0dcb82ff4d924340bd. ESC-only domain/TLD exceptions
  were omitted. The compiler uses the original Template Table components.
- Offline exact-block patch and closure checks adapted from VPS 6aa35824d1da535cb267eda436916ece88347a01.
  Product compares the real Template array of localized `_id` groups; even a
  reordered inventory, changed routes, taxonomy, images or unsupported fields
  sends the decision to Full. No ESC production URL, deploy worker or secret copied.

## Qualify an approved staging installation (no production)
1. Set WordPress environment to staging and set WP constant
   `TEMPLATE_MINI_STAGING` to the boolean true. Install both `template-mini.php`
   and the `template-mini/` directory. Read the private snapshot with
   `wp template-mini snapshot > snapshot.json`; do not commit live snapshots.
   A write contention/corruption marker blocks Mini. There is deliberately no
   CLI ACK, HTTP route or hook that wires this journal to the existing Full flow.
2. On the paired Astro checkout set `TEMPLATE_MINI_STAGING=1` for a baseline
   Full build only on staging. Archive client output immutably. Record source
   SHA, runtime/build environment, complete HTML inventory and SHA-256 of every
   page. Audit all SSR, SEO, Page JSON, assets and external/unknown sources for
   the exact event. **Do not assert closure** where an output outside this
   replay would need refreshing. For independently audited standalone HTML
   only, optionally declare `independent_html` by exact inventory path with
   `sha256` and `independent_of: ["post", "product"]`. In full replay these
   pages must remain byte-for-byte unchanged; in fragment mode the standalone
   audit is trusted. No marked page can be waived. The public SSR catalog
   route is unchanged.
3. Prepare trusted before/updated inputs for the original component, using
   fresh CMS+Table data and the exact archived source/render props. Run from
   that checkout with dependencies installed:
   `TEMPLATE_MINI_STAGING=1 node scripts/template-mini-fragment.mjs --input /private/batch.json --output /private/evidence/fragments.json`.
   Batch version 2 has `items` with `page` (id/lang and actual fields),
   `table`, `data.items`, `index`, `role` (baseline/updated), and actual
   `props`/`basename`. Use only trusted staging content and a private runner.
   Every selected fragment needs one exact old/new pair; missing React/nested
   components, absent marker, or old render byte mismatch causes Full. For
   compiler qualification there is also `--batch-probe` (bundled fixture).
4. Replay:
   `TEMPLATE_MINI_STAGING=1 python3 scripts/template-mini/replay.py --baseline /private/client --evidence /private/evidence --proof /private/proof.json --snapshot /private/snapshot.json --output /private/new-overlay`.
   Proof JSON: `schema:1`, `site:"template-staging"`, exact `source_sha` and
   `renderer_source_sha`, `pages` (all relative HTML paths to SHA-256),
   `snapshot_sha256` (SHA-256 of Python sorted-key compact JSON of the complete
   snapshot), the independently audited booleans `complete_ssg_inventory`,
   `no_unmapped_cms_consumers`, `no_affected_companion_assets`,
   `original_renderer`. In fragment mode include `fragment_sha256` and
   `page_languages` (each path to vi/en). In stronger replay/comparison
   mode omit those two fields and supply full `before/` and `after/`
   evidence trees with exactly those HTML paths. Product needs the real
   before/after `data/cms-products.json` from the original Template mapper
   and `catalog_sha256` in both modes. If an event changes static HTML,
   Page JSON, redirects, assets or other data outside the admitted outputs,
   do not pass the proof. There are no default optimistic attestations.
5. `POST_MINI` / `PRODUCT_MINI` produces a private local overlay, not a
   deploy; `SKIP` produces no files; `FULL` exits 2 with no stage and means
   use the unchanged existing Full pathway, not that this tool dispatched it.

## Acceptance boundary
This port does not supply a trusted **site adapter** that fetches staging
inputs, binds proof to published WP revisions, signs/activates/rolls back a
release, or automatically dispatches builds. Proof and caller are trusted
inputs for isolated staging, not release authority. Re-run against the real
Template staging pair with actual locale/routes and untouched companion
data, run independent fresh Full parity, rehearse rollback, then separately
design the authenticated site-specific release adapter. Never use the
manual staging software as an instruction to enable live Mini.
