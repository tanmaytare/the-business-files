from __future__ import annotations

import json
import re
from typing import Any

import requests

import config
from src.storage import next_niche_category, slugify, used_slugs, used_titles

# Fact-based curated Hinglish documentary story bank.
# Used automatically when GEMINI_API_KEY is not configured, ensuring zero-setup testability.
CURATED_STORIES: list[dict[str, Any]] = [
    {
        "title": "How Zerodha Built a Profit Empire with Zero Funding",
        "slug": "zerodha-zero-funding-empire",
        "category": "Indian Startups",
        "hook": "Jab India ke har startup ne investors ke billions jalaye, ek company ne zero funding lekar hazaron crore ka profit banaya.",
        "scenes": [
            {
                "headline": "ZERO FUNDING. MASSIVE PROFIT.",
                "sublabel": "FILE 001 // HOOK",
                "stat": "₹0 VC",
                "visual_query": "stock market trading screen dark office",
                "narration": "Jab India ke har startup ne investors ke billions jalaye, ek company ne zero funding lekar hazaron crore ka profit banaya.",
            },
            {
                "headline": "THE 2010 PROBLEM",
                "sublabel": "LEGACY BROKERS",
                "stat": "2010",
                "visual_query": "mumbai financial district skyline",
                "narration": "Saal 2010 mein stock market trading mehangi thi. Traditional brokers har trade par heavy percentage charge karte the.",
            },
            {
                "headline": "FLAT ₹20 DISRUPTION",
                "sublabel": "SIMPLE PRICING",
                "stat": "₹20",
                "visual_query": "indian rupee finance trading graph",
                "narration": "Tab Nithin aur Nikhil Kamath ne Zerodha launch kiya. Na fancy ads, na big offices. Bas ek simple promise: flat bees rupaye per order.",
            },
            {
                "headline": "WORD OF MOUTH ENGINE",
                "sublabel": "ZERO AD SPEND",
                "stat": "0 ADS",
                "visual_query": "laptop coding modern minimal desk",
                "narration": "Unke competitors TV aur cricket ads par karodon phoonk rahe the. Zerodha ne woh paisa clean tech aur traders ke trust par lagaya.",
            },
            {
                "headline": "THE KITE BREAKTHROUGH",
                "sublabel": "PRODUCT FIRST",
                "stat": "1 CR+",
                "visual_query": "smartphone finance app analytics dark",
                "narration": "2015 mein unhone Kite launch kiya—super fast, clean, aur beginner-friendly app. Dekhte hi dekhte croreon Indians stock market mein aa gaye.",
            },
            {
                "headline": "PROFIT WITHOUT INVESTORS",
                "sublabel": "RARE STARTUP MODEL",
                "stat": "₹4,700 CR",
                "visual_query": "corporate skyscraper night lights gold",
                "narration": "FY24 tak Zerodha ka net profit chaar hazaar saat sau crore se zyada tha—bina ek bhi dollar external funding ke.",
            },
            {
                "headline": "THE LESSON",
                "sublabel": "THE BUSINESS FILES",
                "stat": "100%",
                "visual_query": "minimal luxury chess board dark",
                "narration": "Lesson simple hai: loud marketing hype laati hai, lekin asli product profit banata hai. Follow The Business Files for daily stories.",
            },
        ],
        "caption": "Zero VC funding. Zero celebrity ads. Phir bhi India ke sabse profitable startups mein se ek. Zerodha ne jo strategy use ki, woh har founder ko seekhni chahiye.",
        "hashtags": [
            "#TheBusinessFiles",
            "#Zerodha",
            "#IndianStartups",
            "#NithinKamath",
            "#BusinessStory",
            "#Hinglish",
            "#StockMarketIndia",
            "#FinanceReels",
        ],
        "sources": [
            "Zerodha founded in 2010 by Nithin and Nikhil Kamath in Bengaluru (bootstrapped).",
            "FY24 reported net profit ~₹4,700 crore (Zerodha public filings / FY24 reports).",
            "Flat ₹20 per order pricing for intraday & F&O; Kite platform launched in 2015.",
        ],
    },
    {
        "title": "How D-Mart Secretly Beats Every Online Grocery Giant",
        "slug": "dmart-secret-retail-model",
        "category": "Company Secrets",
        "hook": "Blinkit aur BigBasket losses mein hain, par D-Mart har saal profit chapta hai. Unka secret delivery nahi, real estate hai.",
        "scenes": [
            {
                "headline": "SILENT RETAIL GIANT",
                "sublabel": "FILE 002 // HOOK",
                "stat": "100% PROFIT",
                "visual_query": "supermarket aisle shopping cart dark",
                "narration": "Blinkit aur BigBasket losses mein hain, par D-Mart har saal profit chapta hai. Unka secret delivery nahi, real estate hai.",
            },
            {
                "headline": "THE 2002 BEGINNING",
                "sublabel": "RADHAKISHAN DAMANI",
                "stat": "2002",
                "visual_query": "mumbai city street building evening",
                "narration": "2002 mein investor Radhakishan Damani ne Mumbai mein pehla D-Mart store khola. Unka focus tha: Every Day Low Price.",
            },
            {
                "headline": "OWN, DON'T RENT",
                "sublabel": "THE REAL SECRET",
                "stat": "₹0 RENT",
                "visual_query": "commercial real estate building architecture",
                "narration": "Baki retailers mehenge malls rent par lete hain. D-Mart zameen aur buildings khud kharidta hai—zero rent ka matlab permanent high margins.",
            },
            {
                "headline": "FASTEST SUPPLIER PAY",
                "sublabel": "BARGAINING POWER",
                "stat": "7 DAYS",
                "visual_query": "warehouse logistics boxes pallets",
                "narration": "Dusre supermarkets suppliers ko 60 din baad paisa dete hain. D-Mart sirf ek hafte mein payment karke sabse saste wholesale rates lock kar leta hai.",
            },
            {
                "headline": "NO-FRILLS STORES",
                "sublabel": "EFFICIENCY FIRST",
                "stat": "360+ STORES",
                "visual_query": "grocery shelf products neatly arranged",
                "narration": "Na fancy lighting, na unnecessary staff. Isliye sasta samaan dekh kar customers khud baar-baar wapas aate hain.",
            },
            {
                "headline": "COMPOUNDING EMPIRE",
                "sublabel": "SILENT BILLIONAIRE",
                "stat": "₹2,500 CR+",
                "visual_query": "financial growth chart upward gold",
                "narration": "Aaj D-Mart 360 se zyada stores aur dhai hazaar crore se zyada annual profit ke saath India ka retail powerhouse hai.",
            },
            {
                "headline": "THE LESSON",
                "sublabel": "THE BUSINESS FILES",
                "stat": "STAY LOW",
                "visual_query": "dark modern skyscraper dusk",
                "narration": "D-Mart ne sikhaya ki boring fundamentals hamesha flashy discounts ko hara dete hain. Follow The Business Files for daily business secrets.",
            },
        ],
        "caption": "Jab sabhi grocery startups discounts par paisa jala rahe the, Radhakishan Damani ne silently India ka sabse profitable retail model bana diya. Yahan hai D-Mart ka asli secret.",
        "hashtags": [
            "#TheBusinessFiles",
            "#DMart",
            "#RadhakishanDamani",
            "#BusinessSecrets",
            "#RetailIndia",
            "#IndianBillionaires",
            "#Hinglish",
        ],
        "sources": [
            "Avenue Supermarts (D-Mart) opened its first store in Powai, Mumbai in 2002.",
            "Ownership-led store model avoids high recurring lease rentals.",
            "FY24 profit exceeded ₹2,500 crore across 360+ stores (public filings).",
        ],
    },
    {
        "title": "Why Maggi Came Back Stronger After the 2015 Ban",
        "slug": "maggi-2015-ban-comeback",
        "category": "Business Rivalries & Mysteries",
        "hook": "2015 mein India ne 38,000 ton Maggi jala di thi. Har expert bola brand khatam hai—par sirf paanch mahine mein woh phir number one ban gayi.",
        "scenes": [
            {
                "headline": "THE ₹500 CR CRISIS",
                "sublabel": "FILE 003 // HOOK",
                "stat": "38,000 T",
                "visual_query": "instant noodles kitchen steam dark moody",
                "narration": "2015 mein India ne 38,000 ton Maggi jala di thi. Har expert bola brand khatam hai—par sirf paanch mahine mein woh phir number one ban gayi.",
            },
            {
                "headline": "THE 2015 BAN",
                "sublabel": "OVERNIGHT COLLAPSE",
                "stat": "80% → 0%",
                "visual_query": "empty supermarket shelf dark",
                "narration": "Lead content aur MSG ke allegations ke baad Nestlé ko market se saara stock recall karna pada. 80 percent market share overnight zero ho gaya.",
            },
            {
                "headline": "SILENCE VS TRANSPARENCY",
                "sublabel": "CRISIS PLAYBOOK",
                "stat": "₹500 CR",
                "visual_query": "press conference microphone dark",
                "narration": "Naye CEO Suresh Narayanan ne ladne ke bajaye silence toda. Unhone labs ke saath openly cooperate kiya aur public se honest communication rakhi.",
            },
            {
                "headline": "EMOTIONAL CAMPAIGN",
                "sublabel": "NOSTALGIA STRATEGY",
                "stat": "#WeMissYou",
                "visual_query": "social media phone glow night",
                "narration": "Jab Maggi gayab thi, Nestlé ne product nahi, nostalgia becha. #WeMissYouToo campaign ne logon ki hostel aur bachpan ki yaadein jaga di.",
            },
            {
                "headline": "THE SNAPDEAL RETURN",
                "sublabel": "FIVE-MINUTE SELLOUT",
                "stat": "5 MIN",
                "visual_query": "online delivery package box",
                "narration": "November 2015 mein jab court clearance mili, Snapdeal par 60,000 Maggi welcome kits sirf paanch minute mein sold out ho gayin.",
            },
            {
                "headline": "BACK ON TOP",
                "sublabel": "FASTEST COMEBACK",
                "stat": "60%+",
                "visual_query": "grocery aisle colorful bright",
                "narration": "Sirf ek saal ke andar Maggi phir se 60 percent market share ke saath India ki favourite noodles ban chuki thi.",
            },
            {
                "headline": "THE LESSON",
                "sublabel": "THE BUSINESS FILES",
                "stat": "TRUST",
                "visual_query": "golden light dark horizon minimal",
                "narration": "Asli brands factories mein nahi, customers ke dil mein bante hain. Follow The Business Files for more unbelievable comebacks.",
            },
        ],
        "caption": "2015 ka ₹500 crore Maggi crisis India ke business history ka sabse bada comeback tha. Dekho Nestlé ne trust wapas kaise jeeta.",
        "hashtags": [
            "#TheBusinessFiles",
            "#Maggi",
            "#NestleIndia",
            "#BusinessComeback",
            "#MarketingStrategy",
            "#CaseStudy",
            "#Hinglish",
        ],
        "sources": [
            "In 2015, Nestlé India destroyed ~38,000 tonnes of Maggi noodles during the recall.",
            "Suresh Narayanan took charge as MD in August 2015; Bombay HC cleared re-testing.",
            "60,000 welcome kits sold out within ~5 minutes on Snapdeal upon relaunch in Nov 2015.",
        ],
    },
    {
        "title": "Why Rolex Secretly Restricts Its Own Supply",
        "slug": "rolex-artificial-scarcity-secret",
        "category": "Billionaire Stories",
        "hook": "Agar aap aaj lakhon rupaye lekar Rolex ke showroom jao, toh woh aapko ghadi bechne se mana kar denge. Yeh mistake nahi, genius business trap hai.",
        "scenes": [
            {
                "headline": "MONEY CAN'T BUY ONE",
                "sublabel": "FILE 004 // HOOK",
                "stat": "WAITLIST",
                "visual_query": "luxury mechanical watch dark macro",
                "narration": "Agar aap aaj lakhon rupaye lekar Rolex ke showroom jao, toh woh aapko ghadi bechne se mana kar denge. Yeh mistake nahi, genius business trap hai.",
            },
            {
                "headline": "THE NON-PROFIT TWIST",
                "sublabel": "SWISS STRUCTURE",
                "stat": "1945",
                "visual_query": "geneva switzerland luxury skyline",
                "narration": "Bahut kam log jaante hain ki Rolex ek stock-market company nahi hai. Yeh Hans Wilsdorf Foundation ke under chalti hai—isliye quarterly pressure zero hai.",
            },
            {
                "headline": "ONE MILLION A YEAR",
                "sublabel": "CONTROLLED OUTPUT",
                "stat": "1M / YR",
                "visual_query": "watchmaker precision gears macro",
                "narration": "Rolex har saal sirf lagbhag das lakh watches banata hai. Demand isse kahin zyada hai, phir bhi company supply nahi badhati.",
            },
            {
                "headline": "THE WAITLIST PSYCHOLOGY",
                "sublabel": "DESIRE ENGINE",
                "stat": "3X VALUE",
                "visual_query": "luxury boutique store interior dark",
                "narration": "Jab cheez aasaani se nahi milti, uski value explode hoti hai. Steel Daytona jaisi watches resale market mein double se zyada price par bikti hain.",
            },
            {
                "headline": "BRAND OVER VOLUME",
                "sublabel": "₹85,000 CR+ REVENUE",
                "stat": "$10B+",
                "visual_query": "gold clock luxury minimal black",
                "narration": "Morgan Stanley ke estimate ke mutabik Rolex ka annual revenue das billion dollar se upar hai—aur yeh sab sirf exclusivity bech kar.",
            },
            {
                "headline": "THE LESSON",
                "sublabel": "THE BUSINESS FILES",
                "stat": "SCARCITY",
                "visual_query": "chess king gold dark studio",
                "narration": "Cheap brands volume chase karte hain, legendary brands desire create karte hain. Follow The Business Files for daily luxury secrets.",
            },
        ],
        "caption": "Showroom mein watch khali hoti hai, par sales staff kehte hain 'For Exhibition Only'. Janiye Rolex ki scarcity game ka asli math.",
        "hashtags": [
            "#TheBusinessFiles",
            "#Rolex",
            "#LuxuryBusiness",
            "#BillionaireMindset",
            "#MarketingPsychology",
            "#CompanySecrets",
            "#Hinglish",
        ],
        "sources": [
            "Rolex is owned by the Hans Wilsdorf Foundation (Switzerland, established 1945).",
            "Annual production estimated around ~1–1.2 million watches; Morgan Stanley estimated ~$10B+ revenue.",
        ],
    },
    {
        "title": "How Credit Card Companies Make Billions From Your Points",
        "slug": "credit-card-rewards-secret",
        "category": "Money & Finance",
        "hook": "Credit cards aapko free cashback aur airport lounge kyun dete hain? Kyunki is game ka sabse mehenga bill aap nahi, koi aur bhar raha hota hai.",
        "scenes": [
            {
                "headline": "NOTHING IS TRULY FREE",
                "sublabel": "FILE 005 // HOOK",
                "stat": "FREE LOUNGE?",
                "visual_query": "black credit card dark luxury",
                "narration": "Credit cards aapko free cashback aur airport lounge kyun dete hain? Kyunki is game ka sabse mehenga bill aap nahi, koi aur bhar raha hota hai.",
            },
            {
                "headline": "THE HIDDEN SWIPE FEE",
                "sublabel": "MERCHANT DISCOUNT",
                "stat": "1.5–2.5%",
                "visual_query": "payment terminal card tap store",
                "narration": "Jab bhi aap card swipe karte ho, dukandaar ko 1.5 se 2.5 percent fee banks aur Visa-Mastercard ko deni padti hai.",
            },
            {
                "headline": "THE 40% INTEREST TRAP",
                "sublabel": "REVOLVING DEBT",
                "stat": "36–42% APR",
                "visual_query": "calculator money finance desk dark",
                "narration": "Jo log sirf minimum due bharte hain, unse banks har saal 36 se 42 percent tak ka heavy interest vasoolte hain.",
            },
            {
                "headline": "TWO TYPES OF USERS",
                "sublabel": "REVOLVERS VS TRANSACTORS",
                "stat": "THE SPLIT",
                "visual_query": "city skyline split night lights",
                "narration": "Finance world mein jo bill time par bharte hain woh transactors hain—aur jo late fees aur interest dete hain, woh free rewards ko fund karte hain.",
            },
            {
                "headline": "BIGGER SPENDING HABIT",
                "sublabel": "BEHAVIORAL PSYCHOLOGY",
                "stat": "+18% SPEND",
                "visual_query": "shopping bags neon city night",
                "narration": "Studies batati hain ki cash ke bajaye card se payment karte waqt dimaag kam pain feel karta hai—isliye hum naturally zyada kharch karte hain.",
            },
            {
                "headline": "PLAY IT SMART",
                "sublabel": "THE BUSINESS FILES",
                "stat": "AUTO-PAY",
                "visual_query": "minimal dark vault gold",
                "narration": "Rule simple hai: rewards lo, par hamesha total bill due pay karo. Follow The Business Files for smarter money stories.",
            },
        ],
        "caption": "Free lounge, 5% cashback, aur reward points ke peeche banks ka asli profit engine kya hai? Simple Hinglish breakdown.",
        "hashtags": [
            "#TheBusinessFiles",
            "#MoneyAndFinance",
            "#CreditCards",
            "#PersonalFinanceIndia",
            "#BankingSecrets",
            "#Hinglish",
        ],
        "sources": [
            "Credit card revenue combines merchant interchange/MDR fees, annual fees, and revolving interest.",
            "Indian credit card revolving APR typically ranges around 36%–42% p.a.",
        ],
    },
    {
        "title": "The Real Story Behind India's ₹1 Lakh Crore Titan Empire",
        "slug": "titan-tanishq-comeback-story",
        "category": "Business Success Stories",
        "hook": "1980s mein jab HMT har ghar ki ghadi thi, ek joint venture ne watch industry ko tod diya—aur phir jewelry se poora India jeet liya.",
        "scenes": [
            {
                "headline": "DISRUPTING A MONOPOLY",
                "sublabel": "FILE 006 // HOOK",
                "stat": "₹3 LAKH CR+",
                "visual_query": "luxury watch jewelry showcase dark",
                "narration": "1980s mein jab HMT har ghar ki ghadi thi, ek joint venture ne watch industry ko tod diya—aur phir jewelry se poora India jeet liya.",
            },
            {
                "headline": "TATA MEETS TAMIL NADU",
                "sublabel": "1984 BIRTH",
                "stat": "1984",
                "visual_query": "vintage watch mechanical factory",
                "narration": "1984 mein Tata Group aur TIDCO ne milkar Titan shuru kiya. Tab sarkari HMT reliable thi, par boring dikhti thi.",
            },
            {
                "headline": "QUARTZ + DESIGN",
                "sublabel": "THE WINNING BET",
                "stat": "QUARTZ",
                "visual_query": "wristwatch closeup moody light",
                "narration": "Titan ne affordable quartz watches aur stylish ads introduce kiye. Unka signature tune har Indian ke dimaag mein baith gaya.",
            },
            {
                "headline": "THE TANISHQ GAMBLE",
                "sublabel": "NEAR BANKRUPTCY",
                "stat": "1994",
                "visual_query": "gold jewelry indian bridal dark",
                "narration": "1994 mein Titan ne Tanishq launch kiya. Shuruat mein 18-karat European designs flop ho gaye aur company bhaari losses mein chali gayi.",
            },
            {
                "headline": "THE KARATMETER MOVE",
                "sublabel": "TRUST REVOLUTION",
                "stat": "22K PURE",
                "visual_query": "gold bar testing scale dark",
                "narration": "Tab Tanishq ne local jewelers ko hila diya: free Karatmeter launch karke har customer ko unke sone ki asli purity dikhayi.",
            },
            {
                "headline": "HOUSEHOLD POWERHOUSE",
                "sublabel": "TRUST EQUALS SCALE",
                "stat": "NO. 1",
                "visual_query": "golden skyline night lights",
                "narration": "Aaj Titan Sirf ghadi nahi—Tanishq, Fastrack, Eye+ aur CaratLane ke saath India ki sabse valued lifestyle giant hai.",
            },
            {
                "headline": "THE LESSON",
                "sublabel": "THE BUSINESS FILES",
                "stat": "PURE TRUST",
                "visual_query": "minimal luxury black gold",
                "narration": "Jab aap customer ke trust ka dhandha karte ho, tab koi competitor aapko nahi hara sakta. Follow The Business Files.",
            },
        ],
        "caption": "HMT monopoly todne se lekar Tanishq ke Karatmeter revolution tak—Titan ki kahani Indian business ki masterclass hai.",
        "hashtags": [
            "#TheBusinessFiles",
            "#Titan",
            "#Tanishq",
            "#TataGroup",
            "#BusinessSuccess",
            "#IndianBrands",
            "#Hinglish",
        ],
        "sources": [
            "Titan Company founded in 1984 as a joint venture between Tata Group and TIDCO.",
            "Tanishq launched in 1994 and turned around via 22K focus and Karatmeter purity checks.",
        ],
    },
]


