# Workbench console portal search

On 30 November 2026, the opted-in console opened a fictional loopback search page in a new tab in the Codex internal browser on macOS. With the optional query parameter configured, the receiving fixture recovered the submitted text, including Unicode and reserved URL characters, and retained the configured document type. The fixture received two navigations, one for the submitted intranet query and one for the attended link. Both requests omitted the referrer. The console returned the selected local-search fixture and hid the portal controls with the default configuration.

The startup tests reproduced the missing options before implementation. All 27 Workbench tests then passed under repo-local Python 3.15.2. The `serve` command returned the expected authenticated status in both portal modes. The regressions cover destination and credential validation, token-scoped configuration and refusal of client-supplied destinations and execution actions.

Live portal sign-in and query behaviour still need qualification against the selected site and device. See the [console operating instructions](../docs/R8_ACCEPTANCE.md#search-a-live-intranet-portal).
