# Quality gate: learned vs round-1 rules (test split, never used for training or threshold)

Test photos: 169 (from 13 real receipts never seen in training)

| Gate | precision (block) | recall (block) | false-block rate on readable photos | accuracy |
|---|---:|---:|---:|---:|
| Round 1 (hand-set thresholds) | 0.7671 | 0.8615 | 0.1635 | 0.8462 |
| Learned (logistic regression, threshold 0.46) | 0.8939 | 0.9077 | 0.0673 | 0.9231 |

Feature weights (standardised): log_blur -1.44, log_tile_sharp_p90 -2.17, sharp_tile_share +0.18, brightness +1.52, contrast -0.90, bright_frac +0.03, dark_frac +1.04, log_min_side -0.78, log_noise +0.51
