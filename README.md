# Scratch That

[![The quote changed. Did the invoice? This example catches a $300 overcharge while protecting a $100 rush fee.](docs/cover.svg)](https://franksharpe008.github.io/scratch-that/)

**[Open the interactive demo →](https://franksharpe008.github.io/scratch-that/)** &nbsp; · &nbsp; [Install the skill](#install-the-skill) &nbsp; · &nbsp; [Download](https://github.com/Franksharpe008/scratch-that/releases/latest)

*No account or files needed for the demo. Switch between the old rate, the corrected invoice and a missing workbook.*

[![Agent Skill](https://img.shields.io/badge/Agent_Skill-Codex_%C2%B7_Claude_Code-126054)](skills/scratch-that/SKILL.md)
[![Python](https://img.shields.io/badge/Python-3.10%2B-1c5557)](skills/scratch-that/scripts/check.py)
[![License MIT](https://img.shields.io/badge/License-MIT-126054)](LICENSE)
[![Tests](https://github.com/Franksharpe008/scratch-that/actions/workflows/test.yml/badge.svg)](https://github.com/Franksharpe008/scratch-that/actions/workflows/test.yml)

**Turn one correction into a check you can run on every revision.** Scratch That compares approved changes with the files you're about to send. It points to the old value, recalculates affected totals and checks the exceptions you asked to keep.

Built by [Frank Sharpe](https://github.com/Franksharpe008) with AI assistance. [Explore my work](https://frank-sharpe-portfolio.vercel.app/) · [Talk to me about a custom workflow](https://www.linkedin.com/in/therelentlessconnoisseur/)

## What you get before you send

| You tell your agent | Scratch That gives you |
| --- | --- |
| Which change was approved | A reusable plan with the changed field, the old value and the protected exceptions |
| Which copies need checking | A result for every selected field, with a page, row or cell when located |
| Which revision to check next | A fresh report against the same approved numbers |

[Worked example](#one-old-number-three-failed-checks) · [Live checks](#check-on-save) · [Standalone Python](#try-it-without-an-agent) · [Supported files](#what-it-can-verify) · [Report a case](https://github.com/Franksharpe008/scratch-that/issues/new/choose)

## One old number, three failed checks

A client approves **20 kits at $85** instead of $100. The **$100 rush fee stays**. Searching for "$100" flags the fee too. Replacing every match would make the invoice wrong in a different way.

| Field | Approved | PDF quote | Excel invoice | Finding |
| --- | ---: | ---: | ---: | --- |
| Quantity | 20 | 20 | 20 | Correct |
| Unit price | $85 | $85 | **$100** | Old rate in B3 |
| Subtotal | $1,700 | $1,700 | **$2,000** | B4 multiplies quantity by B3 |
| Rush fee | $100 | $100 | $100 | Correct, keep it |
| **Total** | **$1,800** | **$1,800** | **$2,100** | **$300 too high** |

One mistake caused all three failures. Change the unit price in B3 and rerun the same check. All ten fields pass. Remove the invoice and its five fields become **unverified**.

[Quote PDF](skills/scratch-that/assets/demo/quote.pdf) · [Original invoice](skills/scratch-that/assets/demo/stale.xlsx) · [Corrected invoice](skills/scratch-that/assets/demo/fixed.xlsx) · [Download the offline demo](https://github.com/Franksharpe008/scratch-that/raw/refs/heads/main/docs/index.html)

⭐ **[Would this catch save you a second round of edits? Star Scratch That on GitHub.](https://github.com/Franksharpe008/scratch-that)**

The [live demo](https://franksharpe008.github.io/scratch-that/) replays real checker results on fictional documents. The offline version runs in your browser too.

## Finance examples you can try

| What you need | Sample check | Result on the fictional files |
| --- | --- | --- |
| Compare a PDF quote with an Excel invoice | [Order 018](skills/scratch-that/assets/demo/stale.json) | $300 overcharge from one old unit price |
| Match an invoice to a purchase order | [Accounts payable example](skills/scratch-that/assets/purchase-order/plan.json) | $9 above the approved amount on PO-72. The same item on PO-73 keeps its $9 rate. |
| Check one customer’s rate after a change | [Two customers](skills/scratch-that/assets/two-customers/plan.json) | One $36 discrepancy in the summary. The other rate stays intact. |

These examples cover invoice validation against a known approval. They do not reconcile bank accounts, approve payments or provide financial advice.

## Install the skill

With Node.js and the [skills CLI](https://github.com/vercel-labs/skills), run this in a project and choose your agent.

```sh
npx skills add Franksharpe008/scratch-that --skill scratch-that
```

Open a fresh agent session and ask in plain language.

> Use Scratch That to run the bundled demo with the old rate, then the corrected invoice. Which cell caused the difference?

For your own files, give the agent the approved change, the files to inspect and what must stay unchanged. For example, Oak's setup rate changed to $45.50 for eight units. Pine still pays $50. Both keep the June 10 deadline. Ask for a repeatable check before sending the summary.

[See the two-customer example](skills/scratch-that/assets/two-customers/plan.json) · [Read the skill](skills/scratch-that/SKILL.md) · [Download the repository ZIP](https://github.com/Franksharpe008/scratch-that/archive/refs/heads/main.zip)

## Try it without an agent

The checker is a local Python program. No AI subscription, API key or Excel installation is required. With [uv](https://docs.astral.sh/uv/) installed, run each command separately.

```sh
git clone https://github.com/Franksharpe008/scratch-that.git
cd scratch-that/skills/scratch-that
uv run --script scripts/check.py --demo stale
uv run --script scripts/check.py --demo fixed
uv run --script scripts/check.py --demo missing
```

| Case | Passed | Failed | Unverified | Exit |
| --- | ---: | ---: | ---: | ---: |
| Old rate | 7 | 3 | 0 | 1 |
| Fixed | 10 | 0 | 0 | 0 |
| Missing workbook | 5 | 0 | 5 | 2 |

The old-rate and missing-file cases deliberately return nonzero. Add `--json` for a structured report. If any field is unverified, exit 2 takes precedence and the report still lists confirmed errors.

<details>
<summary>Use regular Python instead of uv</summary>

From the skill directory, use a Python 3.10+ virtual environment.

```sh
python -m pip install -r requirements.txt
python scripts/check.py --demo fixed
```

For CSV, TSV, Markdown and plain text only, the Python standard library is enough. This purchase order example needs no packages. It should exit 1 because the supplier invoice is $9 too high.

```sh
python scripts/check.py assets/purchase-order/plan.json
```

</details>

## Recheck your own files

1. Put the relevant copies in one local folder. Identify the latest approved instruction independently of the files.
2. Ask your agent to write the check, or use the [plan guide](skills/scratch-that/references/plan.md). Each rule names an expected value and a specific field. Protect exceptions explicitly.
3. Run the saved plan on the next revision. Change the folder, keep the same relative filenames and checks.

```sh
uv run --script scripts/check.py checks.local.json --root ./revision-3 --json
```

## Check on save

Open the checker once and leave it running while you edit. The first report reads the current files. Each time you save, the watcher rechecks the selected documents and prints a new report.

```sh
uv run --script scripts/check.py checks.local.json --root ./revision-3 --watch
```

Stop with **Ctrl+C**. Add `--json` for one complete JSON object per report. A plan edit ends the session so you can review the new approval. No background service is installed. The watcher observes saved files. Fast successive saves can merge. Always rerun on the final copy.

### How fast is it?

| Measured on one M1 Max Mac, small bundled files | Time |
| --- | ---: |
| First report with dependencies installed | 162 ms |
| Median saved change to full report | **7.92 ms** |
| 95th percentile | 14.14 ms |
| Slowest of 60 changes | 15.12 ms |

All 60 results matched the reference checks. The benchmark alternates the two sample Excel workbooks by atomic replacement while the PDF stays in place. Timing starts just before replacement and ends after reading and decoding the full report. It excludes Excel's own export time, installation and AI conversation time. This measures repeatability on two known cases. Larger files, network folders, machines and other save methods will differ.

[Reproduce the benchmark](benchmarks/watch.py) from the repository root with Python and uv.

```sh
python benchmarks/watch.py --uv
```

On macOS the watcher uses native file events for small sets of local files. Elsewhere it checks file metadata periodically. Each triggered run reads the documents again. No prior verdict is reused.

## What it can verify

| Source | How it finds the field |
| --- | --- |
| Excel XLSX | Sheet and cell, with optional row labels. Recalculates supported same-sheet arithmetic, SUM ranges and ROUND. Flags conflicting stored results. |
| CSV and TSV | Exact headers and a unique row, such as a customer and SKU |
| PDF with selectable text, DOCX body, TXT and Markdown | A unique line or paragraph such as `Unit price: $85` |

Scratch That checks **selected fields**. Scans, ambiguous rows, missing files and unsupported formulas need review. It cannot establish that a customer received the right attachment. Check the actual copy. See [limits and examples](skills/scratch-that/references/plan.md).

The checker reads local files without changing them or calling an external service. Installing dependencies can use the network. Your AI agent may send context to its provider. If the files are sensitive, run the standalone checker and keep plans and reports private.

## Questions before you install

**Does it edit the invoice?** No. The checker reports what it found. You decide what to correct, then run it again.

**Do I need to write JSON?** With an agent, describe the correction in plain language. The agent can inspect the layout and prepare the plan. Review the planned fields and exceptions before relying on the result. The standalone route uses a JSON plan directly.

**Will it understand every invoice automatically?** No. It needs a named field, row or cell for each check. A layout change may require a new selector. A clean result applies to the checked fields only.

**How was it tested?** [The 29 tests](tests/test_scratch.py) cover the example order, a corrected copy, a revision that brings the mistake back, two customers with different prices, broken formulas and missing evidence. [See the latest CI run](https://github.com/Franksharpe008/scratch-that/actions/workflows/test.yml).

## Help improve it

Have a document layout that trips it up? [Open an issue](https://github.com/Franksharpe008/scratch-that/issues/new/choose) with invented data and the result you expected. Please keep client files, account details and real invoices private.

[Contributing and tests](CONTRIBUTING.md) · [MIT license](LICENSE)

The small, reusable skill format draws inspiration from [Matt Pocock's skills](https://github.com/mattpocock/skills). [Evidence-Bound Execution](https://github.com/ShiYuPro/evidence-bound-execution) is related work on verifying completion. Scratch That implements its own file readers, correction plan and arithmetic checks.
