# VarsityApex SDK

**VarsityApex helps people who publish high school sports results check scores and match teams to the right schools.**

Suppose a meet report lists “Central” and two schools on your list use that name. If both match, VarsityApex keeps “Central” as printed and lists both schools for you to review.

The Python library reads supported track and field PDFs, swimming reports, scorebook CSVs and dual match cards. It converts the results to JSON and reports which checks passed or failed.

You need Python 3.10 or later. The SDK uses only Python's standard library and runs on your computer.

## Install the SDK

Install from GitHub with pip:

```sh
python -m pip install 'git+https://github.com/quarterback/varsity-apex-sdk.git'
```

To install from a copy of this repository, run this from its folder:

```sh
python -m pip install .
```

## Import a file from the command line

```sh
varsityapex formats
varsityapex import championships.pdf --adapter hytek_pdf --out results.json
varsityapex import scorebook.csv --schools schools.json --fail-on-findings
```

| Option | What it does |
| --- | --- |
| `--adapter` | Names the file format. Leave it off, and the SDK detects the format. |
| `--schools` | Names a JSON file of known schools. The SDK matches names in the results against it. |
| `--sport`, `--season` | Adds these labels to records that don't have them. |
| `--placing-table` | Scores a meet with `track_16`, `track_dual`, or `swim_16`. |
| `--out` | Writes the results to this file. Without it, the results go to standard output. |
| `--fail-on-findings` | Exits with code 1 when any check fails. |

## Import a file in Python

```python
from varsityapex import ingest

result = ingest("championships.pdf", adapter="hytek_pdf")
result.to_json("results.json")

for contest, checks in zip(result.contests, result.checks):
    print(contest.name, [(c.code, c.status) for c in checks])
```

## Check which formats it reads

An adapter is the part of the SDK that reads one file format.

| Adapter | File format |
| --- | --- |
| `hytek_pdf` | Hy-Tek track and field results PDF with a text layer |
| `hytek_swim` | Hy-Tek swimming results as text |
| `scorebook_csv` | Scorebook CSV with GAME, TEAM, and PLAYER rows |
| `dual_card` | Fixed-width dual match card |

Run text recognition on scanned pages before you import them.

## Read the results

Each import returns one JSON document in the `varsityapex.import/0.1` format. It includes:

- A record for each meet, dual, game, or tournament
- A fingerprint of the source file, called a SHA-256 hash, and the version of the adapter that read it
- The checks the SDK ran on each record
- The school names the SDK matched for each record

Each check reports one of three results:

| Result | Meaning |
| --- | --- |
| `pass` | The check ran, and the numbers agree. |
| `fail` | The check ran and found a conflict. |
| `not_checked` | The check didn't have what it needs, such as printed totals or a placing table. |

The SDK marks every import `needs_review`.

## Match school names

Give the SDK a list of school objects, each with a `name`. In Python, pass the list to `ingest`. From the command line, use `--schools` with a JSON file.

The SDK matches names in the results against your list:

- It links exact and close matches to the school in your list.
- It links fuzzy matches and lists them in the report for you to confirm.
- If a name matches more than one school, it keeps the name as printed and lists the candidates.
- If a name doesn't match, it keeps the name as printed.

In Python, use `aliases` to map other spellings to names in your list.

## Read the exit codes

| Code | Meaning |
| --- | --- |
| 0 | The import finished. With `--fail-on-findings`, every check that ran passed. |
| 1 | With `--fail-on-findings`, one or more checks failed. |
| 2 | The import stopped because of an input error, such as an unreadable file, an unknown format, or an invalid school list. |

## Review each import before you publish

Treat every import as a draft that you review.

- The fingerprint identifies the file you imported. Compare the results with the source file.
- The built-in placing tables cover simple scoring. For federation rules, cross-country team scoring, ties, and relay rules, use your own scoring.
- The box score total checks cover box scores with a single section.

## Use the lower-level functions

The importer is built on these functions, which you can also call directly:

- `parse_mark`
- `score_meet`
- `build_bracket`
- `advance`
- `layout_bracket`
- `contest_to_dict`
- `load_contest_dict`

## Run the tests

```sh
python -m unittest discover -s tests -v
```

Continuous integration builds the package, installs it, and runs these tests from outside the repository folder.

## Learn about this release

Version 0.1.0 is the first release candidate. The code comes from [Prep Network ↗](https://github.com/quarterback/prep-network/tree/68a5d2574a3f547987fb8b46307602fd65223bfb), and it's MIT-licensed.

The installed package includes code only. Test files stay in this repository, and third-party results files stay with their publishers.
