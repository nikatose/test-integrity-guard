# Targeted next-holdout freeze (2026-12-26 Kyiv)

Before running TIG on any of these inputs, freeze the scanner at `8413be620d1739d02f2b9e1e7740d498065a2946`. All local scanner module and packaging file Git blob hashes matched that commit. Main at start: `47095bc23c9b9acfeed7589b6a866e4380dbc7ce`.

- 31 fixed title searches, top 40 by best match, 2024-01-01 through 2026-12-24, 45 unique-repository candidates per search family; 332 repositories from prior work excluded.
- Candidate order and every exclusion/reserve recorded in the sampling audit. Bounded 180-PR convenience review, not representative. 178 complete diffs verified against GitHub file and line counts; two HTTP 406; one exact duplicate, retained as a separate non-metric category.
- Clear positives 58 (TIG001 16, TIG002 8, TIG003 23, TIG008 19; multi-label overlap); clean 76; mixed 7; uncertain 4; out-of-scope 32; unavailable 2; duplicate 1. Target of 20 clear positives per family not achieved for three families.
- Developer AI labeled TIG001; three separate AI reviewers blindly labeled TIG002, TIG003, TIG008, with reviewer B independently reviewing 16 TIG001 cases. Four label/rule disagreements were categorized mixed before any scan. No human review. Actual evidence, path and blocking judgment are frozen in annotations.
- Manifest SHA-256: `dbdf62fdecc38f19ee60438757e5ad6a560205f43c0ad4f620703e5e213d5bc6`.
- Annotations SHA-256: `749e1875fe382df4737974a68e633aeaac3cace97bfd2edea2e6a0efe2c286a4`.
- Sampling audit SHA-256: `96674788f108bf8d70c9cd71a13ddbed197da3311d41a13f19b14f1930b55f5d`.
- Exact input archive retained privately (raw patches, retrieval records, search pools, reviewers' original TSVs, verification and run scripts). SHA-256: `0e6e94598dc24d2f7175d1b8056e7d3557b476f1ada4323a0cb9207cb8dd539d`. Raw external source is not republished in this repository.

No rules, expected results, release tag or workflow pin changed. Do not use outcomes to adjust this holdout.
