# RowProof · Code Olympics Winter 2026 · Precision

Both files report 14 units of SKU A. A last-row importer can turn that agreement into six different discrepancies just by reordering the records. Would you sign off?

Run the included example with Python 3.9+ (standard library only).

    python3 rowproof.pyz system.csv physical.csv

The sample deliberately exits 2. Read items A, B and C in the JSON.

* A totals 14 on both sides. If an importer keeps the last row for each key, changing row order can yield a shortage of 4 or a surplus of 9. RowProof shows both bounds and all five source records. No adjustment is recommended. Check whether these are separate lots or duplicate snapshots.
* B has an actionable difference of −2 even while A is on hold.
* C has an empty quantity. Counting that as zero would manufacture agreement.

## Reproduce

    python3 -B -m unittest -v

### Verify the counterexample by hand

Pick any system row for A to be last, then pick the last physical row. Each cell below is the resulting adjustment in units, physical minus system.

| Last physical row | System 2 | System 5 | System 7 |
| --- | ---: | ---: | ---: |
| 3 | +1 | −2 | −4 |
| 11 | +9 | +6 | +4 |

None of the six choices gives zero. The reported bounds contain zero, which is why the program never uses the interval alone to certify a match. Swap the last two A rows in either file and rerun. Source locations change while the bounds and the decision to hold A stay the same.

Run the source directly with the same arguments as the build. The build is a zip containing rowproof.py as __main__.py.

## Contract

Try putting the same broken row `A"B,2` in both files. Python's strict CSV reader can treat the bare quote as part of the SKU, so both copies look correct. RowProof rejects bare quotes and NUL bytes before reconciliation. The valid spelling `"A""B",2` still works. A malformed record could conceal another occurrence of a previously matched SKU, so all earlier matches are held as well.

UTF-8 with optional BOM, literal sku,quantity header, Python csv.reader strict Excel dialect. SKU identity preserves spaces, case, newlines and leading zeros. Whitespace-only or absent keys cause line errors and are skipped. Counts are 1–100 ASCII digits. JSON represents quantities and signed physical minus system deltas as strings to avoid precision loss. Lines are inclusive physical ranges. Exit 0 means agreement, 1 differences or one-sided keys, 2 invalid input or ambiguity. Two header-only files agree.

A parser failure could hide a later duplicate. All observed keys then go on hold. Complete means both files parsed to EOF, including files with row errors. Bounds are extrema of possible last-row selections, not a continuous set of possible values. They require only minima and maxima, even for many duplicates. Storage scales with input size and output is sorted by key. Use files that fit memory. The Python CSV field size limit applies.

## AI disclosure

OpenAI Codex generated the implementation, tests, synthetic examples and documentation from a participant-provided inventory reconciliation brief. No real stock data is included.
