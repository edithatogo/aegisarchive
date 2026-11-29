# Accessibility statement

Aegis Workbench aims to make its preservation, knowledge, process analysis and reviewed automation tools, documentation and contribution process usable by people with disabilities. We welcome reports of barriers, including barriers encountered using keyboard navigation, assistive technology or alternative input.

## Scope and conformance

Our accessibility target for project-controlled web interfaces and documentation is [WCAG 2.2 Level AA](https://www.w3.org/TR/WCAG22/). Conformance status: **not yet assessed**. No comprehensive WCAG audit or assistive-technology qualification is recorded. Functional capture, replay and platform tests do not establish accessibility conformance.

The statement applies to project-maintained interfaces, launchers, command-line tools and documentation. Captured third-party content, its original accessibility, external services and the host operating system or browser are not under the project's control. This statement does not claim accessibility of third-party archived pages.

## Supported environments and limitations

The web console uses standard HTML, CSS and JavaScript in a compatible modern browser. See the [README](README.md) for platform and runtime requirements. The command line is an alternative for some operations, but not all graphical actions have a qualified command-line equivalent. Archive capture/replay, Knowledge search and graph exploration, Motion observation and the optional Study interface, and Forge plan review and terminal execution require separate assessment. The Workbench console does not execute reviewed commands.

Keyboard-only operation, screen-reader output, focus order and visibility, contrast, zoom and reflow, dynamic progress announcements, replay navigation and native or optional interfaces still require systematic testing. Specific browser and assistive-technology combinations have not been qualified for accessibility. Text extraction from an archive does not necessarily preserve reading order or provide accessible alternatives to its visual content.

## Reporting a barrier

Open an [issue](https://github.com/edithatogo/aegisworkbench/issues/new/choose) using the bug report template and prefix the title with `[ACCESSIBILITY]`. A useful report includes, where possible:

- The affected interface, operation and version or commit.
- The operating system, browser and assistive technology, if relevant.
- Steps to reproduce, the barrier encountered and the expected accessible behaviour.
- An alternative interaction or format that would help, if known.

No disability or medical information is required. Avoid including private archive contents, credentials or identifying information in a public report. Follow the [support guidance](SUPPORT.md) and use the [private security reporting process](SECURITY.md) if the issue involves a security vulnerability.

The maintainers triage accessibility reports alongside other defects on a best-effort basis; no response time or remediation date is guaranteed. If a workflow is blocked, please say so in the report and indicate whether an alternative format or workflow would help.

## Contributor expectations and assessment

Contributions should preserve semantic structure and accessible names, keyboard operation, visible focus, meaningful text alternatives and understandable status and error messages. Do not rely solely on colour, pointer input or audio to convey essential information. Provide an equivalent non-visual path for new functionality where practical.

The next assessment should combine automated checks of project-controlled interfaces with manual keyboard, screen-reader and zoom/reflow testing of representative capture, search, graph exploration, replay, manual observation, plan review and configuration tasks. Include native Study and terminal workflows where supported; record which actions have an equivalent keyboard or non-visual route. Record the tested revision, environments, results and known limitations; fix reproducible failures and add regression coverage. The maintainer should review this statement when interfaces change or new assessment evidence becomes available.

See [contribution guidelines](CONTRIBUTING.md) for review and verification requirements.

Last reviewed: 29 November 2026.
