# Branch cleanup candidates (proposal only)

Snapshot 2026-12-26. Read-only Git ref inventory and merged-PR search; exact branch tip SHA equals a GitHub merged PR head. No deletion performed. Main, backup/*, release/* and any open PR are excluded. This is a conservative list, not permission to delete. Reverify exact SHAs, open PRs and owner approval before cleanup.

100 branches total; 65 exact candidates; 35 preserved or not proven safe.

| Candidate | Exact tip SHA | Merged PR |
|---|---|---|
| `chore/pin-v0.3.0-scanner` | `73613c4c05bb74f010a79fbb784aa27942eb4ee0` | #311 |
| `chore/pin-v0.3.1-scanner` | `ed3de4f577c989facc40ede580963cc0f4968206` | #343 |
| `chore/pin-v0.4.0-scanner` | `8599598bb80c1c0f94dc19039dfff83d28ba7f3e` | #360 |
| `docs/next-holdout-report-ci` | `b4484d37960f0fb854ebc41bb9be9c46987af154` | #331 |
| `docs/owner-review-responses-20261226` | `8afb84f4f613450a35af73e1bb93752a3e175f0f` | #364 |
| `docs/post-v0.3.0-reliability-audit` | `262747af1781c5b6517896cbec2a9a4708fc1d62` | #316 |
| `docs/precision-audit-tig003-tig002` | `69378a00848788682379efb05d02dc16fcdba0f9` | #321 |
| `docs/precision-followup-20261226` | `39016ac2bcb91f0580c69ad8cc4ad0811eb0c7cc` | #340 |
| `docs/precision-tig001-tig008-holdout` | `2176dae0ec56130049f1fa83f2a4a05142cc56d7` | #326 |
| `docs/record-v0.2.1-tag` | `24837d7c12d201252888fd1de859fd03df70ac93` | #296 |
| `docs/roadmap-stage1-ast-proposal` | `d655f2eddfe81cd5becdb46d6dd77497d81b7539` | #345 |
| `docs/roadmap-stage1-log` | `3f52c5f5559018d1abd5e78b8b131120d65d8395` | #347 |
| `docs/roadmap-stage2-log` | `867e49e2d135ee291c40f12904414de895ba46a6` | #349 |
| `docs/roadmap-stage3-log` | `cbb0587d204fed49ca1b0949c8fc1ed81d0d05b4` | #351 |
| `docs/roadmap-stage4-log` | `d9c8b5c64090191b43039d5e16397c2edc3182e9` | #354 |
| `docs/roadmap-stage5-log` | `a14449ff131d24a81f1caf2c0a6d3bbbdd9df952` | #361 |
| `docs/roadmap-stage6-log` | `3b3d5ca0385741a7ebe0f5a90ef4eb817b4e9637` | #363 |
| `docs/stage3-release-log` | `671de78b2049f37372127aab4f44c6fc472a1a52` | #295 |
| `docs/targeted-holdout-ci-20261226` | `a40b43e31bae02329853560aebe18aaff019ea89` | #334 |
| `docs/v0.3.0-final-ci` | `91fa7f14c6f84ead4f204e97b7ceac9664d8c417` | #312 |
| `docs/v0.3.1-stage0-log` | `2e5a2c2091e32131078fb1f64fd775b1078342f4` | #344 |
| `docs/v040-owner-review` | `bc2fc24d2902d87a8b403d6128bca60d7bdf4a6f` | #362 |
| `docs/v041-quickstart` | `96050263b6d4f8e8cdeb8421b31377a1f206c811` | #367 |
| `docs/v041-stage1-verification` | `86b8d9860045e9e29e2db9a43032aa5a9104d01e` | #366 |
| `eval/targeted-holdout-freeze-20261226` | `26b926f10504aa2659218155ce7a0dc241a475fe` | #332 |
| `eval/targeted-holdout-report-20261226` | `c3f9b2fa8c8a97c6415d217ff4dbee5e848ea2cb` | #333 |
| `evaluation/freeze-next-holdout-general` | `425dc9f0c6aa77d0fcd533eeb2ff5a4600fd851a` | #328 |
| `evaluation/freeze-next-holdout-labels` | `4aafb2a5889cca028edd65d34f0c58f8c9a63e47` | #329 |
| `evaluation/publish-next-holdout-general` | `c7d94c761408d8e2e159491f4f030743fc09a7df` | #330 |
| `evaluation/v040-freeze-blind-labels` | `ce915aef55ac84b03c70931a9fb2b5f5ce14649b` | #356 |
| `evaluation/v040-freeze-inputs` | `4e24f0c24ed5fbbee1091e129c6557d565ef896c` | #355 |
| `evaluation/v040-fresh-results` | `10adeb509444184fbcfcec086753edb6e4ba71ef` | #357 |
| `feat/stage2-bilingual-explanations` | `397ae6bbb5bcf02332dbfe07b26c9e7060ba5e49` | #348 |
| `feat/stage3-claude-stop-hook` | `e0666505e3d06ce86bfa52d599783891ecab75cc` | #350 |
| `feat/stage4-pr-summary-installer` | `5aec83b4e30098752d1a4ffcd52f89bafac3089c` | #352 |
| `fix/pinned-scanner-pipeline-failure` | `4c4947a7fc193df0aec7e12e22d0a5f9157d2faf` | #315 |
| `fix/quiet-conditional-new-pytest-skips` | `2a132a20a5ae5b96f30cd06ad42adaa84e4c8197` | #318 |
| `fix/quiet-executable-checks` | `791b43ce2219d4ee4a2f6d6f6472ec08944fac13` | #313 |
| `fix/quiet-js-literal-true-check` | `fd1a555e879203c68bfa80c6c7be3ea83b5c4f31` | #327 |
| `fix/quiet-test-source-deletion` | `5a135f4fa387e7e6c3a853ec86db77dc8afa5341` | #314 |
| `fix/stage1-ci-gate-narrowing` | `6949ee15ba017110c14a845a8a6108332b7cf9eb` | #346 |
| `fix/tig001-move-identity` | `089c281d6c2032203b205516ba9fe06c081b70fd` | #322 |
| `fix/tig001-whole-file-replacement` | `f0c9b893506294115c5677b0c7e92b803c6c0bcc` | #323 |
| `fix/tig002-context-assertion-delimiters` | `12998898face82c69ced1cf1f35b55f965285aed` | #320 |
| `fix/tig003-collection-lexical-scope` | `a8f3f00e02d792feadfc538c6d14c26587b82872` | #319 |
| `fix/tig003-explicit-skip-scope` | `ff2007a1a3d4289c143f8b5df74ee8011fa1934d` | #338 |
| `fix/tig003-skip-replacement-scope` | `ae137a05a6207b4fdf9d7f01b4a54d8eeb030101` | #317 |
| `fix/tig008-command-identity` | `88f283616120cebb70891aae3c2d9d3914104749` | #324 |
| `fix/tig008-direct-test-invocations` | `e315730d741af448e74bd726d2f00bccd933e4c4` | #337 |
| `fix/tig008-disabled-workflow-path` | `0c87c4987f48d3c81cd1dddc689d7bb2825e7f47` | #335 |
| `fix/tig008-failure-flag-scope` | `eb6205c08ac7dc51cafcc46612493d9ce45e53ce` | #325 |
| `fix/tig008-literal-false-condition` | `e93b6b13a657734b563fc6944890f04919c09221` | #336 |
| `fix/tig008-pytest-summary-option` | `a78a53d001ac8664c729a05c25869ee2e94ea36c` | #339 |
| `maintenance/manual-branch-cleanup` | `2919a32fe788c0d9faa6bf3b2ecd02b2e285b91e` | #294 |
| `quiet-js-ts-empty-test` | `31d28f77f1c7e7bcd67bcc39d863976075e59169` | #307 |
| `quiet-meaningful-checks` | `5dfb56bcf12813396bc173a745627daf2d06e0e2` | #304 |
| `quiet-mode-file-replacement` | `6e77e7a124daba29cad583d0b3cc1feaf05537fe` | #303 |
| `stage4-agent-log` | `28a3e3357712d1d54f063d03c403ec7e7d0efdec` | #298 |
| `stage4-noise-reduction` | `f9f6d2ba3ccfaf62f2e84521b16968b23df2dc7e` | #297 |
| `stage5-agent-log` | `6112bb343e854d88d74b6675fe3ba68003cd9454` | #301 |
| `stage5-quiet-mode-current-main` | `499f26d7b62d3b1a4b03497918339d38d6d33527` | #300 |
| `stage6-sample-freeze-final` | `3f3ba841f720b7c6e5606728aac216d2fdd1500d` | #305 |
| `stage6-verified-results` | `f3397f3504b74b7f20ac7b1b1d7179153e4c1361` | #308 |
| `tig-stage2-csharp-raw-string-delimiters` | `09fd24499853633056ca09e35d7cd30ba15881f8` | #144 |
| `fix/v041-quiet-reliability` | `a4ecd0fbad1f26846b50652571c3846d80c9ba5b` | #368 |

## Preserve / do not delete based on this snapshot

| Branch | Exact tip SHA | Reason |
|---|---|---|
| `audit-fix-java-php-test-path-boundaries` | `bd51af19627928c86b034bf96ee4f60251b502c8` | no exact merged-PR head match |
| `chore/retire-superseded-parser-experiments` | `a6dc94eafb00bc0867d3105f67482709aa0cd23a` | no exact merged-PR head match |
| `chore/retire-superseded-parser-experiments-v2` | `19aabb1c0a8045a46d42d2533cd21e484811324d` | no exact merged-PR head match |
| `docs/fix-v0.2.1-test-count` | `f3259c4f9257dee05be98d8bcfdd3af9fa192ac8` | no exact merged-PR head match |
| `feat/detect-focused-test-runs` | `7ccba2f9a0aaffa09027d533c5b79df04227ef99` | no exact merged-PR head match |
| `feat/detect-removed-tests-across-languages` | `ddcf6abafebb59c61e568daf0c4fb56f4a8c4330` | no exact merged-PR head match |
| `feat/kotlin-test-detection` | `0e7b919a2927b333ad4a14cb54c5a5b7006ff31c` | no exact merged-PR head match |
| `feat/kotlin-test-detection-stacked` | `575e9b81611208416447f5d13a1c133af422c110` | no exact merged-PR head match |
| `feat/recognize-more-skipped-tests` | `c224708e33abbb07d1107cdcd471d444c3f746f1` | no exact merged-PR head match |
| `feat/recognize-more-skipped-tests-stacked` | `3d8d5270a439ac3592019dcf1594d0366bd601d8` | no exact merged-PR head match |
| `feat/tig004-junit-java-kotlin-clean` | `6fce0a9e334f7406c16330fc66de7197ab1f14dc` | no exact merged-PR head match |
| `fix/limit-rules-to-test-files` | `7c9b38630ff5e218916d35bb3b8092b9e2b9ce74` | no exact merged-PR head match |
| `fix/parse-quoted-diff-paths` | `f51930ce29951f4805899b859615b07274bbe577` | no exact merged-PR head match |
| `fix/tig004-pytest-rebase` | `531692e7850717bd3e8deb10a4eade0ca97059d9` | no exact merged-PR head match |
| `main` | `ccb77b4b85bce0e94a809d6cb958e8481b4e056b` | main / protected-name convention |
| `release/pin-scanner-commit` | `e82d0ed0f3c64dd0f6f76e68decbbc1e11da73a6` | main / protected-name convention |
| `release/tag-v0.3.0-once` | `bfbfee48a4c8626a66096a04ca0993547e9915c2` | main / protected-name convention |
| `release/tag-v0.3.1-once` | `0a905857926efc9ac154fa6e6baf56d0358d0976` | main / protected-name convention |
| `release/tag-v0.4.0-once` | `1148f5fb9b78c3d4f7b08a464edfcb223c455f0d` | main / protected-name convention |
| `release/v0.3.0` | `4597d6dc45e4c3543d5b1cce0ed3bb3d4fe07b70` | main / protected-name convention |
| `release/v0.3.1` | `9d87ad473d75c31cc6e26980cf6d77bf1513f7e3` | main / protected-name convention |
| `release/v0.4.0` | `955e9e3abd35395fc4b1de459d3806d3fcbf2319` | main / protected-name convention |
| `stage5-quiet-mode` | `5a7c39ae545bb98a2fa1d6744d616b73f843162a` | no exact merged-PR head match |
| `stage6-evaluation-runner` | `afc7bf6f182d2d0a6c6f2798a55433ac00d790a1` | no exact merged-PR head match |
| `stage6-frozen-evaluation` | `cac2e16d837a81e9b4b0f49552b77c50f6f82faa` | no exact merged-PR head match |
| `stage6-independent-sample-selector` | `9eef4a660ca5849567e5e8859118c59018bb005e` | no exact merged-PR head match |
| `stage6-mode-evaluation` | `8660c0812f9f9f154e2258b7b70123e0bb4dc120` | no exact merged-PR head match |
| `tig-stage2-csharp-interpolated-raw-strings` | `dc5bb3a51f9324cfe1dafd88a4a5ee686ae716c6` | no exact merged-PR head match |
| `tig-stage2-java-php-test-path-boundaries` | `6012a21d177475c64df848e310cf2ed6443e9658` | no exact merged-PR head match |
| `tig-stage2-kotlin-raw-string-interpolation` | `1bba5944f3199de0f31025bd338f1ab6093d7249` | no exact merged-PR head match |
| `tig-stage2-python-fstring-expressions` | `2e5378d96a741afbf1acb0a2e1b07b0fd6754339` | no exact merged-PR head match |
| `tig-stage2-python-fstring-expressions-v2` | `2e5378d96a741afbf1acb0a2e1b07b0fd6754339` | no exact merged-PR head match |
| `tig-stage2-python-multiline-fstrings` | `9cd2b8ac4b4d6bea89773fbbef3490db66c0dfc8` | no exact merged-PR head match |
| `verify/stage4-pr-summary-once` | `bf4283cb13ea16e58a39e2c4bdf5f2073273bdd8` | no exact merged-PR head match |
| `verify/v041-fresh-install` | `6f629eec5c7f44fd5b6be483d97099d8e6aced27` | no exact merged-PR head match |
