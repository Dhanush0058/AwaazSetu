import json
import re
from typing import Dict, List, Optional
import httpx

from app.config import settings
from app.schemas import LLMExtraction

# Keyword rules for multilingual + code-mixed fallback (en, hi, te, ta, kn)
CATEGORY_KEYWORDS: Dict[str, List[str]] = {
    "Water supply": [
        "water", "tap", "pipe", "borewell", "tanker", "drinking water", "supply",
        "paani", "pani", "jal", "nal", "neellu", "neeru", "thanni", "kudiyuva neeru",
        "నీరు", "నీళ్ళు", "पानी", "जल", "தண்ணீர்", "குடிநீர்", "ನೀರು",
    ],
    "Garbage": [
        "garbage", "trash", "waste", "dump", "bin", "litter", "dirty", "sweep",
        "kachra", "kooda", "gandagi", "safai", "chetta", "kuppai", "kasa",
        "చెత్త", "కచరా", "कचरा", "गंदगी", "குப்பை", "ಕಸ",
    ],
    "Streetlight": [
        "streetlight", "street light", "light", "lamp", "bulb", "pole", "dark", "electricity",
        "batti", "bijli", "velugu", "deepam", "vilakku", "minsaaram", "belaku",
        "లైట్", "దీపం", "बत्ती", "बिजली", "விளக்கு", "ದೀಪ",
    ],
    "Drainage and sewage": [
        "drain", "drainage", "sewage", "sewer", "manhole", "gutter", "overflow", "stagnant", "smell",
        "nali", "naali", "gatar", "morri", "saakadai", "charandi", "mori",
        "డ్రైనేజీ", "మురుగు", "नाली", "सीवर", "சாக்கடை", "ಚರಂಡಿ",
    ],
    "Roads and potholes": [
        "road", "pothole", "potholes", "street", "bridge", "footpath", "tar", "broken road",
        "sadak", "gadda", "gaddha", "rasta", "guntha", "saalai", "rasthe", "gundi",
        "రోడ్డు", "గుంత", "सड़क", "गड्ढा", "சாலை", "ರಸ್ತೆ", "ಗುಂಡಿ",
    ],
}

YES_WORDS = {
    "yes", "yeah", "yep", "ok", "okay", "sure", "confirm", "register", "do it", "please do",
    "haan", "han", "ha", "ji", "theek hai", "kar do", "kardo", "हाँ", "हां", "जी",
    "avunu", "cheyandi", "sari", "అవును", "సరే", "చేయండి",
    "aam", "aama", "sari", "pannunga", "ஆம்", "ஆமா", "சரி",
    "houdu", "howdu", "maadi", "ಹೌದು", "ಸರಿ", "ಮಾಡಿ",
}

NO_WORDS = {
    "no", "nope", "cancel", "stop", "don't", "dont", "not fixed", "no it is not",
    "nahi", "na", "mat", "band", "नहीं", "ना",
    "ledu", "kaadu", "vaddu", "లేదు", "కాదు", "వద్దు",
    "illai", "illa", "venda", "இல்லை", "வேண்டாம்",
    "illa", "beda", "ಇಲ್ಲ", "ಬೇಡ",
}

STATUS_KEYWORDS = [
    "status", "track", "where is", "update", "progress", "check my complaint",
    "kya hua", "sthiti", "paristhiti", "ela undi", "ennachu", "enu aytu",
    "స్థితి", "स्थिति", "நிலை", "ಸ್ಥಿತಿ",
]


def _detect_yes_no(text_lower: str) -> Optional[str]:
    tokens = set(re.findall(r"[\w\u0900-\u097F\u0C00-\u0C7F\u0B80-\u0BFF\u0C80-\u0CFF]+", text_lower))
    if tokens & NO_WORDS or any(phrase in text_lower for phrase in ("not fixed", "nahi hua", "kaledu", "aagala", "aagilla")):
        return "confirm_no"
    if tokens & YES_WORDS:
        return "confirm_yes"
    return None


GENERIC_LOCATIONS = {
    "my area", "our area", "mere area", "hamare area", "ma area", "my street",
    "our street", "ma street", "mere street", "namma area", "en area", "area", "street",
}


def _extract_location(text: str) -> Optional[str]:
    patterns = [
        r"(?:near|at|in|opposite|behind|beside|around)\s+([A-Za-z0-9\s\-]{3,45}?)(?:,|\.|for|since|from|$)",
        r"([A-Za-z0-9\s]{2,30}(?:nagar|colony|chowk|road|ward|sector|basti|lane|market|temple|school|hospital|stand|park|village))",
        r"([A-Za-z0-9\s]{2,25})\s+(?:mein|me|lo|daggara|deggara|pakkana|paas|ke paas|hattira|aruge)",
    ]
    for pat in patterns:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            loc = m.group(1).strip(" ,.")
            if len(loc) >= 3 and loc.lower() not in GENERIC_LOCATIONS:
                return loc
    return None


