# Template Chatbox QA · no production release

Run **Template Chatbox contracts** for source and isolated browser verification;
the workflow does not build Astro, access WordPress, invoke a live model, or
deploy. The source job identifies the actual checked-out Astro/PHP SHAs.
The browser job loads source modules in a local, mobile-sized Chromium fixture
and serves a synthetic SSE response. Its timing artifact is a protocol check,
not a production or model latency benchmark.

## Runtime acceptance on a verified staging instance

Do not substitute either configured production URL when staging is unknown.
Verify the frontend and WordPress origins, their deployed source SHAs, an
isolated catalog and an authorized test account/fixture first. Use no real
customer information. Do not copy production secrets or use live orders.

1. **Baseline, then candidate.** Use the same configured model and catalog on
   both versions. On mobile and desktop, repeat a simple lookup and a
   synthesis-heavy question. Capture durations (not response bodies): request →
   first status; first nonempty delta; done; and WordPress phase durations
   where available. At least one supported-provider synthesis must receive a
   text delta while WordPress is still generating. A deterministic or
   non-stream-capable answer may correctly return only the final frame.
2. **Context and evidence.** Ask for one existing catalog item, compare it with
   a second, then ask the price and ask for a detail missing from both records.
   Assert the cited item/source, unchanged selection, no invented data and a
   useful next action. Check that only same-site links and explicit follow-up
   questions are rendered. Do not rely on hard-coded item IDs.
3. **Reliability and accessibility.** With content overflowing, scroll up
   during deltas, rotate or resize the mobile viewport, and verify copy for a
   single completed reply and for the conversation. Interrupt after a delta
   and replay the same turn ID **only on isolated staging**: no automatic
   resend, no duplicate user record, no partial answer presented as complete.
   Check local browser session isolation and fallback only when the route is
   definitively unavailable.
4. **Finalize.** Save the staging origin, candidate SHAs, fixture ID, run link,
   pass/fail for each step and any environment caveat. Redact transcripts and
   credentials. Successful source or browser fixtures do not mark staging,
   deploy or live QA as passed. See the
   [runtime checkpoint](../harness/checkpoints/chatbox-runtime-qa.json).
