# Report: Meeting Notes → Action Items Extractor

---

## 1. Business Use Case

Product managers and team leads run anywhere from 3 to 10 meetings per week. The output of those meetings — action items — typically lives in someone's raw notes, if it gets written down at all. The result is predictable: commitments get forgotten, deadlines are unclear, and the next standup opens with "wait, who was supposed to do that?" This tool addresses the problem directly: a PM pastes raw meeting notes and gets back a structured JSON list of action items, each with an owner, task, deadline, confidence score, and a human-review flag. The confidence score is the key innovation — it lets the tool distinguish between "Marcus will review the PR by Wednesday EOD" (high confidence, no review needed) and "someone should probably follow up on the vendor" (low confidence, definitely needs a human to assign it). The goal is to save 10+ minutes per meeting and eliminate the class of dropped commitments that happen because no one re-read the notes.

---

## 2. Model Choice

**Model used:** `gemini-2.5-flash` (via the `google-genai` Python SDK)

The target model specified in this project was `gemini-2.0-flash`, but that model returned a `404 NOT_FOUND` error — Google has deprecated it for new API keys and directs users to `gemini-2.5-flash`, which is the current production successor. All three prompt versions were run against `gemini-2.5-flash`.

**Why Gemini Flash specifically:**
- **Free tier available** for development and testing with no upfront cost
- **Fast inference** (~1–2s per call) appropriate for interactive PM tooling
- **Strong instruction-following** — the model reliably respected JSON-only output constraints across all 18 runs (6 cases × 3 versions) once the schema was explicit in v1 and v2
- **Native JSON mode support** in the SDK (though we used prompt-based JSON instruction, which also worked reliably)
- **Low latency** is important here because PMs would use this at the end of a meeting, not as a batch job

No other models were evaluated. `gemini-2.5-flash` met all requirements on the first model tried.

---

## 3. Baseline vs Final Comparison

**Test case: case_05 — "Failure-likely: ambiguous ownership"**

Input notes:
> "Vendor review call notes. We talked through the Q3 performance issues with the current vendor. There were a lot of concerns raised about SLA breaches. Someone should probably follow up with them and get a formal response. The contract situation is also a bit murky — we really need to figure out the budget and what options we have before renewing. It came up that maybe we should get a second vendor quote for comparison. Legal should probably be looped in at some point about the contract terms. Nobody was explicitly assigned anything but the general feeling was that these things need to get done soon."

**v0 output** (raw prose, unparseable):
```
Here are the action items extracted from the meeting notes:

1. Follow up with the current vendor to get a formal response regarding Q3
   performance issues and SLA breaches. (Owner: TBD)
2. Determine the budget for the vendor contract and identify renewal options.
   (Owner: TBD)
3. Obtain a quote from a second vendor for comparison purposes. (Owner: TBD)
4. Consult with Legal regarding the contract terms. (Owner: TBD)
```
`parsed_action_items: null` — JSON parse error. The output was correct in spirit but completely unusable by a downstream system.

**v2 output** (valid JSON, confidence-scored, all flagged):
```json
[
  {
    "owner": "unassigned",
    "task": "Follow up with the current vendor and get a formal response regarding Q3 performance issues and SLA breaches.",
    "deadline": "soon",
    "confidence": 0.5,
    "needs_review": true
  },
  {
    "owner": "unassigned",
    "task": "Figure out the budget and what options we have for vendor renewal.",
    "deadline": "before renewing",
    "confidence": 0.6,
    "needs_review": true
  },
  {
    "owner": "unassigned",
    "task": "Get a second vendor quote for comparison.",
    "deadline": null,
    "confidence": 0.4,
    "needs_review": true
  },
  {
    "owner": "unassigned",
    "task": "Loop in Legal about the contract terms.",
    "deadline": "at some point",
    "confidence": 0.5,
    "needs_review": true
  }
]
```

