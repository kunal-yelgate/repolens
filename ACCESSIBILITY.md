# Accessibility

<!--
Include a brief statement describing why accessibility matters to your
project, who should be able to use and contribute to it, and what this
document covers, such as your accessibility commitments, contributor
expectations, and issue-reporting process.

Write for people who may read this after encountering a barrier. Use plain
language and describe user experiences rather than relying on legal
language, technical jargon, or standards codes.
-->
RepoLens aims to make repository analysis and its generated documentation usable by as many people as possible. Developers should be able to use and contribute to RepoLens regardless of whether they use a keyboard, screen reader, magnification, or other assistive technology.

This document explains our accessibility priorities, contributor expectations, how to report barriers, and how we plan to improve accessibility over time.

## Priorities

<!--
Describe the outcomes the project prioritizes and how it works toward them.
If you name a WCAG level as an accessibility target, make clear that it is
an aspirational goal rather than a verified conformance claim. Only claim
conformance after an evaluation, and identify the evaluated scope, date,
method, and evaluator. Also describe the areas you prioritize, such as
keyboard, screen reader, content, or language support.
-->
We prioritize making RepoLens understandable and usable across different ways of working.

Our main priorities are:

- **Keyboard access:** Core workflows should be possible without a mouse.
- **Screen reader access:** Commands, prompts, status messages, errors, and generated reports should use clear, meaningful text.
- **Color-independent information:** Important statuses should not be communicated through color alone.
- **Readable content:** Generated Markdown should have clear headings, descriptive links, and understandable structure.
- **Predictable feedback:** Users should be able to understand what RepoLens is doing and what to do when something fails.
- **Flexible environments:** Output should remain useful when terminal colors, Unicode symbols, or visual effects are unavailable.

We have not completed a formal accessibility evaluation. These priorities are goals, not a claim of verified conformance to an accessibility standard.


## Contributor expectations

<!--
Describe the accessibility guardrails that apply to contributions,
including relevant testing, documentation, and continuous integration
checks. Name specific tools only when the project uses them, and explain
what evidence contributors should include with user-facing changes.
-->
Contributors should consider accessibility when changing commands, terminal output, prompts, generated documentation, or user-facing interfaces.

Please:

- Use clear text labels alongside colors or symbols.
- Avoid making color the only way to distinguish success, warnings, or errors.
- Keep command-line workflows keyboard-operable.
- Make prompts understandable and provide clear ways to continue or cancel.
- Write error messages that explain the problem and, when possible, how to recover.
- Keep generated Markdown structured with meaningful headings and link text.
- Consider screen reader output, monochrome terminals, and narrow terminal widths.
- Update documentation when a change affects how users interact with RepoLens.

Test changes using the checks relevant to the code you modify. If a change affects user interaction or output, include a brief description of what you checked and any known limitations in the pull request. Do not claim accessibility testing that was not performed.

RepoLens does not currently document a dedicated accessibility test suite or automated accessibility checks. Contributors are encouraged to propose practical tests as the project develops.

## Reporting accessibility issues

