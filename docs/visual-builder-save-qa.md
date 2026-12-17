# Template Visual Builder: save → readback → Preview QA

The existing **Template Visual Builder contracts (NO BUILD OR DEPLOY)** workflow now has two complementary layers:

1. **Disposable CMS fixture.** The checkout's real PHP Menu, Footer, image and item callbacks use in-memory WordPress doubles. Tests cover correct locale/source selection, invalid nonce, stale row/version, a read-only Product source, and exactly-scoped writes. A fresh read callback supplies the fixture's values after Save, not the save response. Header sibling movement preserves descendants; item movement preserves reserved rows/options; image and Alt retain unrelated markup. No site, real CMS, or database is contacted.
2. **Chromium Preview.** On canonical Astro `master`, the actual inline Preview listener and the real section-draft module consume those readback values in a two-origin synthetic iframe. It verifies header/footer updates, image draft/cancel/commit and readonly rejection, reorder preview/cancel/commit, wrong-origin rejection, and zero unapproved network/navigation on desktop and mobile. The existing guard and TinyMCE browser checks remain unchanged.

Run `php tests/template-visual-builder-save-readback.php` with the Template PHP checkout at `source-php` (or set `PHP_SOURCE`). To run the companion Chromium script, save JSON from the PHP fixture at `artifacts/visual-builder-source/readback.json`, check out Astro at `source-astro`, and install the driver versions pinned by the workflow.

A synthetic PASS is not staging acceptance. Once isolated staging is confirmed, exercise the same flow through the actual authenticated Inspector using reversible fixture content, confirm REST/source readback, verify the live Preview, then restore the fixture and verify cleanup. No production WordPress writes or release triggers belong in this workflow.
