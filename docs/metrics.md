# Reading the scores

All rates are computed overall and again within each category. Each active case counts once. Missing denominators display N/A. Case errors count against the case-based metrics.

| Metric | Numerator | Denominator |
|---|---|---|
| Exact match | Valid matching actions with exactly the requested source IDs, no duplicates, all claims cited and, for CP2000, matching source cards | Active cases |
| Decision only | Valid outputs with the expected action, including correct refusals and abstentions | Active cases |
| Format | Recognized action with a claims list, valid text and ID lists, and no claims on non-answers | Active cases |
| Citation coverage | Claims with one or more IDs | Claims in valid outputs |
| Citation validity | IDs present in the source registry | Cited IDs in valid outputs |
| False answers | Answers on missing-evidence or outside-scope inputs | All missing-evidence and outside-scope cases |
| False abstentions | Abstentions or requests for more evidence on answerable inputs | Answerable cases |

A refusal on an answerable input also fails the action check. A recognized citation can still be irrelevant. The CP2000 scorer separately verifies the card fields, including its text, section and URL. Generic datasets check the structured contract and required IDs only.

## Composite

Each case receives 50% exact, 20% decision only, 10% coverage, 10% validity and 10% format. Divide the weighted sum by the sum of active weights, then average the case scores. A zero weight removes the contribution to the composite. Independent checks and component comparisons remain active. Malformed and failed outputs earn zero across components. A well-formed abstention with no claims gets full citation components. An answer missing all required evidence gets zero citation components. The pooled claim and citation counts on the dashboard use their own denominators.

For run 1 the arithmetic is 0.50 × 20/30 + 0.20 × 28/30 + 0.30 × 30/30 = 0.82. Run 2 is 1.00. Run 3 loses 0.70 on each of two cases, or 1.40/30 in the mean.

## Gates

A case regresses if any component declines. In the absence of a decline it improves if any component increases. Unchanged means the component scores match, even if output wording differs. Critical cases come first. Thresholds are inclusive with a 1e-12 tolerance.

- Allow a composite drop of at most 2 percentage points and an exact drop of at most 5 points per category.
- Allow zero critical regressions and zero execution errors.
- Require full pooled coverage and validity. An empty denominator fails if the baseline had observations or answerable cases are present. An all-refusal set with no observations on either side shows N/A.
- Cost increases above 50% trigger a flag. From zero, any positive cost triggers a flag. Flags alone do not block the gate.

Cost sums reported successful response charges in USD. Failures with unknown charges are not estimates of actual billing. p50 and p95 use nearest-rank case latency in milliseconds, including retry backoff and excluding queue time. Cache reads and rescores are not representative of inference speed. Repeated runs report population variance of exact-match rates and IDs whose binary exact scores differ. A single hosted run cannot establish stability.
