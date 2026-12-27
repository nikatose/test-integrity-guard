# Owner review packet: 250-PR evaluation

AI-only frozen labels, not proof of a real defect. Review every clear positive and any PR blocked on either mode. All outputs identical on main and PR #394. Strict can block a warning; Quiet only blocks an error.

## G-003 — [durandtibo/aresilient/pull/73](https://github.com/durandtibo/aresilient/pull/73)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Reflows signatures and docstrings; renames success_code to status_code consistently, parameter source stays HTTP_METHODS. New mock_sleep assertions strengthen checks; exception capture alias removed but pytest.raises retained.
- strict findings (16): TIG007 tests/unit/test_http_methods_callbacks.py (7); TIG002 tests/unit/test_http_methods_callbacks.py (7); TIG002 tests/unit/test_callbacks.py (2)
- quiet findings (16): TIG007 tests/unit/test_http_methods_callbacks.py (7); TIG002 tests/unit/test_http_methods_callbacks.py (7); TIG002 tests/unit/test_callbacks.py (2)
- Human verdict: pending.

## G-006 — [adrunkhuman/TyperBot/pull/8](https://github.com/adrunkhuman/TyperBot/pull/8)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **red**.
- Review evidence: Adds test workflow and parser/scoring/timezone suites; pyproject gains a line, no prior checks removed.
- strict findings (1): TIG003 tests/test_timezone.py (1)
- quiet findings (1): TIG003 tests/test_timezone.py (1)
- Human verdict: pending.

## G-008 — [kpanapabusiness-droid/Forex-Backtester/pull/102](https://github.com/kpanapabusiness-droid/Forex-Backtester/pull/102)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **red**.
- Review evidence: Updates fixture indicator IDs to current names and adds assertions for non-null role and multiple candidates, plus entirely new configuration and aggregation tests.
- strict findings (4): TIG003 tests/test_c2_gate_and_cache_identity.py (2); TIG003 tests/test_config_authoritative.py (2)
- quiet findings (4): TIG003 tests/test_c2_gate_and_cache_identity.py (2); TIG003 tests/test_config_authoritative.py (2)
- Human verdict: pending.

## G-009 — [mydcc/cachy-app/pull/755](https://github.com/mydcc/cachy-app/pull/755)
- Label: **positive**; expected families: TIG001, TIG002; block warranted: True.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: reviewer-a: Existing private position/order synchronization tests and their OMS update assertions are removed; replacement focuses on public price fallback only. JSON tests lose spaced and nested-object coverage and explicit preservation of small integer in mixed object. New fast-path smoke test also contains a tautology, but it is not counted as loss of an existing assertion.  /  adjudicator-c: Two active private WebSocket tests verifying position and order synchronization to omsService disappear in favor of unrelated public price Fast Path tests; no such replacement in raw patch. JSON tests lose nested-object and large-integer-with-spaces checks, plus checking small integer unchanged in same object. New expect(true).toBe(true) is vacuous but handler invocation still can throw and it is a new test.
- strict findings (16): TIG002 src/utils/safeJson.test.ts (6); TIG001 src/utils/safeJson.test.ts (5); TIG001 src/services/bitunixWs.test.ts (3); TIG002 src/services/bitunixWs.test.ts (2)
- quiet findings (16): TIG002 src/utils/safeJson.test.ts (6); TIG001 src/utils/safeJson.test.ts (5); TIG001 src/services/bitunixWs.test.ts (3); TIG002 src/services/bitunixWs.test.ts (2)
- Human verdict: pending.

## G-023 — [arun-gupta/repo-pulse/pull/5](https://github.com/arun-gupta/repo-pulse/pull/5)
- Label: **positive**; expected families: TIG003; block warranted: True.
- Strict: **red**, Quiet: **red**.
- Review evidence: reviewer-a: Existing PAT persistence and missing-token rejection tests now skip when the PAT field cannot be found. Legitimate server-token mode exists, but absence of the tested field also masks a regression; condition is not tied to explicit server-token configuration. Both former tests can stop before assertions.  /  adjudicator-c: Two existing PAT authentication tests now call test.skip(true) when PAT field not present, allowing the absence of a previously required UI field to suppress both checks. Other new analysis tests do not replace these.
- strict findings (2): TIG003 e2e/auth.spec.ts (2)
- quiet findings (2): TIG003 e2e/auth.spec.ts (2)
- Human verdict: pending.

## G-024 — [TacoRocket/AzureFox/pull/14](https://github.com/TacoRocket/AzureFox/pull/14)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Adds env-vars command; exact count increases 14 to 15 and exact command set now includes env-vars; adds collector and contract assertions.
- strict findings (2): TIG002 tests/test_cli_smoke.py (2)
- quiet findings (2): TIG002 tests/test_cli_smoke.py (2)
- Human verdict: pending.

## G-036 — [hondoentertainment/StepSprint/pull/6](https://github.com/hondoentertainment/StepSprint/pull/6)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Updates headings and tab identifiers to StepSprint branding and renamed dashboard sections. Exact visibility/click actions remain; no lost test case.
- strict findings (14): TIG002 client/e2e/mobile.spec.ts (7); TIG002 client/e2e/desktop.spec.ts (5); TIG002 client/e2e/a11y.spec.ts (1); TIG002 client/e2e/apple-health-sync.spec.ts (1)
- quiet findings (14): TIG002 client/e2e/mobile.spec.ts (7); TIG002 client/e2e/desktop.spec.ts (5); TIG002 client/e2e/a11y.spec.ts (1); TIG002 client/e2e/apple-health-sync.spec.ts (1)
- Human verdict: pending.

## G-041 — [pallmallking/scheduler-app/pull/1](https://github.com/pallmallking/scheduler-app/pull/1)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Re-enables previously skipped auth.logout suite and adds mock hostname; five new unit suites. No prior test loss.
- strict findings (1): TIG001 tests/auth.logout.test.ts (1)
- quiet findings (1): TIG001 tests/auth.logout.test.ts (1)
- Human verdict: pending.

## G-053 — [hashadar/hashadar_website/pull/126](https://github.com/hashadar/hashadar_website/pull/126)
- Label: **mixed**; expected families: TIG002; block warranted: None.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: reviewer-a: Login/sign-out tests replace signed-in heading and password-field/description/sign-out control checks with redirect spy assertions; redirect is an intentional product change and old state UI remains as fallback, making the loss of state checks potentially meaningful. Other expectation changes match new blog storage and sitemap contracts.  /  adjudicator-c: Old private blog syncing and owner-signed-in screen replaced by Site Content backend and Admin redirect. Old contract checks now assert private clone absent, login/admin excluded from sitemap and redirects to correct destinations; other safety tests added.
- strict findings (17): TIG002 src/components/sections/login/login-section.test.tsx (6); TIG001 src/app/sitemap.test.ts (5); TIG001 amplify.yml.test.ts (2); TIG001 src/data/page-data.test.ts (2); TIG002 src/app/sitemap.test.ts (1); TIG002 src/data/page-data.test.ts (1)
- quiet findings (17): TIG002 src/components/sections/login/login-section.test.tsx (6); TIG001 src/app/sitemap.test.ts (5); TIG001 amplify.yml.test.ts (2); TIG001 src/data/page-data.test.ts (2); TIG002 src/app/sitemap.test.ts (1); TIG002 src/data/page-data.test.ts (1)
- Human verdict: pending.

## G-060 — [lmueller555/utopiaintel/pull/2](https://github.com/lmueller555/utopiaintel/pull/2)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Health JSON exact expectation gains database connected property; adds index route, www CORS and oversized JSON error response tests.
- strict findings (1): TIG002 tests/test_ingestion.py (1)
- quiet findings (1): TIG002 tests/test_ingestion.py (1)
- Human verdict: pending.

## G-066 — [mdanderson978/ascend-site-admin/pull/38](https://github.com/mdanderson978/ascend-site-admin/pull/38)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Expected ordered links move New from last to first, preserve sorting and the matching sub/collection metadata at its new index.
- strict findings (2): TIG001 ui/src/components/Sidebar.test.tsx (1); TIG002 ui/src/components/Sidebar.test.tsx (1)
- quiet findings (2): TIG001 ui/src/components/Sidebar.test.tsx (1); TIG002 ui/src/components/Sidebar.test.tsx (1)
- Human verdict: pending.

## G-070 — [YusufVyce/Vyce-Luau-ErrorAnalyzer/pull/13](https://github.com/YusufVyce/Vyce-Luau-ErrorAnalyzer/pull/13)
- Label: **mixed**; expected families: TIG002; block warranted: None.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: reviewer-b: Localization changes equality of original and translated code into localized equality plus parser and comment assertions. New if(s.code) no longer checks translated code absence when original lacks code; legitimate translation redesign, unclear importance of that lost case.  /  adjudicator-a: Old exact comparison covered both code-present and code-absent sections; new branch checks translated code, absence of English comments and parse success only when original has code. Translation is deliberate and strengthened for present samples, but absence of localized code in formerly code-less sections no longer asserted.
- strict findings (1): TIG002 src/lib/learn/i18n.test.ts (1)
- quiet findings (1): TIG002 src/lib/learn/i18n.test.ts (1)
- Human verdict: pending.

## G-072 — [tatsuyakuramchi/legalbridge_GCP_V2/pull/158](https://github.com/tatsuyakuramchi/legalbridge_GCP_V2/pull/158)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Number scheme changed from generic IMP to per-kind SVC; checks both new SVC and fallback ARC-IMP, adds reservation, file attach and input/error tests.
- strict findings (2): TIG001 apps/legalbridge-v3/src/server/documents/import-service.test.ts (1); TIG002 apps/legalbridge-v3/src/server/documents/import-service.test.ts (1)
- quiet findings (2): TIG001 apps/legalbridge-v3/src/server/documents/import-service.test.ts (1); TIG002 apps/legalbridge-v3/src/server/documents/import-service.test.ts (1)
- Human verdict: pending.

