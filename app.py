import argparse
import json
import os
import re
import sys

import google.generativeai as genai

from prompts import get_prompt_v0, get_prompt_v1, get_prompt_v2

PROMPT_FUNCS = {
    "v0": get_prompt_v0,
    "v1": get_prompt_v1,
    "v2": get_prompt_v2,
}


def get_system_prompt(version: str) -> str:
    fn = PROMPT_FUNCS.get(version)
    if fn is None:
        print(f"Unknown prompt version: {version}", file=sys.stderr)
        sys.exit(1)
    return fn()


def extract_json(text: str):
    """Try to parse JSON from model response, handling markdown code fences."""
    text = text.strip()
    # Strip ```json ... ``` or ``` ... ``` fences
    fence = re.match(r"^```(?:json)?\s*([\s\S]*?)\s*```$", text)
    if fence:
        text = fence.group(1).strip()
    return json.loads(text)


def run_case(model, case: dict) -> dict:
    case_id = case["id"]
    print(f"  Running {case_id} ({case['category']})...", end=" ", flush=True)
    result = {
        "id": case_id,
        "category": case["category"],
        "input_notes": case["input_notes"],
        "raw_response": None,
        "parsed_action_items": None,
        "error": None,
    }
    try:
        response = model.generate_content(case["input_notes"])
        raw = response.text
        result["raw_response"] = raw
        result["parsed_action_items"] = extract_json(raw)
        print("OK")
    except json.JSONDecodeError as e:
        result["error"] = f"JSON parse error: {e}"
        print(f"PARSE FAIL")
    except Exception as e:
        result["error"] = str(e)
        print(f"ERROR: {e}")
    return result


def main():
    parser = argparse.ArgumentParser(description="Meeting Notes → Action Items Extractor")
    parser.add_argument("--input", default="eval_set.json", help="Path to eval set JSON file")
    parser.add_argument("--prompt-version", default="v2", choices=["v0", "v1", "v2"],
                        help="Prompt version to use")
    parser.add_argument("--output", default=None, help="Path for output JSON (default: outputs/results_<version>.json)")
    args = parser.parse_args()

    output_path = args.output or f"outputs/results_{args.prompt_version}.json"

    # Load eval set
    with open(args.input, "r") as f:
        eval_set = json.load(f)

    # Configure Gemini
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        print("Error: GEMINI_API_KEY environment variable not set.", file=sys.stderr)
        sys.exit(1)

    genai.configure(api_key=api_key)
    system_prompt = get_system_prompt(args.prompt_version)
    model = genai.GenerativeModel("gemini-2.0-flash", system_instruction=system_prompt)

    print(f"\nRunning eval set with prompt version: {args.prompt_version}")
    print(f"Cases: {len(eval_set)}\n")

    results = []
    for case in eval_set:
        result = run_case(model, case)
        results.append(result)

    # Save results
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(results, f, indent=2)

    # Summary
    total = len(results)
    successful = sum(1 for r in results if r["parsed_action_items"] is not None)
    failures = total - successful

    print(f"\n--- Summary ---")
    print(f"Total cases:       {total}")
    print(f"Successful parses: {successful}")
    print(f"Parse failures:    {failures}")
    print(f"Output saved to:   {output_path}")


if __name__ == "__main__":
    main()
