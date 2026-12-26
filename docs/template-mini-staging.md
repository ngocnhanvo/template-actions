# Template Mini Build: isolate and replay before release

Historical stage/replay qualification below remains supported. The new runtime port is an opt-in source feature; the default remains no Live hooks, no Live SSG markers, no live queue and no overlay. The existing Full Build signed release flow stays intact. Do not turn on the capability without the acceptance gates below.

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
Offline replay remains private. The new Live adapter renders original Astro components with a private 0600, single-use spool ticket, exact revision ACK/CAS and authenticated Full Build epoch. It is not automatically enabled or qualified for a real tenant. Re-run against the actual paired staging installations when available, compare with an independent fresh Full build, and rehearse rollback before enabling.


## Runtime port qualification (not deployed)
- Build-time: set `TEMPLATE_LIVE_BUILD=1` in the chosen tenant's environment only after the upgraded signed receiver is ready. Runtime Node needs `TEMPLATE_LIVE_BUILD=1` in its private process environment, not a public .env.
- WordPress: set boolean `TEMPLATE_LIVE_BUILD` only on the chosen installation. The admin **Settings → Live Build** checkbox remains off. Source uses `get_site_domain()`, WordPress uploads and the paired tenant domains directory. Do not copy source tenant secrets, IDs or paths. If configured, the private directory is the frontend sibling `.template-live` with mode 0700 and no symlink; both processes must be able to access it without broadening access.
- Source qualification: `node --test tests/template-live-build.test.mjs` (Astro); `php tests/template-live-build.test.php` and `php tests/template-mini-events.test.php` (PHP); `python3 tests/template-live-epoch.test.py` (Actions). Also run all preexisting source regression, Astro compiler fragment probe and package build using the tenant-specific staging config.
- Existing Page editorial text/CSS/SEO changes only; preserve routes, locale, action, label, slugs, explicit shortcode layout, H1 shape and source identity. Creating/deleting/renaming/unpublishing, global and unindexed consumers, new bundles/scripts, ambiguous/missing table references, and protected pages remain parked for manual Full Build. Mini never triggers Full Build automatically.
- Verify Product group changes, tombstones, Post fixed/API-dependent mounts, ESC Table nested dependencies, duplicate/mixed-case checks, hide/unhide per Page/global, exact media filenames and slider interactions in both locales. Validate independent source readback, including second edits while a worker is rendering.
- Full Build preflight captures the signed `live_epoch` before compiling. Receiver rejects mismatched epoch under the existing activation lock, never overrides a newer Live publication. Full activation generates a fresh release identity and old overlay becomes ineligible. The Live CAS journal is separate from Full Build cache logs; Live ACK cannot consume Full Build invalidations.
- If the staging domain or runtime is inaccessible, preserve offline CI results as source qualification only. Keep the checkbox and configuration off; do not deploy, write CMS records, or manufacture a success claim.