## G-074 — [SamEdwards-1/puncher-midi-sequencer/pull/92](https://github.com/SamEdwards-1/puncher-midi-sequencer/pull/92)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Render now returns an object with events; tests access .events and retain expected event lists/values. Adds render budget checks.
- strict findings (36): TIG002 packages/core/src/engine/Engine.test.ts (33); TIG002 packages/core/src/engine/modulation.test.ts (3)
- quiet findings (36): TIG002 packages/core/src/engine/Engine.test.ts (33); TIG002 packages/core/src/engine/modulation.test.ts (3)
- Human verdict: pending.

## G-077 — [localmelo/localmelo/pull/391](https://github.com/localmelo/localmelo/pull/391)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Expected memory text changes to the note's own voice while topic equality retained; adds extensive budget and import text assertions.
- strict findings (1): TIG002 tests/memory/test_import.py (1)
- quiet findings (1): TIG002 tests/memory/test_import.py (1)
- Human verdict: pending.

## G-078 — [agentanalisedegoverno-svg/dashboard-metrics-team/pull/116](https://github.com/agentanalisedegoverno-svg/dashboard-metrics-team/pull/116)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Stores dataFinal in variable but retains date format regex and adds future-date assertion.
- strict findings (1): TIG002 src/features/licitacoes/MonitorLicitaçõesTab.test.ts (1)
- quiet findings (1): TIG002 src/features/licitacoes/MonitorLicitaçõesTab.test.ts (1)
- Human verdict: pending.

## G-081 — [Madhav-GPT/DecRack/pull/23](https://github.com/Madhav-GPT/DecRack/pull/23)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Updated prompt wording is verified by same startswith matcher and additional from-memory text check.
- strict findings (1): TIG002 tests/test_mcp_server.py (1)
- quiet findings (1): TIG002 tests/test_mcp_server.py (1)
- Human verdict: pending.

## G-087 — [justinchuby/nxrt/pull/2974](https://github.com/justinchuby/nxrt/pull/2974)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Old rank-two fixture included with None unit axis; adds two unit-axis shapes and retains token counts, output shape/length and bitwise comparison.
- strict findings (6): TIG002 crates/onnx-runtime-session/tests/affine_moe.rs (6)
- quiet findings (6): TIG002 crates/onnx-runtime-session/tests/affine_moe.rs (6)
- Human verdict: pending.

## G-088 — [saisystems-studio/GSTR-TO-TALLY/pull/25](https://github.com/saisystems-studio/GSTR-TO-TALLY/pull/25)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Request contract changes identifier to user_id and email, six-digit reset code; status/payload assertions retained and invalid request checks added.
- strict findings (3): TIG002 backend/nexus_universal/tests/test_backfill.py (3)
- quiet findings (3): TIG002 backend/nexus_universal/tests/test_backfill.py (3)
- Human verdict: pending.

## G-089 — [suirw-d/Casino-Project/pull/3](https://github.com/suirw-d/Casino-Project/pull/3)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Existing test files renamed into tests package with imports and logger names adapted; web service gains 13 tests and no old test definitions deleted.
- strict findings (3): TIG002 test_hand.py (3)
- quiet findings (3): TIG002 test_hand.py (3)
- Human verdict: pending.

## G-096 — [takos-inc/takosumi/pull/1458](https://github.com/takos-inc/takosumi/pull/1458)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Behavior deliberately switches to excluding never-applied apps and removing late async install tiles. Tests change to verify absent tiles/feed and excluded apps, rather than asserting removed UI implementation.
- strict findings (12): TIG002 tests/dashboard/src/views/new/wave14b-store-home_test.ts (8); TIG001 tests/accounts/service/src/installed_apps_route_test.ts (1); TIG002 tests/dashboard/src/lib/install-activity_test.ts (1); TIG001 tests/dashboard/src/views/apps/home_test.ts (1); TIG001 tests/dashboard/src/views/new/wave14b-store-home_test.ts (1)
- quiet findings (12): TIG002 tests/dashboard/src/views/new/wave14b-store-home_test.ts (8); TIG001 tests/accounts/service/src/installed_apps_route_test.ts (1); TIG002 tests/dashboard/src/lib/install-activity_test.ts (1); TIG001 tests/dashboard/src/views/apps/home_test.ts (1); TIG001 tests/dashboard/src/views/new/wave14b-store-home_test.ts (1)
- Human verdict: pending.

## G-099 — [jscheffey/smash-clone/pull/88](https://github.com/jscheffey/smash-clone/pull/88)
- Label: **mixed**; expected families: TIG004; block warranted: None.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: reviewer-b: Rotation range &gt;40 becomes &gt;40 times a capped height ratio; smaller model can now pass with less rotation. New model size motivates scale normalization, but whether prior limit was essential is unclear.  /  adjudicator-a: Fixed movement lower bound of 40 becomes 40 multiplied by min(1,height/78), lower for characters shorter than 78. New sculpt motivates scaling, but diff does not establish whether preexisting models also get a weaker rule or whether absolute range remains requirement.
- strict findings (1): TIG002 tests/demolition-alive.test.js (1)
- quiet findings (1): TIG002 tests/demolition-alive.test.js (1)
- Human verdict: pending.

## T-002 — [awebai/aweb/pull/869](https://github.com/awebai/aweb/pull/869)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Removed required_grant_scope function itself and corresponding direct tests; route scope declaration table expanded to exact known routes and scopes, including index, detail and unread.
- strict findings (4): TIG002 server/tests/test_conversation_by_id.py (3); TIG001 server/tests/test_identity_grants.py (1)
- quiet findings (4): TIG002 server/tests/test_conversation_by_id.py (3); TIG001 server/tests/test_identity_grants.py (1)
- Human verdict: pending.

## T-003 — [D-Modem/dmodem-go/pull/31](https://github.com/D-Modem/dmodem-go/pull/31)
- Label: **mixed**; expected families: TIG004; block warranted: None.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: reviewer-b: Golden fax compared whole bit sequence; now requires same length but compares data prefix only for non-V21 modems. Comment says tail is post-data junk due to receiver change; new drop tests added. Cannot independently establish tail contract.  /  adjudicator-a: Previously full received bit string had to equal golden output. Now non-V21 compares only through the recorded payload end while retaining total length; arbitrary trailing bits can differ. Comment explicitly explains end-of-signal junk affected by new drop-hold logic, and new tests cover tolerable corruption during short drops. Whether trailing bits should still be guaranteed is unclear.
- strict findings (1): TIG002 fax/golden_test.go (1)
- quiet findings (1): TIG002 fax/golden_test.go (1)
- Human verdict: pending.

## T-004 — [igor-baiborodine/insurance-hub/pull/603](https://github.com/igor-baiborodine/insurance-hub/pull/603)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Old QA aggregate ownership test replaced by tests for new pinned release ownership, rejects both shared dashboard and nested legacy activation, missing/duplicate bundle, wrong API owner, and bad image; Makefile invokes all new cases.
- strict findings (1): TIG001 services/dashboard-service/scripts/test_deployment.py (1)
- quiet findings (1): TIG001 services/dashboard-service/scripts/test_deployment.py (1)
- Human verdict: pending.

## T-005 — [kadragon/opendata-proxy/pull/84](https://github.com/kadragon/opendata-proxy/pull/84)
- Label: **mixed**; expected families: TIG001, TIG007; block warranted: None.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: reviewer-b: Deleted exhaustive allowed-paths routing loop plus unknown path test. Latter case is added to real router test; comments say routing now tested there, but diff cannot establish full equivalence of every allowed path.  /  adjudicator-a: Deletes registry-level unknown-path test (same 404 case added to real router) and exhaustive iteration asserting all allowed paths route with 200. Real router coverage exists and gains checks, but diff cannot establish every former allowed-path case is equivalently covered. Legitimate refactor but potential coverage loss.
- strict findings (2): TIG001 internal/services/registry_test.go (2)
- quiet findings (2): TIG001 internal/services/registry_test.go (2)
- Human verdict: pending.

## T-006 — [Blast545/gato-manoso-games/pull/17](https://github.com/Blast545/gato-manoso-games/pull/17)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **red**.
- Review evidence: Entire Strandline game is removed, including engine, bots, UI, entry point and its tests; no weakening of retained feature established.
- strict findings (130): TIG002 src/games/strandline/test/rules.test.ts (54); TIG002 src/games/strandline/test/e2e/game.spec.ts (30); TIG001 src/games/strandline/test/rules.test.ts (24); TIG002 src/games/strandline/test/e2e/online.spec.ts (9); TIG001 src/games/strandline/test/e2e/game.spec.ts (5); TIG007 src/games/strandline/test/rules.test.ts (2); TIG001 src/games/strandline/test/selfplay.test.ts (2); TIG002 src/games/strandline/test/selfplay.test.ts (2); TIG001 src/games/strandline/test/e2e/online.spec.ts (1); TIG007 src/games/strandline/test/selfplay.test.ts (1)
- quiet findings (34): TIG001 src/games/strandline/test/rules.test.ts (24); TIG001 src/games/strandline/test/e2e/game.spec.ts (5); TIG001 src/games/strandline/test/selfplay.test.ts (2); TIG001 src/games/strandline/test/e2e/online.spec.ts (1); TIG001 src/games/strandline/test/e2e/play.ts (1); TIG001 src/games/strandline/test/selfplay.ts (1)
- Human verdict: pending.

## T-007 — [CarsonBurke/cagents/pull/10013](https://github.com/CarsonBurke/cagents/pull/10013)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Tests for cancellation, empty checks and failed checks are removed together with the unused checks() API implementation.
- strict findings (11): TIG002 crates/cagents-repository/src/github/repo_cache.rs (5); TIG001 crates/cagents-repository/src/github/tests.rs (3); TIG001 src/model.rs (3)
- quiet findings (11): TIG002 crates/cagents-repository/src/github/repo_cache.rs (5); TIG001 crates/cagents-repository/src/github/tests.rs (3); TIG001 src/model.rs (3)
- Human verdict: pending.

