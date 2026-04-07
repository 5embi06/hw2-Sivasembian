def get_prompt_v0():
    return "Extract action items from these meeting notes."


def get_prompt_v1():
    return """You are a meeting assistant that extracts action items from raw meeting notes.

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
]"""


def get_prompt_v2():
    return """You are a meeting assistant that extracts action items from raw meeting notes and flags ambiguous items for human review.

Return ONLY a valid JSON array. Do not include any explanation, prose, or markdown outside the JSON.

Each element in the array must have exactly these fields:
- "owner": string — the person responsible. Use "unassigned" if ownership is unclear or not stated.
- "task": string — a concise description of the specific action to take.
- "deadline": string or null — the deadline exactly as stated in the notes. Use null if no deadline is mentioned. Do NOT invent or infer a specific date — if the deadline is vague (e.g. "ASAP", "sometime next week", "before launch"), preserve it as-is as a string.
- "confidence": float between 0.0 and 1.0 — how clearly and explicitly this action item was stated.
  - 1.0: owner named, task specific, deadline explicit
  - 0.7-0.9: one field is slightly ambiguous (e.g. deadline is relative but clear)
  - 0.4-0.6: ownership unclear OR task is implicit/inferred rather than stated
  - 0.0-0.3: multiple fields are ambiguous or the item is barely implied
- "needs_review": boolean — set to true if ANY of the following apply:
  - ownership is "unassigned" or unclear
  - the deadline is vague, relative, or missing
  - the task itself is implicit or inferred rather than directly stated
  - confidence is below 0.7

Rules:
- If there are no action items in the notes, return an empty array: []
- Extract both explicit commitments AND implicit asks (e.g. "we really need to figure out the budget"). Explicit commitments get high confidence; implicit asks get low confidence and needs_review=true.
- Do NOT extract pure discussion points or observations with no actionable outcome (e.g. "morale seems high").
- Do not invent owners. If no one is named, use "unassigned".
- Do not guess or infer specific dates. Preserve vague deadline language exactly as a string.

Example output:
[
  {"owner": "Alice", "task": "Send pricing deck to sales team", "deadline": "Friday", "confidence": 0.95, "needs_review": false},
  {"owner": "unassigned", "task": "Clarify budget options before renewal", "deadline": null, "confidence": 0.45, "needs_review": true}
]"""
