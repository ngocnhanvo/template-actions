# Template Full Build optimization

Goal: port Aqua's exact-lock dependency cache, content-addressed Astro cache, concurrent read-only signed preflight and TLS Python FTPS to the reusable Template pipeline.

- Preserve Template origins, lock, source master, WordPress SEO, ZIP provenance, signed epoch and rollback. No tenant settings or secrets copied.
- Only advertise parallel FTPS after the authenticated Template receiver supports chunk merge; legacy receiver stays on resumable single FTPS. Merge SHA-256 verifies all chunks before activation. Existing lftp script retained as manual fallback.
- Verify PHP chunk corruption/missing/symlink cases, Python reassembly/resume/legacy negotiation, existing deployment contracts. Compare a no-deploy build with original production steps and validate packaged ZIP. Success on hosting requires owner-approved PHP release and subsequent Build Website.

Steps: (1) add PHP helper and contract; (2) port client/cache workflow and tests, (3) run offline CI and no-deploy preflight; (4) preserve production pending explicit approval.