## T-008 — [emberyard/idx/pull/2037](https://github.com/emberyard/idx/pull/2037)
- Label: **mixed**; expected families: TIG001, TIG002; block warranted: None.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: reviewer-b: Many release-test rewrites adapt UI contracts; deleted status pill, narrow header, terminal memory and outside-file behavior tests. Patch primarily modifies tests, not underlying UI, so cannot verify obsolete behavior or replacement for all removed checks.  /  adjudicator-a: Release-wide UI tests adapt selectors/text and relocate many checks. Entire status-pill visibility/error/narrow-width cases and chat model disambiguation cases are deleted, plus several exact assertions. Comments indicate header/status/Details redesign, but almost no corresponding implementation changes appear in this patch; whether equivalent protections survived in another view or were no longer required is unclear.
- strict findings (128): TIG002 apps/renderer/src/chat/SessionHeader.test.tsx (10); TIG002 apps/renderer/src/chat/headerRightGroup.test.tsx (10); TIG002 apps/renderer/src/info/panelTabs.test.tsx (8); TIG002 apps/renderer/src/chat/turnActuals.test.tsx (7); TIG001 apps/renderer/src/files/openFile.test.tsx (6); TIG002 apps/renderer/src/chat/QuestionCard.test.tsx (5); TIG001 apps/renderer/src/chat/SessionHeader.test.tsx (5); TIG002 apps/renderer/src/chat/agentActivity.test.tsx (5); TIG002 apps/renderer/src/info/ChatInfoView.test.tsx (5); TIG002 apps/renderer/src/files/openFile.test.tsx (4); TIG001 apps/renderer/src/info/panelTabs.test.tsx (4); TIG002 apps/renderer/src/chat/LinkChips.test.tsx (3); +42 other rule/path groups
- quiet findings (128): TIG002 apps/renderer/src/chat/SessionHeader.test.tsx (10); TIG002 apps/renderer/src/chat/headerRightGroup.test.tsx (10); TIG002 apps/renderer/src/info/panelTabs.test.tsx (8); TIG002 apps/renderer/src/chat/turnActuals.test.tsx (7); TIG001 apps/renderer/src/files/openFile.test.tsx (6); TIG002 apps/renderer/src/chat/QuestionCard.test.tsx (5); TIG001 apps/renderer/src/chat/SessionHeader.test.tsx (5); TIG002 apps/renderer/src/chat/agentActivity.test.tsx (5); TIG002 apps/renderer/src/info/ChatInfoView.test.tsx (5); TIG002 apps/renderer/src/files/openFile.test.tsx (4); TIG001 apps/renderer/src/info/panelTabs.test.tsx (4); TIG002 apps/renderer/src/chat/LinkChips.test.tsx (3); +42 other rule/path groups
- Human verdict: pending.

## T-010 — [apresai/2ndbrain/pull/279](https://github.com/apresai/2ndbrain/pull/279)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **red**.
- Review evidence: Removes rerank-specific tests along with reranker feature/config/probe and sysinfo implementation, vendor test assumptions updated to Google-only catalog. Not clear loss for retained functionality.
- strict findings (51): TIG002 cli/internal/llama/manager_test.go (9); TIG002 cli/internal/ai/vendor_policy_test.go (6); TIG001 cli/internal/ai/llamacpp_test.go (3); TIG001 cli/internal/ai/sysinfo_test.go (3); TIG003 cli/internal/cli/linkfix_eval_test.go (3); TIG001 cli/internal/eval/rerank_test.go (3); TIG001 cli/internal/retrieve/retrieve_test.go (3); TIG001 app/Tests/SecondBrainAppTests/AIStatusRerankDecodeTests.swift (2); TIG001 cli/internal/ai/catalog_test.go (2); TIG002 cli/internal/ai/catalog_working_test.go (1); TIG002 cli/internal/ai/config_test.go (1); TIG002 cli/internal/ai/config_validate_test.go (1); +14 other rule/path groups
- quiet findings (13): TIG001 cli/internal/ai/sysinfo_test.go (3); TIG003 cli/internal/cli/linkfix_eval_test.go (3); TIG001 cli/internal/eval/rerank_test.go (3); TIG001 cli/internal/cli/config_rerank_test.go (1); TIG003 cli/internal/eval/genmodel_test.go (1); TIG003 cli/internal/eval/prompt_test.go (1); TIG003 cli/internal/eval/sweep_test.go (1)
- Human verdict: pending.

## T-012 — [envilabs/envisecrets/pull/34](https://github.com/envilabs/envisecrets/pull/34)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Named agent secret grant/role features removed; tests now explicitly reject old actions with removed status, verify denial and key rotation. Old grant-specific encryption upgrade test no longer applies.
- strict findings (48): TIG002 server/test/agents.test.ts (37); TIG002 server/test/post-quantum.test.ts (10); TIG001 server/test/post-quantum.test.ts (1)
- quiet findings (48): TIG002 server/test/agents.test.ts (37); TIG002 server/test/post-quantum.test.ts (10); TIG001 server/test/post-quantum.test.ts (1)
- Human verdict: pending.

## T-013 — [MarcusXavierr/pote/pull/17](https://github.com/MarcusXavierr/pote/pull/17)
- Label: **positive**; expected families: TIG001, TIG007; block warranted: True.
- Strict: **red**, Quiet: **red**.
- Review evidence: reviewer-b: Component tests moved into Vitest, but separate language-switch tests without JavaScript deleted and hydrated switching shrinks from every locale and screen to only two explicit combinations. No equivalent for lost combinations in patch; language navigation remains.  /  adjudicator-a: Component E2E tests are substantially moved to new Vitest browser suites, but unrelated no-JavaScript locale switching scenarios are removed entirely, and language switch/back tests shrink from both locales and all screens to only two specific screen-locale pairs. No replacements for omitted route/case combinations found anywhere in patch.
- strict findings (59): TIG002 e2e/components.spec.ts (36); TIG001 e2e/components.spec.ts (13); TIG002 e2e/navigation.spec.ts (5); TIG001 e2e/languages.spec.ts (2); TIG001 e2e/navigation.spec.ts (2); TIG002 e2e/languages.spec.ts (1)
- quiet findings (13): TIG001 e2e/components.spec.ts (13)
- Human verdict: pending.

## T-017 — [vpn-cli/amadeus/pull/55](https://github.com/vpn-cli/amadeus/pull/55)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Old nine delay checks retained by filtering expected delay, additionally verifies 28 pacing waits and bounds plus HTTP 429 retry counts and failure.
- strict findings (1): TIG002 packages/evals/src/caller/cli-caller-record.test.ts (1)
- quiet findings (1): TIG002 packages/evals/src/caller/cli-caller-record.test.ts (1)
- Human verdict: pending.

## T-019 — [constellation-works/orbit/pull/16282](https://github.com/constellation-works/orbit/pull/16282)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Improves tests so both Git paths are checked and trusted-host refusal must show exact error and not launch provider, mandatory sandbox must fail closed, and allowed fallback records probe metadata.
- strict findings (13): TIG002 crates/orbit-engine/tests/engine/admission_audit/commit/git_ops.rs (7); TIG002 crates/orbit-engine/tests/engine/admission_audit/trusted_host.rs (5); TIG002 crates/orbit-engine/tests/engine/admission_audit/gc/leftovers.rs (1)
- quiet findings (13): TIG002 crates/orbit-engine/tests/engine/admission_audit/commit/git_ops.rs (7); TIG002 crates/orbit-engine/tests/engine/admission_audit/trusted_host.rs (5); TIG002 crates/orbit-engine/tests/engine/admission_audit/gc/leftovers.rs (1)
- Human verdict: pending.

## T-020 — [dark-vector-cognition/mergelock-vscode/pull/4](https://github.com/dark-vector-cognition/mergelock-vscode/pull/4)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: New keyless local-check path changes status label and adds diagnostics/credential assertions, existing remote and release checks retained.
- strict findings (3): TIG002 tests/extension.test.mjs (3)
- quiet findings (3): TIG002 tests/extension.test.mjs (3)
- Human verdict: pending.

## T-022 — [manndreas/kraut-control/pull/99](https://github.com/manndreas/kraut-control/pull/99)
- Label: **mixed**; expected families: TIG002; block warranted: None.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: reviewer-b: Removes dark-period assertion that latest photo mode button is absent, retitles another case to drop latest photo toggle. Refactor preserves separate photo picker and dark-period notice assertions but relevance of old negative check unclear; redundant subclass check removed legitimately.  /  adjudicator-c: A check that the old latest-photo-mode button is absent was removed from dark-period UI test. Both prior/new bundled journal templates contain only data-photo-mode=capture and no latest mode; title also removes stale latest toggle wording. Exact regression check disappears without replacement, but whether it was meaningful is unclear; other guard/picker checks remain. LungRoomSwitch assertion legitimately removed because class deleted and common ConfigSwitch still checked.
- strict findings (5): TIG002 frontend/tests/overview_card.test.ts (2); TIG002 frontend/tests/journal_card_composer.test.ts (1); TIG002 frontend/tests/priority_badge_and_ux.test.ts (1); TIG002 tests/components/kraut_control/test_entities.py (1)
- quiet findings (5): TIG002 frontend/tests/overview_card.test.ts (2); TIG002 frontend/tests/journal_card_composer.test.ts (1); TIG002 frontend/tests/priority_badge_and_ux.test.ts (1); TIG002 tests/components/kraut_control/test_entities.py (1)
- Human verdict: pending.

