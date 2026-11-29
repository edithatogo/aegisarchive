# Motion Conductor

Parent integration: Aegis Workbench. This child owns observation input, timing and
event-log export; it does not own shared search, source acquisition or execution.

- [Track and acceptance map](tracks.md)
- [Execution evidence](verification.md)
- [Capabilities and provider pins](../capabilities.json)
- [Input fixture](../fixtures/synthetic.json)

Status vocabulary: `[x]` checked in the stated synthetic scope; `[ ]` remaining;
`[!]` blocked by a named external capability. Existing-source reuse is the first
implementation choice. A passing schema or synthetic test never promotes native
capture, causal interpretation or real workflow execution.
