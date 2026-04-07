# Prompt Iteration Log

---

## v0 — Baseline

**Prompt text:**
```
Extract action items from these meeting notes.
```

**Observed issues:**

1. **Zero JSON — all 6 cases returned prose bullet lists.** The model never attempted JSON output. Every response used markdown bullets like `* **Priya:** Push auth refactor to staging (today, Nov 11).` — useful to a human reader but completely unparse-able as structured data.

2. **Hallucinated 5 action items in case_04 (discussion-only retro).** The notes explicitly stated "No decision made" and contained no commitments, yet the model fabricated tasks: "Review estimation process for complex integrations", "Investigate and stabilize the staging environment", "Schedule follow-up to decide on two-week sprints", etc. This is the most dangerous failure — the model invented work items that were never assigned.

3. **Ambiguous ownership represented as "(Owner: TBD)" not a machine-readable field.** In case_05, owners were embedded in prose parentheticals rather than a consistent field. "TBD" is not a normalized sentinel value.

4. **Vague deadlines accepted and reproduced as-is.** In case_06, "ASAP" and "Next week or the week after" were output verbatim without any flag that these are ambiguous. A downstream system consuming this output would have no way to detect deadline ambiguity programmatically.

5. **No confidence or review flags.** There is no mechanism to distinguish a clearly stated action item (case_01) from an implicit one inferred from retro discussion (case_04). Everything is presented with equal certainty.

---

## v1 — Add structure and JSON schema

**Prompt text:**
```
You are a meeting assistant that extracts action items from raw meeting notes.

Return ONLY a valid JSON array. Do not include any explanation, prose, or markdown outside the JSON.

Each element in the array must have exactly these fields:
- "owner": string — the person responsible. Use "unassigned" if ownership is unclear or not stated.
- "task": string — a concise description of the specific action to take.
- "deadline": string — the deadline as stated in the notes, or null if no deadline is mentioned.

Rules:
- If there are no action items in the notes, return an empty array: []
- Only extract genuine commitments — things someone agreed or was explicitly asked to do.
- Do NOT extract discussion points, suggestions, or observations as action items.
- Do not invent owners. If no one is named, use "unassigned".

Example output:
[
  {"owner": "Alice", "task": "Send pricing deck to sales team", "deadline": "Friday"},
  {"owner": "unassigned", "task": "Get second vendor quote", "deadline": null}
]
```

**What changed and why:**
- Added an explicit role instruction ("You are a meeting assistant") to anchor the model's persona.
- Added a strict JSON-only output instruction to eliminate prose responses.
- Defined an exact schema with field names and types.
- Added the `[]` empty-array instruction for no-action-item cases — specifically to fix the case_04 hallucination.
- Added `"unassigned"` as the canonical sentinel for unknown owners.
- Added the rule "Only extract genuine commitments" to distinguish commitments from discussion.

**What improved (by case):**

- **case_01**: All 4 action items extracted correctly as valid JSON — Marcus, Tom, Priya, Tom with proper owners and deadlines. Zero parse errors.
- **case_02**: All 6 items correct. Owner correctly listed as "Raj" (not "Raj's team"). All deadlines accurate. Parse successful.
- **case_03**: Single item correctly extracted — Carlos, vendor renewal, "end of month". No hallucination.
- **case_04**: Returns `[]` — the "genuine commitments" rule successfully suppressed all hallucinated retro tasks that plagued v0.
- **case_06**: 4 of 5 items correctly extracted. Vague deadlines ("ASAP", "before launch") preserved as strings per output.

**What's still broken:**

- **case_05 over-applied the no-hallucination rule and returned `[]`.** The notes explicitly say "Nobody was explicitly assigned anything" which the model used as a reason to return nothing. But there ARE real implicit asks (follow up with vendor, get second quote, loop in legal) that should be surfaced — just with low confidence and flagged for review. The model chose silence over ambiguity, which is the wrong trade-off for this use case.
- **case_06 dropped Dev's action item.** "The last two bugs should be fixed next week or maybe the week after" was not extracted — likely because the deadline was too uncertain. This is a false negative on a real commitment.
- No confidence scoring — case_01's clear items look identical in structure to case_06's vague ones.
- No `needs_review` flag — "ASAP" and "before launch" deadlines silently pass through with no machine-detectable signal that a human needs to interpret them.

---

## v2 — Confidence scoring and ambiguity handling