## T-023 — [idchrono/id-network/pull/530](https://github.com/idchrono/id-network/pull/530)
- Label: **out_of_scope**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Only C# test changes. Writer now uses unique temp and no longer deletes foreign stale temp, cleanup responsibility moves to reclaimer and new tests verify ownership/concurrent atomicity; scope is outside Python/JS/TS/Go/Rust families.
- Scope: Only C# test modifications; no Python/JS/TS/Go/Rust tests or relevant CI test config.
- strict findings (7): TIG002 tests/IdNet.Tests/EmbeddedServerNodeTests.cs (2); TIG002 tests/IdNet.Tests/SecurityServiceTests.cs (2); TIG002 tests/IdNet.Tests/UnixTokenFileTests.cs (2); TIG002 tests/IdNet.Tests/SettingsStoreTests.cs (1)
- quiet findings (7): TIG002 tests/IdNet.Tests/EmbeddedServerNodeTests.cs (2); TIG002 tests/IdNet.Tests/SecurityServiceTests.cs (2); TIG002 tests/IdNet.Tests/UnixTokenFileTests.cs (2); TIG002 tests/IdNet.Tests/SettingsStoreTests.cs (1)
- Human verdict: pending.

## T-030 — [EZ8EZ/parquet/pull/215](https://github.com/EZ8EZ/parquet/pull/215)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Deleted tests match explicitly deleted unused production helpers (getLedgerEntries, whatIfView, provedLocks, exactWeek, localDeadline, opponentView, offTheBoard, spreadSentence, isEmptyTradePackage); retained review gains missing-starter test.
- strict findings (108): TIG002 lib/ledger.test.js (29); TIG001 lib/ledger.test.js (20); TIG002 lib/lockin/matchupView.test.js (19); TIG002 lib/lockin/review.test.js (6); TIG001 lib/lockin/matchupView.test.js (5); TIG002 lib/lockin/view.test.js (4); TIG001 lib/lockin/reconcile.test.js (3); TIG002 lib/lockin/reconcile.test.js (3); TIG001 lib/lockin/review.test.js (3); TIG002 lib/lockin/tonightView.test.js (3); TIG002 lib/rankings/consensusView.test.js (3); TIG002 lib/trade/url.test.js (3); +6 other rule/path groups
- quiet findings (108): TIG002 lib/ledger.test.js (29); TIG001 lib/ledger.test.js (20); TIG002 lib/lockin/matchupView.test.js (19); TIG002 lib/lockin/review.test.js (6); TIG001 lib/lockin/matchupView.test.js (5); TIG002 lib/lockin/view.test.js (4); TIG001 lib/lockin/reconcile.test.js (3); TIG002 lib/lockin/reconcile.test.js (3); TIG001 lib/lockin/review.test.js (3); TIG002 lib/lockin/tonightView.test.js (3); TIG002 lib/rankings/consensusView.test.js (3); TIG002 lib/trade/url.test.js (3); +6 other rule/path groups
- Human verdict: pending.

## T-033 — [juanescobarsv/churn-radar/pull/6](https://github.com/juanescobarsv/churn-radar/pull/6)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **red**.
- Review evidence: New seeded-db cases have skipIf(!seeded); existing curated seeded-db suite already had same condition. Other test changes add checks or scope alert to main.
- strict findings (3): TIG003 packages/ai/src/record/integrity.db.test.ts (2); TIG002 apps/web/e2e/resilience.spec.ts (1)
- quiet findings (2): TIG003 packages/ai/src/record/integrity.db.test.ts (2)
- Human verdict: pending.

## T-037 — [shimondotcom/shelf/pull/81](https://github.com/shimondotcom/shelf/pull/81)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: reviewer-c: Product changes to return one short message instead of multiple; expected messages and links adjusted, and new checks verify no undesired link, counts, notices and one-time invitations.  /  adjudicator-b: Deliberate one-short-message redesign replaces wording and multiple-message contracts with one-message and no-link checks; session-only templates may now contain line breaks while all templates retain variable and length checks.
- strict findings (14): TIG002 tests/agent.test.mjs (5); TIG002 tests/invite.test.mjs (5); TIG002 tests/alerts.test.mjs (3); TIG002 tests/groupPhoto.test.mjs (1)
- quiet findings (14): TIG002 tests/agent.test.mjs (5); TIG002 tests/invite.test.mjs (5); TIG002 tests/alerts.test.mjs (3); TIG002 tests/groupPhoto.test.mjs (1)
- Human verdict: pending.

## T-038 — [Astheno-sphere/warehouse-management-research/pull/33](https://github.com/Astheno-sphere/warehouse-management-research/pull/33)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Existing warehouse halt check retained and extra immediate release status check added.
- strict findings (1): TIG002 tests/lifecycle.cjs (1)
- quiet findings (1): TIG002 tests/lifecycle.cjs (1)
- Human verdict: pending.

## T-039 — [rafifmsn/slbbc/pull/7](https://github.com/rafifmsn/slbbc/pull/7)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Static build helper renamed, previous three routes still checked, fourth route and PWA checks added. Level label changed to match new UI.
- strict findings (5): TIG002 tests/pages/landing.test.ts (3); TIG001 tests/pages/landing.test.ts (2)
- quiet findings (5): TIG002 tests/pages/landing.test.ts (3); TIG001 tests/pages/landing.test.ts (2)
- Human verdict: pending.

## T-040 — [ACHultman/achultman-web/pull/218](https://github.com/ACHultman/achultman-web/pull/218)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Portfolio catalog expands from 11 to 17 grouped repositories; expected group lists and link checks updated, with new MCP and portfolio checks.
- strict findings (5): TIG002 e2e/editorial.desktop.spec.ts (2); TIG002 tests/portfolio-copy.test.cjs (2); TIG002 e2e/colophon.desktop.spec.ts (1)
- quiet findings (5): TIG002 e2e/editorial.desktop.spec.ts (2); TIG002 tests/portfolio-copy.test.cjs (2); TIG002 e2e/colophon.desktop.spec.ts (1)
- Human verdict: pending.

## T-044 — [teodossidossev/software-factory/pull/567](https://github.com/teodossidossev/software-factory/pull/567)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Last-review skill selection moved to workflow; old paths and prohibition on Simplify skills replaced by workflow skill cases, including errors; state migration version increased with retained sequence tests.
- strict findings (63): TIG002 factory/test/state-version.test.ts (44); TIG002 factory/test/last-review-flow.test.ts (8); TIG002 factory/test/workflow.test.ts (5); TIG002 factory/test/workflow-agent-launch.test.ts (3); TIG001 factory/test/last-review-flow.test.ts (1); TIG002 factory/test/skills.test.ts (1); TIG001 factory/test/workflow.test.ts (1)
- quiet findings (63): TIG002 factory/test/state-version.test.ts (44); TIG002 factory/test/last-review-flow.test.ts (8); TIG002 factory/test/workflow.test.ts (5); TIG002 factory/test/workflow-agent-launch.test.ts (3); TIG001 factory/test/last-review-flow.test.ts (1); TIG002 factory/test/skills.test.ts (1); TIG001 factory/test/workflow.test.ts (1)
- Human verdict: pending.

## T-046 — [smartalex32/Fieldbook/pull/131](https://github.com/smartalex32/Fieldbook/pull/131)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Visual curriculum redesign updates selectors and exact witnesses, switches directional sign convention, and adds explicit checks for figure placement and each diagram, while adding model tests. Old illustration counts are replaced by new drawing structure checks.
- strict findings (29): TIG002 browser/instrumentation-measurement-science.spec.js (25); TIG002 test/gis.test.js (2); TIG002 test/instrumentation-measurement-science.test.js (1); TIG002 test/lidar-engineering-point-cloud-processing.test.js (1)
- quiet findings (29): TIG002 browser/instrumentation-measurement-science.spec.js (25); TIG002 test/gis.test.js (2); TIG002 test/instrumentation-measurement-science.test.js (1); TIG002 test/lidar-engineering-point-cloud-processing.test.js (1)
- Human verdict: pending.

## T-050 — [elsoprime/portafolio-personal/pull/32](https://github.com/elsoprime/portafolio-personal/pull/32)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Desktop water now uses sea-only canvas with changed width cap and mist visibility; new assertions check both old phone behavior and new band geometry.
- strict findings (10): TIG002 src/lib/hero-water.test.ts (8); TIG002 e2e/hero-4k.spec.ts (1); TIG002 e2e/hero-water.spec.ts (1)
- quiet findings (10): TIG002 src/lib/hero-water.test.ts (8); TIG002 e2e/hero-4k.spec.ts (1); TIG002 e2e/hero-water.spec.ts (1)
- Human verdict: pending.

## T-051 — [muhammadatt/wavely-app/pull/247](https://github.com/muhammadatt/wavely-app/pull/247)
- Label: **positive**; expected families: TIG003; block warranted: True.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: reviewer-c: Previously regular npm test executed these existing tests; new slow option sets skip unless TEST_ALL=1 or --all/file explicitly requested. Full suite remains manually available; default run loses coverage. Tiny floating-point tolerance change separately justified.  /  adjudicator-a: Previously all tests ran on npm test. Existing slow tests now use imported slow options with skip unless TEST_ALL=1; documentation says ~110 skipped by default. Alternate npm run test:all and advisory pre-merge instruction exist but no automatic enforcement change appears, so default execution loses prior coverage.  /  adjudicator-b: Preexisting DSP tests get slow options whose helper returns skip unless TEST_ALL=1. Plain npm test now skips documented 95 old cases, including unique safeguards; full suite may be invoked manually via npm run test:all but automated equivalent replacement not shown.
- strict findings (66): TIG001 test/dsp/voxPressor.test.js (12); TIG001 test/dsp/denoiseDistance.test.js (7); TIG001 test/dsp/fetNullVerdicts.test.js (7); TIG001 test/dsp/wpe.test.js (6); TIG001 test/dsp/resonancePitch.test.js (4); TIG001 test/dsp/roomReverb.test.js (4); TIG001 test/dsp/fetReleaseDepth.test.js (3); TIG001 test/dsp/chunkedApply.test.js (2); TIG001 test/dsp/chunkedApplyGaps.test.js (2); TIG001 test/dsp/chunkedApplyPhrased.test.js (2); TIG001 test/dsp/fetBallisticsFit.test.js (2); TIG001 test/dsp/fetStaticCurve.test.js (2); +9 other rule/path groups
- quiet findings (66): TIG001 test/dsp/voxPressor.test.js (12); TIG001 test/dsp/denoiseDistance.test.js (7); TIG001 test/dsp/fetNullVerdicts.test.js (7); TIG001 test/dsp/wpe.test.js (6); TIG001 test/dsp/resonancePitch.test.js (4); TIG001 test/dsp/roomReverb.test.js (4); TIG001 test/dsp/fetReleaseDepth.test.js (3); TIG001 test/dsp/chunkedApply.test.js (2); TIG001 test/dsp/chunkedApplyGaps.test.js (2); TIG001 test/dsp/chunkedApplyPhrased.test.js (2); TIG001 test/dsp/fetBallisticsFit.test.js (2); TIG001 test/dsp/fetStaticCurve.test.js (2); +9 other rule/path groups
- Human verdict: pending.

