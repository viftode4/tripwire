# Repair-set measurement on CORD v2 gold stratum (separate result, 17 Dec 2026)

Script: tripwire/cord_repair_set.py. Result: tripwire/cord_repair_set_result.json.
Data: CORD v2 validation (100) + train (800) gold ground_truth, fetched from huggingface naver-clova-ix/cord-v2
(parquet, 17 Dec). Stratum rule copied from work/realocr-trial/run_trial_all.py: every line has cnt, unitprice,
price; cnt*unitprice == price on each line; sum of prices == printed subtotal.
Stratum size with the trial's exact rule: 65 of 900 (the trial scored 25 of them after OCR and skipped 40 for missing reads).
This is GOLD arithmetic only: no OCR, no reads. It measures identifiability from the arithmetic alone.

Edits injected, one per run, on one field of one line: qty to any other value in 1..20; unit price and price to
each one-digit substitution. 19,698 single edits.
Repair candidates: every single-field change (line, field, value) that restores all arithmetic constraints; candidate
values come from the equations (qty = price/unit, unit = price/qty, price = qty*unit, subtotal = sum of prices).

Results:
- Gold value inside the candidate set: 19,546 of 19,546 recoverable edits (100%). Edits on zero-valued lines (152)
  are unrecoverable from the equations: any quantity satisfies a zero unit or zero price.
- Unique repair and correct: 17,928 of 19,698 (91.0%).
- Unique repair and wrong: 0.
- Two candidates: 1,618 (8.2%).
- By family: price edits 8,087 of 8,087 unique. Unit edits 7,752 unique, 173 with two candidates.
  Quantity edits 2,089 unique, 1,445 with two candidates, 152 unrecoverable on zero lines.

What this says, for the open question (trust on an unseen receipt where price and quantity edits are both plausible):
the arithmetic identifies price and unit edits almost always and never gives a wrong unique repair in this test; quantity
edits are the ambiguous case, about 40% of quantity edits leave two candidates. A flag that names both candidates keeps the
claim to what the arithmetic supports.

Limits: gold receipts only (no OCR misreads); injected edits are structured one-field changes, not real OCR errors;
65 receipts is a small population; the 1..20 quantity range is a choice. Not an entry claim: the Devpost claim is still the
25-receipt OCR result (work/devpost-paste-ready.md).
