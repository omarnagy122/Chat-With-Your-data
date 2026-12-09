"""The one normaliser, the one tokenizer, and every message the graph writes itself."""
import re

ARABIC_CHAR = re.compile(r"[\u0600-\u06FF]")


def normalize_text(text: str) -> str:
    """The one normaliser: strip diacritics and tatweel, fold the Arabic letter variants, lowercase.
    The tokenizer starts here, so every part of the notebook agrees on what a word is."""
    text = re.sub(r"[\u064B-\u0652\u0670\u0640]", "", text or "")
    return re.sub(r"[أإآٱ]", "ا", text).replace("ى", "ي").replace("ة", "ه").lower()


def tokens(text: str) -> list[str]:
    """The one tokenizer: normalize, then drop single characters. No stemming, so a word matches only
    itself and its own spelling. BM25 uses it; an empty token list means BM25 finds nothing and the
    vector side carries the turn."""
    return [t for t in re.findall(r"[\w\u0600-\u06FF]+", normalize_text(text)) if len(t) > 1]


def question_language(text: str) -> str:
    """Arabic wins on a mixed question: one Arabic letter means the user wrote Arabic."""
    return "ar" if ARABIC_CHAR.search(text or "") else "en"


# Every message the graph writes itself. The question's language picks the row.
TEXT = {
    "en": {
        "not_found": "I couldn't find this in your documents.",
        "empty": ("I didn't catch a question. Ask me something about your documents, "
                  "the sales table, or what I can do."),
        "busy": "I'm having trouble answering right now. Try again in a moment.",
        "sql_header": "From {name} (sheet {sheet}, {rows} rows):",
        "sql_empty": "No rows in {name} match that question.",
        "sql_error": "I couldn't run that query. Try asking it another way.",
    },
    "ar": {
        "not_found": "مش لاقي ده في مستنداتك.",
        "empty": "مفهمتش سؤال. اسألني عن مستنداتك، أو جدول المبيعات، أو أقدر أعمل إيه.",
        "busy": "في مشكلة في الإجابة دلوقتي. جرّب تاني بعد لحظة.",
        "sql_header": "من {name} (شيت {sheet}، {rows} صف):",
        "sql_empty": "مفيش صفوف في {name} تطابق السؤال ده.",
        "sql_error": "مش قدرت أنفّذ الاستعلام ده. جرّب تسأله بطريقة تانية.",
    },
}


def msg(key: str, lang: str, **fields) -> str:
    """One user-facing message, in the question's language."""
    template = TEXT.get(lang, TEXT["en"])[key]
    return template.format(**fields) if fields else template
