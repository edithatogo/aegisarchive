# Optional rendered capture

This optional adapter uses caller-supplied Playwright to open one specified URL
on an explicit origin, optionally scroll, and return rendered HTML and request
metadata. It opens a fresh browser context. Pass authorised, origin-scoped
`storageState` when needed.

## Choose a browser

Set `browser` in the recipe passed to `capture(playwright, recipe)`.

| Recipe value | Browser |
| --- | --- |
| `chromium` (default) | The Chromium build prepared for Playwright |
| `chrome` | Google Chrome already installed in its usual location |
| `msedge` | Microsoft Edge already installed in its usual location |

```json
{
  "url": "https://portal.example.test/selected-page",
  "browser": "msedge",
  "headless": false
}
```

`headless: false` makes the selected browser visible. The capture result
records the selection and launch mode. Playwright reports errors from
unavailable or policy-blocked channels. [Playwright browser channels](https://playwright.dev/docs/browsers#google-chrome--microsoft-edge)

For live intranet search, use the portal's search UI in an attended browser or
in a site-specific Forge Playwright script. Use this adapter for the rendered
HTML of an individual result. Retain original document downloads separately
from that HTML derivative.
