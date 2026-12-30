"""Rule-based job categories from job titles.

Author: Srishti Sharma

Titles are normalised (normalise_title) and matched against an ordered keyword
dictionary. The main rules are checked from top to bottom and the FIRST matching
category wins, so more specific groups (for example video or design work) come
before broad ones (for example marketing). If no main rule matches, a second tier of
generic fallback words is tried in the same way. Titles that match nothing are
labelled "Other".

The dictionary is a transparent baseline. NB02 S2 compares it with data-driven
clusters; any change to the rules is made here so every consumer stays in sync.
"""

import re

import pandas as pd

OTHER = "Other"

# Ordered: first match wins. Each pattern is matched on the normalised title
# (lower case, ASCII, punctuation removed except + # . inside tokens).
CATEGORY_RULES = [
    ("Video, Audio & Animation", [
        r"video", r"videos", r"videographer", r"youtube", r"tiktok", r"reels?", r"shorts",
        r"animation", r"animator", r"animated", r"motion graphics?", r"after effects", r"premiere",
        r"capcut", r"davinci", r"voice ?over", r"voice actor", r"voice artist", r"narrator",
        r"narration", r"podcast", r"audio", r"sound", r"music", r"mixing", r"mastering", r"ugc",
        r"thumbnails?", r"explainer",
    ]),
    ("Writing & Translation", [
        r"writer", r"writers", r"writing", r"copywriter", r"copywriting", r"copy ?writ\w*",
        r"ghostwriter", r"ghostwriting", r"scriptwriter", r"screenwrit\w*", r"screenplay",
        r"blog posts?", r"blog articles?", r"blog content",
        r"article", r"articles", r"proofread\w*", r"transcri\w*", r"translat\w*", r"interpreter",
        r"resume", r"cv", r"cover letter", r"ebook", r"e book", r"novel", r"newsletter", r"wikipedia",
    ]),
    ("Data, AI & Analytics", [
        r"ai", r"artificial intelligence", r"machine learning", r"ml", r"deep learning", r"llm",
        r"llms", r"gpt", r"chatgpt", r"openai", r"chatbot", r"nlp", r"computer vision",
        r"data scien\w*", r"data analy\w*", r"data engineer\w*", r"data mining", r"analyst",
        r"power ?bi", r"tableau", r"looker", r"statistic\w*", r"scrap\w*", r"data visuali\w*",
        r"big data",
    ]),
    ("Design & Creative", [
        r"logo", r"logos", r"graphic", r"graphics", r"(?<!web )(?<!website )designers?",
        r"illustrat\w*", r"ui", r"ux",
        r"figma", r"canva", r"photoshop", r"branding", r"brand identity", r"banner", r"flyer",
        r"poster", r"packaging", r"label design", r"t ?shirt", r"merch", r"mockup", r"infographic",
        r"presentation", r"pitch deck", r"powerpoint", r"slides", r"3d", r"render\w*", r"blender",
        r"character design", r"artist", r"art", r"drawing", r"photo", r"photos", r"photographer",
        r"photography", r"image", r"images", r"retouch\w*", r"interior design", r"nft",
    ]),
    ("Web Development", [
        r"website", r"websites", r"web", r"webpage", r"landing page", r"wordpress", r"wp", r"shopify",
        r"webflow", r"wix", r"squarespace", r"elementor", r"woocommerce", r"html", r"css",
        r"front ?end", r"frontend", r"back ?end", r"backend", r"full ?stack", r"fullstack", r"react",
        r"next.js", r"nextjs", r"vue", r"vue.js", r"angular", r"node", r"node.js", r"nodejs", r"php",
        r"laravel", r"django", r"javascript", r"typescript", r"site", r"bubble", r"framer",
        r"ghl", r"gohighlevel", r"go high level", r"clickfunnels", r"funnel",
    ]),
    ("Software & Mobile Development", [
        r"app", r"apps", r"application", r"mobile", r"ios", r"android", r"flutter", r"react native",
        r"swift", r"kotlin", r"software", r"developer", r"developers",
        r"(?<!business )development", r"programmer", r"programming", r"coder", r"coding", r"code",
        r"python", r"java", r"c\+\+", r"c#", r".net",
        r"golang", r"rust", r"api", r"apis", r"integration", r"plugin", r"extension", r"bot", r"bots",
        r"game", r"games", r"unity", r"unreal", r"roblox", r"blockchain", r"smart contracts?",
        r"solidity", r"web3", r"devops", r"aws", r"azure", r"gcp", r"cloud", r"docker", r"kubernetes",
        r"linux", r"server", r"database", r"sql", r"mysql", r"postgres\w*", r"firebase", r"supabase",
        r"cyber ?security", r"security", r"penetration", r"network", r"it support", r"automation",
        r"zapier", r"make.com", r"integromat", r"n8n", r"engineer", r"qa", r"tester", r"testing",
        r"salesforce", r"hubspot", r"crm", r"play console", r"app store",
    ]),
    ("Admin & Customer Support", [
        r"virtual assistants?", r"virtual assistance", r"va", r"assistant", r"assistants", r"admin",
        r"administrative", r"administrator", r"data entry", r"customer service", r"customer support",
        r"customer success", r"support", r"chat support", r"call center", r"receptionist",
        r"secretary", r"executive assistance", r"project manager", r"project management",
        r"operations", r"coordinator", r"recruit\w*", r"hr", r"human resources", r"research",
        r"researcher", r"typing", r"pdf", r"word document",
    ]),
    ("Sales & Lead Generation", [
        r"sales", r"salesperson", r"lead", r"leads", r"lead generation", r"appointment setter",
        r"appointment setting", r"setter", r"cold call\w*", r"cold email\w*", r"caller", r"callers",
        r"telemarket\w*", r"closer", r"closers", r"business development", r"b2b", r"outreach",
        r"prospect\w*", r"representative", r"rep", r"account executive", r"bdr", r"sdr",
        r"commission", r"agent", r"agents", r"broker",
    ]),
    ("Digital Marketing", [
        r"marketing", r"marketer", r"seo", r"search engine optimi\w*", r"sem", r"ppc", r"cro",
        r"ads", r"ad", r"advertising", r"media buyer", r"social media", r"instagram", r"facebook",
        r"linkedin", r"pinterest", r"twitter", r"influencer", r"email", r"klaviyo", r"activecampaign",
        r"mailchimp", r"campaign", r"campaigns", r"google ads", r"gtm", r"tag manager", r"meta",
        r"growth", r"brand", r"content creator", r"content", r"community manager", r"amazon",
        r"ecommerce", r"e commerce", r"etsy", r"ebay", r"dropshipping", r"listing", r"listings",
        r"backlinks?", r"traffic", r"promotion", r"pr", r"public relations",
    ]),
    ("Finance, Accounting & Legal", [
        r"accountant", r"accounting", r"bookkeep\w*", r"quickbooks", r"xero", r"tax", r"taxes",
        r"cpa", r"financial", r"finance", r"payroll", r"invoice", r"invoicing", r"audit\w*",
        r"legal", r"lawyer", r"attorney", r"paralegal", r"contract", r"contracts", r"trademark",
        r"patent", r"compliance", r"business plan", r"valuation", r"investment", r"investor",
        r"fundraising", r"grant", r"real estate", r"mortgage", r"insurance",
    ]),
]