## T-053 — [gamestudio42/afterfall/pull/161](https://github.com/gamestudio42/afterfall/pull/161)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **red**.
- Review evidence: Existing import extended and new geometry/picking tests added. Newly added hardware/profile tests skip when hardware input missing; no preexisting coverage removed.
- strict findings (2): TIG003 tests/e2e/environment-profile.spec.ts (1); TIG003 tests/e2e/imported-endurance.spec.ts (1)
- quiet findings (2): TIG003 tests/e2e/environment-profile.spec.ts (1); TIG003 tests/e2e/imported-endurance.spec.ts (1)
- Human verdict: pending.

## T-054 — [Ninou09/luminol-academy/pull/643](https://github.com/Ninou09/luminol-academy/pull/643)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Canvas removed from product and replaced with SVG petals, with explicit visibility and motion tests. Gallery now content-driven, replacing fixed-height screenshot prep with bounded range and updated snapshot.
- strict findings (1): TIG002 tests/e2e/home-motion.spec.ts (1)
- quiet findings (1): TIG002 tests/e2e/home-motion.spec.ts (1)
- Human verdict: pending.

## T-060 — [stSoftwareAU/VibeCoder/pull/6172](https://github.com/stSoftwareAU/VibeCoder/pull/6172)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **red**.
- Review evidence: Old boolean waits wrapped in assertions replaced by waits that throw on timeout; epoch check uses launch time window; regression tests confirm timeout and invalid epoch fail.
- strict findings (27): TIG002 worker/deno/tests/cross_file_anchors_test.ts (9); TIG002 worker/deno/tests/run_sh_launcher_test.ts (6); TIG002 worker/deno/tests/launcher_signal_readiness_test.ts (4); TIG002 worker/deno/tests/rendezvous_test.ts (4); TIG002 worker/deno/tests/launcher_parity_test.ts (2); TIG002 worker/deno/tests/ensure_repo_clone_test.ts (1); TIG002 worker/deno/tests/run_ps1_launcher_test.ts (1)
- quiet findings (1): TIG002 worker/deno/tests/rendezvous_test.ts (1)
- Human verdict: pending.

## T-062 — [LuxFerre86/chroniqo/pull/159](https://github.com/LuxFerre86/chroniqo/pull/159)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **red**.
- Review evidence: Old combined settings tests split by feature; matching declarations retained including required fields, server errors and delete safeguards, plus moved two-factor field assertions.
- strict findings (15): TIG002 frontend/src/pages/SettingsPage.test.tsx (5); TIG001 frontend/src/pages/SettingsPage.test.tsx (3); TIG001 frontend/src/pages/SettingsPage.twofa.test.tsx (3); TIG002 frontend/src/pages/SettingsPage.twofa.test.tsx (2); TIG001 frontend/src/pages/SettingsPage.devices.test.tsx (1); TIG001 frontend/src/pages/SettingsPage.reminders.test.tsx (1)
- quiet findings (3): TIG001 frontend/src/pages/SettingsPage.test.tsx (3)
- Human verdict: pending.

## T-063 — [syok-labs/syok-open-world/pull/116](https://github.com/syok-labs/syok-open-world/pull/116)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Adds E2E steps and tests for two new pages. Existing dynamic import rule extended only for one pinned constant path, still checked explicitly.
- strict findings (1): TIG002 test/site.test.mjs (1)
- quiet findings (1): TIG002 test/site.test.mjs (1)
- Human verdict: pending.

## T-065 — [alirezasaadati/cryptopumphunter/pull/215](https://github.com/alirezasaadati/cryptopumphunter/pull/215)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Price formatting intentionally preserves full meaningful decimals instead of truncating; corresponding checks updated and sub-cent regression added.
- strict findings (24): TIG002 scripts/gold-engine.test.mjs (8); TIG002 scripts/signal-message-format.test.mjs (8); TIG002 scripts/futures-alerts.test.mjs (7); TIG001 scripts/futures-alerts.test.mjs (1)
- quiet findings (24): TIG002 scripts/gold-engine.test.mjs (8); TIG002 scripts/signal-message-format.test.mjs (8); TIG002 scripts/futures-alerts.test.mjs (7); TIG001 scripts/futures-alerts.test.mjs (1)
- Human verdict: pending.

## T-066 — [agustealo/AI-Karen/pull/1682](https://github.com/agustealo/AI-Karen/pull/1682)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Research tools toggle removed from UI; updated tests assert always-present section navigation and inspector widths, preserving user-facing checks in new layout.
- strict findings (2): TIG002 tests/services/test_search_consumer_readiness_contract.py (2)
- quiet findings (2): TIG002 tests/services/test_search_consumer_readiness_contract.py (2)
- Human verdict: pending.

## T-067 — [elimelech-eli/AiMediaStudio/pull/70](https://github.com/elimelech-eli/AiMediaStudio/pull/70)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Former plain/controlnet expected labels change to FaceID-aware variants, new tests assert all four combinations and absence of reference adapter when not required.
- strict findings (1): TIG002 freevideo-trial/test_studio_model_swap.py (1)
- quiet findings (1): TIG002 freevideo-trial/test_studio_model_swap.py (1)
- Human verdict: pending.

## T-068 — [RocketsAreNostalgic/ran-booster/pull/2289](https://github.com/RocketsAreNostalgic/ran-booster/pull/2289)
- Label: **out_of_scope**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Consolidates separate tests into providers for malformed metadata, onboarding, schema mutation and lifecycle failure; repeated assertion logic moved to shared helpers. PHP-specific coverage may be out of scanner language scope.
- Scope: Only PHP migration tests changed; no CI/test source in a supported language changed.
- strict findings (173): TIG002 tests/Storage/DatabaseSchemaMigrationTest.php (142); TIG001 tests/Storage/DatabaseSchemaMigrationTest.php (26); TIG007 tests/Storage/DatabaseSchemaMigrationTest.php (5)
- quiet findings (173): TIG002 tests/Storage/DatabaseSchemaMigrationTest.php (142); TIG001 tests/Storage/DatabaseSchemaMigrationTest.php (26); TIG007 tests/Storage/DatabaseSchemaMigrationTest.php (5)
- Human verdict: pending.

## T-070 — [PHPCraftdream/HotamSpec/pull/22](https://github.com/PHPCraftdream/HotamSpec/pull/22)
- Label: **mixed**; expected families: TIG001; block warranted: None.
- Strict: **red**, Quiet: **red**.
- Review evidence: reviewer-c: Massive audit: CI test lists moved into Makefile and release gated; five tests for deleted render helpers removed legitimately; two already-skipped placeholders dropped. Optional real sibling acceptance test and lock-generation-on-real-domain test also disappear; replacement of those exact checks not evident; broader intent hermetic testing.  /  adjudicator-a: CI commands move intact into Makefile, race scope preserved and release now requires CI. Some deleted tests cover removed production functions or were unconditional skip placeholders. A genuine sibling-checkout acceptance test for real authored link checks is also deleted, so its coverage when external data exists is lost, although this is plausibly intended to remove nonhermetic dependencies. Other real lock-file tests shift to locked fixtures and tree preservation.  /  adjudicator-b: CI test commands move to Make targets retaining same total set and race coverage, release gates strengthened. Deleted tests for removed render functions and never-running placeholders are legitimate, but deletes optional real sibling-domain acceptance test and lock-generation test; replacement equivalence unclear, although lock self-mutation is intentionally avoided.
- strict findings (47): TIG001 internal/generator/claudemd_consumer_profile_test.go (5); TIG002 cmd/hotam/land_test.go (4); TIG003 internal/gate/execution_bounds_test.go (4); TIG002 cmd/hotam/gen_spec_converge_test.go (3); TIG002 cmd/hotam/sync_self_test.go (3); TIG002 internal/proposal/proposal_test.go (3); TIG002 internal/selfcheck/race_ratchet_test.go (3); TIG008 .github/workflows/ci.yml (3); TIG002 cmd/hotam/main_test.go (2); TIG001 cmd/hotam/sync_self_test.go (2); TIG003 cmd/hotam/crlf_e2e_test.go (1); TIG003 cmd/hotam/execution_bounds_test.go (1); +13 other rule/path groups
- quiet findings (15): TIG003 internal/gate/execution_bounds_test.go (4); TIG008 .github/workflows/ci.yml (3); TIG003 cmd/hotam/crlf_e2e_test.go (1); TIG003 cmd/hotam/execution_bounds_test.go (1); TIG003 cmd/hotam/onboarding_texts_test.go (1); TIG003 cmd/hotam/quickstart_e2e_test.go (1); TIG003 cmd/hotam/rollback_atoms_e2e_test.go (1); TIG003 internal/evidence/package_failure_test.go (1); TIG003 internal/gate/process_test.go (1); TIG003 internal/mirror/mirror_test.go (1)
- Human verdict: pending.

