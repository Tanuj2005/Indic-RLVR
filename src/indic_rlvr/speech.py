"""Local responses, speech cues and fallback when a live rewrite is unavailable."""

from .dialogue import normalize
from .language import PHRASES, Question

# Always keep the offline interaction usable, even if a style call fails.
# more, agree, uncertain, forgot, sure, acknowledge, introduction
LINES = {
    "en-IN": (
        "Want me to tell you where to go from there?",
        "Yes",
        "If I remember right,",
        "Sorry, I can't quite remember. Give me a moment.",
        "Yes, I'm sure.",
        "All right.",
        "I'm {}.",
    ),
    "hi-IN": (
        "वहाँ से आगे का रास्ता भी बताऊँ?",
        "हाँ",
        "जहाँ तक मुझे याद है,",
        "अभी ठीक से याद नहीं आ रहा… एक मिनट।",
        "हाँ जी, पक्का।",
        "अच्छा, ठीक है।",
        "मेरा नाम {} है।",
    ),
    "bn-IN": (
        "তারপর কোথায় যাবেন বলব?",
        "হ্যাঁ",
        "আমার যতদূর মনে পড়ে,",
        "ঠিক মনে পড়ছে না।",
        "হ্যাঁ, নিশ্চিত।",
        "আচ্ছা।",
        "আমার নাম {}।",
    ),
    "ta-IN": (
        "அடுத்து எங்கே போக வேண்டும் என்று சொல்லவா?",
        "ஆம்",
        "எனக்கு நினைவிருப்பது வரை,",
        "சரியாக நினைவில்லை.",
        "ஆம், நிச்சயமாக.",
        "சரி.",
        "என் பெயர் {}.",
    ),
    "te-IN": (
        "ఆ తర్వాత ఎక్కడికి వెళ్లాలో చెప్పనా?",
        "అవును",
        "నాకు గుర్తున్నంత వరకు,",
        "సరిగ్గా గుర్తు రావడం లేదు.",
        "అవును, ఖచ్చితంగా.",
        "సరే.",
        "నా పేరు {}.",
    ),
    "kn-IN": (
        "ಆಮೇಲೆ ಎಲ್ಲಿಗೆ ಹೋಗಬೇಕು ಅಂತ ಹೇಳಲಾ?",
        "ಹೌದು",
        "ನನಗೆ ನೆನಪಿರುವಂತೆ,",
        "ಸರಿಯಾಗಿ ನೆನಪಿಲ್ಲ.",
        "ಹೌದು, ಖಂಡಿತ.",
        "ಸರಿ.",
        "ನನ್ನ ಹೆಸರು {}.",
    ),
    "ml-IN": (
        "പിന്നെ എങ്ങോട്ട് പോകണമെന്ന് പറയട്ടെ?",
        "അതെ",
        "എന്റെ ഓർമ്മ ശരിയാണെങ്കിൽ,",
        "കൃത്യമായി ഓർമ്മയില്ല.",
        "അതെ, ഉറപ്പാണ്.",
        "ശരി.",
        "എന്റെ പേര് {} ആണ്.",
    ),
    "mr-IN": (
        "पुढचा रस्ता सांगू का?",
        "हो",
        "मला आठवतं त्याप्रमाणे,",
        "नीट आठवत नाही.",
        "हो, नक्की.",
        "ठीक आहे.",
        "माझं नाव {} आहे.",
    ),
    "gu-IN": (
        "આગળનો રસ્તો કહું?",
        "હા",
        "મને યાદ છે ત્યાં સુધી,",
        "બરાબર યાદ નથી.",
        "હા, ચોક્કસ.",
        "સારું.",
        "મારું નામ {} છે.",
    ),
    "pa-IN": (
        "ਅੱਗੇ ਦਾ ਰਾਹ ਦੱਸਾਂ?",
        "ਹਾਂ",
        "ਜਿੱਥੋਂ ਤੱਕ ਮੈਨੂੰ ਯਾਦ ਹੈ,",
        "ਠੀਕ ਤਰ੍ਹਾਂ ਯਾਦ ਨਹੀਂ।",
        "ਹਾਂ, ਪੱਕਾ।",
        "ਠੀਕ ਹੈ।",
        "ਮੇਰਾ ਨਾਂ {} ਹੈ।",
    ),
    "od-IN": (
        "ଆଗକୁ କେଉଁଠି ଯିବେ କହିବି?",
        "ହଁ",
        "ମୋର ଯେତେଦୂର ମନେ ଅଛି,",
        "ଠିକରେ ମନେ ପଡୁନି।",
        "ହଁ, ନିଶ୍ଚୟ।",
        "ଠିକ ଅଛି।",
        "ମୋ ନାଁ {}।",
    ),
}