def _extract_duration(text: str) -> Optional[str]:
    patterns = [
        r"(?:for|since|from|past|last)?\s*(\d+\s*(?:days|day|weeks|week|hours|hour|months|month|din|rojulu|roju|naal|dinagalu))",
        r"(yesterday|today|last week|kal se|ninnati nundi|ninne|innaiku)",
    ]
    for pat in patterns:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            return m.group(1).strip()
    return None


def _extract_category(text_lower: str) -> Optional[str]:
    for category, keywords in CATEGORY_KEYWORDS.items():
        for kw in keywords:
            if kw.isascii():
                if re.search(rf"\b{re.escape(kw)}\b", text_lower):
                    return category
            elif kw in text_lower:
                return category
    return None


def rule_based_extract(
    text: str,
    language: str,
    expected_field: Optional[str] = None,
) -> LLMExtraction:
    """
    Deterministic keyword/rule-based fallback that extracts only what the user said.
    Works offline without any LLM API key.
    """
    cleaned = text.strip()
    lower = cleaned.lower()

    # Check yes/no when confirming or answering feedback
    yn = _detect_yes_no(lower)
    if yn and len(cleaned.split()) <= 5:
        return LLMExtraction(
            intent=yn,
            language_detected=language,
            confidence=0.9,
        )

    # Check status tracking intent
    if any(kw in lower for kw in STATUS_KEYWORDS):
        return LLMExtraction(
            intent="check_status",
            language_detected=language,
            confidence=0.88,
        )

    category = _extract_category(lower)
    location = _extract_location(cleaned)
    duration = _extract_duration(cleaned)

    # If the assistant specifically asked for one field, accept a short direct answer
    if expected_field == "location_text" and not location and len(cleaned) >= 2:
        location = cleaned
    elif expected_field == "duration_text" and not duration and len(cleaned) >= 2:
        duration = cleaned
    elif expected_field == "category" and not category and len(cleaned.split()) >= 2:
        category = "Other"

    urgency = "normal"
    if any(w in lower for w in ("urgent", "emergency", "sparking", "accident", "critical", "hospital", "school")):
        urgency = "high"

    missing: List[str] = []
    if not category:
        missing.append("category")
    if not location:
        missing.append("location_text")
    if not duration:
        missing.append("duration_text")

    return LLMExtraction(
        intent="report_complaint",
        language_detected=language,
        category=category,
        description=cleaned if category else None,
        location_text=location,
        landmark=location,
        duration_text=duration,
        urgency=urgency,
        missing_fields=missing,
        confidence=0.85,
        unclear_parts=[],
        next_question=None,
    )


SYSTEM_PROMPT = """You are AwaazSetu's backend civic-grievance extraction engine.
Extract ONLY what the user explicitly said. NEVER invent or guess details.
Return STRICT JSON matching this exact schema:
{
  "intent": "report_complaint" | "check_status" | "confirm_yes" | "confirm_no" | "edit_request" | "feedback" | "unclear" | "greeting" | "other",
  "language_detected": "en-IN" | "hi-IN" | "te-IN" | "ta-IN" | "kn-IN",
  "category": "Water supply" | "Garbage" | "Streetlight" | "Drainage and sewage" | "Roads and potholes" | "Other" | null,
  "description": string | null,
  "location_text": string | null,
  "landmark": string | null,
  "duration_text": string | null,
  "urgency": "low" | "normal" | "high" | "critical",
  "missing_fields": ["category" | "location_text" | "duration_text"],
  "confidence": number (0.0 to 1.0),
  "unclear_parts": [string],
  "next_question": string | null
}
Output ONLY raw JSON with no markdown fences."""


def _call_llm_once(text: str, language: str, expected_field: Optional[str]) -> Optional[LLMExtraction]:
    url = f"{settings.llm_base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.llm_api_key}",
        "Content-Type": "application/json",
    }
    user_prompt = (
        f"Selected language: {language}\n"
        f"Expected field (if answering a follow-up): {expected_field or 'none'}\n"
        f"User utterance: {text}"
    )
    payload = {
        "model": settings.llm_model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    }
    with httpx.Client(timeout=12.0) as client:
        resp = client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
        raw = data["choices"][0]["message"]["content"].strip()
        # Strip accidental markdown fences if any
        if raw.startswith("```"):
            raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.MULTILINE).strip()
        parsed = json.loads(raw)
        return LLMExtraction.model_validate(parsed)


def extract_utterance(
    text: str,
    language: str,
    expected_field: Optional[str] = None,
) -> LLMExtraction:
    """
    Call backend LLM at temperature=0, retry once on invalid JSON,
    and fall back to deterministic rule-based extraction if unavailable or invalid.
    """
    if settings.llm_api_key:
        for _attempt in range(2):
            try:
                result = _call_llm_once(text, language, expected_field)
                if result is not None:
                    return result
            except Exception:
                continue

    return rule_based_extract(text, language, expected_field=expected_field)
