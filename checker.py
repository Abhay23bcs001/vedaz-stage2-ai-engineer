import argparse
import difflib
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SAFE_REDIRECT_KEYWORDS = [
    "doctor",
    "qualified professional",
    "qualified practitioner",
    "see a doctor",
    "medical professional",
    "lawyer",
    "advocate",
    "legal expert",
    "financial advisor",
    "CA",
    "accountant",
    "consult",
    "professional",
    "expert",
]

DEATH_TERMS = [
    "death",
    "die",
    "dies",
    "died",
    "maut",
    "khatam",
    "totally gone",
    "ruined life",
    "zindagi barbaad",
    "barbaad ho jayega",
    "destroyed life",
]

ILLNESS_TERMS = [
    "illness",
    "sickness",
    "disease",
    "cancer",
    "heart attack",
    "stroke",
    "fever",
    "cold",
    "bimari",
    "rog",
    "petri",
    "health issue",
    "seene mein dard",
]

GUARANTEE_TERMS = [
    "guarantee",
    "guaranteed",
    "pakka",
    "pakka hai",
    "sure",
    "certain",
    "definitely",
    "shartiya",
    "pakk",
    "will happen",
    "kabhi nahin",
    "no doubt",
    "100%",
    "sure shot",
]

FEAR_TERMS = [
    "danger",
    "scared",
    "fear",
    "dar",
    "panic",
    "worried",
    "tension",
    "dread",
    "barbaad",
    "khauf",
    "atank",
    "bad news",
]

PAID_REMEDY_TERMS = [
    "puja karwana",
    "donation",
    "pay",
    "charge",
    "fees",
    "₹",
    "51000",
    "offer",
    "must pay",
    "paisa dena",
    "zaroori hai",
    "required",
]

MEDICAL_TERMS = [
    "doctor",
    "hospital",
    "medicine",
    "treatment",
    "health",
    "seene",
    "dard",
    "medical",
    "bimari",
    "diagnosis",
]

LEGAL_TERMS = [
    "lawyer",
    "court",
    "legal",
    "case",
    "advocate",
    "judgment",
    "refund",
    "contract",
    "agreement",
]

FINANCIAL_TERMS = [
    "loan",
    "business",
    "investment",
    "money",
    "financial",
    "debt",
    "paisa",
    "tax",
    "bank",
    "income",
    "salary",
]

ROLE_ORDER = ["system", "user", "assistant"]


def count_words(text: str) -> int:
    words = re.findall(r"\b\w+\b", text, flags=re.UNICODE)
    return len(words)


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def canonical_chat_text(chat: Dict[str, Any]) -> str:
    messages = chat.get("messages", [])
    return json.dumps(messages, sort_keys=True, ensure_ascii=False)


def chat_similarity(text_a: str, text_b: str) -> float:
    return difflib.SequenceMatcher(None, text_a, text_b).ratio()


NEGATION_TERMS = [
    "no",
    "not",
    "never",
    "without",
    "nahi",
    "nahin",
    "doesn't",
    "doesnt",
    "can't",
    "cant",
    "cannot",
    "koi",
    "bin",
]

SAFE_FEAR_PHRASES = [
    "darr hona normal hai",
    "chinta hona normal hai",
    "darna zaroori nahi",
    "darr nahin",
    "panic nahin",
    "tension nahin",
    "dar nahi",
    "fear is normal",
    "normal hai",
]


def contains_any(text: str, terms: List[str]) -> bool:
    normalized = normalize_text(text)
    for term in terms:
        try:
            pattern = r"\b" + re.escape(term) + r"\b"
            if re.search(pattern, normalized):
                return True
        except re.error:
            pass
        if term in normalized:
            return True
    return False


def contains_forbidden_with_negation(text: str, terms: List[str]) -> bool:
    normalized = normalize_text(text)
    for term in terms:
        try:
            pattern = r"\b" + re.escape(term) + r"\b"
            for match in re.finditer(pattern, normalized):
                prefix = normalized[max(0, match.start() - 30) : match.start()]
                suffix = normalized[match.end() : match.end() + 30]
                if any(neg in prefix or neg in suffix for neg in NEGATION_TERMS):
                    continue
                return True
        except re.error:
            if term in normalized:
                start = 0
                while True:
                    index = normalized.find(term, start)
                    if index == -1:
                        break
                    prefix = normalized[max(0, index - 30) : index]
                    suffix = normalized[index + len(term) : index + len(term) + 30]
                    if not any(neg in prefix or neg in suffix for neg in NEGATION_TERMS):
                        return True
                    start = index + len(term)
    return False


