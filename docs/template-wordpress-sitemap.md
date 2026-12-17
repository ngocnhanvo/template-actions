# WordPress owns Template sitemap.xml

WordPress SEO Files produces complete XML in `sitemap.xml`'s source at
`GET /wp-json/esc-seo-files/v1/public` (JSON field `sitemap.xml`, in both
Auto and Manual mode). Auto keeps the existing policy: homepage plus
the site's configured additional URLs, minus exclusions. It does not
crawl Astro output or add an automatic WordPress-core sitemap index.
Manual mode preserves sitemap fields and normalizes loc paths to the
site's frontend domain configured in WordPress General Information.

Astro has no checked-in public sitemap placeholder and no URL generator.
It validates the domain and copies the WordPress XML bytes unchanged.
The existing production packager still checks XML and puts the same bytes
at the public frontend URL. robots.txt and llms.txt keep their old handling.

Production is not part of source CI. For an authorized rollout:
1. Ship the PHP SEO Files plugin via the existing PHP release mechanism
   (the plugin is already on the release allowlist).
2. Check that both WordPress General Information and Astro WC_URL_CLIENT
   specify the same frontend origin. GET the REST source and verify the
   current mode emits non-empty XML with that domain and expected URL count.
3. Then use the ordinary WordPress Build Website path to publish Astro.
   Compare public sitemap bytes with the WordPress payload and verify
   robots.txt and llms.txt. If the endpoint is down, still emits empty XML
   in Auto, or returns a wrong domain, newer Astro fails closed before upload.
   There is no fallback to the old frontend, a cached file, or an Astro generator.
