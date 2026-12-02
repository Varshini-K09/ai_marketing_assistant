# tests/test_parser.py
from crawler.parser import parse_page

URL = "https://example.com/page"


def parse(html: str):
    return parse_page(URL, html.encode("utf-8"))


def test_title_and_meta_are_extracted_with_lengths():
    p = parse('<html><head><title>Hello World</title>'
              '<meta name="description" content="A short description"></head></html>')
    assert p.title == "Hello World" and p.title_length == 11
    assert p.meta_description == "A short description" and p.meta_length == 19


def test_missing_title_and_meta_are_none():
    p = parse("<html><head></head><body>hi</body></html>")
    assert p.title is None and p.title_length == 0
    assert p.meta_description is None and p.meta_length == 0


def test_empty_or_whitespace_title_counts_as_missing():
    assert parse("<html><head><title>   \n  </title></head></html>").title is None


def test_whitespace_collapsed_and_entities_decoded():
    p = parse("<html><head><title>  Tom &amp;\n   Jerry  </title></head></html>")
    assert p.title == "Tom & Jerry"


def test_length_counts_characters_not_bytes():
    p = parse("<html><head><title>Café ☕</title></head></html>")
    assert p.title_length == 6                      # 6 characters (more than 6 bytes in UTF-8)


def test_meta_name_is_case_insensitive_and_first_wins():
    p = parse('<html><head><meta name="Description" content="first">'
              '<meta name="description" content="second"></head></html>')
    assert p.meta_description == "first"


def test_multiple_titles_are_counted():
    assert parse("<html><head><title>A</title><title>B</title></head></html>").title_count == 2


def test_heading_levels_and_h1_count():
    p = parse("<body><h1>A</h1><h2>B</h2><h4>C</h4><h1>D</h1></body>")
    assert p.heading_levels == [1, 2, 4, 1] and p.h1_count == 2


def test_links_are_normalised_deduplicated_and_filtered():
    p = parse('<body><a href="/about">a</a><a href="/about#team">b</a>'
              '<a href="mailto:x@y.com">c</a><a href="javascript:void(0)">d</a>'
              '<a href="https://other.com/x?utm_source=z">e</a></body>')
    assert p.links == ["https://example.com/about", "https://other.com/x"]


def test_jsonld_types_including_graph_and_list_forms():
    p = parse('<head>'
              '<script type="application/ld+json">{"@type": "Organization"}</script>'
              '<script type="application/ld+json">{"@graph": [{"@type": "Product"}, {"@type": ["FAQPage", "WebPage"]}]}</script>'
              '</head>')
    assert p.jsonld_types == ["Organization", "Product", "FAQPage", "WebPage"]
    assert p.jsonld_invalid == 0


def test_invalid_jsonld_is_counted_not_fatal():
    p = parse('<head><script type="application/ld+json">{ not json </script></head>')
    assert p.jsonld_invalid == 1 and p.jsonld_types == []


def test_noindex_detected():
    assert parse('<head><meta name="robots" content="noindex, follow"></head>').noindex is True


def test_js_shell_page_has_scripts_but_little_text():
    p = parse('<body><div id="root"></div><script src="a.js"></script><script src="b.js"></script></body>')
    assert p.script_count == 2 and p.text_length == 0