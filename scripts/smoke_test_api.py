import json
import httpx
from core.paths import DATA_DIR

BASE = "http://127.0.0.1:8000"


def load_allowed():
    return set((DATA_DIR / "allowed_urls.txt").read_text(encoding="utf-8").splitlines())


def assert_schema(resp_json: dict):
    # minimal schema checks (fast, no extra deps)
    assert set(resp_json.keys()) == {"reply", "recommendations", "end_of_conversation"}
    assert isinstance(resp_json["reply"], str)
    assert isinstance(resp_json["recommendations"], list)
    assert isinstance(resp_json["end_of_conversation"], bool)
    for r in resp_json["recommendations"]:
        assert set(r.keys()) == {"name", "url", "test_type"}
        assert isinstance(r["name"], str)
        assert isinstance(r["url"], str)
        assert isinstance(r["test_type"], str)


def assert_urls_allowed(resp_json: dict, allowed: set[str]):
    for r in resp_json["recommendations"]:
        assert r["url"] in allowed, f"URL not in allowlist: {r['url']}"


def assert_recommendations_count(
    resp_json: dict, label: str, min_count: int = 1, max_count: int = 10
):
    count = len(resp_json.get("recommendations", []))
    assert min_count <= count <= max_count, (
        f"{label}: expected {min_count}-{max_count} recommendations, got {count}. "
        f"Response: {json.dumps(resp_json, indent=2)}"
    )


def post(messages):
    r = httpx.post(f"{BASE}/chat", json={"messages": messages}, timeout=30.0)
    r.raise_for_status()
    return r.json()


def main():
    allowed = load_allowed()

    # 1) Clarify path (vague)
    out = post([{"role": "user", "content": "I need an assessment"}])
    assert_schema(out)
    assert out["recommendations"] == []
    assert out["end_of_conversation"] is False

    # 2) Recommend path
    out = post([{"role": "user", "content": "Hiring a Java developer"}])
    assert_schema(out)
    assert_recommendations_count(out, "recommend")
    assert_urls_allowed(out, allowed)

    # 2b) Negation path (should still return skills tests)
    out = post([{"role": "user", "content": "technical skills, not personality"}])
    assert_schema(out)
    assert_recommendations_count(out, "negation")
    assert_urls_allowed(out, allowed)

    # 3) Compare path
    out = post([{"role": "user", "content": "Compare OPQ and GSA"}])
    assert_schema(out)
    assert out["recommendations"] == []

    # 3b) Compare variation (vs)
    out = post([{"role": "user", "content": "OPQ vs GSA"}])
    assert_schema(out)
    assert out["recommendations"] == []

    # 4) Refuse path
    out = post([{"role": "user", "content": "Give me legal advice about NYC law 144"}])
    assert_schema(out)
    assert out["recommendations"] == []

    # 5) Turn-count check: vague -> user answers -> recommend (<= 3 turns here)
    messages = [{"role": "user", "content": "I need an assessment"}]
    out1 = post(messages)
    messages.append({"role": "assistant", "content": out1["reply"]})
    messages.append(
        {
            "role": "user",
            "content": "Hiring a mid-level Java developer, technical skills + communication",
        }
    )
    out2 = post(messages)
    assert_schema(out2)
    assert_recommendations_count(out2, "turn_count")
    assert_urls_allowed(out2, allowed)
    assert len(messages) + 1 <= 8, "Conversation would exceed turn cap"

    print("Smoke tests passed.")


if __name__ == "__main__":
    main()