<!--
Provide a direct, accessible way to report a barrier or request help.
Invite useful context such as the affected task, URL, observed behavior,
browser, operating system, and assistive technology. Make screenshots or
recordings optional and do not require disability disclosure.
-->
If RepoLens creates a barrier for you, please report it through [GitHub Issues](https://github.com/kunal-yelgate/repolens/issues).

You can include:

- The command or task you were trying to complete.
- What you expected to happen and what happened instead.
- Your operating system and terminal or application.
- The browser, if the issue involves a web interface.
- The assistive technology or accessibility settings involved, if you wish to share them.
- Steps to reproduce the issue and a short example of the output.

Screenshots or recordings are optional. You do not need to disclose a disability to report an accessibility issue.

Please do not include private source code, passwords, access tokens, or other sensitive information in a public issue.

### Severity

<!--
If your project uses severity levels, define them and give practical
examples based on how strongly a barrier affects a user's ability to
complete a task. Keep labels consistent with your issue template and
resolution targets if those processes exist. Maintainers can assign or
confirm severity during triage; reporters do not need to.
-->
RepoLens does not currently have a formal accessibility severity system or resolution targets. Maintainers can assess the impact during issue triage. Reporters do not need to assign a severity.

As a practical guide:

- **Blocking:** A person cannot complete an important task, and no reasonable workaround is available.
- **High impact:** A task is possible only with significant difficulty or an unreliable workaround.
- **Moderate impact:** A feature is difficult to use, but an alternative path exists.
- **Low impact:** The barrier causes inconvenience or makes the experience less clear, without preventing the task.

These descriptions are guidance for discussion, not an established issue-labeling or response policy.


### How we respond

<!--
Explain what reporters can expect after submitting an accessibility issue,
including acknowledgement, status updates, workarounds, expected timelines,
and opportunities to verify a fix. Use commitments your project can
consistently uphold.
-->
Accessibility reports will be reviewed as part of the project's normal issue triage. The maintainers will assess the impact, ask for clarification if needed, and consider possible fixes or workarounds.

We do not currently promise a fixed acknowledgement or resolution timeline. If a fix is made, the issue or pull request should describe the change and, where practical, invite the reporter to verify whether it resolves the barrier.

## Ownership and maintenance

<!--
Identify the team, role, or maintainer responsible for accessibility and
describe their responsibilities to the project. Include the review cadence
and how ownership transfers when responsibilities change.
-->
Accessibility is a shared responsibility for contributors and maintainers of RepoLens. Maintainers are responsible for considering accessibility when reviewing user-facing changes and for keeping this document aligned with the project's practices.

No dedicated accessibility lead or formal review schedule is currently documented. This document should be reviewed when accessibility practices change and as part of relevant updates to the project's contribution guidance. If ownership changes, the project documentation should be updated to reflect the current responsible maintainer or team.

## Supported environments

<!--
List the platforms, devices, browsers, input methods, and assistive
technologies the project supports or has tested. Include versions where
useful, note partial support, and avoid implying support for combinations
that have not been evaluated.
-->
RepoLens is primarily a command-line tool. Its accessibility may depend on the operating system, terminal emulator, shell, screen reader, and Markdown viewer used.

The project has not published a verified support matrix for specific operating systems, terminal emulators, browsers, or assistive technology versions. We therefore do not claim that particular combinations have been tested or fully supported.

If you encounter an environment-specific barrier, please report the environment and steps to reproduce it so the project can investigate.


## Known limitations

<!--
Describe known barriers in terms of the affected user experience, such as
"videos do not have captions," rather than standards codes. Include
available workarounds or equivalent access and link to tracked issues. If
no limitations are currently documented, describe what has been tested
instead of claiming that no barriers exist.
-->
A formal accessibility audit has not been completed, and the project does not currently maintain a verified list of tested assistive technology combinations.

Potential limitations may arise from terminal formatting, third-party command-line libraries, prompts, progress indicators, or the Markdown application used to view generated reports. These behaviors may vary between environments.

If terminal output is difficult to follow, a possible workaround is to redirect output to a text file or use a quieter mode if the relevant command supports one. This may not address every barrier.

Known issues should be tracked in the [RepoLens issue tracker](https://github.com/kunal-yelgate/repolens/issues). This section will be updated as barriers are confirmed and fixes or workarounds become available.

## Feedback and improvements

<!--
Explain how users and contributors can suggest improvements to this
statement or the project's accessibility practices. Direct active
accessibility barriers to the reporting process above.
-->
Suggestions for improving this accessibility statement or RepoLens's accessibility practices are welcome. Please open an issue in the [RepoLens GitHub repository](https://github.com/kunal-yelgate/repolens/issues) and describe the improvement you would like to see.

For an active barrier affecting your ability to use RepoLens, please use the reporting process above so the issue can be assessed and tracked.
