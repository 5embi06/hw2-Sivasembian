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
    # TODO: fill in step 5c
    raise NotImplementedError("v2 prompt not yet implemented")
