import html
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime

OUT_DIR = "profile-cards"
README_PATH = "README.md"

BLOG_FEEDS = ["https://info.chwmwh.cn/index.php/feed/"]
AI_FEEDS = [
    "https://huggingface.co/blog/feed.xml",
    "https://hnrss.org/frontpage?q=AI",
]


def fetch_xml(url: str) -> bytes:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; GitHubProfileBot/1.0)"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read()


def format_date(raw: str) -> str:
    if not raw:
        return ""
    raw = raw.strip()
    try:
        dt = parsedate_to_datetime(raw)
        return dt.strftime("%Y-%m-%d")
    except Exception:
        pass
    m = re.search(r"(\d{4}-\d{2}-\d{2})", raw)
    return m.group(1) if m else raw[:10]


def parse_feed(url: str):
    items = []
    try:
        data = fetch_xml(url)
        root = ET.fromstring(data)
    except Exception as e:
        print(f"[WARN] Failed to fetch {url}: {e}")
        return items

    # RSS 2.0
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub_date = item.findtext("pubDate") or ""
        if title and link:
            items.append((title, link, format_date(pub_date)))

    # Atom
    if not items:
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        for entry in root.findall(".//atom:entry", ns):
            title = (entry.findtext("atom:title", default="", namespaces=ns) or "").strip()
            link_el = entry.find("atom:link", ns)
            link = link_el.attrib.get("href", "").strip() if link_el is not None else ""
            updated = (
                entry.findtext("atom:published", default="", namespaces=ns)
                or entry.findtext("atom:updated", default="", namespaces=ns)
            )
            if title and link:
                items.append((title, link, format_date(updated)))

    return items


def collect_posts(feeds, limit=5):
    seen = set()
    posts = []
    for url in feeds:
        for post in parse_feed(url):
            if post[1] not in seen:
                seen.add(post[1])
                posts.append(post)
    # 按日期倒序
    posts.sort(key=lambda x: x[2] or "", reverse=True)
    return posts[:limit]


def truncate_display(text: str, max_width: int = 58) -> str:
    """按中英文显示宽度截断，防止 SVG 溢出"""
    width = 0
    out = []
    for ch in text:
        w = 2 if ord(ch) > 127 else 1
        if width + w > max_width - 2:
            out.append("…")
            break
        out.append(ch)
        width += w
    return "".join(out)


def render_card_svg(title: str, date: str, tag: str, accent: str) -> str:
    safe_title = html.escape(truncate_display(title, 62))
    safe_date = html.escape(date or "Recent")
    safe_tag = html.escape(tag)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="760" height="72" viewBox="0 0 760 72" fill="none">
  <rect x="1" y="1" width="758" height="70" rx="12" fill="#141321" stroke="#2f2b4e" stroke-width="1.5"/>
  <rect x="1" y="14" width="5" height="44" rx="2.5" fill="{accent}"/>
  <text x="24" y="33" fill="#ffffff" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', sans-serif" font-size="15" font-weight="600">{safe_title}</text>
  <text x="24" y="54" fill="{accent}" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', monospace" font-size="12" font-weight="600">{safe_tag}</text>
  <text x="736" y="54" text-anchor="end" fill="#a9fef7" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', monospace" font-size="12">{safe_date}</text>
</svg>
"""


def build_section(prefix: str, posts, tag: str, accent: str) -> str:
    lines = ['<p align="center">']
    for i, (title, link, date) in enumerate(posts, start=1):
        filename = f"{prefix}-{i}.svg"
        filepath = os.path.join(OUT_DIR, filename)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(render_card_svg(title, date, tag, accent))
        safe_link = html.escape(link, quote=True)
        safe_alt = html.escape(title, quote=True)
        lines.append(
            f'  <a href="{safe_link}"><img src="./{OUT_DIR}/{filename}" alt="{safe_alt}" /></a><br/>'
        )
    lines.append("</p>")
    return "\n".join(lines)


def replace_block(content: str, tag: str, new_body: str) -> str:
    start = f"<!-- {tag}:START -->"
    end = f"<!-- {tag}:END -->"
    pattern = re.compile(rf"{re.escape(start)}.*?{re.escape(end)}", re.S)
    replacement = f"{start}\n{new_body}\n{end}"
    if pattern.search(content):
        return pattern.sub(replacement, content, count=1)
    return content


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    blog_posts = collect_posts(BLOG_FEEDS, limit=5)
    ai_posts = collect_posts(AI_FEEDS, limit=5)

    with open(README_PATH, "r", encoding="utf-8") as f:
        readme = f.read()

    if blog_posts:
        blog_html = build_section("blog", blog_posts, "zero_K · BLOG", "#fe428e")
        readme = replace_block(readme, "BLOG-POST-LIST", blog_html)

    if ai_posts:
        ai_html = build_section("ai", ai_posts, "AI · NEWS", "#f8d847")
        readme = replace_block(readme, "AI-NEWS-LIST", ai_html)

    with open(README_PATH, "w", encoding="utf-8") as f:
        f.write(readme)

    print(f"Generated {len(blog_posts)} blog cards and {len(ai_posts)} AI news cards.")


if __name__ == "__main__":
    main()
