# Firefox add-on data collection taxonomy

Source: https://extensionworkshop.com/documentation/develop/firefox-builtin-data-consent/
and https://extensionworkshop.com/documentation/publish/add-on-policies/#data-collection-and-transmission-disclosure-and-control

"Data transmission" = anything collected, used, transferred, shared, or
handled *outside* the add-on or the local browser — including data sent to a
native application via native messaging.

## Personal data (manifest key → meaning)

| Manifest key | Covers | Can be implicit-consent eligible? |
|---|---|---|
| `personallyIdentifyingInfo` | Contact info (name, address, email, phone), ID numbers, voice/video recordings, age, demographics, biometric data | No |
| `healthInfo` | Medical history, symptoms, diagnoses, treatments, procedures, heart rate, etc. | No |
| `financialAndPaymentInfo` | Credit card numbers, transactions, credit ratings, financial statements, payment history | No |
| `authenticationInfo` | Passwords, usernames, PINs, security questions, account registration info | No |
| `personalCommunications` | Emails, texts/chats, social posts, call/conference data | No |
| `locationInfo` | Region, GPS coordinates, proximity info | Yes |
| `browsingActivity` | URLs/domains/categories of pages visited | Yes |
| `websiteContent` | Anything visible on a page (text/images/video/links) or embedded (cookies, audio, headers, request/response info) | Yes |
| `websiteActivity` | Mouse/keyboard interaction, scrolling, clicking, saving, downloading | Yes |
| `searchTerms` | Search terms entered into search engines or the browser | Yes |
| `bookmarksInfo` | Bookmarked sites, bookmark/folder names | Yes |

"Implicit-consent eligible" means installation itself *can* count as consent,
but only when every condition in `implicit-consent-checklist.md` is met — it
is the exception, not the default, and only applies to AMO-hosted add-ons.

## Technical & interaction data

| Manifest key | Covers |
|---|---|
| `technicalAndInteraction` | Device/browser info, extension usage/settings data, crash and error reports |

This one is special: it can **only ever be optional**, never required, and —
unlike other optional data types — the user gets to toggle it right in the
install prompt itself, not just later in `about:addons`.

## No data collection

If literally nothing leaves the local browser, declare that explicitly:

```json
"data_collection_permissions": { "required": ["none"] }
```

Don't just omit the key — Firefox treats an omitted key differently from an
explicit "we collect nothing," and Mozilla's policy wants the explicit
statement.

## Required vs optional — the actual test

Ask: **does the add-on's stated primary function work at all without this
data leaving the browser?**

- If no — it's a candidate for `required`. The user either accepts the
  transmission or doesn't install/uninstalls; you cannot offer a degraded
  "silent" mode instead as a way around asking.
- If yes, but the feature is meaningfully better with it — it's `optional`.
  Declining must not break the core functionality, only the enhancement.
- `technicalAndInteraction` is always `optional`, regardless of how useful
  the telemetry is to you as the developer.

Personal data types additionally require **affirmative, explicit opt-in** —
never bundle personal data into a single blanket "I agree" for the whole
extension if technical data is also being collected; the policy requires
*separate* choices for personal vs. technical/interaction data.

## Firefox version gating

Firefox's built-in consent UI (reading `data_collection_permissions` and
showing it in the install prompt) needs Firefox desktop 140+ / Android 142+.
If `browser_specific_settings.gecko.strict_min_version` is below that (or
`gecko_android.strict_min_version` below 142), a *custom* consent experience
is still required for those older versions — see
`consent-page-requirements.md` for what that page must do. The manifest
declaration should be made either way; it's the extra custom UI that's
version-conditional.