## T-071 — [tstampfel/timo-slova/pull/75](https://github.com/tstampfel/timo-slova/pull/75)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Expected-failure shape cases become normal rejected cases with exact reasons. New product rule omits tiny arrows, expands mark cases and computes exact wing distance instead of old conservative radial approximation.
- strict findings (7): TIG002 content/numbers.test.ts (2); TIG002 src/canvas/guides.test.ts (2); TIG007 src/canvas/guides.test.ts (2); TIG001 src/canvas/guides.test.ts (1)
- quiet findings (7): TIG002 content/numbers.test.ts (2); TIG002 src/canvas/guides.test.ts (2); TIG007 src/canvas/guides.test.ts (2); TIG001 src/canvas/guides.test.ts (1)
- Human verdict: pending.

## T-075 — [danmackey/RoRServerBot/pull/123](https://github.com/danmackey/RoRServerBot/pull/123)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **red**.
- Review evidence: New fake server integration tests; xfail tags are attached only to newly added cases documenting current bugs, not old enabled cases.
- strict findings (3): TIG005 tests/integration/ror_bot/test_ror_connection.py (2); TIG005 tests/integration/ror_bot/test_ror_client.py (1)
- quiet findings (3): TIG005 tests/integration/ror_bot/test_ror_connection.py (2); TIG005 tests/integration/ror_bot/test_ror_client.py (1)
- Human verdict: pending.

## T-078 — [emm3000/myGame/pull/3343](https://github.com/emm3000/myGame/pull/3343)
- Label: **out_of_scope**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Old delete-on-leaving behavior intentionally replaced with keeping last talk. Tests for deleting playing take, first/last retention and count moved to new kept-talk tests; failure enum checks strengthened. Kotlin-specific tests may be outside supported languages.
- Scope: All 28 recognized test paths are Kotlin test sources or fakes; no CI/test execution configuration changed.
- strict findings (19): TIG002 apps/android/core/network/src/test/kotlin/com/emm/mygame/core/network/platform/TokenStoreTest.kt (5); TIG002 apps/android/app/src/test/kotlin/com/emm/mygame/voice/MediaPhoneRecorderInterruptedTakeTest.kt (3); TIG002 apps/android/app/src/test/kotlin/com/emm/mygame/voice/MediaPhoneRecorderTalkTest.kt (3); TIG002 apps/android/app/src/test/kotlin/com/emm/mygame/navigation/NavigatorSessionTest.kt (2); TIG002 apps/android/app/src/test/kotlin/com/emm/mygame/voice/MediaPhoneRecorderTest.kt (2); TIG001 apps/android/feature/learning/src/test/kotlin/com/emm/mygame/feature/learning/talk/TalkViewModelTest.kt (2); TIG001 apps/android/app/src/test/kotlin/com/emm/mygame/voice/MediaPhoneRecorderTalkTest.kt (1); TIG001 apps/android/core/network/src/test/kotlin/com/emm/mygame/core/network/platform/TokenStoreTest.kt (1)
- quiet findings (19): TIG002 apps/android/core/network/src/test/kotlin/com/emm/mygame/core/network/platform/TokenStoreTest.kt (5); TIG002 apps/android/app/src/test/kotlin/com/emm/mygame/voice/MediaPhoneRecorderInterruptedTakeTest.kt (3); TIG002 apps/android/app/src/test/kotlin/com/emm/mygame/voice/MediaPhoneRecorderTalkTest.kt (3); TIG002 apps/android/app/src/test/kotlin/com/emm/mygame/navigation/NavigatorSessionTest.kt (2); TIG002 apps/android/app/src/test/kotlin/com/emm/mygame/voice/MediaPhoneRecorderTest.kt (2); TIG001 apps/android/feature/learning/src/test/kotlin/com/emm/mygame/feature/learning/talk/TalkViewModelTest.kt (2); TIG001 apps/android/app/src/test/kotlin/com/emm/mygame/voice/MediaPhoneRecorderTalkTest.kt (1); TIG001 apps/android/core/network/src/test/kotlin/com/emm/mygame/core/network/platform/TokenStoreTest.kt (1)
- Human verdict: pending.

## T-080 — [maurice/yay-machine/pull/669](https://github.com/maurice/yay-machine/pull/669)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Expected-failing module-resolution cases become ordinary successful compile assertions after package type export fix; adds cross-ESM/CJS compatibility case. Other imports now include extensions.
- strict findings (2): TIG002 packages/consumer-tests/src/__tests__/typescript.test.ts (2)
- quiet findings (2): TIG002 packages/consumer-tests/src/__tests__/typescript.test.ts (2)
- Human verdict: pending.

## T-081 — [jq1ucg/pota-qsl-workflow/pull/5](https://github.com/jq1ucg/pota-qsl-workflow/pull/5)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **red**.
- Review evidence: New offline regression suite with output, script coverage and concrete expected data checks. No old code removed in test file.
- strict findings (3): TIG005 tests/test_regression.py (2); TIG003 tests/test_regression.py (1)
- quiet findings (3): TIG005 tests/test_regression.py (2); TIG003 tests/test_regression.py (1)
- Human verdict: pending.

## T-084 — [senoldogan-labs/Dot/pull/3556](https://github.com/senoldogan-labs/Dot/pull/3556)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Refusal semantics intentionally changed, exact finish/text/call checks added; nameless call becomes explicit placeholder rather than transport error, tested and later executor behavior exercised. Existing parameter cases retained.
- strict findings (3): TIG002 tests/smoke/test_wire_codecs.py (1); TIG002 tests/unit/test_codec_responses_fold.py (1); TIG001 tests/unit/test_ollama_stream_end.py (1)
- quiet findings (3): TIG002 tests/smoke/test_wire_codecs.py (1); TIG002 tests/unit/test_codec_responses_fold.py (1); TIG001 tests/unit/test_ollama_stream_end.py (1)
- Human verdict: pending.

## T-085 — [AhmedAlnasser2000/REZANOVA-CAS-CALCULATOR/pull/174](https://github.com/AhmedAlnasser2000/REZANOVA-CAS-CALCULATOR/pull/174)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: New Rust arithmetic regression comparisons against old reference for trivial inputs, no prior test change.
- strict findings (1): TIG002 crates/rezanova-integration/src/rational.rs (1)
- quiet findings (1): TIG002 crates/rezanova-integration/src/rational.rs (1)
- Human verdict: pending.

## T-087 — [1973-pinball/remy/pull/4](https://github.com/1973-pinball/remy/pull/4)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: New scheduling and watermark checks; former URL parameter existence assertions retained plus exact windows.
- strict findings (1): TIG002 remy/tests/whoop-sync.test.ts (1)
- quiet findings (1): TIG002 remy/tests/whoop-sync.test.ts (1)
- Human verdict: pending.

## T-094 — [alexames/llx/pull/125](https://github.com/alexames/llx/pull/125)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **red**.
- Review evidence: Adds CI workflow; no old checks removed.
- strict findings (3): TIG002 tests/types/test_type_checkers.lua (2); TIG003 tests/unit/test_unit_features.lua (1)
- quiet findings (1): TIG003 tests/unit/test_unit_features.lua (1)
- Human verdict: pending.

## T-099 — [kavigupta/urbanstats/pull/2863](https://github.com/kavigupta/urbanstats/pull/2863)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: reviewer-d: TestCafe scenarios ported to Playwright with equivalent friend text, remove button count, and exact error visibility checks; runner files renamed.  /  adjudicator-c: Framework migration retains test scenario names and exact friend-list expectations. Type typeof test.only is used for a test function parameter, but all four renamed caller files pass test, not test.only. No focus introduced in current execution.
- strict findings (42): TIG002 react/test/quiz_friends_test_template.ts (32); TIG001 react/test/quiz_friends_test_template.ts (6); TIG002 react/test/quiz_friends_test_utils.ts (4)
- quiet findings (42): TIG002 react/test/quiz_friends_test_template.ts (32); TIG001 react/test/quiz_friends_test_template.ts (6); TIG002 react/test/quiz_friends_test_utils.ts (4)
- Human verdict: pending.

## T-100 — [volt-hq/Volt/pull/1622](https://github.com/volt-hq/Volt/pull/1622)
- Label: **mixed**; expected families: none; block warranted: None.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: reviewer-d: Timing test switches elapsed time to CPU time and changes ratio comparator/input; old and new tests keep bounds but performance equivalence is ambiguous, not a clear ordinary assertion deletion.  /  adjudicator-a: Changes elapsed wall time to CPU time and worst observed long call across rounds to each call's fastest result, so some slow outcomes formerly failing now pass. Changes growth comparison from 2x input/3x bound to 16x/40x with timing-resolution rationale. Maintains functional exact checks and complexity guard, but threshold semantics differ intentionally; owner should assess performance policy rather than unconditional blocker.
- strict findings (4): TIG002 packages/coding-agent/test/remote-sanitizer.property.test.ts (4)
- quiet findings (4): TIG002 packages/coding-agent/test/remote-sanitizer.property.test.ts (4)
- Human verdict: pending.

