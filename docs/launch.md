# Launch materials (alpha; drafts only)

These drafts are for the owner to adapt and publish if desired. Nothing has been posted. The example is synthetic and reproducible, not an actual agent transcript. Do not claim production precision, human ground truth, or a live Claude session unless it has been verified. v0.4.1 alpha is tagged and published; the accuracy numbers below describe the historical v0.4.0 holdout, not a new accuracy estimate. The hook has not been tested in a real Claude Code session.

![TIG alpha example: assertion removed and red TIG002](assets/tig-alpha-demo.png)

[PNG for posting](assets/tig-alpha-demo.png) · [Editable SVG](assets/tig-alpha-demo.svg)

The graphic is an excerpt/paraphrase of [actual English CLI output](../examples/weakened-test.en.txt); the executable demo and exit code 1 are documented in [examples](../examples/README.md).

## Draft 1 — problem

I use AI to help write code, but a green test isn't always reassuring.

What if the agent makes it green by deleting the assertion?

I'm building Test Integrity Guard, an open-source alpha that reads Git diffs and flags suspicious test changes. In quiet mode, red findings fail CI; yellow findings ask for review.

It's a guardrail, not a guarantee.

https://github.com/nikatose/test-integrity-guard

## Draft 2 — show the demo

Two lines of Python. One removed assertion. The test still runs, but it checks nothing.

TIG alpha catches this exact synthetic diff as TIG002 and exits with code 1 in quiet mode. With explanations enabled it tells you what changed, why it matters, and what to ask your coding agent.

The demo is reproducible, not a screenshot of a fake agent run. No changed project code is executed by TIG itself.

https://github.com/nikatose/test-integrity-guard/tree/main/examples

## Draft 3 — honest measurement

I don't want to call my test-integrity guard production-ready just because its regression tests pass.

On a frozen v0.4.0 alpha targeted sample, independently AI-labeled before scanning, quiet blocked 13/46 clear positives, warned on 20 and missed 13. It also falsely blocked 12/97 clean-labeled PRs.

Not great yet, and not human-verified accuracy. I published the full results anyway.

I'd rather improve the guardrail in public than promise it catches everything. If you're using coding agents, I'd love feedback.

https://github.com/nikatose/test-integrity-guard/blob/main/evaluation/v040-holdout-report.md

## Verified facts and links

- MIT-licensed repository, deterministic diff scanning, no execution of the changed project code; [v0.4.1](https://github.com/nikatose/test-integrity-guard/releases/tag/v0.4.1) is alpha.
- The real installed v0.4.1 CLI blocks the synthetic last-assertion removal in quiet; both EN/RU explanations are available. [Demo](../examples/).
- 280 distinct PRs with frozen blind AI labels, all results published including the weak ones; the same data is now development-only for v0.4.1. [Original report](../evaluation/v040-holdout-report.md), [development diagnosis](../evaluation/v041-development-diagnosis.md).
- The same-repository live PR comment created and updated one bot comment; [verification](v041-install-verification.md). Not a claim of verified live Claude Code or fork behavior.
