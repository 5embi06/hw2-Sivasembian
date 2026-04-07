# Meeting Notes → Action Items Extractor

## Use Case

**Who uses it:** Product managers and team leads who run frequent meetings (standups, sprint planning, cross-functional syncs).

**The problem:** After a meeting, action items are buried in messy, unstructured notes — scattered across sentences, attributed implicitly, or never written down at all. People leave meetings with different mental models of who owns what, and commitments slip.

**The value:** This tool parses raw meeting notes and returns a structured list of action items in seconds. It saves 10+ minutes per meeting spent manually combing notes, reduces dropped commitments, and creates a clear record of who agreed to do what by when. Items flagged as ambiguous are surfaced for human review rather than silently guessed.

## Input

Raw meeting notes as a plain text string. Can be messy, incomplete, or unformatted — real notes from real meetings.

## Output

A JSON list of action items, each with the following fields:

```json
[
  {
    "owner": "Alice",
    "task": "Send updated pricing deck to the sales team",
    "deadline": "2024-11-15",
    "confidence": 0.92,
    "needs_review": false
  }
]
```

- `owner` — person responsible (or `"unassigned"` if unclear)
- `task` — specific action to be taken
- `deadline` — ISO date string, or `null` if not mentioned
- `confidence` — 0.0 to 1.0, how clearly the action item was stated
- `needs_review` — `true` if ownership, task, or deadline is ambiguous

Returns `[]` if no action items are found.

## Setup

```bash
pip install -r requirements.txt
export GEMINI_API_KEY=your_key_here
```

## How to Run

```bash
python app.py --input eval_set.json --prompt-version v2
```

Options:
- `--input` — path to a JSON file with test cases (default: `eval_set.json`)
- `--prompt-version` — `v0`, `v1`, or `v2` (default: `v2`)
- `--output` — path to save results (default: `outputs/results_<version>.json`)

## Video Walkthrough

Video walkthrough: https://www.loom.com/share/ea45a29028a94bacb1d4e7ad40f10557