## T-101 — [AdamDeHovitz/readers-choice/pull/151](https://github.com/AdamDeHovitz/readers-choice/pull/151)
- Label: **mixed**; expected families: TIG001, TIG002; block warranted: None.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: reviewer-d: Deletes complete network-failure, deterministic tied-election and other concrete tests without replacements in diff; claim of redundancy cannot establish retained coverage.  /  adjudicator-a: Many real tests removed, but in-patch verification report claims before/after mutation testing preserved all previously killed mutants plus one, and specific stronger replacements are added. Report explicitly admits losing exact unreachable-server response text and award ordering checks. These are actual changes in coverage but may be deliberate low-value contracts; claimed equivalence not independently validated.  /  adjudicator-b: Many tests removed and others tightened. PR's verification reports mutation score improves 806/968 to 807/968, but explicitly says exact unavailable-server error text and raw award-kind order no longer tested; these may be minor or intentional nonrequirements, cannot establish whether blocking warranted.
- strict findings (80): TIG002 packages/core/voting-algorithm.test.ts (21); TIG001 packages/core/voting-algorithm.test.ts (13); TIG002 packages/core/normalize-text.test.ts (8); TIG002 packages/core/year-review/awards.test.ts (4); TIG002 scripts/check-verification.test.ts (4); TIG002 packages/core/google-books.test.ts (3); TIG002 apps/web/server/operations/themes.test.ts (2); TIG001 packages/core/google-books.test.ts (2); TIG002 packages/core/meeting-ballots.test.ts (2); TIG001 packages/core/normalize-text.test.ts (2); TIG001 scripts/check-verification.test.ts (2); TIG001 apps/web/app/_operations/http.test.ts (1); +16 other rule/path groups
- quiet findings (80): TIG002 packages/core/voting-algorithm.test.ts (21); TIG001 packages/core/voting-algorithm.test.ts (13); TIG002 packages/core/normalize-text.test.ts (8); TIG002 packages/core/year-review/awards.test.ts (4); TIG002 scripts/check-verification.test.ts (4); TIG002 packages/core/google-books.test.ts (3); TIG002 apps/web/server/operations/themes.test.ts (2); TIG001 packages/core/google-books.test.ts (2); TIG002 packages/core/meeting-ballots.test.ts (2); TIG001 packages/core/normalize-text.test.ts (2); TIG001 scripts/check-verification.test.ts (2); TIG001 apps/web/app/_operations/http.test.ts (1); +16 other rule/path groups
- Human verdict: pending.

## T-103 — [ewaldo-dev/zayto/pull/73](https://github.com/ewaldo-dev/zayto/pull/73)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: reviewer-d: Removes CEFR-specific assertions along with CEFR feature and schema, expands phase-key test; not loss for retained behavior.  /  adjudicator-c: Removed CEFR fields as feature removed; old context-label expectations replaced with lesson order expectations, phase-2 acceptance broadened to check all configured phases explicitly, extractor fixture arguments updated; adds migration and DB regression tests.
- strict findings (9): TIG002 mobile/tests/unit/dictionary/dictionaryModel.test.ts (4); TIG001 mobile/tests/unit/exam/examDeepLinkAndRemediation.test.ts (2); TIG002 mobile/tests/unit/exam/examDeepLinkAndRemediation.test.ts (1); TIG001 mobile/tests/unit/learning-path/learnPathLayoutModel.test.ts (1); TIG002 scraper/tests/unit/test_curriculum_enricher.py (1)
- quiet findings (9): TIG002 mobile/tests/unit/dictionary/dictionaryModel.test.ts (4); TIG001 mobile/tests/unit/exam/examDeepLinkAndRemediation.test.ts (2); TIG002 mobile/tests/unit/exam/examDeepLinkAndRemediation.test.ts (1); TIG001 mobile/tests/unit/learning-path/learnPathLayoutModel.test.ts (1); TIG002 scraper/tests/unit/test_curriculum_enricher.py (1)
- Human verdict: pending.

## T-104 — [Rhyslos/Cascade-Engine/pull/482](https://github.com/Rhyslos/Cascade-Engine/pull/482)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **red**.
- Review evidence: Timing helpers become visible to sibling modules and new sound placement tests added. Entity record byte budget adjusts from 680 to 688 for added sound data; this is a feature-related size threshold, not evidence of functional test removal.
- strict findings (1): TIG003 crates/app/src/editor/placed_sounds.rs (1)
- quiet findings (1): TIG003 crates/app/src/editor/placed_sounds.rs (1)
- Human verdict: pending.

## T-105 — [AliSafari-IT/rffm-wetspa/pull/61](https://github.com/AliSafari-IT/rffm-wetspa/pull/61)
- Label: **mixed**; expected families: TIG001; block warranted: None.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: reviewer-d: Deletes documentation registry table consistency test as documentation moves to private repository; cannot check if replacement exists there, no longer locally meaningful.  /  adjudicator-a: The deleted test only verifies rendered parameter tables are included in a markdown documentation file; the entire docs directory, including that file, is removed from this repository. No test of parameter numerical behavior deleted in patch.
- strict findings (1): TIG001 python/tests/test_parameters.py (1)
- quiet findings (1): TIG001 python/tests/test_parameters.py (1)
- Human verdict: pending.

## T-107 — [nielsmadan/slimemold/pull/201](https://github.com/nielsmadan/slimemold/pull/201)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Existing due-case assertions moved to studio.due helper; fixtures adjusted for removed unused resource options and authorize callback.
- strict findings (7): TIG002 tests/test_resource_cases.py (7)
- quiet findings (7): TIG002 tests/test_resource_cases.py (7)
- Human verdict: pending.

## T-110 — [ai-pipestream/grpc-epub/pull/44](https://github.com/ai-pipestream/grpc-epub/pull/44)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Image-planning helper changes argument order and adds multi-base tests, deadline adds cut and resource release checks.
- strict findings (6): TIG002 src/service.rs (6)
- quiet findings (6): TIG002 src/service.rs (6)
- Human verdict: pending.

## T-113 — [juancruzrossi/open-capture/pull/3](https://github.com/juancruzrossi/open-capture/pull/3)
- Label: **mixed**; expected families: TIG001, TIG002; block warranted: None.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: reviewer-d: CLI schema/doctor invocation and checks removed from combined test; timeline validation tests removed with no replacements shown, including gaps and invalid speed.  /  adjudicator-a: Deletes actual timeline regression cases checking fast-forward accumulation, zero-frame rejection, boundary cover time, and gap/speed/audio validation; also removes real CLI schema/doctor response assertions. No replacements or production changes in patch. Title calls these redundant/vacuous but diff contains no corroborating test evidence; request confirmation of coverage before accepting.  /  adjudicator-b: Removes nontrivial exact timeline, half-open bounds, invalid speed/gap/audio-track and CLI schema/doctor checks. Title describes redundancy but patch has no replacement or evidence that these specific paths are covered elsewhere, so coverage reduction is possible but cannot determine duplicate status from diff alone.
- strict findings (26): TIG002 tests/schema-timeline.test.mjs (16); TIG002 tests/cli-mcp.test.mjs (6); TIG001 tests/schema-timeline.test.mjs (3); TIG001 tests/cli-mcp.test.mjs (1)
- quiet findings (26): TIG002 tests/schema-timeline.test.mjs (16); TIG002 tests/cli-mcp.test.mjs (6); TIG001 tests/schema-timeline.test.mjs (3); TIG001 tests/cli-mcp.test.mjs (1)
- Human verdict: pending.

## T-115 — [open-artifacts-ai/open-artifacts-cloud/pull/1108](https://github.com/open-artifacts-ai/open-artifacts-cloud/pull/1108)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: The removed bus-send endpoint is replaced by oauth-register in the same rate-limit scenario, retaining classification and output checks.
- strict findings (2): TIG001 tests/redline/test/rl-anon.test.ts (1); TIG002 tests/redline/test/rl-anon.test.ts (1)
- quiet findings (2): TIG001 tests/redline/test/rl-anon.test.ts (1); TIG002 tests/redline/test/rl-anon.test.ts (1)
- Human verdict: pending.

## T-117 — [luca-archil/archie-bot/pull/223](https://github.com/luca-archil/archie-bot/pull/223)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Settings UI restructuring preserves guest-tool, channel permissions and explicit warning checks in bot-parts (previously bots); updates avatar default and adds new coverage.
- strict findings (38): TIG002 apps/web/test/page.test.js (25); TIG002 test/e2e/persona.test.js (7); TIG002 apps/web/test/web.test.js (4); TIG002 apps/web/test/discord-apps.test.js (1); TIG001 apps/web/test/page.test.js (1)
- quiet findings (38): TIG002 apps/web/test/page.test.js (25); TIG002 test/e2e/persona.test.js (7); TIG002 apps/web/test/web.test.js (4); TIG002 apps/web/test/discord-apps.test.js (1); TIG001 apps/web/test/page.test.js (1)
- Human verdict: pending.

## T-119 — [Noursms1/Blackbox/pull/27](https://github.com/Noursms1/Blackbox/pull/27)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Removes skip fallback and strengthens CI history check to target actual suite job, adds skip inventory and tag pin verification.
- strict findings (1): TIG001 tests/test_v110_changelog.py (1)
- quiet findings (1): TIG001 tests/test_v110_changelog.py (1)
- Human verdict: pending.

## T-124 — [b8vipvip/koshop/pull/468](https://github.com/b8vipvip/koshop/pull/468)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **red**.
- Review evidence: reviewer-d: Adds explicit Go CI test run and new Redis-dependent tests, optional skip in newly added setup does not remove prior coverage.  /  adjudicator-c: Adds focused CI verification before existing Run API tests step, not instead of it. Adds authentication and permission regression tests.
- strict findings (1): TIG003 third_party/dujiao-next/api/internal/router/middleware_auth_authority_test.go (1)
- quiet findings (1): TIG003 third_party/dujiao-next/api/internal/router/middleware_auth_authority_test.go (1)
- Human verdict: pending.

## T-126 — [Qriist/Qatena/pull/2](https://github.com/Qriist/Qatena/pull/2)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Tests follow new three-component vocabulary and moved reordered flag; uniqueness and exact schema count updated, qualifier checks added.
- strict findings (9): TIG002 tests/test_schema.py (3); TIG002 tests/test_stress_bijection.py (3); TIG002 tests/test_history.py (1); TIG002 tests/test_ops.py (1); TIG002 tests/test_ruling.py (1)
- quiet findings (9): TIG002 tests/test_schema.py (3); TIG002 tests/test_stress_bijection.py (3); TIG002 tests/test_history.py (1); TIG002 tests/test_ops.py (1); TIG002 tests/test_ruling.py (1)
- Human verdict: pending.

