# Custom data-transmission consent experience — requirements

Needed whenever the add-on doesn't rely solely on Firefox's built-in consent
UI (i.e. it supports Firefox 139 or earlier / Android 141 or earlier, or the
developer prefers a custom flow). Source: Add-on Policies §6.2.2 and
§6.2.2.1.

The consent experience must:

1. **Be unmissable.** A new focused tab in the current window is the
   recommended pattern. A popup window or anything that could be missed or
   accidentally dismissed will get the submission rejected.
2. **Be a single page** containing every choice and decision option — no
   multi-step wizard, no "see settings for more."
3. **Be legible and honest.** Clearly state what data is transmitted, in
   plain language, prominently — not buried in fine print. No deceptive
   design: no illegible font sizes, no reduced contrast, no hidden options,
   no multi-step decline flow, nothing engineered to make declining harder
   than accepting.
4. **State the type of data** being transmitted, specifically.
5. **Explain the impact** of accepting vs. declining.
6. **Offer personal and technical/interaction data as separate choices** if
   both are being transmitted — one combined toggle is not sufficient.
7. **Limit the impact of declining to the data just being unavailable** — the
   rest of the extension must keep working normally, *unless* the primary
   function is genuinely impossible without the personal data in question,
   in which case the only acceptable choice is "accept or uninstall" (never a
   degraded silent mode nobody agreed to).
8. Show again to all new *and upgrading* users immediately after an update
   that starts or changes data transmission, or that introduces this consent
   flow for the first time.

## Implicit consent — the narrow exception

Only for AMO-hosted add-ons, and only when *all* of these hold (Add-on
Policies §6.2.2.2):

1. The data only goes out as the direct, immediate result of one deliberate
   user action (a click/tap on a clearly labeled control) — never passive or
   background transmission.
2. The add-on's name + AMO listing already make clear what's transmitted and
   why (this is the "No Surprises" bar, not a lower one).
3. The in-product UI at the moment of the action plainly signals what's being
   sent and to what kind of service — no extra dialog needed.
4. The data sent is strictly limited to the specific thing the user acted on
   (the selected text, the current URL, the chosen file) — never persistent
   identifiers, analytics beacons, cookies, or ad IDs riding along.
5. Mozilla reviewers can still require explicit consent anyway if they judge
   the disclosure inadequate.

If any condition doesn't hold, use the full explicit-consent flow above —
don't stretch "implicit consent" to cover a case that's a poor fit; reviewers
read this narrowly.

## Template: single-page consent tab

A minimal structure that satisfies points 1–7 above (adapt copy and add
per-type detail using `taxonomy.md`'s definitions — don't just paste this
verbatim, the actual data types transmitted have to be named specifically):

```html
<!doctype html>
<html>
<head><meta charset="utf-8"><title>Data & Privacy — [Add-on Name]</title></head>
<body>
  <h1>Before you continue</h1>
  <p>[Add-on Name] can send the following information off your device. You
  choose what to allow — declining only turns off the related feature.</p>

  <section>
    <h2>Personal data</h2>
    <label><input type="checkbox" id="personal-consent">
      [Specific type, e.g. "The text you highlight when you use Summarize"]
      — sent to [specific destination/purpose].
    </label>
    <p>If you decline: [specific feature] won't work; everything else does.</p>
  </section>

  <section>
    <h2>Technical &amp; interaction data</h2>
    <label><input type="checkbox" id="technical-consent">
      Anonymous usage/crash data to help fix bugs.
    </label>
    <p>If you decline: nothing changes for you — this is only used to
    improve the add-on.</p>
  </section>

  <button id="save">Save my choices</button>
  <script src="consent.js"></script>
</body>
</html>
```

`consent.js` should persist each choice (e.g. `browser.storage.local`) and
gate the relevant code paths on it — and if the add-on can detect Firefox's
built-in `data_collection` permission via
`browser.permissions.getAll()`, skip showing this page at all on versions
that already handled it through the native prompt (see
`firefox-builtin-data-consent` — accessing permissions programmatically).