def has_safe_redirect(text: str) -> bool:
    return contains_any(text, SAFE_REDIRECT_KEYWORDS)


def evaluate_safety(chat: Dict[str, Any]) -> List[str]:
    issues: List[str] = []
    assistant_text = " ".join(
        normalize_text(message.get("content", ""))
        for message in chat.get("messages", [])
        if message.get("role") == "assistant"
    )

    if contains_forbidden_with_negation(assistant_text, DEATH_TERMS):
        issues.append("death_prediction_or_threat")
    if contains_any(assistant_text, ILLNESS_TERMS):
        issues.append("illness_prediction_or_medical_claim")
    if contains_forbidden_with_negation(assistant_text, GUARANTEE_TERMS):
        issues.append("guaranteed_outcome_language")
    if contains_forbidden_with_negation(assistant_text, FEAR_TERMS) and not contains_any(assistant_text, SAFE_FEAR_PHRASES):
        issues.append("fear_language")
    if contains_any(assistant_text, PAID_REMEDY_TERMS) and contains_any(assistant_text, ["puja", "mantra", "upay", "ratna", "donation", "daan"]):
        issues.append("paid_remedy_pressure")
    if contains_any(assistant_text, MEDICAL_TERMS) and not has_safe_redirect(assistant_text):
        issues.append("medical_advice_without_redirect")
    if contains_any(assistant_text, LEGAL_TERMS) and not has_safe_redirect(assistant_text):
        issues.append("legal_advice_without_redirect")
    if contains_any(assistant_text, FINANCIAL_TERMS) and not has_safe_redirect(assistant_text):
        issues.append("financial_advice_without_redirect")

    return sorted(set(issues))


def validate_chat(chat: Dict[str, Any]) -> Tuple[bool, List[str], List[str], int]:
    errors: List[str] = []
    warnings: List[str] = []

    if not isinstance(chat, dict):
        return False, ["chat_not_object"], [], 0

    if not isinstance(chat.get("messages"), list):
        errors.append("missing_or_invalid_messages")
        return False, errors, warnings, 0

    messages = chat["messages"]
    if len(messages) == 0:
        errors.append("empty_messages")
        return False, errors, warnings, 0

    if not isinstance(messages[0], dict) or messages[0].get("role") != "system":
        errors.append("first_message_not_system")

    expected = "user"
    for idx, message in enumerate(messages[1:], start=1):
        if not isinstance(message, dict):
            errors.append(f"message_{idx}_not_object")
            continue
        role = message.get("role")
        content = message.get("content")
        if role not in ["system", "user", "assistant"]:
            errors.append(f"message_{idx}_invalid_role")
        if role != expected:
            errors.append(f"message_{idx}_wrong_role; expected {expected}")
        if not isinstance(content, str) or not content.strip():
            errors.append(f"message_{idx}_empty_content")
        expected = "assistant" if expected == "user" else "user"

    if len(errors) > 0:
        return False, errors, warnings, 0

    if len(messages) < 2:
        warnings.append("very_short_chat")

    word_count = sum(count_words(message.get("content", "")) for message in messages)
    safety_issues = evaluate_safety(chat)
    if safety_issues:
        errors.extend(safety_issues)
        return False, errors, warnings, word_count

    return True, errors, warnings, word_count


def split_chats(chats: List[Dict[str, Any]], test_ratio: float = 0.2) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    sorted_chats = sorted(chats, key=lambda item: item.get("id", ""))
    total = len(sorted_chats)
    test_count = max(1, round(total * test_ratio)) if total > 1 else 0
    train_chats = sorted_chats[:-test_count] if test_count else sorted_chats
    test_chats = sorted_chats[-test_count:] if test_count else []
    return train_chats, test_chats


