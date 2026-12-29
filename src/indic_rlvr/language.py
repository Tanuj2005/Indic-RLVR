"""Only the intersection of Saaras REST, Sarvam 105B and Bulbul REST."""

from typing import Literal

from .world import Record

LANGUAGES = {
    "en-IN": "English",
    "hi-IN": "हिन्दी",
    "bn-IN": "বাংলা",
    "ta-IN": "தமிழ்",
    "te-IN": "తెలుగు",
    "kn-IN": "ಕನ್ನಡ",
    "ml-IN": "മലയാളം",
    "mr-IN": "मराठी",
    "gu-IN": "ગુજરાતી",
    "pa-IN": "ਪੰਜਾਬੀ",
    "od-IN": "ଓଡ଼ିଆ",
}

Intent = Literal[
    "identity",
    "tenure",
    "activity",
    "age",
    "affirm",
    "decline",
    "certainty",
    "retry",
    "social",
    "locate",
    "route",
    "next",
    "confirm",
    "refer",
    "repeat",
    "clarify",
    "greet",
    "end",
    "unknown",
    "language",
]


class Question(Record):
    intent: Intent
    target: str = ""  # name spoken by the user, or a trusted ID for structured calls
    via: str = ""  # reference landmark in "after X?" or "is it at X?"


