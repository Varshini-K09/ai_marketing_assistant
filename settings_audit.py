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