# Next holdout: input freeze (before annotation and scanning)

Scanner: `8413be620d1739d02f2b9e1e7740d498065a2946` (PR #327). Rules frozen. 100 distinct merged PRs, 0 overlap with 232 excluded repositories; monthly quotas fulfilled. 99 exact returned UTF-8 diff texts validated independently with `git apply --numstat -z` and API file/line counts; one PR (#055) unavailable (HTTP 406, >20,000 lines), remains in manifest. No TIG results have been opened.

Raw archive: `tig-next-holdout-20261225-raw.zip`, SHA-256 `7670ea10cc37a16e3a66b0a17773c856354765371236bac24d742dd908525fb6`, retained privately for exact-byte reproducibility rather than republishing third-party patches. Individual hashes in [manifest](next-holdout-general-manifest.json). Manifest in archive SHA-256 `1368b825acf9c1ac270c0e303d92565b3828f1778e7880b96a34f114a8138473`.

**Sampling limitation:** full transient candidate pool and per-candidate exclusion log lost on environment/session restart. Original selected identities, quotas, hashes, exclusions and aggregate selection counts retained. The selection is a keyword-biased convenience sample, not fully compliant with the complete selection-log requirement. Do not silently replace any PR or claim production accuracy. Labels, results and targeted positive-enriched set are not complete. No release gate verdict yet.
