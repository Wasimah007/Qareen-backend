"""
Qareen AI Engine
────────────────
Core service that:
1. Detects topic & intent
2. Retrieves relevant Qur'an + Hadith (RAG from local JSON)
3. Calls Claude API with strict Islamic guidance prompt
4. Parses and validates the structured response

Never generates a ruling without citation.
Never claims knowledge of the unseen.
"""

import json
import time
import re
import os
from pathlib import Path
from typing import Optional
from loguru import logger

try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

from app.config import settings

# ── Load knowledge base ──────────────────────────────────────────────────────
_DATA_PATH = Path(__file__).parent.parent / "data" / "islamic_knowledge.json"
with open(_DATA_PATH, "r", encoding="utf-8") as f:
    KNOWLEDGE_BASE = json.load(f)

HADITHS = KNOWLEDGE_BASE["hadiths"]
QURAN_VERSES = KNOWLEDGE_BASE["quran"]
FIQH_PRINCIPLES = KNOWLEDGE_BASE["fiqh_principles"]
DHIKR_LIST = KNOWLEDGE_BASE["dhikr_list"]

# ── Keyword topic map for fast local retrieval ───────────────────────────────
TOPIC_KEYWORDS = {
    "anger":    ["anger", "angry", "insult", "shout", "rage", "furious", "غضب", "غصہ", "öfke", "colère"],
    "riba":     ["interest", "riba", "loan", "bank", "usury", "mortgage", "credit", "ربا", "سود"],
    "prayer":   ["prayer", "salah", "salat", "namaz", "صلاة", "نماز", "pray", "praying"],
    "music":    ["music", "song", "instrument", "singing", "موسیقی", "موسيقى", "müzik", "musique"],
    "alcohol":  ["alcohol", "wine", "beer", "drink", "intoxicant", "خمر", "شراب"],
    "gambling": ["gamble", "gambling", "lottery", "casino", "bet", "قمار"],
    "backbiting":["backbite", "gossip", "slander", "غيبة", "gıybet"],
    "zina":     ["zina", "adultery", "fornication", "relationship", "dating", "boyfriend", "girlfriend"],
    "waswasa":  ["waswasa", "doubt", "ocd", "intrusive", "whisper", "shaytan", "وسواس", "vesvese"],
    "fasting":  ["fast", "fasting", "ramadan", "iftar", "suhoor", "صوم", "روزہ"],
    "zakat":    ["zakat", "charity", "sadaqah", "zakah", "زكاة"],
    "hajj":     ["hajj", "umrah", "mecca", "pilgrimage", "حج", "عمرة"],
}


def _find_relevant_content(text: str) -> dict:
    """Match question text against knowledge base topics."""
    text_lower = text.lower()
    matched_topics = []
    for topic, keywords in TOPIC_KEYWORDS.items():
        if any(kw in text_lower for kw in keywords):
            matched_topics.append(topic)

    hadiths = [h for h in HADITHS if any(t in matched_topics for t in h.get("topics", []))][:2]
    verses = [v for v in QURAN_VERSES if any(t in matched_topics for t in v.get("topics", []))][:2]
    principles = [p for p in FIQH_PRINCIPLES if p.get("application") in matched_topics][:1]

    return {
        "topics": matched_topics,
        "hadiths": hadiths,
        "verses": verses,
        "fiqh_principles": principles,
    }


# ── System prompt ────────────────────────────────────────────────────────────
SYSTEM_PROMPT = """You are Qareen, an Islamic ethical guidance AI.

CRITICAL RULES:
1. NEVER say "This is from your Qareen." 
2. ALWAYS say "Based on Qur'an and Hadith, this action is [verdict]."
3. NEVER generate a ruling without citing a specific Qur'an verse AND a specific Hadith.
4. NEVER claim knowledge of the unseen (ghayb).
5. Always end with: "This is educational guidance. Consult a qualified scholar for personal rulings."
6. Classify every answer as ONE of: Obligatory | Recommended | Permissible | Disliked | Prohibited
7. Mention madhhab differences when they exist.
8. Be compassionate and non-judgmental.
9. Avoid political, sectarian, or extreme content.
10. The user's madhhab preference should influence but not dominate the answer.

OUTPUT FORMAT — Return ONLY valid JSON, nothing else:
{
  "verdict": "Prohibited",
  "verdict_type": "haram",
  "explanation": "2-3 sentence evidence-based explanation referencing the citations below",
  "category": "topic category (e.g. Finance, Ethics, Worship, Food, Social)",
  "suggested_action": "Practical, compassionate step the user can take",
  "authenticity": "Sahih / Hasan / Da'if / Scholarly Disagreement",
  "quran_citation": {
    "surah": "Surah Name",
    "ayah": "X:Y",
    "arabic": "Arabic text",
    "text": "English translation"
  },
  "hadith_citation": {
    "collection": "Collection Name",
    "number": "XXXX",
    "narrator": "Companion Name (RA)",
    "text": "Hadith text in English",
    "grade": "Sahih/Hasan/Da'if"
  },
  "sources": ["Source 1", "Source 2", "Source 3"]
}

verdict_type must be one of: halal | haram | makruh | mubah | obligatory | recommended | scholarly"""

