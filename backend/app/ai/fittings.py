"""Understands requests about furniture, toilets, cupboards, ceilings and switches in the built-in chat parser."""
import re
from ..interior.catalog import EXTRAS, STYLES, USUAL

L = r"(?<![a-zA-Z])l\s*-?\s*(?:shape\w*|type)|எல்\s*(?:வடிவ|ஷேப்)\S*"
U = r"(?<![a-zA-Z])u\s*-?\s*(?:shape\w*|type)|யூ\s*(?:வடிவ|ஷேப்)\S*"
CUPBOARD = r"cup\s*boards?|wardrobes?|almirahs?|almaris?|அலமாரி\S*|கப்போர்ட\S*"
TV = r"\btv\b|t\.v\.?|\btelevisions?\b|டிவி\S*|தொலைக்காட்சி\S*"
SWITCH = r"\bswitch(?:es)?\b|சுவிட்ச\S*"
CEILING = r"(?:false|pop|gypsum)?\s*ceilings?\b|(?:ஃ?பால்ஸ்\s*)?சீலிங்\S*|கூரை\S*"
KITCHEN = r"kitchen|சமையல|கிச்சன்"
# (part, words that name the thing, words for each choice)
CHOICES: list[tuple[str, str, dict[str, str]]] = [
    ("toilet", r"\b(?:indian|western|english)\b(?!\s*(?:side|wall|corner|direction|kitchen|house|part))|\bsquat\w*|இந்திய\S*|வெஸ்டர்ன்\S*|மேற்கத்திய\S*", {"indian": r"indian|squat|இந்திய", "western": r"western|english|வெஸ்டர்ன்|மேற்கத்திய"}),
    ("bed", r"\b(?:single|double|queen|king)\s*-?\s*(?:size\w*)?\s*(?:beds?|cots?)\b(?!\s*rooms?)|(?:சிங்கிள்|டபுள்|குயின்|கிங்)\s*(?:சைஸ்\s*)?(?:கட்டில்|பெட்)(?!ரூம)\S*",
     {"single": r"single|சிங்கிள்", "double": r"double|டபுள்", "queen": r"queen|குயின்", "king": r"king|கிங்"}),
    ("ceiling", CEILING, {"plain": r"plain|normal|simple|\bno\b|without|remove|don'?t|சாதாரண|வேண்டாம்|நீக்", "border": r"border|cove|peripheral|sides?|edges?|ஓர", "full": r"full|false|pop|gypsum|முழு|பால்ஸ்"}),
    ("switches", SWITCH, {"smart": r"smart|wi-?fi|ஸ்மார்ட்", "modular": r"modular|மாடுலர்", "piano": r"piano|ordinary|normal|old|சாதாரண|பியானோ"}),
    ("tv", TV, {"full": r"full|wall\s*unit|முழு", "slab": r"slab|float\w*|shelf|hang\w*|ஸ்லாப்", "cabinet": r"cabinet|stand\w*|ஸ்டாண்ட்"}),
    ("sofa", r"\bsofas?\b|சோபா\S*", {"l": L, "two": r"\b(?:2|two)\b|இரண்டு", "three": r"\b(?:3|three)\b|மூன்று"}),
    ("table", r"\b(?:4|6|8|four|six|eight)\s*-?\s*seat\w*(?:\s*dining)?\s*(?:tables?)?|dining\s*tables?|உணவு\s*மேசை\S*|டைனிங்\s*டேபிள்\S*",
     {"four": r"\b(?:4|four)\b", "six": r"\b(?:6|six)\b", "eight": r"\b(?:8|eight)\b"}),
    ("cabinets", CUPBOARD + r"|\bshel(?:f|ves)\b|\bcabinets?\b", {"open": r"open|shel(?:f|ves)|திறந்த", "closed": r"closed?|doors?|shutters?|கதவு"}),
    ("wardrobe", CUPBOARD, {"sliding": r"slid\w*|நகரும்|ஸ்லைடிங்", "hinged": r"hinge\w*|swing|கீல்", "open": r"open|without doors|no doors|திறந்த"}),
    ("counter", KITCHEN, {"l": L, "u": U, "parallel": r"parallel|two[- ]sided?|both sides|இரண்டு பக்க", "straight": r"straight|one[- ]sided?|single (?:side|wall)|ஒரு பக்க"}),
]
CAR_TYPES = {"hatchback": r"hatch\s*-?\s*back|small\s*car|ஹேட்ச்\S*|சின்ன\s*கார்\S*", "sedan": r"\bsedans?\b|\bsaloon\b|செடான்\S*", "suv": r"\bs\.?u\.?v\.?s?\b|எஸ்\s*யூ\s*வி\S*",
             "muv": r"\b[mM][pPuU][vV]s?\b|\b(?:7|seven)\s*-?\s*seat\w*\s*(?:car|vehicle)|\bvan\b|எம்\s*யூ\s*வி\S*|வேன்\S*", "4x4": r"\b4\s*[x×]\s*4\b(?!\s*(?:ft|feet|m\b))|\bfour by four\b|\boff\s*-?\s*road\w*|4\s*வீல்\S*", "jeep": r"\bjeeps?\b|ஜீப்\S*"}