def _extract_json_block(raw: str) -> dict[str, Any]:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("Model response did not contain valid JSON.")
    candidate = raw[start : end + 1]
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        # Clean common LLM JSON quirks: trailing commas before } or ] and control chars
        repaired = re.sub(r",\s*([}\]])", r"\1", candidate)
        repaired = repaired.replace("\r\n", "\\n").replace("\t", " ")
        return json.loads(repaired)


def generate_story_with_gemini(category: str, avoid_titles: list[str]) -> dict[str, Any]:
    """Use Gemini REST API to pick a fresh topic, fact-check, and write a Hinglish script."""
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{config.GEMINI_MODEL}:generateContent?key={config.GEMINI_API_KEY}"
    )
    avoid_block = "\n".join(f"- {t}" for t in avoid_titles[-40:]) or "- (none yet)"

    prompt = f"""
You are the lead documentary writer for "The Business Files", a viral Instagram Reels / YouTube Shorts channel.

Pick ONE fascinating, verifiable, fact-based business story in the category: "{category}".
DO NOT repeat or closely overlap with any of these previously covered stories:
{avoid_block}

Requirements:
- Language: Natural, punchy Roman Hinglish (Hindi + English written in English letters, so Indian audiences love reading and listening to it).
- Tone: Cinematic investigative documentary. Strong shocking hook in Scene 1.
- Total narration length: 150 to 175 words (48–56 seconds spoken at brisk documentary pace).
- 6 to 7 scenes (never fewer than 6).
- Every fact/number must be real and broadly verifiable (never fabricate exact numbers).
- Provide clean English `visual_query` terms (3–6 words) for stock photo search.
- Provide concise `headline` (3–5 words uppercase), `sublabel` (2–4 words uppercase), and optional short `stat` (like "₹4,700 CR", "2015", "80% → 0%").

Return STRICT JSON only with this exact shape:
{{
  "title": "Short English documentary title",
  "slug": "kebab-case-unique-slug",
  "category": "{category}",
  "hook": "Exact Scene 1 Hinglish hook line",
  "scenes": [
    {{
      "headline": "SHORT PUNCHY TITLE",
      "sublabel": "CONTEXT TAG",
      "stat": "OPTIONAL STAT",
      "visual_query": "english visual search query",
      "narration": "Roman Hinglish narration for this scene."
    }}
  ],
  "caption": "Engaging Hinglish caption for Reels/Shorts (2 lines max, no hashtags).",
  "hashtags": ["#TheBusinessFiles", "#BusinessStory", "... 5-7 relevant tags"],
  "sources": ["Fact note 1", "Fact note 2"]
}}
""".strip()

    resp = requests.post(
        url,
        json={
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.65,
                "maxOutputTokens": 2048,
                "responseMimeType": "application/json",
            },
        },
        timeout=60,
    )
    resp.raise_for_status()
    data = resp.json()
    text = data["candidates"][0]["content"]["parts"][0]["text"]
    story = _extract_json_block(text)

    # Normalize & validate minimum fields
    story["slug"] = slugify(story.get("slug") or story["title"])
    story.setdefault("category", category)
    story.setdefault("hashtags", ["#TheBusinessFiles", "#BusinessStory", "#Hinglish"])
    story.setdefault("sources", [])
    if not story.get("scenes") or len(story["scenes"]) < 4:
        raise ValueError("Generated story has too few scenes.")
    return story


