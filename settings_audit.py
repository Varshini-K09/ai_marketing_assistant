TITLE_MIN = 30
TITLE_MAX = 60
META_MIN = 70
META_MAX = 160

DEFAULT_MAX_PAGES = 30
MAX_PAGES_LIMIT = 100       
MAX_DEPTH = 3                
REQUEST_TIMEOUT = 10         
TOTAL_TIME_BUDGET = 90      
MAX_BODY_BYTES = 2_000_000   
CONCURRENCY = 5             
REQUEST_DELAY = 0.2         
USER_AGENT = "MarketingAuditBot/1.0 (SEO audit assignment)"

TRACKING_PARAM_PREFIXES = ("utm_",)
TRACKING_PARAMS = {"gclid", "fbclid"}

WEIGHTS = {
    "title_meta": 25,
    "broken_links": 25,
    "structured_data": 20,
    "headings": 15,
    "ai_crawler_access": 15,
}
assert sum(WEIGHTS.values()) == 100, "Metric weights must add up to 100"

AI_BOTS = ["GPTBot", "OAI-SearchBot", "ClaudeBot", "PerplexityBot", "Google-Extended", "CCBot"]

ROBOT_TOKEN = "MarketingAuditBot"   # the name robots.txt rules are matched against
MAX_CRAWL_DELAY = 5                 # never let a robots.txt Crawl-delay stall us longer than this (seconds)

# --- added: fetcher / link checker ---
MAX_REDIRECTS = 5                  # hops followed before giving up (redirect loop protection)
MAX_LINK_CHECKS = 50               # extra HEAD/GET checks for links the crawl did not fetch
LINK_CHECK_TIME_BUDGET = 30        # seconds for the whole link-check phase

# Results that say "we could not verify this link", NOT "the link is broken"
UNVERIFIED_ERRORS = {"timeout", "connection_error", "blocked_address", "bad_redirect"}
UNVERIFIED_STATUSES = {401, 403, 429}   # login walls, bot blocking, rate limiting

# --- added: metrics 3-5 (chosen metrics) ---
RECOMMENDED_SCHEMA_TYPES = ("Organization", "Product", "BreadcrumbList")   # site-level, searched across all pages
THIN_TEXT_MIN = 200            # visible characters below this ...
THIN_SCRIPT_MIN = 3            # ... on a page with at least this many <script> tags = likely built by JavaScript
AI_ACCESS_BOT_WEIGHT = 0.7     # share of the AI-access score that comes from robots.txt rules; the rest is JS-free content
assert 0 <= AI_ACCESS_BOT_WEIGHT <= 1