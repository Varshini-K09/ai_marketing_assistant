from urllib.robotparser import RobotFileParser

from crawler.parser import PageData
from crawler.robots import RobotsInfo
from seo_analyzer.ai_access import analyze_ai_access

ROOT = "https://example.com/"


def robots(text: str, found=True) -> RobotsInfo:
    p = RobotFileParser()
    p.parse(text.splitlines())
    return RobotsInfo(url=ROOT + "robots.txt", parser=p, found=found)


def page(text=1000, scripts=0, url=ROOT):
    return PageData(url=url, text_length=text, script_count=scripts)


def test_open_robots_and_readable_pages_score_100():
    r = analyze_ai_access([page()], robots("User-agent: *\nAllow: /"), ROOT)
    assert r["score"] == 100 and r["bots_blocked"] == []


def test_blocking_one_ai_bot_is_reported():
    r = analyze_ai_access([page()], robots("User-agent: GPTBot\nDisallow: /"), ROOT)
    assert r["bots_blocked"] == ["GPTBot"] and r["score"] < 100


def test_blocking_everyone_blocks_every_ai_bot():
    r = analyze_ai_access([page()], robots("User-agent: *\nDisallow: /"), ROOT)
    assert len(r["bots_blocked"]) == 6


def test_js_built_page_is_flagged_and_lowers_score():
    r = analyze_ai_access([page(text=50, scripts=10)], robots(""), ROOT)
    assert r["js_dependent_pages"] == [ROOT] and r["score"] == 70


def test_short_page_with_few_scripts_is_not_flagged():
    assert analyze_ai_access([page(text=50, scripts=1)], robots(""), ROOT)["js_dependent_pages"] == []


def test_no_robots_file_means_everything_allowed():
    r = analyze_ai_access([page()], robots("", found=False), ROOT)
    assert r["score"] == 100 and r["robots_txt_found"] is False


def test_missing_robots_info_gives_no_score_instead_of_crashing():
    assert analyze_ai_access([page()], None, ROOT)["score"] is None