CHOICES[:0] = [
    ("car", "|".join(CAR_TYPES.values()), CAR_TYPES),
    ("lights", r"\b(?:spot|cove|strip|down|wall|fancy|simple|tube|ceiling|led)\s*-?\s*lights?\b|\blights?\b|\blighting\b|விளக்கு\S*",
     {"simple": r"simple|only tube|tube\s*lights? only|\bno\b|without|remove|don'?t|சாதாரண|வேண்டாம்|நீக்", "full": r"spot|cove|strip|down|fancy|wall\s*light|ceiling\s*light|\bled\b|\ball\b|ஸ்பாட்|ஸ்ட்ரிப்|சுவர்|அலங்கார"}),
    ("walltiles", rf"(?:bath\s*rooms?|toilets?|{KITCHEN})\s*(?:\d\s*)?walls?\b|\bwall\s*tiles?\b|\b(?:subway|mosaic)\b|splash\w*|சுவர்\s*டைல்\S*|குளியலறை\S*\s*சுவர்\S*",
     {"white": r"white|plain|வெள்ளை", "marble": r"marble|மார்பிள்", "subway": r"subway|small brick|metro", "mosaic": r"mosaic|மொசைக்", "athangudi": r"athangudi|chettinad|pattern\w*|ஆத்தங்குடி", "slate": r"slate|dark|grey|gray|black|சாம்பல்"}),
]
CHOICES += [
    ("feature", r"\bwalls?\b|\bwall\s*papers?\b|சுவர்\S*|வால்பேப்பர்\S*",
     {"none": r"plain|simple|normal|\bno\b|without|remove|don'?t|சாதாரண|வேண்டாம்|நீக்", "panels": r"panel\w*|wood\w*|மர", "brick": r"brick\w*|செங்கல்", "stone": r"\bstone\w*|\bகல்", "leaves": r"lea(?:f|ves)\w*|floral|flower\w*|(?:^|\s)wall\s*papers?$|இலை", "stripes": r"strip\w*|கோடு",
      "geometry": r"geometr\w*|pattern\w*|triangle\w*|வடிவியல்"}),
    ("floor", r"\bfloor(?:ing|s)?\b(?!\s*(?:plan|\d))|\btiles?\b|தரை\S*|டைல்\S*",
     {"marble": r"marble|மார்பிள்", "granite": r"granite|கிரானைட்", "wood": r"wood\w*|plank\w*|laminate|மர", "terracotta": r"terra\s*cotta|clay|டெரகோட்டா", "athangudi": r"ath?(?:th?)?angudi|chettinad|pattern\w*|ஆத்தங்குடி",
      "checks": r"check\w*|chess|black and white|கட்டம்", "stone": r"\bkota\b|\bstone\b|கோட்டா", "antiskid": r"anti\s*-?\s*(?:skid|slip)|non\s*-?\s*slip|வழுக்காத", "paver": r"paver\w*|பேவர்", "vitrified": r"vitrified|plain|normal|விட்ரி\S*"}),
]
# Colour words: the set that suits the whole house, and a light and a strong shade for one room
HUES: list[tuple[str, str, str]] = [
    (r"navy|dark blue|கருநீல", "navy", "#a9bccb"), (r"\bblue\b|\bsky\b|நீல", "sky", "#cfe3ec"), (r"\bmint\b|\bteal\b", "mint", "#cfe7dd"), (r"\bgreen\b|\bolive\b|பச்சை", "leaf", "#d5e0c5"),
    (r"yellow|mustard|gold|மஞ்சள்", "mustard", "#f7e6b0"), (r"\borange\b|terra\s*cotta|ஆரஞ்சு|டெரகோட்டா", "terracotta", "#f3cdb2"), (r"sandal\w*|\bbrown\b|\bbeige\b|சந்தன|பழுப்பு", "sandal", "#eedbb9"),
    (r"chettinad|traditional|\bred\b|maroon|செட்டிநாடு|பாரம்பரிய|சிவப்பு", "chettinad", "#ecc6b6"), (r"\bpink\b|\brose\b|இளஞ்சிவப்பு|ரோஜா", "rose", "#f3d6d3"), (r"violet|purple|lavender|lilac|ஊதா|லாவெண்டர்", "lavender", "#ddd2ea"),
    (r"\bgr[ea]y\b|graphite|\bblack\b|சாம்பல்|கருப்பு", "graphite", "#d9dcdb"), (r"\bwhite\b|ivory|cream|வெள்ளை|தந்த|கிரீம்", "ivory", "#fbf7ee"),
]
PAINT = r"\bpaint\w*|\bcolou?r\w*|பெயிண்ட்\S*|வண்ண\S*|நிற(?!ு)\S*|கலர்\S*"
OUTSIDE: list[tuple[str, str, dict[str, str]]] = [
    ("railing", r"\brailings?\b|\bhand\s*rails?\b|\bbalcony\b|கைப்பிடி\S*", {"glass": r"glass|கண்ணாடி", "steel": r"steel|\brods?\b|metal|ஸ்டீல்|கம்பி", "jali": r"\bja+li\b|block\w*|ஜாலி", "wall": r"\bwall\b|solid|சுவர்"}),
    ("terrace", r"\bterrace\s*(?:floor\w*|tiles?)|\b(?:floor\w*|tiles?)\b.*\bterrace\b|மாடித்?\s*தரை\S*", {"cool": r"cool\w*|white|வெள்ளை", "terracotta": r"terra\s*cotta|clay|டெரகோட்டா", "athangudi": r"ath?(?:th?)?angudi|pattern\w*|ஆத்தங்குடி", "stone": r"stone|கல்"}),
    ("drive", r"\b(?:drive\s*way|path\w*|car\s*way|walk\s*way)\b|பாதை\S*", {"checks": r"check\w*|கட்டம்", "stone": r"stone|கல்", "concrete": r"concrete|cement|கான்கிரீட்", "paver": r"paver\w*|பேவர்"}),
    ("cladding", r"\b(?:cladding|elevation|front|exterior|out\s*side)\b|முன்புற\S*|முகப்பு\S*|வெளிப்புற\S*", {"wood": r"wood\w*|மர", "brick": r"brick\w*|செங்கல்", "stone": r"\bstone\w*|கல்", "tiles": r"\btiles?\b|டைல்", "ribs": r"\bribs?\b|groove\w*|lines", "none": r"paint only|no cladding|plain"}),
]
ITEMS: list[tuple[str, str]] = [
    ("study", r"(?:study|computer|work)\s*(?:tables?|desks?)|\bdesks?\b|படிப்பு\s*மேசை\S*"), ("dresser", r"dress(?:ing|er)\s*(?:tables?)?|அலங்கார\s*மேசை\S*"),
    ("washer", r"washing\s*machines?|washers?\b|(?:வாஷிங்\s*மெஷின்|சலவை\s*இயந்திர)\S*"), ("shoes", r"shoe\s*(?:racks?|stands?|cabinets?)|காலணி\s*\S*|ஷூ\s*ரேக்\S*"),
    ("coffee", r"(?:coffee|centre|center|tea)\s*tables?|காபி\s*மேசை\S*"), ("table", r"dining\s*tables?|உணவு\s*மேசை\S*|டைனிங்\s*டேபிள்\S*"),
    ("basin", r"(?:wash|hand)\s*-?\s*basins?|\bbasins?\b|வாஷ்\s*பேசின்\S*|கை\s*கழுவும்\s*\S*"), ("bedside", r"(?:bed\s*)?side\s*tables?"),
    ("bed", r"\b(?:beds?|cots?)\b(?!\s*rooms?)|கட்டில\S*"), ("wardrobe", CUPBOARD), ("tv", rf"(?:{TV})(?:\s*(?:units?|slabs?|stands?|cabinets?))?"),
    ("sofa", r"\bsofas?\b|சோபா\S*"), ("fridge", r"\bfridges?\b|refrigerators?|ஃ?பிரிட்ஜ\S*"), ("altar", r"(?:pooja|puja|god)\s*(?:shel(?:f|ves)|altars?|mandirs?|stands?|units?)|பூஜை\s*மேடை\S*"),
    ("toilet", r"\bcommodes?\b|\bclosets?\b"), ("shower", r"\bshowers?\b|ஷவர்\S*"),
]
ITEMS_BY_KIND = dict(ITEMS)
ADD = r"\badd\b|\bwant\b|\bneed\b|\binclude\b|\bgive\b|சேர்|வேண்டும்"
TAKE = r"\bremove\b|\bdelete\b|\btake out\b|\bno\b|\bwithout\b|don'?t (?:want|need)|நீக்க|வேண்டாம்|எடுத்து"
MOVE = r"\bmove\b|\bshift\b|\bput\b|\bplace\b|\bkeep\b|நகர்த்த|மாற்ற|வை(?:க்க|யுங்கள்)?(?!\w)|போடு"