DELIVERY = dict(
    zip(
        LINES,
        [
            "Are you delivering something?",
            "अच्छा, कोई पार्सल देना है क्या?",
            "আপনি কি কিছু দিতে এসেছেন?",
            "பார்சல் கொடுக்க வந்தீங்களா?",
            "మీరు పార్సెల్ ఇవ్వడానికి వచ్చారా?",
            "ಪಾರ್ಸೆಲ್ ಕೊಡಲು ಬಂದಿದ್ದೀರಾ?",
            "പാഴ്സൽ കൊടുക്കാൻ വന്നതാണോ?",
            "पार्सल द्यायला आला आहात का?",
            "પાર્સલ આપવા આવ્યા છો?",
            "ਪਾਰਸਲ ਦੇਣ ਆਏ ਹੋ?",
            "ପାର୍ସଲ ଦେବାକୁ ଆସିଛନ୍ତି କି?",
        ],
        strict=True,
    )
)
COMMANDS = {
    "identity": (
        "what's your name",
        "what is your name",
        "who are you",
        "आपका नाम क्या है",
        "आप कौन हैं",
        "आपका नाम",
        "नाम क्या है",
    ),
    "tenure": (
        "how long have you lived here",
        "आप यहाँ कब से हैं",
        "आप यहाँ कब से रहते हैं",
        "आप यहाँ कब से दुकान चला रहे हो",
        "कितने साल से यहाँ हैं",
    ),
    "age": ("how old are you", "आपकी उम्र क्या है"),
    "activity": ("what are you doing", "आप क्या कर रहे हैं", "आप क्या कर रही हैं"),
    "affirm": (
        "हाँ पार्सल देना है",
        "पार्सल देना है",
        "पार्सल डिलीवर करना है",
        "yes",
        "yeah",
        "sure",
        "please",
        "go on",
        "yes please",
        "हाँ",
        "हां",
        "जी",
        "हाँ जी",
        "हाँ बताओ",
        "हाँ बताइए",
        "जी हाँ",
        "बताओ",
        "बताइए",
        "हां बताओ",
        "जी बताइए",
    ),
    "decline": ("no", "no thanks", "no thank you", "नहीं", "नही", "नहीं धन्यवाद", "नहीं रहने दो"),
    "certainty": (
        "sure about that",
        "are you sure",
        "पक्का",
        "पक्का है",
        "आपको पक्का पता है",
        "पक्का पता है",
        "क्या आपको यकीन है",
    ),
    "retry": ("try again", "think again", "याद कीजिए", "फिर से सोचिए", "याद आया"),
    "social": ("how are you", "कैसे हैं आप", "आप कैसे हैं"),
    "end": ("शुक्रिया", "धन्यवाद", "thank you", "ठीक है धन्यवाद"),
}


def command(text):
    key = normalize(text)
    for intent, phrases in COMMANDS.items():
        if any(normalize(s) == key for s in phrases):
            return Question(intent=intent)
    for lang, row in LINES.items():
        if key in (normalize(row[1]), normalize(PHRASES[lang]["yes"])):
            return Question(intent="affirm")
        if key == normalize(PHRASES[lang]["no"]):
            return Question(intent="decline")


HINDI_ACTIVITIES = {
    "taking a walk": "टहलने का समय है।",
    "waiting for a friend": "बस, एक दोस्त का इंतज़ार है।",
    "running errands": "कुछ काम से बाहर आना पड़ा।",
    "checking stock": "बस, सामान का हिसाब देखना है।",
    "arranging goods": "दुकान का सामान जमाना है।",
    "taking a break": "बस, थोड़ी फुर्सत मिली थी।",
    "waiting for a passenger": "सवारी का इंतज़ार है।",
    "visiting a friend": "एक दोस्त से मिलने का प्लान है।",
    "looking around": "बस, थोड़ा घूमने का मन था।",
    "on a walk": "बस, थोड़ी सैर का मन था।",
    "on the way to work": "अभी काम पर जाना है।",
}


def route_line(plan, lang, persona):
    marks = plan.stops
    warm = persona.tone in ("warm", "easygoing")
    brief = persona.talkativeness == "brief"
    chatty = persona.talkativeness == "chatty"
    if plan.explaining and plan.origin and len(marks) == 1:
        if lang == "hi-IN":
            return f"{plan.origin} से एक सड़क {marks[0]} तक जाती है। उसी सड़क से पहुँच जाएँगे।"
        if lang == "en-IN":
            return f"There's a road from {plan.origin} to {marks[0]}. Take that one."
    if lang == "hi-IN":
        verb = "जाइए" if persona.formality == "polite" else "जाना"
        start = (
            "फिर " if plan.continuing else ("पहले " if len(marks) > 1 or plan.followup else "")
        )
        if warm and not brief and not plan.continuing and plan.confidence >= 0.85:
            start = "अच्छा, " + start
        if plan.endpoint == "ask" and len(marks) == 1:
            text = (
                f"{plan.origin} से {marks[0]} चले जाइए। वहाँ किसी से पूछ लीजिए।"
                if plan.continuing and plan.origin
                else marks[0] + " पर पूछ लीजिए।"
            )
        elif plan.endpoint == "address" and len(marks) == 1:
            text = (
                ("उसके बाद " if plan.continuing else "") + marks[0] + " " + verb + "। यही पता है।"
            )
        else:
            text = start + (" " + verb + ", फिर ").join(marks) + " " + verb + "।"
            if plan.endpoint == "ask":
                text += " वहाँ पूछ लीजिए।"
            if plan.endpoint == "address":
                text += " वही पता है।"
        if chatty and plan.endpoint == "ask":
            text += " मुझे इससे आगे का पता नहीं मालूम।"
        return text
    if lang == "en-IN":
        if plan.endpoint == "ask" and len(marks) == 1:
            text = f"Ask at {marks[0]}."
        elif plan.endpoint == "address" and len(marks) == 1:
            text = f"You're looking for {marks[0]}."
        else:
            start = "From there, head to " if plan.continuing else "Head to "
            if warm and not brief and not plan.continuing:
                start = "Sure, start with " if plan.confidence >= 0.85 else "Start with "
            text = start + ", then go to ".join(marks) + "."
            if plan.endpoint == "ask":
                text += " Ask there."
            if plan.endpoint == "address":
                text += " That's the address."
        if chatty and plan.endpoint == "ask":
            text += " That's as far as I can help."
        return text
    phrases = PHRASES[lang]
    if len(marks) == 1 and plan.endpoint:
        return phrases[plan.endpoint].format(marks[0])
    text = phrases["go"].format(", ".join(marks))
    if plan.endpoint:
        text += " " + phrases[plan.endpoint].format(marks[-1])
    return text


