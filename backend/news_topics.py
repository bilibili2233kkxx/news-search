"""Assign a primary topic from the English newsletter text."""

import re

TOPICS = {
    "sports": r"olympic\w*|ioc|fifa|world cup|nba|nfl|tennis|football|basketball|athlet\w*|paralympic\w*",
    "health": (
        r"health\w*|cancer\w*|diabet\w*|vaccin\w*|malaria|patients?|drugs?|diseases?|"
        r"syndrome|hospital\w*|therap\w*|medic\w*|clinical|transplant\w*|antibiotic\w*|"
        r"psoriasis|alzheimer\w*|parkinson\w*|polio|fda|weight loss|measles|"
        r"hiv|nih|cholesterol|obesity|spinal cord|assisted dying|sleeping sickness"
    ),
    "environment": (
        r"climate\w*|carbon dioxide|emissions?|warming|fossil fuels?|pollut\w*|"
        r"biodiversity|ecosystem\w*|deforestation|wildfire\w*|drought\w*|"
        r"sea levels?|litter|ozone|ice sheets?|glaciers?|extinct\w*|conservation|"
        r"renewable\w*|wind power|heat pumps?|glyphosate"
    ),
    "business": (
        r"trade\w*|tariff\w*|export\w*|import\w*|stock market|inflation|"
        r"interest rates?|revenue|investment\w*|acqui\w*|merger\w*|"
        r"bank\w*|econom\w*|billion in funding|raises? .{0,12} billion|"
        r"oil prices?|energy crisis|energy triage|ration\w* power|oil reserves?|"
        r"growth target|dow|gold prices?|stake in|port concessions?|rare earth\w*"
    ),
    "technology": (
        r"ai|artificial intelligence|openai|chatgpt|nvidia|cpu\w*|gpu\w*|"
        r"chips?|semiconductor\w*|robots?|routers?|data cent(?:er|re)s?|"
        r"darknet|cyber\w*|software|smartphone\w*|social media|video games?|"
        r"quantum comput\w*|starlink|generative|brain-computer interface|"
        r"gemini|anthropic|iphones?|app stores?|flying cars?|battery technology|"
        r"age verification|autonomous helicopters?|nuclear reactors?"
    ),
    "science": (
        r"scientists?|researchers?|astronom\w*|telescop\w*|antimatter|"
        r"cern|nasa|spacecraft\w*|exoplanet\w*|planets?|asteroid\w*|"
        r"fossils?|spectrometr\w*|molecule\w*|physics|lunar|mars|species|"
        r"dark matter|galax\w*|big bang|james webb|earth's core|great apes|gut bacteria"
    ),
    "politics": (
        r"elections?|elected|electoral|parliament\w*|president\w*|government\w*|congress|"
        r"senate|militar\w*|navy|marines|pentagon|defen[sc]e|"
        r"wars?|airstrike\w*|ceasefire\w*|sanction\w*|treat(?:y|ies)|"
        r"diploma\w*|un general assembly|national assembly|nato|strait of hormuz|"
        r"prime minister\w*|referendum\w*|legislation|deport\w*|"
        r"ruling part(?:y|ies)|security guarantees?|strategic partnership|nuclear deal|"
        r"revolutionary guard|naval forces|submarines?|invasion|unrwa|"
        r"board of peace|trump (?:administration|order)|genocide"
    ),
    "culture": (
        r"museums?|novel\w*|oscars?|cinema|films?|musicians?|music|"
        r"literature|libraries|wikipedia|encycloped\w*|heritage|artworks?|"
        r"theatre\w*|theater\w*|archaeolog\w*"
    ),
    "society": (
        r"school\w*|education|housing|homeless\w*|migration|migrants?|"
        r"refugee\w*|children|minors?|crime\w*|police|courts?|"
        r"judges?|jur(?:ies|y)|legal|rights|slavery|inequality|privacy|"
        r"workers?|employment|labor|labour|displace\w*|prison sentences?|"
        r"child exploitation|internet blackout|asylum seekers?"
    ),
}
PATTERNS = {
    topic: re.compile(rf"\b(?:{keywords})\b", re.IGNORECASE)
    for topic, keywords in TOPICS.items()
}


def classify_topic(title: str, summary: str = "") -> str:
    for text in (title, summary):
        scores = {
            topic: len({match.group().lower() for match in pattern.finditer(text)})
            for topic, pattern in PATTERNS.items()
        }
        topic = max(scores, key=scores.__getitem__)
        if scores[topic]:
            return topic
    return "other"
