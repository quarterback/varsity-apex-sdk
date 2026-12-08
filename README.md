<!-- DRAFT: agent edit for Ron's approval. Red-pen, plainlanguage.gov and AP style pass, 2026-12-08. -->

# VarsityApex SDK

VarsityApex turns published sports results into structured data you can check before you publish it. Give it a meet results PDF, a swim results file, a scorebook CSV or a dual match card. You get back JSON records, a pass or fail report for each check and a list of the school names it matched.

It runs on your own machine, needs Python 3.10 or later and uses only the standard library.

## Install

From a checkout of this repository:

```sh
python -m pip install .
```

From GitHub:

```sh
python -m pip install 'git+https://github.com/quarterback/varsity-apex-sdk.git'
```

## Import results from the command line

```sh
varsityapex formats
varsityapex import championships.pdf --adapter hytek_pdf --out results.json
varsityapex import scorebook.csv --schools schools.json --fail-on-findings
```

| Option | What it does |
| --- | --- |
| `--adapter` | Names the source format. Leave it off and the SDK detects the format. |
| `--schools` | A JSON file of known schools, used to match names in the results. |
| `--sport`, `--season` | Labels added to records that lack them. |
| `--placing-table` | Scores a meet with `track_16`, `track_dual` or `swim_16`. |
| `--out` | Writes JSON to this file. Without it, JSON goes to standard output. |
| `--fail-on-findings` | Exits with code 1 when any check fails. |

## Import results in Python

```python
from varsityapex import ingest

result = ingest("championships.pdf", adapter="hytek_pdf")
result.to_json("results.json")

for contest, checks in zip(result.contests, result.checks):
    print(contest.name, [(c.code, c.status) for c in checks])
```

## Supported formats

| Adapter | Source |
| --- | --- |
| `hytek_pdf` | Hy-Tek track and field results PDF with a text layer |
| `hytek_swim` | Hy-Tek swimming results as text |
| `scorebook_csv` | Scorebook CSV with GAME, TEAM and PLAYER rows |
| `dual_card` | Fixed-width dual match card |

Each adapter reads one format. Scanned pages need OCR before import.

## What you get back

Each import returns one JSON document in the `varsityapex.import/0.1` format. It holds:

- a record for each meet, dual, game or tournament
- the SHA-256 hash of the source file and the adapter version
- the checks run on each record
- the school-name matches for each record

Every check reports one of three results: `pass`, `fail` or `not_checked`. A `not_checked` result means the check lacked what it needs, such as printed totals or a placing table.

Every import carries the review state `needs_review`.

## School names

Pass a list of school objects, each with a `name`, either in Python or as a JSON file with `--schools`. The SDK matches names in the results against that list:

- Exact and close matches link to the school in your list.
- Fuzzy matches link to a school and appear in the report for you to confirm.
- Names that match more than one school stay as printed, with the candidates listed.
- Unmatched names stay as printed.

In Python, `aliases` maps other spellings to names in your list.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | The import finished. With `--fail-on-findings`, every check that ran passed. |
| 1 | With `--fail-on-findings`, one or more checks failed. |
| 2 | The import stopped on an input error: an unreadable file, an unknown format or an invalid school list. |

## Before you publish

Treat every import as a draft for a person to review.

- The source hash identifies the file you imported. Confirm the results against the source itself.
- The built-in placing tables cover simple scoring. Federation rules, cross-country team scoring, ties and relay rules need your own scoring.
- Box score total checks cover single-section box scores.
- The JSON record format is provisional and may change before version 1.0.

## Lower-level tools

These functions come from the same model the importer uses: `parse_mark`, `score_meet`, `build_bracket`, `advance`, `layout_bracket`, `contest_to_dict` and `load_contest_dict`.

## Run the tests

```sh
python -m unittest discover -s tests -v
```

Continuous integration builds the package, installs it and runs these tests from outside the checkout.

## About this release

Version 0.1.0 is the first release candidate. The code comes from [Prep Network ↗](https://github.com/quarterback/prep-network/tree/68a5d2574a3f547987fb8b46307602fd65223bfb). It is MIT-licensed. The installed package holds code only; test files stay in this repository, and third-party results documents stay with their publishers.
