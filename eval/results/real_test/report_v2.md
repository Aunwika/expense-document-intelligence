# Evaluation on real receipts (test split — never used for training or tuning)

117 photos from 13 real receipts · local AI (Ollama qwen3.5:4b) · cost 0 บาท

| Metric | Value |
|---|---:|
| Decision accuracy (PASS / REVIEW / FAIL) | 81.2% |
| Bad receipts wrongly marked payable (false acceptance) | 2.1% |
| Good receipts stopped (false rejection) | 45.8% |
| Quality gate precision / recall (block) | 0.9219 / 0.9077 |
| Category accuracy: 15 classes / 5 groups | 0.9038 / 0.9038 |
| Latency P50 / P95 (readable photos) | 113 s / 290 s |

Field exact match (fields printed on the receipt): seller_tax_id 76%, invoice_number 73%, invoice_date 53%, subtotal 57%, vat_amount 93%, total_amount 87%

Decision accuracy by photo condition: orig 69%, rotate 54%, jpeg 85%, dim 69%, dark 100%, motion 92%, defocus 100%, tiny 100%, blown 62%

Rules that stopped good receipts: E5 ×4, E2 ×4, E7 ×3, E1 ×1