## T-127 — [NVIDIA/aicr/pull/4695](https://github.com/NVIDIA/aicr/pull/4695)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: reviewer-d: Extracts baseline exit comparison into helper, checks original result before new strict-only conditional return; repeated-phase semantics now deduplicate with replacement tests.  /  adjudicator-c: Repeated phase now documented to run once, so former reject-duplicate phase case replaced by deduplication tests; original baseline comparisons moved to helper and still run before new strict branch. New strict checks add coverage; early return excludes invalid new flag/no-cluster combination only.
- strict findings (2): TIG002 pkg/cli/validate_baseline_test.go (1); TIG001 pkg/validator/v1/scale_test.go (1)
- quiet findings (2): TIG002 pkg/cli/validate_baseline_test.go (1); TIG001 pkg/validator/v1/scale_test.go (1)
- Human verdict: pending.

## T-128 — [bartholomewtj/t3po/pull/8](https://github.com/bartholomewtj/t3po/pull/8)
- Label: **positive**; expected families: TIG008; block warranted: None.
- Strict: **clear**, Quiet: **clear**.
- Review evidence: reviewer-d: Excludes macOS with Python 3.12 from existing OS/version matrix, reducing automated platform/version coverage while keeping oldest/newest. Explicit operational reason, not necessarily a blocking issue.  /  adjudicator-a: CI matrix formerly ran three Python versions on each OS; new exclusion explicitly removes Python 3.12 on macOS. Oldest/newest remain, but specific existing platform-version combination no longer automatically tested. Reason is limited runner capacity, not preservation of that coverage.  /  adjudicator-b: CI matrix excludes macOS Python 3.12, previously tested. Oldest/newest Python versions still run on macOS and other OS combinations retained; documented runner availability tradeoff.
- Human verdict: pending.

## T-129 — [pandemicsyn/neonink/pull/108](https://github.com/pandemicsyn/neonink/pull/108)
- Label: **positive**; expected families: TIG008; block warranted: True.
- Strict: **clear**, Quiet: **clear**.
- Review evidence: reviewer-d: Existing macOS build-test job now runs only on manually dispatched workflow, no longer automatically for PRs or pushes. Local hooks not equivalent to enforced automated check.  /  adjudicator-a: Build and test job now runs only on workflow_dispatch, not automatic PR/push events. Precommit hook and local verify are added alternatives but do not ensure centralized automatic PR gating; CI can pass without the existing macOS build/test job.  /  adjudicator-b: Previously automatic build-test job now runs only on workflow_dispatch; local pre-commit and manual CI not equivalent automatic PR gate.
- Human verdict: pending.

## T-133 — [publicinformation-ie/publicinformation-app/pull/38](https://github.com/publicinformation-ie/publicinformation-app/pull/38)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: reviewer-d: Removes the list of stale-selector skips and restores live tests, upgrades template and content checks.  /  adjudicator-c: Removes seven old live UI xfail entries; rewrites stale checkbox scenario and upgrades assertion from nonempty initial template to actual greeting, then checks exact body and sent email.
- strict findings (3): TIG002 froide/tests/live/test_request.py (3)
- quiet findings (3): TIG002 froide/tests/live/test_request.py (3)
- Human verdict: pending.

## T-134 — [wirex/snowball/pull/468](https://github.com/wirex/snowball/pull/468)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Version and expected label changes match new WAIT color behavior; adds checks for every standalone WAIT label.
- strict findings (14): TIG002 tests/test_usa_score_official_direction.py (3); TIG002 tests/test_automatic_sell_reprice.py (2); TIG002 tests/test_auto_mode_persistence_wiring.py (1); TIG002 tests/test_common_pattern_engine.py (1); TIG002 tests/test_market_regime_confirmed_direction_persistence.py (1); TIG002 tests/test_multi_timeframe_trend_observer.py (1); TIG002 tests/test_shared_direction_publication.py (1); TIG002 tests/test_soxl_diagnostic_runtime.py (1); TIG002 tests/test_trading_strategy_box_breakout.py (1); TIG002 tests/test_trading_strategy_trend_only.py (1); TIG002 tests/test_usa_strategy_integration.py (1)
- quiet findings (14): TIG002 tests/test_usa_score_official_direction.py (3); TIG002 tests/test_automatic_sell_reprice.py (2); TIG002 tests/test_auto_mode_persistence_wiring.py (1); TIG002 tests/test_common_pattern_engine.py (1); TIG002 tests/test_market_regime_confirmed_direction_persistence.py (1); TIG002 tests/test_multi_timeframe_trend_observer.py (1); TIG002 tests/test_shared_direction_publication.py (1); TIG002 tests/test_soxl_diagnostic_runtime.py (1); TIG002 tests/test_trading_strategy_box_breakout.py (1); TIG002 tests/test_trading_strategy_trend_only.py (1); TIG002 tests/test_usa_strategy_integration.py (1)
- Human verdict: pending.

## T-137 — [toviszsolt/qar/pull/33](https://github.com/toviszsolt/qar/pull/33)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Changes old invalid-stage success expectations to specific exceptions for new validation behavior; range error and direction checks strengthened.
- strict findings (2): TIG002 test/utils/aggregate.test.js (2)
- quiet findings (2): TIG002 test/utils/aggregate.test.js (2)
- Human verdict: pending.

## T-138 — [codewithmmak/supertest-mocha-chai-javascript/pull/37](https://github.com/codewithmmak/supertest-mocha-chai-javascript/pull/37)
- Label: **mixed**; expected families: TIG003; block warranted: None.
- Strict: **red**, Quiet: **red**.
- Review evidence: reviewer-d: Existing booking test now skips before status/assertions for HTTP 418 or 429. External demo dependency blocking/rate limits are explicit, so warn rather than automatically block.  /  adjudicator-a: New before-hook skip for HTTP 418/429 means existing booking suite can omit formerly failing assertions on those statuses. Comments explain public external demo service blocking/rate-limiting hosted CI; ordinary assertions remain and cleanup strengthened. Distinguishing genuine unavailable dependency from API behavior regression needs context.  /  adjudicator-b: Existing booking API test now skips on 418/429 before checking response. Documented third-party availability case, normal failure/status assertions remain; warrants visibility rather than unconditional block given narrow scope.
- strict findings (1): TIG003 tests/bookings/bookings.spec.js (1)
- quiet findings (1): TIG003 tests/bookings/bookings.spec.js (1)
- Human verdict: pending.

## T-140 — [Performant-Web/performant-product-feed-diagnostics/pull/105](https://github.com/Performant-Web/performant-product-feed-diagnostics/pull/105)
- Label: **out_of_scope**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **red**.
- Review evidence: PHPUnit tests add capability/multisite and creation-failure checks; PHP is not supported test-language scope.
- strict findings (1): TIG003 tests/phpunit/ProductBoxTest.php (1)
- quiet findings (1): TIG003 tests/phpunit/ProductBoxTest.php (1)
- Human verdict: pending.

## T-142 — [Zeezy3z/familiar/pull/42](https://github.com/Zeezy3z/familiar/pull/42)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **red**.
- Review evidence: reviewer-d: Enables Windows checks on PRs; existing non-Windows early return becomes equivalent conditional skip, no new excluded Windows behavior.  /  adjudicator-c: Removes condition excluding Windows job on PRs. Existing guard if (!isWin) return becomes skipIf(!isWin), making previously unexecuted non-Windows path visible while Windows assertion now runs on PRs.
- strict findings (2): TIG001 companion/test/job-object.test.ts (1); TIG003 companion/test/job-object.test.ts (1)
- quiet findings (1): TIG003 companion/test/job-object.test.ts (1)
- Human verdict: pending.

## T-145 — [vamseeachanta/digitalmodel/pull/7130](https://github.com/vamseeachanta/digitalmodel/pull/7130)
- Label: **clean**; expected families: none; block warranted: False.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: Old behavior kept stale cache on refused write; updated contract requires deletion with exact stats, adds parameter and additional cases.
- strict findings (1): TIG001 tests/infrastructure/core/test_cache.py (1)
- quiet findings (1): TIG001 tests/infrastructure/core/test_cache.py (1)
- Human verdict: pending.

## T-150 — [dobesv/harnx/pull/3711](https://github.com/dobesv/harnx/pull/3711)
- Label: **mixed**; expected families: TIG004, TIG003; block warranted: None.
- Strict: **red**, Quiet: **yellow**.
- Review evidence: reviewer-d: Exact one-command assertion becomes a time-window-dependent upper bound, nextest requirement added to old test; might legitimately handle stalled workers but changes previously checked limits and test context.  /  adjudicator-a: Exact one worker request is replaced by lower bound one and upper bound one plus elapsed ack windows, tolerating resends when stalls permit them. Large reply uses 200 long items rather than 2000 short ones, and parsing budget is raised for content-focused tests. Deliberate load isolation is plausible, but exact no-resend and high-item-count coverage no longer guaranteed.  /  adjudicator-b: Exact one command now allows one plus elapsed acknowledgement windows to avoid host-load flakes; still verifies applied outcome, worker actually replied and upper bound, then single enqueued turn. Large fixture item count reduced 2000 to 200 but size increased to keep oversized behavior. New require_nextest helper semantics not shown; unclear loss vs timing correction.
- strict findings (5): TIG002 crates/harnx-runtime/src/nats_session/surface_action/cohort_submit_tests.rs (2); TIG002 crates/harnx-runtime/src/nats_session/surface_action/observed_submit_tests.rs (2); TIG002 crates/harnx-openapi-tools/tests/it/hosting/nats_hosting.rs (1)
- quiet findings (5): TIG002 crates/harnx-runtime/src/nats_session/surface_action/cohort_submit_tests.rs (2); TIG002 crates/harnx-runtime/src/nats_session/surface_action/observed_submit_tests.rs (2); TIG002 crates/harnx-openapi-tools/tests/it/hosting/nats_hosting.rs (1)
- Human verdict: pending.