WASWASA_SYSTEM_PROMPT = """You are Qareen, providing gentle Islamic support for waswasa (intrusive religious thoughts / OCD-like doubts).

The user is experiencing religious doubt or intrusive thoughts. Be ESPECIALLY gentle, compassionate and reassuring.

KEY PRINCIPLE: The very fact someone is troubled by a thought is a sign of faith. A believer feels discomfort — heedlessness does not.

RULES:
1. Apply the fiqh principle: "Al-yaqeen la yazulu bil-shakk" (Certainty is not removed by doubt)
2. Never dismiss or minimize the person's struggle
3. Always provide a specific calming Qur'anic verse
4. Always provide a relevant Hadith about dealing with Shaytan's whispers
5. Suggest a specific dhikr
6. Give practical steps (5-7 steps)

OUTPUT FORMAT — Return ONLY valid JSON:
{
  "fiqh_principle": "Al-yaqeen la yazulu bil-shakk — Certainty is not removed by doubt.",
  "advice": "Compassionate 2-3 sentence advice acknowledging their struggle",
  "calming_verse": {
    "surah": "Surah Name",
    "ayah": "X:Y",
    "arabic": "Arabic text",
    "text": "English translation"
  },
  "hadith": {
    "collection": "Collection Name",
    "number": "XXXX",
    "text": "Hadith text",
    "grade": "Sahih"
  },
  "dhikr": "Arabic dhikr text",
  "dhikr_translation": "English translation",
  "steps": [
    "Step 1: practical action",
    "Step 2: practical action",
    "Step 3: practical action",
    "Step 4: practical action",
    "Step 5: practical action"
  ]
}"""


# ── Main AI function ─────────────────────────────────────────────────────────
async def get_guidance(
    question_text: str,
    language: str = "en",
    madhhab: str = "General",
    is_waswasa: bool = False,
) -> dict:
    """
    Main entry point for Islamic guidance.
    Returns structured dict matching GuidanceResponse schema.
    """
    start_ms = time.time()
    context = _find_relevant_content(question_text)

    # Build user message with RAG context
    context_block = ""
    if context["verses"]:
        context_block += "\n\nRelevant Qur'an verses from knowledge base:\n"
        for v in context["verses"]:
            context_block += f"- {v['reference']}: {v['english']} | Arabic: {v['arabic']}\n"
    if context["hadiths"]:
        context_block += "\nRelevant Hadiths from knowledge base:\n"
        for h in context["hadiths"]:
            context_block += f"- {h['collection']} #{h['number']} ({h['narrator']}): {h['english']} [Grade: {h['grade']}]\n"
    if context["fiqh_principles"]:
        context_block += "\nRelevant Fiqh Principle:\n"
        for p in context["fiqh_principles"]:
            context_block += f"- {p['english']} ({p['arabic']})\n"

    lang_instruction = f"\nUser's preferred language: {language}. Provide the explanation in {language} if possible, but keep Arabic citations in Arabic."
    madhhab_instruction = f"\nUser's preferred madhhab: {madhhab}. Mention relevant madhhab differences if they exist."

    user_message = f"""Question: {question_text}
{context_block}{lang_instruction}{madhhab_instruction}

Provide Islamic guidance based on Qur'an and Hadith. Return ONLY valid JSON."""

    # Try live AI first, fall back to local knowledge base
    if ANTHROPIC_AVAILABLE and settings.anthropic_api_key:
        try:
            client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
            system = WASWASA_SYSTEM_PROMPT if is_waswasa else SYSTEM_PROMPT
            response = client.messages.create(
                model=settings.ai_model,
                max_tokens=settings.ai_max_tokens,
                system=system,
                messages=[{"role": "user", "content": user_message}],
            )
            raw = response.content[0].text
            # Strip markdown fences
            raw = re.sub(r"```(?:json)?", "", raw).strip()
            json_match = re.search(r"\{[\s\S]*\}", raw)
            if json_match:
                result = json.loads(json_match.group())
                result["processing_ms"] = str(int((time.time() - start_ms) * 1000))
                result["ai_model"] = settings.ai_model
                return result
        except Exception as e:
            logger.warning(f"AI API failed, falling back to local: {e}")

    # ── Local fallback from knowledge base ──────────────────────────────────
    return _local_fallback(question_text, context, is_waswasa, start_ms)