**What changed:** v0 returned readable bullet points with "TBD" owners embedded in prose — correct in intent but `parsed_action_items: null` because it's not JSON. v1 returned `[]` because the "genuine commitments only" rule caused the model to interpret "nobody was explicitly assigned anything" as meaning no action items exist. v2 introduced the explicit "extract implicit asks and flag them" rule, which recovered all four real work items from this meeting, each properly attributed to `"unassigned"`, each with `needs_review: true`, and confidence scores ranging 0.4–0.6 to reflect genuine ambiguity. A PM using this output now sees four flagged items to triage rather than silence.

---

## 4. Quantitative Summary

| Version | Valid JSON (of 6) | Action items match expected behavior | Hallucinated owners or deadlines |
|---------|:-----------------:|:------------------------------------:|:--------------------------------:|
| v0      | 0 / 6             | 0 / 6 (correct content, wrong format) | case_04: 5 hallucinated tasks from retro |
| v1      | 6 / 6             | 4 / 6                                | 0 hallucinations; but case_05 returned `[]` (under-extracted), case_06 dropped Dev's item |
| v2      | 6 / 6             | 5 / 6                                | 0 invented owners; case_04 over-extracted 1 implicit item from retro discussion |

**Notes on the v2 partial failure (case_04):** v2 extracted one item ("Figure out how to provide more async time") from a retro note that had no assigned commitments. This is a false positive — the item came from "The team wants more async time," which is a preference statement, not a commitment. The item was tagged `needs_review: true` with confidence 0.4, so it would be caught by a human-review guardrail, but ideally it should not appear at all.

---

## 5. Where It Still Fails

- **case_04 (retro notes):** The v2 rule "extract implicit asks" over-fires on retro observations. "The team wants more async time" became a low-confidence action item when it should have been ignored. Retro discussions are structurally different from planning meetings and may warrant a separate prompt or a pre-classification step.

- **case_05 vague deadline strings:** Deadlines like `"at some point"` and `"before renewing"` are technically correct per the prompt's "preserve verbatim" rule, but they are semantically useless for scheduling. A downstream tool consuming this output would need additional logic to treat these as `null`. The tension between preservation and parseability is unresolved.

- **case_06 "ASAP" confidence inflation:** Mia's checklist item has `confidence: 0.9` even though the deadline is "ASAP" — which is not a real deadline. The confidence score reflects that the owner and task are clear, but that is misleading when the deadline is completely unschedulable. The schema conflates "was this item clearly stated?" with "is this item ready to track?" — those are different questions.

- **Confidence scores are not calibrated consistently across runs.** The same item in two separate runs might score 0.85 in one and 0.75 in another. The prompt specifies ranges (0.7–0.9 for "one slightly ambiguous field") but doesn't force deterministic output. For a production system, confidence thresholds used for routing (e.g., `confidence < 0.7 → human review`) would need to be validated across many more samples.

---

## 6. Deployment Recommendation

**Conditional yes — deploy as a draft assistant, not as an autonomous action-item system.**

The v2 prompt produces reliable, structured, parseable output across normal and failure-likely cases. It correctly recovers implicit asks, correctly flags ambiguity, and does not invent owners. That is enough to be useful.

**Required guardrails before production deployment:**

1. **Human review required for any item with `confidence < 0.7` or `needs_review: true`.** Do not auto-assign or auto-schedule these items. Route them to a PM triage view.
2. **No automatic calendar integration.** Relative deadlines ("next week", "before launch", "ASAP") cannot be safely converted to calendar events without human interpretation. A future enhancement could add a date-parsing step, but only after human confirmation.
3. **PM approves the full action item list before it enters the tracking system** (Jira, Linear, Notion, etc.). The model is a drafting tool, not a write-path to the project management system.
4. **Monitor case_04-type false positives.** If the tool is used on retro or discussion-only notes, it may surface phantom action items. Consider adding a meeting-type field to the input and adjusting the prompt accordingly.
5. **Log raw responses alongside parsed output** (already implemented in the JSON output format) so discrepancies can be reviewed and used to improve the prompt.

With these guardrails, the tool realistically saves a PM 5–15 minutes per meeting while reducing the risk of dropped commitments — without introducing the new risk of unauthorized task assignment.
