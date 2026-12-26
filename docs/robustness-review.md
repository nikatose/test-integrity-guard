# Robustness review (task 3)

Scope: scanner input, not a new detection rule or release. Tests use synthetic
patch text only. No changed project code is executed.

## Confirmed defects and regression checks

- Invalid UTF-8 through stdin previously returned 0 on Linux due to Python's
  surrogateescape behavior. Files already rejected invalid UTF-8. Both paths
  now fail review with exit 2 and no clean message.
- Malformed hunk headers, missing path context, truncated hunks, extra body
  lines, invalid file headers, raw NUL and arbitrary non-patch text could
  silently produce no findings. The CLI and shared scan entry now reject
  incomplete text with exit 2 (local hook hands off to a person).
- A binary marker for recognized test/config source cannot establish a clean
  scan. It is rejected, including an unknown binary identity; a known
  out-of-scope binary asset is skipped, with a CLI stderr notice. The scanner
  cannot inspect binary contents.
- Renaming a supported Python or JS/TS test while removing its last meaningful
  check could leave Quiet yellow: the clue used the new filename, but the
  finding used the old filename. Match the deletion-side filename; a clean
  equivalent check replacement after rename remains nonblocking. Strict is
  unchanged for valid text.
- Deterministic 40-seed-path fuzz loop checks six malformed variants in both
  modes (480 scans), extreme hunk numbers, CRLF, quoted Unicode paths and
  spaces, rename, binary markers, invalid byte stdin, 100k-character line,
  10k-line file and many files. Original parser recovery tests remain intact.

## Large-diff measurement

Reproduce from a trusted checkout: `PYTHONPATH=src python benchmarks/robustness_probe.py`.
Three repetitions per mode, 3,000 files, a 556,560-byte clean diff, one
unchanged assertion and one added comment per file. Linux cloud container,
Python 3.12. Wall time includes process startup; peak child RSS is the
cumulative OS high-water mark, not precisely attributable Python heap.

| Source | Quiet median | Strict median | Peak child RSS |
|---|---:|---:|---:|
| released v0.4.1 | 1.139 s | 0.712 s | 32,436 KiB |
| task 3 robustness changes | 1.093 s | 0.761 s | 20,344 KiB |

These runs are not a hardware-independent performance promise. The earlier
3–4 s estimate was not reproduced on this machine. Very large or adversarial
inputs can still exceed OS memory or host time limits; a process killed by
the OS cannot print a diagnostic. Integrations have separate time/size limits.
An isolated legacy rename-from/rename-to record is still not used to infer
a move across files: the existing regression explicitly expects no finding.
Text parser recovery remains available separately from the gate.

## Replay compatibility

Replayed 126 regression diffs plus 280 archived v0.4.0 development diffs in
both modes (812 complete CLI JSON/stdout/stderr/exit comparisons). 798 runs
are identical. Ten changes are stderr notices for out-of-scope binary
assets; their JSON and status are unchanged. Four are intentional input
errors: the external vespin fixture declares six added lines but contains
seven (both modes), and archived G-045 contains raw NUL bytes (both modes).
The fixture and archived diff were not edited; the low-level frozen benchmark
still matches its original expectations. This is input-validation evidence,
not a new accuracy estimate.
