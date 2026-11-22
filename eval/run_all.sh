#!/bin/sh
# Full evaluation suite on the held-out TEST split — ZERO COST (everything runs locally).
# Needs: Ollama running with qwen3.5:4b (ollama pull qwen3.5:4b) and tesseract (+tha).
set -e
cd "$(dirname "$0")/.."
PY=.venv/bin/python
$PY eval/run_eval.py --extractor tesseract --split test --name test_baselineA_tesseract
$PY eval/run_eval.py --extractor ollama --model qwen3.5:4b --split test --name test_main_ollama-qwen3.5-4b
$PY eval/baseline_llm_only.py --provider ollama --model qwen3.5:4b --split test
$PY eval/compare.py
