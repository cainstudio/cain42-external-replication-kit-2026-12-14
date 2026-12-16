# Checksum notes

Checked 16 December 2026 at commit `cc9332c`, as part of an internal check of every checksum list in the public CAIN-42 repositories.

Some checksum lists here name files that are not in this repository, or whose contents differ from the listed checksum. The lists and the files have been left exactly as they were. This note only records the differences.

| | Entries |
|---|---:|
| Entries in all checksum lists | 79 |
| Present here, but different from the listed checksum | 0 |
| Not in this repository; identical copy in another public CAIN-42 repository | 0 |
| Not in any public CAIN-42 repository | 1 |

## Listed files that are not here

Entries with no public copy: 1. Found in the project's private archive: 0. Not found there either: 1. Outside readers cannot check the private archive.

Some lists name withheld source code on purpose, so that its checksum is on record. Others name files that were never uploaded. The lists do not always say which, so this note does not guess.

| List | Copy in another public repository | No public copy |
|---|---:|---:|
| `bound6/SHA256SUMS.txt` | 0 | 1 |

Every entry, with its full checksum and the location of any public copy, is in [`CHECKSUM_GAPS.csv`](CHECKSUM_GAPS.csv).

**Correction, 16 December 2026:** `CHECKPOINT.jsonl` from `bound6/SHA256SUMS.txt` does have a public copy. It is `CAIN42_RSI_BOUND6_LADDER_EDGE_2026-12-14/CHECKPOINT.jsonl` in the [Research HQ release download](https://github.com/cainstudio/cain42-agi-rsi-superorganism-evidence-2026-12-14/releases/tag/v1.0.0), and its checksum matches. The table and CSV count it as having none because the first check did not look inside archives.

## Limits of this check

It compares checksums only. It does not test whether any result is correct, and archives such as `.zip` files were not opened. The private archive was searched by file name, so a renamed copy could have been missed. It was run by the project itself and is not an external review.
