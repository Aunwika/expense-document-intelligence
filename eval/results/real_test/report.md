# Evaluation on real receipts (test split — never used to train the models; rules were adjusted after trying this set)

117 photos from 13 real receipts · local AI (Ollama qwen3.5:4b) · cost 0 บาท

| Metric | Value |
|---|---:|
| Decision accuracy (PASS / REVIEW / FAIL) | 79.5% |
| Bad receipts wrongly marked payable (false acceptance) | 1.1% |
| Good receipts stopped (false rejection) | 62.5% |
| Quality gate precision / recall (block) | 0.9219 / 0.9077 |
| Category accuracy: 15 classes / 5 groups | 0.8868 / 0.9057 |
| Latency P50 / P95 (readable photos) | 185 s / 361 s |

Field exact match (fields printed on the receipt): seller_tax_id 76%, invoice_number 69%, invoice_date 47%, subtotal 55%, vat_amount 93%, total_amount 89%

Decision accuracy by photo condition: orig 54%, rotate 62%, jpeg 69%, dim 54%, dark 100%, motion 92%, defocus 100%, tiny 100%, blown 85%

Rules that stopped good receipts: E3 ×11, E5 ×3, E6 ×3, E2 ×3, E7 ×2