**Prompt text:**
```
You are a meeting assistant that extracts action items from raw meeting notes and flags ambiguous items for human review.

Return ONLY a valid JSON array. Do not include any explanation, prose, or markdown outside the JSON.

Each element in the array must have exactly these fields:
- "owner": string — the person responsible. Use "unassigned" if ownership is unclear or not stated.
- "task": string — a concise description of the specific action to take.
- "deadline": string or null — the deadline exactly as stated in the notes. Use null if no deadline is mentioned. Do NOT invent or infer a specific date — if the deadline is vague (e.g. "ASAP", "sometime next week", "before launch"), preserve it as-is as a string.
- "confidence": float between 0.0 and 1.0 — how clearly and explicitly this action item was stated.
  - 1.0: owner named, task specific, deadline explicit
  - 0.7–0.9: one field is slightly ambiguous (e.g. deadline is relative but clear)
  - 0.4–0.6: ownership unclear OR task is implicit/inferred rather than stated
  - 0.0–0.3: multiple fields are ambiguous or the item is barely implied
- "needs_review": boolean — set to true if ANY of the following apply:
  - ownership is "unassigned" or unclear
  - the deadline is vague, relative, or missing
  - the task itself is implicit or inferred rather than directly stated
  - confidence is below 0.7

Rules:
- If there are no action items in the notes, return an empty array: []
- Only extract genuine commitments — things someone agreed or was explicitly asked to do.
- Do NOT extract discussion points, suggestions, or observations as action items.
- Extract implicit asks (e.g. "we really need to figure out the budget") but mark them with low confidence and needs_review=true.
- Do not invent owners. If no one is named, use "unassigned".
- Do not guess or infer specific dates. Preserve vague deadline language exactly.

Example output:
[
  {"owner": "Alice", "task": "Send pricing deck to sales team", "deadline": "Friday", "confidence": 0.95, "needs_review": false},
  {"owner": "unassigned", "task": "Clarify budget options before renewal", "deadline": null, "confidence": 0.45, "needs_review": true}
]
```

**What changed and why:**
- Added `confidence` (0.0–1.0) with explicit calibration guidance so the model has a principled basis for scoring rather than guessing.
- Added `needs_review` boolean with clear trigger conditions — any ambiguity in owner, deadline, or task explicitness sets this to true.
- Added explicit instruction to preserve vague deadline strings as-is rather than normalizing them — fixes "ASAP" and "before launch" cases.
- Added rule to extract implicit asks but require them to be flagged, rather than silently include or silently exclude them.

**What improved (compare to v1 by case):**

- **case_05 (ambiguous ownership)**: In v1, the model returned `[]` because "Nobody was explicitly assigned anything." In v2, all 4 implicit asks are correctly extracted — follow up with vendor, clarify budget, get second quote, loop in legal — all with `"owner": "unassigned"`, confidence 0.4–0.6, and `"needs_review": true`. This is the most significant improvement: surfacing real work items that v1 silently dropped.
- **case_06 Dev's bug-fix item**: v1 dropped Dev's action entirely because the deadline "next week or maybe the week after" was too uncertain. v2 correctly recovers it with the full ambiguous deadline string preserved verbatim, confidence 0.8, and `needs_review: true`.
- **case_02 (relative deadlines)**: Keiko's "sometime next week" correctly scores 0.8 with `needs_review: true`. Dana's "once the pricing page is live" correctly scores 0.75 with `needs_review: true`. The confidence calibration is well-graded — items with explicit ISO-like dates (Dana: Nov 18, Sam: Nov 22) score 1.0; relative items score lower.
- **case_01, 03 (normal)**: Clear items with named owners and explicit deadlines score 0.95 and `needs_review: false`, which is correct. Parse successful.

**What still fails:**

- **case_04 (retro notes)**: v1 correctly returned `[]`. v2 extracted one implicit item — "Figure out how to provide more async time and fewer interruptions during deep work hours" — with confidence 0.4 and `needs_review: true`. The item technically comes from "The team wants more async time" which is a preference statement, not a commitment. The v2 rule "extract implicit asks" was too broad here — it should not apply to retro observations with no actionable owner at all. This is a minor regression from v1.
- **case_05 deadline strings**: "at some point" and "before renewing" are preserved as strings rather than `null`. These are technically deadlines as stated but convey no scheduling information — a downstream calendar tool would have no idea what to do with them. The tension between "preserve verbatim" and "use null for unparseable deadlines" is unresolved.
- **case_06 "ASAP" confidence**: Mia's checklist item has `deadline: "ASAP"` and `confidence: 0.9`, but `needs_review: true`. The high confidence (0.9) is misleading — the owner and task are clear, but "ASAP" is not a real deadline. The confidence score should probably be lower to reflect that the deadline is completely unparseable.