def select_next_story(force_slug: str | None = None) -> tuple[dict[str, Any], str]:
    """Return (story_dict, source_label) guaranteeing no duplicate slugs."""
    seen = used_slugs()
    avoid_titles = used_titles()
    category = next_niche_category()

    # Optional explicit pick for testing
    if force_slug:
        for item in CURATED_STORIES:
            if item["slug"] == force_slug:
                return dict(item), "curated_forced"

    # Prefer Gemini AI when key is configured (up to 2 attempts for resilience)
    if config.GEMINI_API_KEY:
        last_err: Exception | None = None
        for attempt in range(2):
            try:
                story = generate_story_with_gemini(category, avoid_titles)
                if story["slug"] not in seen:
                    return story, f"gemini:{config.GEMINI_MODEL}"
                avoid_titles = avoid_titles + [story["title"]]
            except Exception as exc:
                last_err = exc
                print(f"[topics] Gemini attempt {attempt + 1} failed: {exc}")
        print(f"[topics] Gemini generation failed ({last_err}); falling back to curated bank.")

    # Curated bank fallback (prefer matching category first, then any unused)
    unused = [s for s in CURATED_STORIES if s["slug"] not in seen]
    if not unused:
        raise RuntimeError(
            "All built-in curated stories have already been generated! "
            "Set GEMINI_API_KEY in .env or GitHub Secrets to generate unlimited new stories."
        )

    preferred = [s for s in unused if s["category"] == category]
    chosen = dict(preferred[0] if preferred else unused[0])
    return chosen, "curated_bank"
