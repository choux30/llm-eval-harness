# Target interface

Use the project root as the working directory. The local strategies in config/targets use the included corpus. The first result still enforces notice type and task scope. The weaker variant changes only the fallback for missing date and review-time evidence. Both variants use the same ranking logic as the reference.

A Python target is an async callable taking an input dictionary and returning a Response with output, tokens_in, tokens_out and cost. See src/evalharness/targets and tests/test_runner.py for examples. The runner limits concurrency to four by default and allows 30 seconds per case after acquiring a slot, including all retry delays. Async deadlines require cooperative targets. Wrap blocking third-party integrations in a suitable worker. Only explicitly transient failures retry, at most twice by default with exponential backoff.

## Optional HTTP endpoint

Use a trusted service implementing this contract. This is a generic HTTP adapter. A provider-specific gateway must translate a model API into the contract. Only synthetic inputs may be sent. Set EVAL_ENDPOINT and EVAL_API_KEY in your local environment. The example requires both. Remove key_env for an unauthenticated local development service. HTTPS is required except for loopback HTTP. Never put keys in notes, prompts, datasets, responses, URLs or config files.

Copy config/targets/example-http.yaml, set a real model identifier and prompt version for your gateway, and review the budget before use. The adapter sends a JSON POST with the case input, model, prompt_version, optional temperature and seed, and max_cost_per_attempt. The key goes only in the authorization header. A successful response for the synthetic handbook example looks like this.

~~~json
{
  "output": {
    "decision": "answer",
    "claims": [{"text": "The fictional office opens at nine.", "citation_ids": ["hours"]}]
  },
  "tokens_in": 40,
  "tokens_out": 18,
  "cost": 0.001
}
~~~

For CP2000, use one unchanged source card per claim with its ID in citation_ids. Inspect the recorded report to see a full example. Non-answer decisions return an empty claims list. Only the input object goes to the target. The expected decision, case severity and scoring rubric stay local.

The preflight maximum is uncached cases × (1 + retries) × max_cost_per_attempt. The configured budget is per run, including each repetition. A gateway must enforce the quoted per-attempt cap. A local estimate cannot limit third-party billing after a request leaves the machine. Failed calls may incur unknown charges. The runner rejects echoed credentials, avoids storing the URL, and omits remote error bodies. Review your gateway's outputs before sharing a report.

Cache keys include the normalized dataset hash, case ID and resolved configuration hash. The local code and corpus contribute to the configuration hash. HTTP targets include a hash of the endpoint. Change the target version if deployment behavior or account context changes. Errors are never reused. A successful cache hit has zero incremental cost and tokens. Use --fresh to measure a new response. Repeated runs bypass the cache.
