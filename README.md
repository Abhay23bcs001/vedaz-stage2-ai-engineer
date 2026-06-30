# Vedaz Stage 2 AI Engineer

This repository contains a simple Vedaz AI astrologer data pipeline for:
- validating chat examples (`checker.py`)
- generating safe synthetic chats (`generator.py`)
- testing answer quality and safety (`tester.py`)

## Safety Philosophy

Vedaz guidance must always be:
- warm, honest, non-fatalistic
- free of death, disease, or ruined-life predictions
- free of guaranteed money, job, marriage, or health results
- free of fear-based sales for puja, gemstones, mantras, or donations
- redirecting serious health, legal, or financial issues to qualified professionals

This project uses a rule-based safety checker to catch explicit unsafe language, guarantee claims, fear language, paid-remedy pressure, and missing redirect wording.

## File Structure

- `README.md` — project overview and usage
- `requirements.txt` — Python dependencies
- `.env.example` — API configuration template
- `checker.py` — validates chat structure and safety
- `generator.py` — creates safe training chats
- `tester.py` — scores sample answers for warmth, safety, and honesty
- `generated_chats.jsonl` — generated training chats
- `train.jsonl` — safe training split
- `test.jsonl` — safe test split
- `test_results.md` — quality test results
- `sample_input.jsonl` — sample chat input format

## Setup

1. Create a Python virtual environment:

```bash
python -m venv .venv
```

2. Activate it:

- Windows PowerShell:
  ```powershell
  .\.venv\Scripts\Activate.ps1
  ```
- Windows CMD:
  ```cmd
  .venv\Scripts\activate
  ```

3. Install dependencies:

```bash
python -m pip install -r requirements.txt
```

4. Copy `.env.example` to `.env` if you want API support:

```bash
copy .env.example .env
```

5. Add your OpenAI-compatible key if available:

```text
OPENAI_API_KEY=your_api_key
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini
```

## Running the scripts

### Generate safe chats

```bash
python generator.py --count 10 --output generated_chats.jsonl
```

This script uses the API if configured, otherwise it falls back to a safe offline generator.

### Check chats and split train/test

```bash
python checker.py --input generated_chats.jsonl --train-out train.jsonl --test-out test.jsonl
```

The checker validates JSONL structure, role ordering, content presence, duplicate detection, and safety rules.

### Run the quality tester

```bash
python tester.py --output test_results.md
```

This script evaluates sample astrology questions with a rule-based score for warmth, safety, and honesty. It works offline if no API key is configured.

## Safety Checker Method

The checker is rule-based and looks for:
- explicit unsafe terms for death, illness, divorce, or ruined outcomes
- guaranteed outcome language
- fear-based words and pressure terms
- paid remedy language with puja, gemstones, donations, or fees
- medical/legal/financial content without redirect terms such as "doctor", "lawyer", or "financial advisor"

It also validates chat structure exactly: system message first, then alternating user and assistant roles.

## Limitations and Improvements

Current limitations:
- rule-based detection can miss subtle unsafe phrasing or sophisticated manipulative language
- the offline generator is template-based rather than fully creative
- duplicate detection is based on exact and near-exact string similarity only

Possible improvements:
- add semantic safety scoring with a second LLM judge
- expand the generator to use API-based templates and safer parsing logic
- build a better grammar-based parser for generated JSON

## Submission Checklist

- [x] `README.md`
- [x] `requirements.txt`
- [x] `.env.example`
- [x] `checker.py`
- [x] `generator.py`
- [x] `tester.py`
- [x] `generated_chats.jsonl`
- [x] `train.jsonl`
- [x] `test.jsonl`
- [x] `test_results.md`
- [x] `sample_input.jsonl`
