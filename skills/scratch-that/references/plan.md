# A correction that can be replayed

Save this UTF-8 JSON as `checks.local.json`. Files resolve from its directory unless you supply `--root`. The source is a short human reference to the approval. Keep sensitive details out of it.

```json
{
  "version": 1,
  "source": "Order 018 / approved revision 2 / USD",
  "facts": {
    "units": {"keep": 20},
    "price": {"was": 100, "value": 85},
    "rush": {"keep": 100},
    "subtotal": {"product": ["units", "price"]},
    "total": {"sum": ["subtotal", "rush"]}
  },
  "checks": [
    {"file": "quote.pdf", "label": "Unit price", "fact": "price"},
    {"file": "items.csv", "where": {"SKU": "KIT"}, "column": "Quantity", "fact": "units"},
    {"file": "invoice.xlsx", "sheet": "Invoice", "cell": "B3", "guard": {"A3": "Unit price"}, "fact": "price"},
    {"file": "invoice.xlsx", "sheet": "Invoice", "cell": "B5", "guard": {"A5": "Rush fee"}, "fact": "rush"},
    {"file": "invoice.xlsx", "sheet": "Invoice", "cell": "B6", "guard": {"A6": "Total"}, "fact": "total"}
  ]
}
```

[The runnable example](../assets/demo/stale.json) includes all ten selectors for two files. A fact can be checked in many places. Every protected or changed fact needs at least one check. Only selected fields count. Decide whether each destination needs each fact.

## Fact types

| Meaning | JSON |
| --- | --- |
| Changed amount | `{"was": "100.00", "value": "85.00"}` |
| Expected number | `{"value": "2.50"}` |
| Protected amount | `{"keep": 100}` |
| Changed wording or date | `{"was": "May 1", "text": "May 9"}` |
| Protected wording | `{"keep_text": "Net 30"}` |
| Derived amount | `{"sum": ["a", "b"]}` or `{"product": ["a", "b"]}` using earlier numeric facts |

Use exact decimals, optionally with US comma grouping and a dollar sign. Use a minus sign before the dollar sign for negative amounts. One consistent unit per comparison. No currency conversion, locale inference, automatic tax rules or tolerance. Text checks are case sensitive and collapse whitespace. A date stored as a numeric Excel serial needs a plain text export first.

## Locations and evidence

- **PDF, DOCX, TXT, MD** use `label`. One entire line or Word body paragraph must be `Unit price: $85` or `Unit price = $85`. Labels are literal and case sensitive. Duplicate labels or no extractable text prevent verification. PDF line numbers refer to extraction order. No OCR, rendering, header or tracked-edit review. For complicated layouts check an approved, labeled export and identify it as such.
- **CSV, TSV** use `where` with exact string keys and values that identify one row, plus `column` for its target header. Use UTF-8 with unique headers. Preserve leading zeros. Row numbers count records, including the header. No formula evaluation here.
- **XLSX** uses `sheet`, `cell` and optional `guard` mapping other cells to exact text. Guards catch shifted layouts. Reads the underlying cell value. Display formats, hidden text and visual appearance are outside scope. Formula support covers same-sheet A1 arithmetic (+, -, *, /), parentheses, numeric rectangular SUM ranges and ROUND with 0–10 places. A populated numeric cache that differs from recomputation is a failure. A missing cache is fine for supported calculations. Unsupported expressions, nonnumeric dependencies and cycles stay unverified. Inspect or recalculate in the source application before relying on an export.
- Use trusted inputs. No network calls by the verifier. Dependency installation can access the network. Plans and output may contain customer data. Keep them local. Use relative paths below the selected directory. Limit each file to 16 MiB, 100 PDF pages, 100,000 data rows or 64 MiB unpacked Office content. Very large or complex files need separate review.

If a correction applies only to one customer, select that customer explicitly. Include another customer's unchanged field as a protected check when approved. A global search for the old price cannot tell those two cases apart.

## Two customers in one export

[Run this plan](../assets/two-customers/plan.json) against the included CSV and text summary. Oak gets the new $45.50 rate. Pine keeps $50. Eight Oak units total $364, but the summary still says $400. This is one $36 discrepancy. The example relies on the supplied assignment of the summary to Oak because there is no customer ID in that file. An unknown assignment needs confirmation.

```sh
uv run --script scripts/check.py assets/two-customers/plan.json
```