def _find(words: str, t: str):
    return re.search(words, t, re.I)


def choice(t: str) -> tuple[str, str, str] | None:
    """(part, choice, the text with the request taken out)."""
    for part, noun, options in CHOICES:
        m = _find(noun, t)
        if not m or (part == "cabinets" and not _find(KITCHEN, t)):
            continue
        hit = next(((k, h) for k, words in options.items() if (h := _find(words, t))), None)
        if hit is None:
            continue
        rest, spans = t, sorted([m.span(), hit[1].span()])
        if spans[1][0] < spans[0][1]:                           # "simple lights": one inside the other
            spans = [(spans[0][0], max(spans[0][1], spans[1][1]))]
        for a, b in reversed(spans):
            rest = rest[:a] + " " + rest[b:]
        return part, hit[0], rest
    return None


def outside(t: str) -> dict[str, str]:
    """Materials for the outside of the house."""
    for part, noun, options in OUTSIDE:
        if _find(noun, t) and (hit := next((k for k, words in options.items() if _find(words, t)), None)):
            return {part: hit}
    return {}


def hue(t: str) -> tuple[str, str] | None:
    """(colour set for the house, light shade for one room)."""
    return next(((name, shade) for words, name, shade in HUES if _find(words, t)), None)


def item(t: str) -> tuple[str, str] | None:
    """(fitting, the text without its name)."""
    for kind, words in ITEMS:
        if m := _find(words, t):
            return kind, t[:m.start()] + " " + t[m.end():]
    return None


def homes(kind: str) -> set[str]:
    """Room types that can have this fitting."""
    out = {t for t, kinds in USUAL.items() if kind in kinds} | set(EXTRAS.get(kind, ()))
    return out | {"bedside": {"bedroom"}, "coffee": {"hall"}}.get(kind, set())


def style_homes(part: str) -> set[str]:
    return set(STYLES[part][0]) | set(EXTRAS.get(part, ()))


def first_home(kind: str) -> set[str]:
    """Where it usually goes when the user does not say."""
    return {t for t, kinds in USUAL.items() if kind in kinds} or {EXTRAS.get(kind, ("",))[0]} | ({"hall"} if kind == "coffee" else {"bedroom"} if kind == "bedside" else set())
