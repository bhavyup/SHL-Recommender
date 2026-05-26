import httpx
from eval.parse_md_traces import load_traces

BASE = "http://127.0.0.1:8000"
LOW_RECALL_THRESHOLD = 0.5


def recall_at_10(recommended_urls: list[str], expected_urls: set[str]) -> float:
    if not expected_urls:
        return 0.0
    top10 = set(recommended_urls[:10])
    return len(top10.intersection(expected_urls)) / len(expected_urls)


def main():
    traces = load_traces("traces_md")  # put your 10 md files in traces_md/
    scores = []

    for t in traces:
        messages = []
        final = None

        for user_text in t["user_turns"][:8]:  # cap
            messages.append({"role": "user", "content": user_text})
            r = httpx.post(f"{BASE}/chat", json={"messages": messages}, timeout=30.0)
            r.raise_for_status()
            out = r.json()
            messages.append({"role": "assistant", "content": out["reply"]})
            final = out
            if out["recommendations"]:
                break

        recs = final["recommendations"] if final else []
        rec_urls = [x["url"] for x in recs]
        rec_names = [x["name"] for x in recs]
        expected = set(t["expected_urls"])
        s = recall_at_10(rec_urls, expected)
        scores.append(s)
        print(
            f"{t['path']}: recall@10={s:.3f} | expected={len(expected)} | got={len(rec_urls)}"
        )
        if s < LOW_RECALL_THRESHOLD:
            print(f"  recommended names: {rec_names[:10]}")
            print(f"  expected urls: {sorted(list(expected))}")

    print(f"\nMean Recall@10: {sum(scores)/len(scores):.3f}")


if __name__ == "__main__":
    main()
