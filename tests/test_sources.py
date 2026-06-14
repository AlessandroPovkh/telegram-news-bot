from telegram_news_bot.models import CandidateKind, SourceDefinition
from telegram_news_bot.sources import parse_rss_candidates


def test_parse_rss_candidates_extracts_release_fields():
    xml = """<?xml version="1.0"?>
    <rss><channel><item>
      <title>Signal Noir - Rift Pressure</title>
      <link>https://example.com/release</link>
      <description>Dark IDM pressure from a new release.</description>
      <pubDate>Sun, 14 Jun 2026 12:00:00 +0000</pubDate>
    </item></channel></rss>"""
    source = SourceDefinition(
        id="bandcamp-dark",
        type="rss",
        url="https://example.com/feed.xml",
        kind=CandidateKind.RELEASE,
        tags=["idm"],
    )

    candidates = parse_rss_candidates(xml, source)

    assert candidates[0].title == "Signal Noir - Rift Pressure"
    assert candidates[0].primary_url == "https://example.com/release"
    assert candidates[0].kind == CandidateKind.RELEASE