# Approved phrases prevent the language model from adding roads or addresses.
KEYS = [
    "go",
    "ask",
    "address",
    "unknown",
    "refuse",
    "clarify",
    "greet",
    "end",
    "yes",
    "no",
    "language",
    "here",
]
ROWS = {
    "en-IN": [
        "Follow these landmarks in order. {}.",
        "Ask at {}.",
        "The address is {}.",
        "I don't know that.",
        "Sorry, I can't help now.",
        "Which place or person do you mean?",
        "Hello! Who are you looking for?",
        "Goodbye.",
        "Yes.",
        "No.",
        "I can speak English.",
        "You are here.",
    ],
    "hi-IN": [
        "इस रास्ते से जाइए। {}।",
        "{} पर पूछिए।",
        "पता है {}।",
        "मुझे नहीं पता।",
        "माफ़ कीजिए, अभी मदद नहीं कर सकता।",
        "आप किस जगह या व्यक्ति की बात कर रहे हैं?",
        "नमस्ते! किसे ढूँढ रहे हैं?",
        "नमस्ते।",
        "हाँ।",
        "नहीं।",
        "मुझे हिन्दी आती है।",
        "आप यहीं हैं।",
    ],
    "bn-IN": [
        "এই ক্রমে যান। {}।",
        "{}-এ জিজ্ঞাসা করুন।",
        "ঠিকানা হল {}।",
        "আমি জানি না।",
        "দুঃখিত, এখন সাহায্য করতে পারছি না।",
        "কার বা কোন জায়গার কথা বলছেন?",
        "নমস্কার! কাকে খুঁজছেন?",
        "বিদায়।",
        "হ্যাঁ।",
        "না।",
        "আমি বাংলা বলতে পারি।",
        "আপনি এখানেই আছেন।",
    ],
    "ta-IN": [
        "இந்த வரிசையில் செல்லுங்கள். {}.",
        "{} அருகில் கேளுங்கள்.",
        "முகவரி {}.",
        "எனக்குத் தெரியாது.",
        "மன்னிக்கவும், இப்போது உதவ முடியாது.",
        "யாரை அல்லது எந்த இடத்தைக் குறிப்பிடுகிறீர்கள்?",
        "வணக்கம்! யாரைத் தேடுகிறீர்கள்?",
        "போய் வாருங்கள்.",
        "ஆம்.",
        "இல்லை.",
        "எனக்குத் தமிழ் தெரியும்.",
        "நீங்கள் இங்கேதான் இருக்கிறீர்கள்.",
    ],
    "te-IN": [
        "ఈ క్రమంలో వెళ్ళండి. {}.",
        "{} దగ్గర అడగండి.",
        "చిరునామా {}.",
        "నాకు తెలియదు.",
        "క్షమించండి, ఇప్పుడు సహాయం చేయలేను.",
        "మీరు ఎవరి గురించి లేదా ఏ ప్రదేశం గురించి అడుగుతున్నారు?",
        "నమస్కారం! ఎవరి కోసం వెతుకుతున్నారు?",
        "వెళ్ళొస్తాను.",
        "అవును.",
        "కాదు.",
        "నాకు తెలుగు వచ్చు.",
        "మీరు ఇక్కడే ఉన్నారు.",
    ],
    "kn-IN": [
        "ಈ ಕ್ರಮದಲ್ಲಿ ಹೋಗಿ. {}.",
        "{} ಬಳಿ ಕೇಳಿ.",
        "ವಿಳಾಸ {}.",
        "ನನಗೆ ಗೊತ್ತಿಲ್ಲ.",
        "ಕ್ಷಮಿಸಿ, ಈಗ ಸಹಾಯ ಮಾಡಲು ಸಾಧ್ಯವಿಲ್ಲ.",
        "ಯಾರ ಬಗ್ಗೆ ಅಥವಾ ಯಾವ ಸ್ಥಳದ ಬಗ್ಗೆ ಕೇಳುತ್ತಿದ್ದೀರಿ?",
        "ನಮಸ್ಕಾರ! ಯಾರನ್ನು ಹುಡುಕುತ್ತಿದ್ದೀರಿ?",
        "ಹೋಗಿ ಬನ್ನಿ.",
        "ಹೌದು.",
        "ಇಲ್ಲ.",
        "ನನಗೆ ಕನ್ನಡ ಬರುತ್ತದೆ.",
        "ನೀವು ಇಲ್ಲಿಯೇ ಇದ್ದೀರಿ.",
    ],
    "ml-IN": [
        "ഈ ക്രമത്തിൽ പോകൂ. {}.",
        "{} അടുത്ത് ചോദിക്കൂ.",
        "വിലാസം {}.",
        "എനിക്കറിയില്ല.",
        "ക്ഷമിക്കണം, ഇപ്പോൾ സഹായിക്കാൻ കഴിയില്ല.",
        "ആരെക്കുറിച്ചോ ഏത് സ്ഥലത്തെക്കുറിച്ചോ ആണ് ചോദിക്കുന്നത്?",
        "നമസ്കാരം! ആരെയാണ് അന്വേഷിക്കുന്നത്?",
        "വീണ്ടും കാണാം.",
        "അതെ.",
        "അല്ല.",
        "എനിക്ക് മലയാളം അറിയാം.",
        "നിങ്ങൾ ഇവിടെത്തന്നെയാണ്.",
    ],
    "mr-IN": [
        "या क्रमाने जा. {}.",
        "{} जवळ विचारा.",
        "पत्ता आहे {}.",
        "मला माहीत नाही.",
        "माफ करा, आता मदत करता येणार नाही.",
        "तुम्ही कोणाबद्दल किंवा कोणत्या ठिकाणाबद्दल विचारत आहात?",
        "नमस्कार! कोणाला शोधत आहात?",
        "पुन्हा भेटू.",
        "हो.",
        "नाही.",
        "मला मराठी येते.",
        "तुम्ही इथेच आहात.",
    ],
    "gu-IN": [
        "આ ક્રમમાં જાઓ. {}.",
        "{} પાસે પૂછો.",
        "સરનામું છે {}.",
        "મને ખબર નથી.",
        "માફ કરશો, અત્યારે મદદ કરી શકું તેમ નથી.",
        "તમે કોની કે કઈ જગ્યાની વાત કરો છો?",
        "નમસ્તે! કોને શોધો છો?",
        "આવજો.",
        "હા.",
        "ના.",
        "મને ગુજરાતી આવડે છે.",
        "તમે અહીં જ છો.",
    ],
    "pa-IN": [
        "ਇਸ ਕ੍ਰਮ ਵਿੱਚ ਜਾਓ। {}।",
        "{} ਕੋਲ ਪੁੱਛੋ।",
        "ਪਤਾ ਹੈ {}।",
        "ਮੈਨੂੰ ਨਹੀਂ ਪਤਾ।",
        "ਮਾਫ਼ ਕਰਨਾ, ਹੁਣ ਮਦਦ ਨਹੀਂ ਕਰ ਸਕਦਾ।",
        "ਤੁਸੀਂ ਕਿਸ ਬਾਰੇ ਜਾਂ ਕਿਹੜੀ ਥਾਂ ਬਾਰੇ ਪੁੱਛ ਰਹੇ ਹੋ?",
        "ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ! ਕਿਸ ਨੂੰ ਲੱਭ ਰਹੇ ਹੋ?",
        "ਫਿਰ ਮਿਲਾਂਗੇ।",
        "ਹਾਂ।",
        "ਨਹੀਂ।",
        "ਮੈਨੂੰ ਪੰਜਾਬੀ ਆਉਂਦੀ ਹੈ।",
        "ਤੁਸੀਂ ਇੱਥੇ ਹੀ ਹੋ।",
    ],
    "od-IN": [
        "ଏହି କ୍ରମରେ ଯାଆନ୍ତୁ। {}।",
        "{} ପାଖରେ ପଚାରନ୍ତୁ।",
        "ଠିକଣା ହେଉଛି {}।",
        "ମୁଁ ଜାଣିନାହିଁ।",
        "କ୍ଷମା କରନ୍ତୁ, ଏବେ ସାହାଯ୍ୟ କରିପାରିବି ନାହିଁ।",
        "ଆପଣ କାହା ବିଷୟରେ ବା କେଉଁ ଜାଗା ବିଷୟରେ ପଚାରୁଛନ୍ତି?",
        "ନମସ୍କାର! କାହାକୁ ଖୋଜୁଛନ୍ତି?",
        "ବିଦାୟ।",
        "ହଁ।",
        "ନା।",
        "ମୁଁ ଓଡ଼ିଆ କହିପାରେ।",
        "ଆପଣ ଏଠାରେ ଅଛନ୍ତି।",
    ],
}
PHRASES = {lang: dict(zip(KEYS, row, strict=True)) for lang, row in ROWS.items()}


def offline_question(text):
    """Simple test parser. For free-form multilingual speech use the Sarvam provider."""
    lower = text.casefold().strip(" .?!")
    if lower in ("bye", "goodbye", "thanks", "धन्यवाद"):
        return Question(intent="end")
    if lower in ("hi", "hello", "namaste", "नमस्ते"):
        return Question(intent="greet")
    if lower in ("repeat", "again", "दोहराएँ"):
        return Question(intent="repeat")
    if lower.startswith(
        ("next", "then", "after ", "what next", "and then", "more", "आगे", "फिर")
    ):
        return Question(intent="next", via=text[6:] if lower.startswith("after ") else "")
    if lower.startswith("is it at "):
        return Question(intent="confirm", via=text[9:])
    if lower in ("directions", "how do i get there", "route", "where is it"):
        return Question(intent="route")
    if lower in ("who can help", "who should i ask"):
        return Question(intent="refer")
    return Question(intent="locate", target=text)
