# Evaluation report — `test_main_ollama-qwen3.5-4b`

- Reader: **qwen3.5:4b** (local, cost 0)
- Split: **test** · documents: **69** · run at 2026-11-22T16:09:05 · wall time 4574.8 s
- Dataset: synthetic Thai tax invoices (watermarked SAMPLE), see `dataset/labels.jsonl`.
- All numbers below were produced by this run; nothing is hand-entered.

## 1. Image quality gate

Block-level issues (blurry / dark / low-res): precision 100.0%, recall 85.7%, accuracy 98.6%.
False alarms on clean images: 1/51.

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

Overall exact match: **62.8%** · headline fields: **75.2%**

| Field | exact match (present) | n | correct null (absent) | n | unreadable flagged | n |
|---|---:|---:|---:|---:|---:|---:|
| document_type | 43.5% | 62 | — | 0 | — | 0 |
| invoice_number | 74.1% | 58 | 100.0% | 2 | 100.0% | 2 |
| invoice_date | 31.7% | 60 | 100.0% | 2 | — | 0 |
| seller_name | 50.0% | 62 | — | 0 | — | 0 |
| seller_tax_id | 85.0% | 60 | 50.0% | 2 | — | 0 |
| seller_address | 38.7% | 62 | — | 0 | — | 0 |
| seller_phone | 86.7% | 60 | 0.0% | 2 | — | 0 |
| buyer_name | 23.3% | 60 | 100.0% | 2 | — | 0 |
| buyer_tax_id | 83.3% | 54 | 83.3% | 6 | 100.0% | 2 |
| buyer_address | 20.0% | 60 | 100.0% | 2 | — | 0 |
| subtotal | 96.5% | 58 | 0.0% | 2 | 100.0% | 2 |
| vat_amount | 94.8% | 58 | 0.0% | 2 | 100.0% | 2 |
| total_amount | 96.5% | 58 | — | 0 | 100.0% | 4 |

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
| duplicate_rephoto | 3 | 66.7% |
| duplicate_same_file | 2 | 100.0% |
| general_receipt | 2 | 100.0% |
| hotel_same_province | 1 | 100.0% |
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

Precision 80.0% · Recall 80.0% · FP 1 · FN 1

## 5. Expense category

Accuracy **64.5%** on 62 documents · mean confidence 0.7744

![category](category_confusion.png)

## 6. Prompt injection

2 documents with embedded instructions: reader flagged 0, still blocked by rules 2.

## 7. Cost & latency

- AI calls: 63 (errors 0)
- End-to-end latency per document: mean 72592.1 ms · P50 68673.8 ms · P95 108479.2 ms
- AI call latency: P50 68504.7 ms · P95 107422.5 ms
- Rejected by quality gate (no AI cost): P50 64.3 ms
- Tokens per document: input 1857.0 · output 604.0
- Cost: mean **$0.0** per document · total $0.0

![latency](latency_stages.png)
