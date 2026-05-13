import json
import os
import uuid
from datetime import datetime, timezone

# Vercel 환경에서는 /tmp 사용, 로컬에서는 backend/data/expenses.json 사용
if os.environ.get("VERCEL"):
    DATA_FILE = "/tmp/expenses.json"
else:
    DATA_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "expenses.json")


def load_expenses() -> list:
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_expenses(data: list) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(DATA_FILE)), exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def append_expense(item: dict) -> dict:
    item["id"] = str(uuid.uuid4())
    item["created_at"] = datetime.now(timezone.utc).isoformat()
    expenses = load_expenses()
    expenses.append(item)
    save_expenses(expenses)
    return item
