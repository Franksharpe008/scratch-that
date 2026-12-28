# Contributing to Scratch That

A useful bug report has three parts. What changed? What had to stay the same? What did the checker report? Use fictional data. Omit real customer names, invoices, account numbers, access credentials and private links.

## Run the tests

From the repository root, with Python 3.10+ in a virtual environment, run the following.

```sh
python -m pip install -r skills/scratch-that/requirements.txt
python -m unittest discover -s tests -v
```

The tests invoke the same command people install. They cover the sample files, an error that returns after a fix, protected values, wrong customers, formula loops, contradictory cached totals, missing evidence file integrity and live checks across edits, replacements, removals and plan changes.

## Propose a change

Include a failing example, a corrected example and a case that must remain unverified. Run all three through the CLI. Keep source documents read-only. Do not introduce network calls into the checker or run code from input files.

When changing dependencies, update the inline script metadata and requirements file together. If a sample result changes, update the offline viewer and README to match.
