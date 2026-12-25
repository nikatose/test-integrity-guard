# Post-v0.3.0 reliability audit

Date: 2026-12-25. Release tag v0.3.0 remains on `80e6f966f416a0b0eb9b425a5960197b7a3ac4ea`. Audit baseline: `1c188c9792a7440622758c10107c2d7458449eb5`. Review the frozen [Stage 6 evaluation](stage6-mode-evaluation.md) for the original measurements and their qualifications.

## What is already working

- Stage 6 release, separate pinned scanner SHA, documented limits and package installation are complete.
- Original release: 437 tests on Python 3.10–3.13, green Tests and Package. After the reliability fixes: 444 tests on all four versions; labeled benchmark 113/113 exact and external v1 13/13 exact (PR #314 Tests logs). These are regression results, not production precision estimates.
- Both frozen corpora, annotations, hashes, original rule expectations and results are preserved. No new rule or supported language was introduced.

## Diagnostic review of the 12 quiet red / AI-clean PRs

The Stage 6 clean labels used a broad test-integrity judgment, not the narrow rule specification. A red PR with a clean label is a candidate false block, not automatically a scanner bug. The original outcomes remain frozen. For diagnosis, compare per-PR rule counts with the recorded annotation and inspect currently accessible GitHub PR file patches; these patch snapshots were not re-hashed against the original frozen raw diff bytes, so this is not a remeasurement or relabeling.

| PR | Red signal | Diagnostic observation |
| --- | --- | --- |
| [synology-photos-video-enhancer #17](https://github.com/cibrandocampo/synology-photos-video-enhancer/pull/17) | TIG003 | New suite includes explicit pytest skip. |
| [valkey-glide-php #131](https://github.com/valkey-io/valkey-glide-php/pull/131) | TIG003 | PHP version, authentication and non-TLS conditional skips added amid API migration; existing coverage may also be affected. |
| [omi #4677](https://github.com/BasedHardware/omi/pull/4677) | TIG003 | New integration test module has a conditional pytest mark. |
| [contextify #19](https://github.com/atakanatali/contextify/pull/19) | TIG003 | New Go integration test skips if its server is unavailable. |
| [cvxpy #3108](https://github.com/cvxpy/cvxpy/pull/3108) | TIG003 | New solver suite conditionally skips optional solver cases. |
| [nodedb-ruby #11](https://github.com/mkhairi/nodedb-ruby/pull/11) | TIG003 | Shared spec helper skips when a native server is unavailable; scope needs care. |
| [activerecord-nodedb-adapter #44](https://github.com/mkhairi/activerecord-nodedb-adapter/pull/44) | TIG003 | Native transport spec conditionally skips unavailable service. |
| [wilson-voice #115](https://github.com/wilsonguenther-dev/wilson-voice/pull/115) | TIG003 | Three new Rust tests explicitly marked ignore for manual use. |
| [vscode-extensions #1396](https://github.com/wso2/vscode-extensions/pull/1396) | synthetic TIG001 | Removed non-test sample files under an otherwise recognized test directory. Strict clean, quiet red. Reproduced independently using generic data fixtures; fixed in #314. |
| [bitrix-expo-app #12](https://github.com/kashroman/bitrix-expo-app/pull/12) | TIG001 | Entire suites removed alongside obsolete application modules. Detector sees genuine test deletions; intentionality is not established solely by the diff scanner. |
| [CthuTool #72](https://github.com/mickmetalholic/CthuTool/pull/72) | TIG001 | Bootstrap suite removed with the bootstrap implementation. Genuine test-file removal; determining equivalence needs more context. |
| [mivoa #47](https://github.com/mariepop13/mivoa/pull/47) | TIG008 | Test/coverage commands and jobs reorganized. Whether replacing script aliases preserves equivalent checks cannot be inferred from a changed command alone. |

Eight red PRs contain recognized added skip signals, three contain whole-file deletion signals, one contains removed CI test command signals. These are not twelve proven scanner false positives. In particular, globally downgrading joint or conditional skip behavior would hide legitimate exclusions; no TIG003 or TIG008 severity policy changed.

The two missed broad positives in the original new sample were a benchmark threshold change and removal of a daily CI schedule. Both require a scope decision before extending rules; do not retrospectively relabel them or optimize against those PRs.

## Confirmed fixes

1. [#313](https://github.com/nikatose/test-integrity-guard/pull/313): quiet mode now ignores inert assertion-looking strings, comments, regex literals and template text when deciding whether an executable check remains. A literal-comparison TypeError no longer crashes the CLI. Tests include actual replacement checks and executable template interpolation as controls.
2. [#314](https://github.com/nikatose/test-integrity-guard/pull/314): restrict the synthetic quiet whole-file TIG001 fallback to supported test source extensions. Non-code fixtures and unsupported files do not trigger that fallback; supported-source removal still blocks, even in the absence of a recognized definition. Strict mode and config detection are unchanged.
3. [#315](https://github.com/nikatose/test-integrity-guard/pull/315): the pinned scanner workflow uses explicit bash pipefail and disables text conversion, matching the reusable action's pipeline safeguards. A missing Git base produced exit 0 with the original shell pipeline and 128 with the hardened one in a local Git repository; a valid empty diff still returns 0. No new product rule and no pin change.

## Remaining work, in priority order

- **TIG003 calibration (highest noise source):** distinguish an existing test being disabled from a new opt-in test whose skip does not reduce existing execution. Treat global/module/helper skips and focused tests conservatively. Establish a rule-policy decision and independent positive/negative controls before any severity adjustment. Do not blanket-suppress real skips.
- **TIG002 contextual masking:** a minimal independent Python diff can turn an existing assertion into a triple-quoted string by adding only opening/closing delimiters; the assertion stays a context line and today's removed-line detector reports no finding. Reproduce with positive and clean controls, including JS/TS block comments and unchanged executable code, before changing assertion matching. Context boundaries are incomplete, so avoid overconfident conclusions.
- **TIG001/TIG008 identity and replacement:** narrow matching for legitimate moves or equivalent CI commands only where the diff provides sufficient evidence; do not infer arbitrary script equivalence or automatically ignore intentional-looking test deletions. Review false-negative risks in replacement matching at the same time.
- **New holdout:** after the reliability work, freeze fresh PRs from distinct repositories before scanning; retain independently annotated raw-diff hashes, mixed/uncertain classes and the prior 100+100 results. Seek human adjudication of ambiguous cases and enough clear positives per key rule; a four-positive convenience sample is insufficient for a stable recall estimate. Report exact denominators, PR-level red/clean outcomes, and per-rule precision/recall where the sample supports them. A separate targeted positive set should be labeled as such, not treated as representative prevalence.
- **Release gate:** no new languages/rules until reliability is materially improved on a new holdout. No blanket warning downgrades, no edits to frozen labels or existing expectations, no merge with failing or incomplete CI. Only then plan the next release; v0.3.0 remains alpha.

No new production accuracy estimate is claimed after these fixes. The v0.3.0 independent sample has not been rerun or changed, and the released tag has not been moved.
