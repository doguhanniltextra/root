import html
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus
import httpx
from datetime import datetime, timedelta, timezone

RSS_FEEDS = {
    "finans": [
        ("Bloomberg Markets", "https://www.bloomberg.com/feeds/markets/news.rss"),
        ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
        ("MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories"),
        ("Yahoo Finance (Son 24s)", "https://news.google.com/rss/search?q=when:24h+site:finance.yahoo.com/economy&hl=en-US&gl=US&ceid=US:en"),
        ("BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml"),
    ],
    "teknoloji": [
        ("The Verge", "https://www.theverge.com/rss/index.xml"),
        ("TechCrunch", "https://techcrunch.com/feed/"),
        ("AA Bilim & Teknoloji", "https://www.aa.com.tr/tr/teyithatti/rss/news?cat=bilim-teknoloji"),
    ],
    "dunya": [
        ("Google News", "https://news.google.com/rss?hl=en-US&gl=US&ceid=US:en"),
        ("WSJ World", "https://feeds.content.dowjones.io/public/rss/RSSWorldNews"),
        ("NPR News", "https://feeds.npr.org/1001/rss.xml"),
    ],
}


def _clean_html(raw: str, max_len: int = 300) -> str:
    if not raw:
        return ""
    text = re.sub(r"<[^>]+>", " ", html.unescape(raw))
    text = " ".join(text.split())
    return text[:max_len] + ("…" if len(text) > max_len else "")


def _parse_date(date_str: str | None) -> datetime:
    if not date_str:
        return datetime.min.replace(tzinfo=timezone.utc)
    try:
        dt = parsedate_to_datetime(date_str)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        try:
            dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except Exception:
            return datetime.min.replace(tzinfo=timezone.utc)


def _fetch_feed(client: httpx.Client, source_name: str, url: str) -> list[dict]:
    items = []
    try:
        resp = client.get(url, follow_redirects=True)
        resp.raise_for_status()
        root = ET.fromstring(resp.content)

        # Standart RSS 2.0 (<item>)
        for node in root.findall(".//item")[:10]:
            title = (node.findtext("title") or "").strip()
            link = (node.findtext("link") or "").strip()
            desc = _clean_html(node.findtext("description") or "")
            pub_raw = node.findtext("pubDate") or ""
            dt = _parse_date(pub_raw)
            if title:
                items.append({
                    "source": source_name,
                    "title": title,
                    "link": link,
                    "summary": desc,
                    "published": dt.strftime("%Y-%m-%d %H:%M UTC") if dt.year > 1 else "",
                    "_ts": dt.timestamp(),
                })

        # Atom beslemeleri (<entry>, örn. The Verge)
        if not items:
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            for node in root.findall(".//atom:entry", ns)[:10]:
                title = (node.findtext("atom:title", default="", namespaces=ns)).strip()
                link_el = node.find("atom:link", ns)
                link = link_el.attrib.get("href", "") if link_el is not None else ""
                summary = _clean_html(
                    node.findtext("atom:summary", default="", namespaces=ns)
                    or node.findtext("atom:content", default="", namespaces=ns)
                )
                pub_raw = (
                    node.findtext("atom:published", default="", namespaces=ns)
                    or node.findtext("atom:updated", default="", namespaces=ns)
                )
                dt = _parse_date(pub_raw)
                if title:
                    items.append({
                        "source": source_name,
                        "title": title,
                        "link": link,
                        "summary": summary,
                        "published": dt.strftime("%Y-%m-%d %H:%M UTC") if dt.year > 1 else "",
                        "_ts": dt.timestamp(),
                    })
    except Exception:
        pass
    return items


def get_latest_news(category: str = "tumu", limit: int = 8) -> dict:
    """Seçilen kategorideki RSS beslemelerinden en güncel haberleri tarih sırasına göre getirir."""
    cat = category.lower().strip()
    if cat in ("tumu", "hepsi", "all", ""):
        selected = [feed for feeds in RSS_FEEDS.values() for feed in feeds]
    elif cat in RSS_FEEDS:
        selected = RSS_FEEDS[cat]
    else:
        return {"ok": False, "error": f"Geçersiz kategori: {category}. Seçenekler: finans, teknoloji, dunya, tumu."}

    all_items = []
    headers = {"User-Agent": "Mozilla/5.0 (compatible; RootAssistant/1.0)"}
    with httpx.Client(timeout=8.0, headers=headers) as client:
        for name, url in selected:
            all_items.extend(_fetch_feed(client, name, url))

    # Tarihe göre en yeniden en eskiye sırala
    all_items.sort(key=lambda x: x["_ts"], reverse=True)
    top_items = all_items[:max(1, min(limit, 15))]
    for item in top_items:
        item.pop("_ts", None)

    return {
        "ok": True,
        "category": cat,
        "count": len(top_items),
        "news": top_items,
    }


def search_news(query: str, limit: int = 8) -> dict:
    """Google News RSS üzerinden herhangi bir konuda (ör. 'İran', 'Fed', 'BIST') güncel haber arar."""
    q = (query or "").strip()
    if not q:
        return {"ok": False, "error": "Arama kelimesi boş olamaz."}

    encoded_q = quote_plus(q)
    url = f"https://news.google.com/rss/search?q={encoded_q}&hl=tr&gl=TR&ceid=TR:tr"

    headers = {"User-Agent": "Mozilla/5.0 (compatible; RootAssistant/1.0)"}
    with httpx.Client(timeout=8.0, headers=headers) as client:
        items = _fetch_feed(client, "Google News", url)

    items.sort(key=lambda x: x["_ts"], reverse=True)
    top_items = items[:max(1, min(limit, 15))]
    for item in top_items:
        item.pop("_ts", None)

    return {
        "ok": True,
        "query": q,
        "count": len(top_items),
        "news": top_items,
    }
