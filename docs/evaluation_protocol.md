# Evaluation protocol

Fixed before any new experiment (2 January 2027). Changes need a dated entry at the end.

## 1. Backtest (thesis-flip detection)

**Cases.** `select_cases` in `scripts/backtest_v3_flags.py`: 252-day lookback, 126-day
forward window. DECLINE: forward return <= -15%. GROWTH: >= +15%. FLAT cases are left
out of the primary metric; their count is reported.

**Primary metric.** Positive class = DECLINE. WEAKENING or BROKEN predicts DECLINE,
HOLDS predicts GROWTH. INSUFFICIENT_DATA, parse failures and errors count as wrong,
and their rate is reported. Report balanced accuracy, macro-F1 and DECLINE recall
(`scripts/flag_metrics.py`), each with a 95% bootstrap interval resampling tickers
(interval not yet implemented).

**Baselines** (same cases): always-HOLDS; always-flag; trailing sign (trailing return
> 0 predicts GROWTH); code rule (flag if trailing return < -30% or max drawdown < -40%,
the facts given to the model; not yet implemented in `flag_metrics.py`).

**Success:** balanced accuracy and macro-F1 both above every baseline.

**Secondary:** the older HOLDS/BROKEN-only score, with WEAKENING unscored.

## 2. Seeds

| Seed | Use |
|---|---|
| 42 | dev (used by v2) |
| 7 | dev (used by v3, exploratory) |
| 101, 202 | dev, new |
| **1301** | **test: never run; run once after the 20 January code freeze** |

Nobody runs seed 1301 before the freeze, not even with `--baselines-only` or
`--check-resume`. The test selection must also skip every ticker that appears in any
dev log, so that no company is in both. `select_cases` does not do this yet; it must
be added and tested before the test run.

## 3. Sentiment data

Built by `scripts/prepare_sentiment_data.py`.

**SEntFiN 1.0** (https://github.com/pyRis/SEntFiN, MIT licence in that repository,
commit eba43610): train/dev/test of about 70/15/15 by a hash of the normalised headline
(case, punctuation and numbers ignored), so the same or templated headline cannot cross
splits. Run of 2 January 2027: 7566 / 1576 / 1598 headlines; 13 rows with unreadable
labels skipped. Reworded versions of one story are not detected.

**FiQA 2018 Task 1: test only.** No training, threshold tuning or prompt selection on it.
Headlines also present in FiQA are removed from SEntFiN.
Licence: the organisers' page (https://sites.google.com/view/fiqa/home) states no
licence for Task 1; its non-commercial statement is under Task 2. Treat it as
research-only, do not commit or redistribute it, and ask the organisers.
**Status: not yet downloaded.**

**Score to label** (fixed before seeing our copy of the data):

| Score | Label |
|---|---|
| -1 <= s < -0.1 | negative |
| -0.1 <= s < 0.1 | neutral |
| 0.1 <= s <= 1 | positive |

Sensitivity check, reported beside it: sign only (0 = neutral).

**Metrics:** macro-F1 (primary), accuracy, per-class recall, on entity-target pairs;
multi-entity headlines also reported separately.
**Baselines:** majority class, VADER, generic MiniLM, current sentence model, FinBERT.
The current sentence model was trained on PhraseBank, not on SEntFiN.

## Changes
(none)