# Second tier: generic words that only decide the category when no rule above matched.
FALLBACK_RULES = [
    ("Design & Creative", [
        r"design", r"designs", r"cover", r"brochure", r"business cards?", r"cad", r"autocad",
        r"revit", r"sketchup", r"drafting", r"drafter", r"architect\w*", r"floor plans?",
        r"sketch\w*", r"stickers?",
    ]),
    ("Video, Audio & Animation", [r"voice", r"recording", r"singer", r"vocals?", r"film\w*"]),
    ("Writing & Translation", [
        r"edit", r"editor", r"editing", r"book", r"script", r"scripts", r"blog", r"blogs", r"copy",
    ]),
    ("Data, AI & Analytics", [
        r"analytics", r"dashboards?", r"excel", r"spreadsheets?", r"google sheets?", r"data", r"datasets?",
    ]),
    ("Admin & Customer Support", [
        r"assistance", r"manager", r"management", r"chatter", r"moderator", r"tasks?", r"helper",
    ]),
    ("Sales & Lead Generation", [r"acquisition", r"client", r"clients", r"partnership", r"affiliate"]),
    ("Digital Marketing", [r"reviews?", r"store", r"shop", r"product", r"products", r"marketplace"]),
    ("Finance, Accounting & Legal", [r"credit", r"bank\w*", r"trading", r"forex", r"stock"]),
    ("Software & Mobile Development", [r"hacker", r"hacking", r"it", r"tech", r"technical", r"system"]),
]


