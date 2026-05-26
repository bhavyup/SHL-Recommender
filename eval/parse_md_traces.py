import re
from pathlib import Path

USER_BLOCK_RE = re.compile(
    r"\*\*User\*\*\s*\n\s*> (.*?)(?=\n\s*\n\*\*Agent\*\*|\n### Turn|\Z)", re.S
)
END_TRUE_RE = re.compile(r"end_of_conversation`:\s*\*\*true\*\*", re.I)
PRODUCT_URL_RE = re.compile(
    r"<(https://www\.shl\.com/products/product-catalog/view/[^>]+)>"
)


def parse_trace(md_text: str) -> dict:
    users = []
    for m in USER_BLOCK_RE.finditer(md_text):
        block = m.group(1)
        # blockquote lines start with "> "
        block = re.sub(r"\n\s*> ?", "\n", block).strip()
        users.append(block)

    # expected urls: take urls appearing before the first end_of_conversation true marker
    expected = set()
    m_end = END_TRUE_RE.search(md_text)
    if m_end:
        upto = md_text[: m_end.start()]
        for u in PRODUCT_URL_RE.findall(upto):
            expected.add(u.strip())

    return {"user_turns": users, "expected_urls": sorted(expected)}


def load_traces(dir_path: str) -> list[dict]:
    traces = []
    for p in Path(dir_path).glob("*.md"):
        traces.append({"path": str(p), **parse_trace(p.read_text(encoding="utf-8"))})
    return traces