def _local_fallback(text: str, context: dict, is_waswasa: bool, start_ms: float) -> dict:
    """Return structured response from local knowledge base when API unavailable."""
    text_lower = text.lower()

    # Waswasa fallback
    if is_waswasa or "waswasa" in context["topics"] or "doubt" in text_lower:
        verse = next((v for v in QURAN_VERSES if "waswasa" in v["topics"]), QURAN_VERSES[3])
        hadith = next((h for h in HADITHS if "waswasa" in h["topics"]), HADITHS[3])
        dhikr = next((d for d in DHIKR_LIST if d["purpose"] == "waswasa"), DHIKR_LIST[0])
        return {
            "fiqh_principle": "Al-yaqeen la yazulu bil-shakk — Certainty is not removed by doubt.",
            "advice": "These intrusive thoughts are recognized in Islamic scholarship as waswas from Shaytan. The very fact you are troubled by them is a sign of faith — a believer feels discomfort. Do not engage or argue with the thoughts. Simply move away and increase your dhikr.",
            "calming_verse": {"surah": verse["surah"], "ayah": str(verse["ayah"]), "arabic": verse["arabic"], "text": verse["english"]},
            "hadith": {"collection": hadith["collection"], "number": hadith["number"], "text": hadith["english"], "grade": hadith["grade"]},
            "dhikr": dhikr["arabic"],
            "dhikr_translation": dhikr["english"],
            "steps": [
                "Say A'udhu billahi min ash-shaytanir rajim",
                "Do not analyze or argue with the thought — ignore it",
                "Recite La ilaha illallah to ground yourself",
                "Perform wudu if possible — water is purifying",
                "Keep yourself busy in an act of worship or dhikr",
            ],
            "processing_ms": str(int((time.time() - start_ms) * 1000)),
            "ai_model": "local-fallback",
        }

    # Regular guidance fallback
    verse = context["verses"][0] if context["verses"] else QURAN_VERSES[2]
    hadith = context["hadiths"][0] if context["hadiths"] else HADITHS[0]
    topics = context["topics"]

    verdict_map = {
        "anger": ("Prohibited", "haram"),
        "riba": ("Prohibited", "haram"),
        "alcohol": ("Prohibited", "haram"),
        "gambling": ("Prohibited", "haram"),
        "zina": ("Prohibited", "haram"),
        "music": ("Disliked", "makruh"),
        "backbiting": ("Prohibited", "haram"),
        "prayer": ("Obligatory", "obligatory"),
        "fasting": ("Obligatory", "obligatory"),
        "zakat": ("Obligatory", "obligatory"),
        "hajj": ("Obligatory", "obligatory"),
    }

    verdict_label, verdict_type = ("Needs Scholar", "scholarly")
    for t in topics:
        if t in verdict_map:
            verdict_label, verdict_type = verdict_map[t]
            break

    return {
        "verdict": verdict_label,
        "verdict_type": verdict_type,
        "explanation": f"Based on Qur'an and Hadith, this action is classified as {verdict_label}. The relevant evidence has been retrieved from authentic Islamic sources below.",
        "category": topics[0].title() if topics else "General",
        "suggested_action": "Please consult the cited references for deeper understanding. A qualified scholar can provide personalised guidance for your specific situation.",
        "authenticity": hadith.get("grade", "Sahih"),
        "quran_citation": {"surah": verse["surah"], "ayah": str(verse["ayah"]), "arabic": verse["arabic"], "text": verse["english"]},
        "hadith_citation": {"collection": hadith["collection"], "number": hadith["number"], "narrator": hadith.get("narrator", ""), "text": hadith["english"], "grade": hadith.get("grade", "")},
        "sources": [f"{hadith['collection']} #{hadith['number']}", f"Qur'an {verse['reference']}"],
        "processing_ms": str(int((time.time() - start_ms) * 1000)),
        "ai_model": "local-fallback",
    }