def local_line(plan, person, memory):
    lang = memory.language
    hi = lang == "hi-IN"
    p = person.persona
    act = plan.action
    more, _, hedge, forgot, sure, ack, intro = LINES[lang]
    phrases = PHRASES[lang]
    if act == "clarify" and plan.house_question:
        if hi:
            return "किसका घर ढूँढ रहे हैं आप?"
        if lang == "en-IN":
            return "Whose house are you looking for?"
    if act == "delivery":
        return DELIVERY[lang]
    if act == "limit":
        if hi:
            return f"बस, {plan.stops[0]} तक का ही रास्ता मालूम है। वहीं पूछ लीजिए।"
        if lang == "en-IN":
            return f"I only know the way as far as {plan.stops[0]}. Try asking there."
        return phrases["ask"].format(plan.stops[0])
    if act == "repeat":
        return memory.last
    if act == "forgot":
        return forgot
    if act == "end" and hi:
        return "अच्छा जी, नमस्ते।" if p.formality == "polite" else "ठीक है, फिर मिलते हैं।"
    if act == "identity":
        return intro.format(p.name)
    if act == "age":
        if hi:
            return f"मेरी उम्र {p.age} साल है।"
        return f"I'm {p.age}." if lang == "en-IN" else str(p.age)
    if act == "tenure":
        if hi:
            return (
                f"यहाँ तो {p.years_local} साल हो गए।"
                if p.years_local
                else "मुझे यहाँ अभी एक साल भी नहीं हुआ।"
            )
        if lang == "en-IN":
            return (
                f"I've been around here for {p.years_local} years."
                if p.years_local
                else "Less than a year."
            )
        return str(p.years_local)
    if act == "activity":
        if hi:
            return HINDI_ACTIVITIES.get(p.activity, ack)
        return f"I'm {p.activity}." if lang == "en-IN" else ack
    if act == "social":
        if hi:
            return "बस, थोड़ा काम है। आप बताइए?" if p.mood == "busy" else "सब ठीक है, आप बताइए?"
        return "I'm doing alright. How can I help?" if lang == "en-IN" else phrases["greet"]
    if act == "ack":
        return ack
    if act == "certainty":
        if plan.confidence >= 0.85:
            return sure
        if hi:
            return (
                "सुना तो यही है, पर पक्का नहीं पता।"
                if plan.source == "neighbour"
                else "मुझे ऐसा ही याद है, पर पूरी तरह यकीन नहीं है।"
            )
        if lang == "en-IN":
            return (
                "That's what I heard, but I'm not certain."
                if plan.source == "neighbour"
                else "That's how I remember it. I'm not certain."
            )
        return phrases["unknown"]
    if act == "arrive":
        return plan.stops[0] + "."
    if act == "route":
        text = route_line(plan, lang, p)
        if plan.followup:
            text += " " + more
    else:
        text = phrases[act]
    if plan.confidence < 0.85:
        if lang == "hi-IN":
            hedge = "सुना है," if plan.source == "neighbour" else hedge
            if plan.confidence < 0.55:
                hedge = "पक्का नहीं पता, पर शायद…"
        elif lang == "en-IN" and plan.confidence < 0.55:
            hedge = "I'm not sure, but I think…"
        if lang == "en-IN" and text:
            text = text[0].lower() + text[1:]
        if lang == "hi-IN" and plan.continuing and plan.confidence >= 0.55:
            hedge = "मेरे खयाल से,"
        text = hedge + " " + text
    return text


def pronounce(text, replacements):
    """For TTS only. Match complete sign names, longest first, in a single pass."""
    import re

    if not replacements:
        return text
    alternatives = "|".join(
        re.escape(s) for s in sorted(replacements, key=len, reverse=True) if s
    )
    return re.sub(
        r"(?<![A-Za-z0-9])(?:" + alternatives + r")(?![A-Za-z0-9])",
        lambda m: replacements.get(m[0], m[0]),
        text,
    )
