# Validating an AI judge

1. Freeze judge model, prompt and version. The judge must come from a different model family to the system under test (self-preference bias).
2. Draw a stratified validation sample from the adjudicated human set, oversampling items with S3 and S4 errors.
3. Report judge sensitivity and specificity for "any S3+ error present", per error class where n allows, with exact intervals.
4. The judge passes only if the exact one-sided 95% lower bound on S3+ sensitivity meets the AL threshold in `rubric.yaml`. At AL3 (0.95) and zero misses this needs at least 59 adjudicated S3+ items (`results/e2_sensitivity_n.csv`).
5. Test omissions on their own. In a [2026 study](https://arxiv.org/abs/2608.31016) of eight judge designs, judges separated notes with added or altered content far better than notes with something left out. `python -m caes.plant` makes notes with one known error each and reports the two kinds apart. Asking the judge to list the facts in the transcript first, then check each one, recovered detection in that study.
6. Compare gate results. If the judge labels would change any gate result that the human labels give, the judge fails, whatever its average agreement. `python -m caes.review judge` runs this check.
7. Uses allowed after passing: ranking items for human review; prediction-powered estimates of rates when the judge is accurate enough to help (see paper, E4). Never allowed: certifying absence of S4 errors without human review.
8. Re-validate on any change to the judge or the system under test, and every 6 months.