def normalise_title(series):
    """Lower case, accents removed (ASCII), punctuation replaced by spaces, single spaces.

    '+', '#' and '.' are kept inside tokens so that 'c++', 'c#', 'node.js' and '.net'
    survive. Titles written only in non-Latin scripts become empty strings.
    """
    text = series.astype("string").str.normalize("NFKD")
    text = text.str.encode("ascii", errors="ignore").str.decode("ascii").astype("string")
    text = text.str.lower().str.replace(r"['’]", "", regex=True)
    text = text.str.replace(r"[^a-z0-9+#.\s]", " ", regex=True)
    text = text.str.replace(r"(?<![a-z0-9])\.(?!net\b)|\.(?![a-z0-9])", " ", regex=True)
    return text.str.replace(r"\s+", " ", regex=True).str.strip().fillna("")


def compile_rules(rules=CATEGORY_RULES):
    """One compiled regex per category; each keyword must match as a whole word or phrase."""
    compiled = []
    for category, patterns in rules:
        alternation = "|".join(f"(?:{p})" for p in patterns)
        compiled.append((category, re.compile(rf"(?<![a-z0-9])(?:{alternation})(?![a-z0-9+#])")))
    return compiled


CATEGORY_NAMES = [category for category, _ in CATEGORY_RULES]
CATEGORY_ORDER = CATEGORY_NAMES + [OTHER]
_COMPILED = compile_rules() + compile_rules(FALLBACK_RULES)


def assign_category(title_norm, compiled=None):
    """Category of one normalised title and the keyword that matched.

    The main rules are tried first, then the fallback rules; the first match wins.
    """
    for category, pattern in compiled or _COMPILED:
        match = pattern.search(title_norm)
        if match:
            return category, match.group(0)
    return OTHER, ""


def categorise(title_norm):
    """Vectorised category assignment for a Series of normalised titles.

    Returns a DataFrame with 'category' (categorical, in CATEGORY_ORDER) and 'category_keyword'
    (the keyword that triggered the match, empty for Other).
    """
    unique_titles = pd.Series(title_norm.unique())
    assigned = unique_titles.map(assign_category)
    lookup = pd.DataFrame(assigned.tolist(), index=unique_titles, columns=["category", "category_keyword"])
    out = lookup.reindex(title_norm.values)
    out.index = title_norm.index
    out["category"] = pd.Categorical(out["category"], categories=CATEGORY_ORDER, ordered=False)
    return out


def match_all(title_norm, compiled=None):
    """Boolean DataFrame: does each title match each category's main keywords (ignoring order)?"""
    compiled = compiled or compile_rules()
    return pd.DataFrame(
        {category: title_norm.str.contains(pattern, regex=True) for category, pattern in compiled},
        index=title_norm.index,
    )
