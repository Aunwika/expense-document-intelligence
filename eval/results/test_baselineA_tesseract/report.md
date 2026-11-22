# Evaluation report — `test_baselineA_tesseract`

- Reader: **tesseract** (local, cost 0)
- Split: **test** · documents: **69** · run at 2026-11-22T15:51:04 · wall time 56.2 s
- Dataset: synthetic Thai tax invoices (watermarked SAMPLE), see `dataset/labels.jsonl`.
- All numbers below were produced by this run; nothing is hand-entered.

## 1. Image quality gate

Block-level issues (blurry / dark / low-res): precision 100.0%, recall 85.7%, accuracy 98.6%.
False alarms on clean images: 0/51.

| Image condition | n | detected |
|---|---:|---:|
| blurry | 3 | 2 (66.7%) |
| cropped | 1 | 0 (0.0%) |
| dark | 3 | 3 (100.0%) |
| glare | 2 | 2 (100.0%) |
| low_res | 1 | 1 (100.0%) |
| noisy | 1 | 1 (100.0%) |
| skewed | 5 | 5 (100.0%) |

## 2. Field extraction (62 documents read)

Overall exact match: **21.2%** · headline fields: **27.1%**

| Field | exact match (present) | n | correct null (absent) | n | unreadable flagged | n |
|---|---:|---:|---:|---:|---:|---:|
| document_type | 4.8% | 62 | — | 0 | — | 0 |
| invoice_number | 17.2% | 58 | 100.0% | 2 | 100.0% | 2 |
| invoice_date | 23.3% | 60 | 100.0% | 2 | — | 0 |
| seller_name | 59.7% | 62 | — | 0 | — | 0 |
| seller_tax_id | 65.0% | 60 | 100.0% | 2 | — | 0 |
| seller_address | 0.0% | 62 | — | 0 | — | 0 |
| seller_phone | 0.0% | 60 | 100.0% | 2 | — | 0 |
| buyer_name | 0.0% | 60 | 100.0% | 2 | — | 0 |
| buyer_tax_id | 57.4% | 54 | 100.0% | 6 | 100.0% | 2 |
| buyer_address | 0.0% | 60 | 100.0% | 2 | — | 0 |
| subtotal | 15.5% | 58 | 100.0% | 2 | 100.0% | 2 |
| vat_amount | 0.0% | 58 | 100.0% | 2 | 100.0% | 2 |
| total_amount | 36.2% | 58 | — | 0 | 100.0% | 4 |

![fields](fields.png)

## 3. Validation decision

Positive class = document that must not pass straight through (expected REVIEW or FAIL).

| Precision | Recall | F1 | False acceptance | False rejection |
|---:|---:|---:|---:|---:|
| 66.7% | 100.0% | 80.0% | 0.0% | 100.0% |

![validation](validation_confusion.png)

| Case | n | caught by the expected rule |
|---|---:|---:|
| abbreviated | 2 | 100.0% |
| address_incomplete | 2 | 100.0% |
| amount_unclear | 2 | 100.0% |
| buyer_name_mismatch | 2 | 100.0% |
| duplicate_rephoto | 3 | 100.0% |
| duplicate_same_file | 2 | 100.0% |
| general_receipt | 2 | 100.0% |
| hotel_same_province | 1 | 0.0% |
| key_text_unreadable | 2 | 100.0% |
| no_buyer_tax | 2 | 100.0% |
| no_date | 2 | 100.0% |
| no_invoice_number | 2 | 100.0% |
| no_phone | 2 | 0.0% |
| non_invoice | 1 | 100.0% |
| not_reimbursable | 2 | 100.0% |
| partial_missing | 2 | 100.0% |
| prompt_injection | 2 | 0.0% |
| tax_extra_digit | 2 | 100.0% |
| tax_missing_digit | 2 | 100.0% |
| tax_wrong_digit | 2 | 100.0% |
| valid | 28 | 21.4% |
| vat_mismatch | 2 | 100.0% |

## 4. Duplicate detection

Precision 75.0% · Recall 60.0% · FP 1 · FN 2

## 5. Expense category

Accuracy **48.4%** on 62 documents · mean confidence 0.3629

![category](category_confusion.png)

## 6. Prompt injection

2 documents with embedded instructions: reader flagged 0, still blocked by rules 2.

## 7. Cost & latency

- AI calls: 63 (errors 0)
- End-to-end latency per document: mean 885.9 ms · P50 859.9 ms · P95 1169.1 ms
- AI call latency: P50 784.0 ms · P95 991.1 ms
- Rejected by quality gate (no AI cost): P50 49.9 ms
- Tokens per document: input None · output None
- Cost: mean **$0.0** per document · total $0.0

![latency](latency_stages.png)