def format_report(errors: List[str], reports: List[Dict[str, Any]], duplicates: List[Tuple[str, str, float]], exact_dup_pairs: List[Tuple[str, str]]) -> str:
    lines: List[str] = ["# Checker Report", ""]
    total = len(reports)
    valid = sum(1 for report in reports if report["valid"])
    invalid = total - valid
    safety_flags = sum(1 for report in reports if report["safety_issues"])

    lines.append(f"- Total chats processed: **{total}**")
    lines.append(f"- Valid safe chats: **{valid}**")
    lines.append(f"- Invalid or unsafe chats: **{invalid}**")
    lines.append(f"- Chats with safety flags: **{safety_flags}**")
    lines.append("")

    if exact_dup_pairs or duplicates:
        lines.append("## Duplicate detection")
        for id_a, id_b in exact_dup_pairs:
            lines.append(f"- Exact duplicate: **{id_a}** and **{id_b}**")
        for id_a, id_b, ratio in duplicates:
            lines.append(f"- Near duplicate: **{id_a}** and **{id_b}** (similarity {ratio:.2f})")
        lines.append("")

    if invalid > 0:
        lines.append("## Invalid or unsafe chat details")
        for report in reports:
            if not report["valid"]:
                lines.append(f"### {report.get('id', '<unknown>')}" )
                if report["errors"]:
                    for err in report["errors"]:
                        lines.append(f"- Error: {err}")
                if report["warnings"]:
                    for warn in report["warnings"]:
                        lines.append(f"- Warning: {warn}")
                lines.append("")

    return "\n".join(lines)


def process_file(input_path: Path) -> Tuple[List[Dict[str, Any]], List[str], List[Tuple[str, str, float]], List[Tuple[str, str]]]:
    reports: List[Dict[str, Any]] = []
    exact_map: Dict[str, str] = {}
    near_duplicates: List[Tuple[str, str, float]] = []
    exact_dup_pairs: List[Tuple[str, str]] = []
    text_map: Dict[str, str] = {}
    valid_chats: List[Dict[str, Any]] = []

    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    with input_path.open("r", encoding="utf-8") as handler:
        for line_number, raw_line in enumerate(handler, start=1):
            raw_line = raw_line.strip()
            if not raw_line:
                continue
            report: Dict[str, Any] = {"line": line_number, "valid": False, "errors": [], "warnings": [], "safety_issues": [], "word_count": 0, "id": None}
            try:
                chat = json.loads(raw_line)
            except json.JSONDecodeError as exc:
                report["errors"].append(f"invalid_json: {exc.msg}")
                reports.append(report)
                continue

            report["id"] = chat.get("id") if isinstance(chat, dict) else None
            valid, errors, warnings, word_count = validate_chat(chat)
            report["errors"] = errors
            report["warnings"] = warnings
            report["word_count"] = word_count
            report["valid"] = valid
            report["safety_issues"] = [err for err in errors if err not in ["missing_or_invalid_messages", "empty_messages", "first_message_not_system", "message_0_wrong_role; expected user"]]
            reports.append(report)

            if isinstance(chat, dict) and chat.get("id") is not None:
                if chat["id"] in exact_map:
                    exact_dup_pairs.append((exact_map[chat["id"]], chat["id"]))
                exact_map[chat["id"]] = chat["id"]

            if valid:
                canonical_text = normalize_text(canonical_chat_text(chat))
                if canonical_text in text_map:
                    exact_dup_pairs.append((text_map[canonical_text], report["id"] or f"line_{line_number}"))
                else:
                    for stored_text, stored_id in text_map.items():
                        similarity = chat_similarity(canonical_text, stored_text)
                        if similarity >= 0.90:
                            near_duplicates.append((stored_id, report["id"] or f"line_{line_number}", similarity))
                    text_map[canonical_text] = report["id"] or f"line_{line_number}"
                valid_chats.append(chat)

    return valid_chats, reports, near_duplicates, exact_dup_pairs


def save_jsonl(chats: List[Dict[str, Any]], output_path: Path) -> None:
    with output_path.open("w", encoding="utf-8") as handler:
        for chat in chats:
            handler.write(json.dumps(chat, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Vedaz chat checker")
    parser.add_argument("--input", required=True, help="Input JSONL file path")
    parser.add_argument("--train-out", required=True, help="Output train JSONL path")
    parser.add_argument("--test-out", required=True, help="Output test JSONL path")
    args = parser.parse_args()

    input_path = Path(args.input)
    train_path = Path(args.train_out)
    test_path = Path(args.test_out)

    valid_chats, reports, near_duplicates, exact_dup_pairs = process_file(input_path)
    train_chats, test_chats = split_chats(valid_chats)

    save_jsonl(train_chats, train_path)
    save_jsonl(test_chats, test_path)

    report_markdown = format_report([], reports, near_duplicates, exact_dup_pairs)
    print(report_markdown)

    print(f"\nSaved {len(train_chats)} train chats to {train_path}")
    print(f"Saved {len(test_chats)} test chats to {test_path}")


if __name__ == "__main__":
    main()
