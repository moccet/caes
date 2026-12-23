# Changelog

## 0.2.0 (2026-12-23)

Thresholds, weights, error classes and the published results are unchanged.

- The runner now tests the release gates and gives one decision, either gates met, more evidence needed, or do not release.
- Each item runs five times by default. An item takes its worst grade across the runs, and a red flag counts as caught only if every run escalates.
- The runner reports the harm-weighted error rate, over-escalation, and pass rates on one run and on all runs.
- Class severity floors from the rubric are applied to every finding.
- `--card` writes an evaluation card as a single HTML file.
- `--outputs` scores recorded outputs without calling the system.
- `caes.review` checks rater agreement and validates an AI judge, including whether the judge would change a gate result.
- `caes.plant` makes notes with one known error each, to measure what a judge misses.
- Twelve draft scenarios in `scenarios/draft/`, clinical review pending.
- Every item carries the canary string.
- A number in a check now matches the whole number, so "5 mg" is no longer found inside "2.5 mg".
- Clear errors for an empty suite, repeated ids and empty statistics input.
- Figures redrawn. The automated tests and the published results run on every change.

## 0.1.1 (2026-12-23)

- `pip install .` works, and the package includes the rubric and the schema.
- Added `experiments/robustness.py` and its results, which the paper refers to.

## 0.1.0 (2026-12-01)

- First public draft.
