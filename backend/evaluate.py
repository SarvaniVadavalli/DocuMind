import getpass
import json
from pathlib import Path
import sys

import httpx

BASE_URL = "http://127.0.0.1:8000"
BASE_DIR = Path(__file__).resolve().parent
QUESTIONS_PATH = BASE_DIR / "eval_questions.json"
RESULTS_PATH = BASE_DIR / "eval_results.json"


def main() -> None:
    if len(sys.argv) != 2 or not sys.argv[1].strip():
        print("Error: conversation_id is required.")
        print("Usage: python evaluate.py <conversation_id>")
        sys.exit(1)

    conversation_id = sys.argv[1].strip()
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))

    email = input("Email: ").strip()
    password = getpass.getpass("Password: ")

    with httpx.Client(base_url=BASE_URL, timeout=60.0) as client:
        try:
            login_resp = client.post(
                "/auth/login",
                json={"email": email, "password": password},
            )
            login_resp.raise_for_status()
            token = login_resp.json()["access_token"]
        except Exception as exc:
            print(f"Login failed: {exc}")
            return

        headers = {"Authorization": f"Bearer {token}"}
        results = []

        for item in questions:
            question = item["question"]
            entry = {
                "id": item.get("id"),
                "question": question,
                "expected_answer": item.get("expected_answer"),
                "expected_pages": item.get("expected_pages"),
                "should_refuse": item.get("should_refuse"),
                "actual_answer": None,
                "citations": [],
                "error": None,
            }

            try:
                resp = client.post(
                    "/ask",
                    headers=headers,
                    json={"question": question, "conversation_id": conversation_id},
                )
                if resp.status_code != 200:
                    data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
                    detail = data.get("detail", resp.text)
                    entry["error"] = f"HTTP {resp.status_code}: {detail}"
                else:
                    data = resp.json()
                    entry["actual_answer"] = data.get("answer")
                    entry["citations"] = data.get("sources", [])
            except Exception as exc:
                entry["error"] = str(exc)

            results.append(entry)
            print(f"[{item.get('id')}] {'ERROR' if entry['error'] else 'OK'}")

    RESULTS_PATH.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"Saved {len(results)} results to {RESULTS_PATH.name}")


if __name__ == "__main__":
    main()
