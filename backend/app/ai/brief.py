"""Reads a whole wish for a house, the way people say it: long, without full stops, in English, Tamil or a mix.

The text becomes a row of known words: rooms, things for the garden, places, floors, and words such as "behind" and "between".
Who a word belongs to is decided by where it stands. "On the left side I want a pooja room and the right side a kitchen": a place
just before a wish goes with what comes next, any other place with what came before.
Nothing is guessed: a wish that is not understood is named in the reply.
"""
import re
import zlib
from dataclasses import dataclass, field
from ..geometry import yard
from ..geometry.plot import seen_from
from ..interior import things
from ..ops.engine import APART, OTHER
from ..ops.fittings import LOOKS
from ..schemas.operations import Operation
from ..schemas.plan import Plan
from . import explainer, fittings
from .explainer import kind_name, say
from .parser import KIND_WORDS, NUM, UNIT, spoken
from .parser import NUMBERS as PLAIN_NUMBERS

NUMBERS = {**PLAIN_NUMBERS, "six": 6, "oru": 1, "onnu": 1, "rendu": 2, "randu": 2, "irandu": 2, "moonu": 3, "munu": 3, "moondru": 3, "naalu": 4, "nalu": 4, "anju": 5, "ainthu": 5}

ROOMS = {
    "balcony": r"balcon(?:y|ies)|பால்கனி\S*",
    "dressing": r"(?:dressing|walk\s*-?\s*in)\s*(?:rooms?|areas?|closets?|wardrobes?)|உடை\s*மாற்றும்\s*அறை\S*",
    "store": r"store\s*-?\s*rooms?|storage(?:\s*(?:rooms?|areas?))?|pantry|சேமிப்பு\s*அறை\S*|ஸ்டோர்\s*ரூம்\S*",
    "utility": r"utilit(?:y|ies)(?:\s*(?:rooms?|areas?))?|laundry(?:\s*(?:rooms?|areas?))?|wash\s*area|யூட்டிலிட்டி\S*",
    "sitout": r"sit\s*-?\s*outs?|verandahs?|verandas?|thinnai|திண்ணை\S*|வராண்டா\S*",
    "theatre": r"(?:home\s*)?(?:theat(?:re|er)s?|cinema)(?:\s*rooms?)?|தியேட்டர்\S*",
    "library": r"librar(?:y|ies)|reading\s*rooms?|நூலக\S*",
    "study": r"study(?!\s*(?:table|desk))(?:\s*rooms?)?|படிப்பு?\s*அறை\S*|படிக்கும்\s*அறை\S*",
    "office": r"(?:home\s*)?office(?:\s*rooms?)?|அலுவலக\S*",
    "servant": r"(?:servant|maid|driver|helper)'?s?\s*rooms?",
    "prayer": r"(?:christian|muslim|islamic|namaz|catholic)\s*prayer\s*(?:rooms?|halls?)?|(?:namaz|salah)\s*rooms?",
    "courtyard": r"(?:open\s*)?court\s*-?\s*yards?|\bnadu\s*-?\s*mu(?:t|tt|d|dd|dr|tr)[ah]\w*|\bmut+r?am\b|open\s*to\s*sky\s*(?:area|space)?|முற்ற\S*",
    "shop": r"\bshops?\b(?:\s*(?:rooms?|space|area))?|கடை(?:கள்)?(?=\s|$)\S*",
    "gym": r"gym(?:nasium)?s?(?:\s*rooms?)?|(?:exercise|workout|fitness|yoga)\s*(?:rooms?|areas?)|உடற்பயிற்சி\s*\S*|ஜிம்\S*",
}
OLD = {**KIND_WORDS,
       "bedroom": rf"(?:master\s*)?(?:guest\s*|kids?\s*|children'?s?\s*|parents?'?\s*)?(?:{KIND_WORDS['bedroom']})|(?:master|guest|kids?|child(?:ren)?'?s?|parents?'?|sons?'?|daughters?'?)\s*rooms?|(?<=\d )beds?\b|(?<=one )room\b(?!\s*(?:should|must|has))",
       "bathroom": rf"(?:common\s*)?(?:{KIND_WORDS['bathroom']})",
       "pooja": r"(?:pooja+i?|puja|prayer|poojai)(?:\s*(?:room|arai))?s?|(?:பூஜை|பூசை|சாமி)\s*(?:அறை|யறை|ரூம்)\S*|(?:temple|mandir)\s*room",
       "stair": r"\bsta(?:ir|re)\s*-?\s*(?:cases?|ways?)|\bstairs?|மாடி\s*ப்?படி\S*|படிக்கட்ட\S*|படி(?:க்கும்|கள்\S*)",
       "kitchen": KIND_WORDS["kitchen"] + r"|samayal\s*(?:arai|ulla)?"}
STATUES = {
    "buddha": r"bu+d+h?a(?:'?s)?|புத்த\S*", "saibaba": r"(?:shirdi\s*)?sai\s*-?\s*ba+ba(?:'?s)?|(?:ஷீரடி\s*)?சாய்\s*பாபா\S*", "ganesha": r"gan(?:esh[a]?|apath?[iy])|vina?yag?k?ar?|pillai?yar|விநாயக\S*|பிள்ளையா\S*|கணபதி\S*",
    "krishna": r"krishna[n]?|radha\s*krishna|கிருஷ்ண\S*", "lakshmi": r"lakshmi|laxmi|லட்சுமி\S*|மகாலட்சுமி\S*", "murugan": r"murugan?|முருக\S*", "shiva": r"shiva|sivan?|nataraja[r]?|lingam|சிவ(?:ன்|லிங்க)\S*|நடராஜ\S*",
    "saraswati": r"sarasw?ath?i|சரஸ்வதி\S*", "perumal": r"perumal|venkateswara|balaji|vishnu|பெருமாள்\S*", "amman": r"amman|durga|kali|அம்மன்\S*", "jesus": r"jesus|christ|இயேசு\S*", "mary": r"(?:mother\s*)?mary|மாதா\S*",
    "angel": r"angels?", "elephant": r"elephants?|யானை\S*", "lion": r"lions?|சிங்க\S*", "horse": r"horses?|குதிரை\S*",
}
WHO = "|".join(STATUES.values())
FEATURES = {
    "statue": rf"(?:(?:{WHO})\s*)?(?:statues?|idols?|sculptures?|சிலை\S*)(?:\s*of\s*(?:lord\s*|a\s*)?(?:{WHO}))?|(?:lord\s*|god\s*)?(?:{WHO})",
    "pool": r"swimming\s*pools?|\bpools?\b|நீச்சல்\s*குள\S*",
    "fountain": r"(?:water\s*)?fountains?|நீரூற்று\S*", "pond": r"(?:lotus|fish|water|koi|lily)?\s*\bponds?\b|(?:தாமரை\s*)?குள(?:ம்|த்|ங்)\S*",
    "swing": r"\bswings?\b|\bjhoola\b|\boonjal\b|\bunjal\b|ஊஞ்ச\S*", "gazebo": r"gazebos?|pavilions?|garden\s*huts?|மண்டப\S*", "bench": r"(?:garden\s*|stone\s*)?bench(?:es)?|பெஞ்ச\S*",
    "skylight": r"sky\s*-?\s*lights?|roof\s*windows?|ஸ்கைலைட்\S*",
    "well": r"(?<=a )wells?\b(?!\s*(?:design|plan|ventil|lit))|water\s*wells?|(?<=, )wells?\b(?=\s*(?:,|\.|and\b|$))|(?<=and )wells?\b(?=\s*(?:,|\.|in\b|at\b|behind\b|$))|\bkinaru\b|கிணறு\S*|கிணற்\S*", "tulsi": r"(?:tulsi|thulasi|tulasi)(?:\s*(?:madam|maadam|plants?|pots?))?|துளசி\s*(?:மாட\S*|செடி\S*)?",
    "slide": r"(?:kids?\s*|children'?s?\s*)?(?:slides?|play\s*areas?|play\s*grounds?)", "lamp": r"garden\s*(?:lamps?|lights?)|lamp\s*posts?",
    "planter": r"planters?|plant(?:er)?\s*(?:beds?|box\w*)|செடிப்\s*பாத்தி\S*",
    "tree": r"(?:mango|coconut|neem|banyan|palm|jackfruit|guava)?\s*\btrees?\b|(?:மா|தென்னை|வேப்ப)?\s*மர(?:ம்|ங்கள்)(?=\s|$)\S*", "plant": r"(?:indoor|potted)\s*plants?|plants?\s*pots?|flower\s*pots?",
    "garden": r"gardens?|lawns?|greenery|landscap\w*|green\s*space|\bthott?am\b|தோட்ட\S*|புல்வெளி\S*",
}
LOOK_WORDS = {
    "traditional": r"(?:traditional|chettinad|kerala|heritage|village|old|tamil)\s*(?:style\w*|type|look\w*|design\w*|model|house|home|villa)|traditional|chettinad|பாரம்பரிய\S*|செட்டிநாடு\S*",
    "modern": r"modern|contemporary|நவீன\S*|மாடர்ன்\S*", "classic": r"classic\w*|colonial|european|roman|palace|royal|luxur\w*|villa", "minimal": r"minimal\w*|simple\s*(?:style|look|design|house|home)|எளிய\S*",
    "tropical": r"tropical|resort|farm\s*house|nature|bali\w*|eco\b",
}
NOT_YET = {                                   # what this way of planning a house has no place for. The answer says why, and what comes closest
    "basement": r"basements?|cellars?|under\s*ground\s*(?:floor|room|parking|garage)|அடித்தள\S*", "double_height": r"double\s*height\w*|high(?:er)?\s*ceilings?",
    "helipad": r"heli\s*-?\s*pads?",
}
OBJECTS = {k: rf"(?<![a-zA-Z])(?:{t.words})(?![a-zA-Z])" for k, t in things.THINGS.items() if k not in NOT_YET}
SMALL_NUM = "|".join(NUMBERS)
FLOORS = {0: r"ground\s*floor|\bkeezh?a\b|\bdown\b(?=\s*(?:with|,|\.|$))|down\s*stairs|down\s*floor|தரை\s*(?:த்)?\s*தள\S*|கீழ்\s*(?:த்)?\s*தள\S*|கீழே", 1: r"(?:first|1st)\s*floor|up\s*stairs|upper\s*floor|top\s*floor|\bmel\s*maadi\w*|\bmaadi(?:la|yil)\b|முதல்\s*(?:மாடி|தள)\S*|மேல்\s*(?:மாடி|தள)\S*|மேலே|மாடியில்",
          2: r"(?:second|2nd)\s*floor|இரண்டாவது\s*(?:மாடி|தள)\S*|இரண்டாம்\s*(?:மாடி|தள)\S*", 3: r"(?:third|3rd)\s*floor|மூன்றாவது\s*(?:மாடி|தள)\S*"}
HAND = r"(?:\s*-?\s*(?:hand)?\s*(?:side|corner|most|part|pakkam|பக்க\S*|புற\S*))"
PLACES = {
    "left": rf"\bleft\b{HAND}*|(?:idathu|edathu)\s*pakkam|இடது{HAND}?|இடப்பக்க\S*", "right": rf"\bright\b{HAND}*|valathu\s*pakkam|வலது{HAND}?|வலப்பக்க\S*",
    "middle": r"(?:in|at)\s*(?:the\s*)?(?:cent(?:er|re)|middle)(?!\s*of)(?:\s*of\s*(?:the\s*)?(?:house|home))?|centrally",
    "front": rf"(?:in\s*)?(?:the\s*)?front(?!\s*(?:of|door|elevation|wall|gate)){HAND}?(?:\s*of\s*(?:the\s*)?(?:house|home))?|(?:in\s*)?front\s*of\s*(?:the\s*|my\s*)?(?:house|home)|(?:vee?tt?u\w*\s*)?\bmunn?adi\b|near\s*(?:the\s*)?(?:entrance|gate|road)|வீட்டின்\s*முன்\S*|வீட்டுக்கு\s*முன்\S*|முன்\s*(?:பக்க|புற)\S*",
    "back": rf"(?:in\s*|at\s*)?(?:the\s*)?(?:back|rear){HAND}(?!\s*of\s*(?:that|it|the\s*(?!house|home)))(?:\s*of\s*(?:the\s*)?(?:house|home))?|(?:at|in)\s*the\s*(?:back|rear)(?!\s*(?:of|side|to)\b)|back\s*yard|(?:vee?tt?u\w*\s*)?\bpinn?adi\b|behind\s*(?:the\s*|my\s*)?(?:house|home)|வீட்டின்\s*பின்\S*|வீட்டுக்கு\s*பின்\S*|பின்\s*(?:பக்க|புற)\S*",
    "N": r"\bnorth\b|வடக்க\S*", "S": r"\bsouth\b|தெற்க\S*", "E": r"\beast\b|கிழக்க\S*", "W": r"\bwest\b|மேற்க\S*",
}
RELATIONS = {
    "between": r"(?:in\s*)?bet(?:ween|wen)", "Tbetween": r"இடையில்|இடையே|நடுவே",
    "within": r"(?:in|at|on)?\s*(?:the\s*)?(?:middle|cent(?:er|re))\s*of|\binside\s*(?:of\s*)?|\bin(?:to)?\s+(?:the\s+|my\s+|our\s+|an?\s+)?(?:(?:small|big|little|large|nice|lotus|fish|water|lily|koi)\s+){0,2}(?=hall|living|bed|dining|pooja|puja|balcon|sit|verand|garden|lawn|pond|pool|master|main\s*b|kitchen|bath|toilet|guest|kids|parents|study|office|library|gym|family|stair|store|utility|court|zqroom|home\s*th|theat|lounge|passage)", "Twithin": r"நடுவில்|மத்தியில்|உள்ளே",
    "behind": r"behind|(?:at\s*|in\s*|on\s*)?(?:the\s*)?back\s*(?:side\s*)?(?:of|to)|after\s*(?=that|the\s*(?:pond|statue|fountain))", "Tbehind": r"பின்னால்|பின்னாடி|பின்னே|பின்(?=\s)",
    "opposite": r"(?:exact(?:ly)?\s*)?(?:opposites?|facing|across)(?:\s*(?:to|from|of))?", "Topposite": r"எதிரே|எதிரில்|எதிராக",
    "near": r"near(?:\s*(?:to|by))?|besides?|next\s*to|adjacent\s*to|close\s*to|along\s*with|by\s*the\s*side\s*of|in\s*front\s*of|\b(?:above|over|under|below)\s+(?=the\s|my\s|stair|hall)|\bfor\s+(?=(?:the\s+|my\s+)?(?:hall|kitchen|bed|bath|pooja|master|kids|guest|zqroom))", "Tnear": r"அருகில்|அருகே|பக்கத்தில்|பக்கத்துல|முன்னால்",
}
QUALITIES = {
    "bath": r"(?:with\s*)?(?:an?\s*)?(?:attach(?:ed|ing|ment)?|en\s*-?\s*suite|own|private|separate)\s*(?:bath\s*rooms?|baths?|toilets?|wash\s*rooms?|rest\s*rooms?)|\battached\b(?!\s*(?:to|balcon))|en\s*-?\s*suite|(?:இணைந்த|இணைக்கப்பட்ட|அட்டாச்ட்?)\s*(?:குளியல|பாத்ரூம்|கழிவறை)\S*",
    "lshape": r"\bl\s*-?\s*(?:shaped?|type|model)|எல்\s*(?:வடிவ|ஷேப்)\S*",
    "master": r"\bmasters?\b|மாஸ்டர்", "open": r"\bopen(?:ed)?\b(?!\s*(?:to|towards|into|space|area|terrace))|open\s*(?:type|concept|style)|திறந்த\S*|ஓபன்",
    "wide": r"\b(?:wide|spacious|big(?:ger|gest)?|large|huge|broad|periya|perusa)\b|அகலமா\S*|பெரிய|விசாலமா\S*", "temple": r"\btemple\b|\bmandir\b|\bkovil\b|\bkoil\b|கோவில்\S*|கோயில்\S*",
    "wood": r"\bwood(?:en)?\b|\bteak\b|மரத்தால\S*|மரப்|மர(?=\s*(?:ப்?படி|மாடி))", "glass": r"\bglass\b|கண்ணாடி\S*", "steel": r"\bsteel\b|\bmetal\b|ஸ்டீல்", "stone": r"\b(?:granite|marble)\b|கிரானைட்",
}
WANT = r"\b(?:i|we)\s*(?:also\s*)?(?:need|want|like|prefer|wish)(?:\s*to\s*have)?\b|\bi(?:'d| would) like\b|\b(?:there|it)\s*(?:should|must|has\s*to|will)\s*(?:be|have)\b|\bthere\s*(?:is|are)\b|\bshould\s*be\s*there\b|\b(?:give|make|add|put|keep|place|build|include|provide)\s*(?:me|us)?\b|\bplease\b"
SAME = r"\b(?:that|it|this|those|these|them)\b|\b(?:both|each|every|all)(?:\s*(?:of\s*(?:them|the)|the))?(?:\s*(?:bed\s*)?rooms?)?\b|\brooms?\b(?=\s*(?:should|must|have|has|with))|இரண்டிலும்|ஒவ்வொரு\s*\S*"
TEMPLE = r"(?:like|as|in)\s*(?:a\s*|an\s*|the\s*)?(?:temple|mandir|kovil)(?:\s*(?:structure|style|shape|type|model))?|temple\s*(?:style|type|like|model|shaped?|structure|look\w*)|temple"


def _named(prefix: str, words: dict) -> list[str]:
    return [f"(?P<{prefix}{k}>{v})" for k, v in words.items()]


TOKENS = re.compile(("|".join([
    r"(?P<low>\b(?:no|without|not)\s+(?:a\s*|any\s*|the\s*)?(?:first|1st|upper|second)\s*floors?|\bonly\s*(?:the\s*)?ground\s*floor|\bground\s*floor\s*only)",
    r"(?P<no>\b(?:do\s*not|don'?t)\s*(?:want|need|like)\b(?:\s*an?\b)?|\bno\s+need\s*(?:of|for)?|\bcan(?:'?t|\s*not)\s*(?:climb|use)\b|\bno\b|\bwithout\b)", r"(?P<tano>வேண்டாம்|\bvendam\b|\bvenda+m?\b)",
    r"(?P<bhk>(?P<bhkn>[1-6])\s*-?\s*(?:bhk|பிஎச்கே))",
    rf"(?P<size>(?P<sw>\d+(?:\.\d+)?)\s*{UNIT}?\s*(?:x|by|\*|×)\s*(?P<sd>\d+(?:\.\d+)?)\s*(?P<su>{UNIT})?)",
    *_named("Z", FLOORS), r"(?P<face>(?:north|south|east|west|வடக்கு|தெற்கு|கிழக்கு|மேற்கு)\s*-?\s*(?:facing|face|பார்த்த|முகம்)\S*)",
    r"(?P<cars>\b(?:2|3|4|two|three|four|double)\s*cars?\b|(?:இரண்டு|மூன்று)\s*கார்\S*)",
    r"(?P<levels>\bg\s*\+\s*[1-3]\b|\bduplex\b|\btriplex\b|\b(?:[1-4]|one|two|three|four|single|double)\s*-?\s*(?:floors?|store?y(?:ed|s)?|stor(?:ies|ied)|levels?)\b|(?:இரண்டு|மூன்று|[2-4])\s*(?:மாடி|தள)\S*)",
    r"(?P<roof>(?:(?:in|on|at|for|to)\s*)?(?:the\s*|my\s*|our\s*)?(?:open\s*)?(?:\bterrace\b|\broof\s*top\b|\broof\b)(?!\s*(?:stair|step))|\bmottai\s*maadi\w*|மொட்டை\s*மாடி\S*)",
    r"(?P<alone>(?:the\s*|its\s*|room\s*)*doors?\b|கதவு\S*)",
    r"(?P<Xroom>zqroom\d+)", r"(?P<Xthing>zqthing\d+)", *_named("N", NOT_YET), *_named("F", OBJECTS), *_named("P", PLACES), *_named("R", RELATIONS),
    *_named("Q", {"bath": QUALITIES["bath"], "lshape": QUALITIES["lshape"]}), rf"(?P<want>{WANT})", *_named("F", FEATURES), *_named("K", ROOMS), *_named("K", OLD),
    r"(?P<Qtemple>" + TEMPLE + "|" + QUALITIES["temple"] + ")", *_named("Q", {k: v for k, v in QUALITIES.items() if k not in ("bath", "lshape", "temple")}),
    rf"(?P<same>{SAME})", rf"(?P<count>(?<![\w.])\d(?![\w.]|\s*{UNIT})|(?<![\w\u0b80-\u0bff])(?:{SMALL_NUM})(?![\w\u0b80-\u0bff]))",
    r"(?P<taend>வேண்டும்|வேணும்|வேண்டும|வைக்கவும்|\bvenum\b|\bvendum\b)", r"(?P<and>\band\b|\balso\b|\bwith\b|\bplus\b|&|மற்றும்|உடன்)", r"(?P<stop>[,;.\n!?]|\bthen\b|பிறகு)",
])).replace(r"\S*", r"[^\s,;.!?]*"), re.I)

NEW = "|".join(f"(?:{w})" for w in [*ROOMS.values(), *(v for k, v in FEATURES.items() if k != "well"), QUALITIES["lshape"], TEMPLE, LOOK_WORDS["traditional"],
                                    r"\b(?:open)\s*(?:type\s*)?kitchen", r"(?:guest|kids?|children'?s?|child|parents?'?|son'?s?|daughter'?s?)\s*(?:bed\s*)?rooms?", r"(?:wide|big|spacious)\s*(?:car\s*)?(?:parking|garage)", r"parking\S*\s*(?:should be\s*)?wide", r"\bwood(?:en)?\s*(?:stair|step)\w*", r"\ba\s+well\b(?=\s*(?:$|[,.]|in\b|at\b|behind|near|for\b|with\b|and\b))", r"master\s*bed"])
SIDED = rf"(?:{PLACES['left']}|{PLACES['right']})"
BUSY = r"\b(?:bigger|smaller|larger|reduce|increase|remove|delete|swap|exchange|rename|undo|redo|doors?|windows?|hinge\w*|resize|move|shift)\b|\bdon'?t\b|நீக்|வேண்டாம்|பெரிதா|சிறிதா|கதவ|ஜன்னல்|இடம்\s*மாற்|ரத்து"
AGAIN = r"\b(?:another|different|new|other|next|change\s*(?:the)?|more)\s*(?:house\s*)?(?:designs?|layouts?|plans?|models?|options?|arrangements?|elevations?)\b|\bredesign\b|வேறு\s*(?:ஒரு\s*)?(?:வடிவமைப்பு|டிசைன்|பிளான்|மாடல்)\S*|புதிய\s*(?:வடிவமைப்பு|டிசைன்)\S*"
VASTU = r"\bvaa?sth?u\b|வாஸ்து"
ON_ROOF = r"\b(?:in|on|at|for|to|over)\s*(?:the\s*|my\s*|our\s*)?(?:open\s*)?(?:terrace|roof(?:\s*top)?)\b(?!\s*(?:stair|step))|\bmottai\s*maadi\s*(?:la|yil|le)\w*|மொட்டை\s*மாடியி\S*"
LIFT = r"\b(?:move|shift|take|put|bring)\b|மாற்"
AFRESH = r"\bstart\s*(?:over|again|fresh)\b|\bnew\s*(?:house|home)\b|\bfrom\s*scratch\b|புதிய\s*வீடு|புதுசா"
FIT = r"\b(?:king|queen|single|double)\s*-?\s*(?:size\w*)?\s*(?:beds?|cots?)\b(?!\s*rooms?)|\b(?:indian|western)\s*(?:toilets?|closets?|commodes?)|\bsofas?\b|false\s*ceiling|\bsuv\b|\bsedan\b|\bjeep\b|\bhatchback\b|sliding\s*(?:wardrobes?|cupboards?)|\b(?:marble|granite|wooden|athangudi)\s*floor\w*"
ONE = {"hall", "kitchen", "pooja", "parking", "stair", "garden", "pond", "pool", "dining", "sitout", "gazebo", "fountain", "theatre", "library", "gym", "office", "utility", "store", "lift", "courtyard", "septic", "sump", "borewell"}
GROWS = 20                                    # more letters than this between a word and a room mean they do not belong together


@dataclass(eq=False)
class Item:
    """One thing the user asked for."""
    kind: str
    room: bool
    count: int | None = None
    floor: int | None = None
    side: str | None = None
    style: str = ""
    has: set = field(default_factory=set)
    links: dict = field(default_factory=dict)       # behind, within, near, between, opposite -> items
    size: tuple | None = None
    roof: bool = False                              # on the terrace
    spaces: int = 1
    known: str | None = None                        # already in the plan, under this id
    ids: list = field(default_factory=list)
    again: bool = False                             # "another"


@dataclass
class Token:
    kind: str                                       # the first letter of the group, or its whole name
    value: str
    start: int
    end: int
    m: re.Match


FILLER = r"(?:big|small|little|large|separate|new|extra|special|nice|simple|private)"
ROMAN = [(r"samaya[l]*\s*arai", "kitchen"), (r"padukk?ai\s*arai|paduka\s*arai", "bedroom"), (r"(?:pooja|puja|poojai)\s*arai", "pooja room"), (r"kuli(?:yal|kkum)\s*arai|kazhiv\s*arai", "bathroom"),
         (r"varaverp+u?\s*arai", "hall"), (r"peru?s+[ua](?:aa?g?a?)?\s*(?:pannu\w*|aakku\w*|akku\w*|venum|vendum|sei\w*)?", "make bigger"), (r"chinn?ath?a(?:aga?)?\s*(?:pannu\w*|aakku\w*|akku\w*|sei\w*)", "make smaller"),
         (r"thottam", "garden"), (r"maram", "tree"), (r"neechal\s*kulam", "swimming pool"), (r"kulam", "pond"), (r"silai", "statue"), (r"maadi\s*padi", "stairs"), (r"jannal", "window"), (r"kadhavu|kathavu", "door")]


def tidy(text: str) -> str:
    t = spoken(text)
    t = re.sub(r"\bmaster\s*be(?:d|a)?\s*-?\s*room", "master bedroom", t, flags=re.I)
    t = re.sub(r"\b(?:bed\s*be|bead|bad)\s*room", "bedroom", t, flags=re.I)
    t = re.sub(r"\bpark(?:ng|in)\b", "parking", t, flags=re.I)
    t = re.sub(r"\bkichen\b|\bkitchan\b", "kitchen", t, flags=re.I)
    if re.search(r"\bterrace\b|\broof", t, re.I):
        t = re.sub(r"(?<!tulsi )(?<!thulasi )(?<!indoor )(?<!potted )\bplants\b(?!\s*(?:pot|bed|box))", "planters", t, flags=re.I)
        t = re.sub(r"(?<!garden )\blamps?\b", "garden lamp", t, flags=re.I)
    for words, plain in ROMAN:
        t = re.sub(rf"\b(?:{words})\b", plain, t, flags=re.I)
    t = re.sub(r"\bflowers?\b(?!\s*(?:beds?|pots?|vases?|shop|garden|wall))", "planter", t, flags=re.I)
    t = re.sub(rf"\b(an?|one|another|extra)\s+((?:{FILLER}\s+)*)rooms?\s+((?:near|beside|next\s*to)\s+(?:the\s+)?\w+\s+)?for\s+(?:(?:my|our|the|an?|his|her|their|keeping|doing|playing|storing)\s+)*([a-z]+)(?!\s*(?:x|by)\b)(?=\s*(?:$|[,.;]|and\b|in\b|on\b|near\b|with\b|up\s*stairs|down\s*stairs))",
               lambda m: f"{m[1]} {m[2]}{m[4]} room {m[3] or ''}".rstrip() + " ", t, flags=re.I)
    t = re.sub(r"\bstorage\s*room", "store room", t, flags=re.I)
    return re.sub(r"\bstatu\b|\bstature\b|\bstatute\b", "statue", t, flags=re.I)


def tokens(t: str) -> list[Token]:
    out = []
    for m in TOKENS.finditer(t):
        g = next(k for k, v in m.groupdict().items() if v is not None and k not in ("bhkn", "sw", "sd", "su"))
        if g[0] == "X":                       # something only the user has a name for
            out.append(Token("K" if g == "Xroom" else "F", "custom", m.start(), m.end(), m))
            continue
        plain = g[0] not in "ZNPRFKQ"
        out.append(Token(g if plain else g[0], m[0] if plain else g[1:], m.start(), m.end(), m))
    return out


ROOM_END = r"(?:rooms?|studios?|labs?|laborator(?:y|ies)|workshops?|clinics?|nurser(?:y|ies)|sal(?:o|oo)ns?|parlou?rs?|godowns?|cabins?|dens?)"
PLACE_END = r"(?:halls?|areas?|spaces?|corners?|zones?|lounges?|suites?)"           # only with a word that says what for
LITTLE = (r"a|an|the|my|our|your|his|her|their|this|that|these|those|it|its|them|me|us|you|we|i|he|she|they|one|two|three|four|five|six|another|other|others|some|any|more|extra|new|separate|each|every|both|all|same|first|second|next|also|"
          r"big|bigger|small|smaller|large|little|nice|good|beautiful|lovely|great|best|better|huge|tiny|long|short|tall|wide|simple|special|proper|own|personal|private|open|closed|dedicated|full|whole|entire|single|double|attached|common|common|cute|"
          r"need|want|add|put|make|build|give|keep|place|have|has|with|and|or|for|to|in|on|at|of|as|is|are|be|should|must|will|can|like|please|also|then|so|too|very|just|only|there|here|not|no|from|by|near|into|inside|extra|which|where|what|how|"
          r"enough|free|empty|blank|living|drawing|bed|bath|wash|rest|store|dining|guest|guests|master|kids?|children'?s?|child'?s?|parents?'?|mother'?s?|father'?s?|mom'?s?|dad'?s?|son'?s?|daughter'?s?|brother'?s?|sister'?s?|servant'?s?|maid'?s?|driver'?s?|"
          r"ladies|family|entrance|main|front|back|left|right|up|down|upstairs|downstairs|ground|floor|terrace|roof|garden|car|house|home|plot|size|sized|number|total|ordinary|normal|regular|standard|color|colour")
# words that are not things, and things that other parts of this project know
VAGUE = (r"look\w*|touch|feel\w*|view|change\w*|way|lot|lots|bit|design\w*|styles?|type|kind|idea|option\w*|budget|place|time|day|life|thing|things|something|anything|everything|nothing|surprise|sense|plan|plans|model|elevation|finish|paint\w*|sure|difference|"
         r"colou?rs?|walls?|doors?|windows?|gates?|floors?|tiles?|flooring|ceilings?|roof\w*|railings?|stairs?|steps?|switch\w*|sockets?|plugs?|points?|lights?|lighting|bulbs?|fans?|ac|a\.c|air|wiring|pipes?|plumbing|taps?|geysers?|heaters?|water|power|"
         r"current|electricity|cupboards?|wardrobes?|almirahs?|shelves|beds?|cots?|sofas?|tables?|desks?|tv|television|fridges?|refrigerators?|stoves?|sinks?|counters?|cabinets?|basins?|toilets?|closets?|commodes?|showers?|washing|machines?|bhk|sq|sqft|feet|foot|ft|"
         r"met(?:er|re)s?|cm|inch\w*|pillars?|columns?|beams?|slabs?|cars?|parking|vastu|vasthu|money|cost|people|persons?|members?|granite|marble|wood|wooden|glass|steel|stone|suv|sedan|jeep|hatchback|king|queen|western|indian|english|tamil|"
         r"dogs?|cats?|pets?|bab(?:y|ies)|child(?:ren)?|kids?|sons?|daughters?|wife|husband|mother|father|parents?|grand\w+|famil(?:y|ies)|guests?|friends?|maids?|drivers?|servants?|cooks?|tenants?|neighbou?rs?|"
         r"undo|redo|help|space|spaces|area|areas|side|sides|corner|middle|center|centre|north|south|east|west|facing|privacy|ventilation|light|sunlight|breeze|greenery|attach\w*|happy|happily|living|safe|modern|traditional|classic|minimal|luxury|luxurious")
FILL = re.compile(rf"(?:{LITTLE})", re.I)


def unnamed(t: str, want_all: bool) -> tuple[str, dict[str, str]]:
    """Gives a token to rooms and things this project has no word for, so that they can be planned under the name the user gave them."""
    names: dict[str, str] = {}

    def token(kind: str, name: str) -> str:
        name = re.sub(r"\s+", " ", name).strip(" .,'\"-")[:40]
        got = next((k for k, v in names.items() if v.lower() == name.lower()), None)
        if got is None:
            got = f"zq{kind}{len(names) + 1}"
            names[got] = name[:1].upper() + name[1:]
        return got

    def room(m: re.Match) -> str:
        words = m["before"].split()
        keep: list[str] = []
        for w in reversed(words):             # back to the first word that is not part of the name
            if FILL.fullmatch(w) or re.fullmatch(r"\d.*", w):
                break
            keep.insert(0, w)
        end = m["end"]
        alone = re.fullmatch(r"clinics?|nurser(?:y|ies)|sal(?:o|oo)ns?|parlou?rs?|workshops?|laborator(?:y|ies)|studios?|godowns?", end, re.I)
        name = " ".join([*keep, end])
        if not keep and not alone or re.fullmatch(r"(?:rooms?)", name, re.I) or any(k.kind in "KFN" and k.end - k.start >= len(name) - 1 for k in tokens(name)):
            return m[0]
        if re.fullmatch(PLACE_END, end, re.I) and not any(re.search(w, " ".join(keep), re.I) for w, _ in things.THEMES):
            return m[0]
        return " ".join([*words[:len(words) - len(keep)], token("room", name)])
    t = re.sub(rf"\b((?:add|need|want|build|make|give|create)\b(?:\s+(?:me|us|to\s+have))*\s+(?:an?|one|another|one\s+more|extra)\s+(?:{FILLER}\s+)*)(?:empty\s+|free\s+|spare\s+)?room\b(?!\s*for\b)", lambda m: m[1] + token("room", "Extra room"), t, flags=re.I)
    t = re.sub(rf"(?P<before>(?:[a-zA-Z][\w'-]*\s+){{0,3}})\b(?P<end>{ROOM_END}|{PLACE_END})\b(?!\s*(?:\d|floor))", room, t, flags=re.I)
    if want_all:
        ask = r"\b(?:add|put|place|keep|install|build|include|provide|fix|fit|need|want|make|give|have|like)\b(?:\s+(?:me|us|to\s+(?:have|add|put|keep|build|see)|also|up|in))*\s+"
        spots = [(m.end(), re.match(r"(?:add|put|place|install|build|include|fix|fit|need|want|keep|provide)", m[0], re.I) is not None) for m in re.finditer(ask, t, re.I)]
        spots += [(m.end(), False) for m in re.finditer(r"(?:\band\b|\bwith\b|\balso\b|,|&|\bplus\b)\s*(?=(?:an?|one|two|three|some|\d)\s)", re.sub(r"[^\x00-\x7f]", "x", t), re.I)] if spots or re.search(r"\bbhk\b|\d\s*bhk|\bhouse\b|\bhome\b|\bvilla\b|\bduplex\b|bed\s*rooms?\b|\bhall\b", t, re.I) else []
        swap = []
        for at, plain in spots:
            m = re.match(r"(?P<det>(?:an?|one|two|three|four|some|another|\d)\s+)?(?P<words>(?:[a-zA-Z][a-zA-Z'-]*)(?:\s+[a-zA-Z][a-zA-Z'-]*){0,5})", t[at:], re.I)
            if not m or not (m["det"] or plain):
                continue
            words, pos = [], at + m.start("words")
            for w in re.finditer(r"[a-zA-Z][a-zA-Z'-]*", m["words"]):
                if FILL.fullmatch(w[0]):
                    if words or not re.fullmatch(r"big|bigger|small|large|little|nice|good|beautiful|lovely|huge|tiny|long|short|tall|wide|simple|special|cute|new|extra|separate|more", w[0], re.I):
                        break
                    continue
                words.append((w[0], pos + w.start(), pos + w.end()))
                if len(words) == 3:
                    break
            if not words or any(re.fullmatch(VAGUE, w, re.I) for i, (w, *_) in enumerate(words) if not (i and re.fullmatch("machines?", w, re.I) and not re.match("wash", words[i - 1][0], re.I))) or "zq" in t[words[0][1]:words[-1][2]]:
                continue
            a, b = words[0][1], words[-1][2]
            if any(k.kind in "KFNRPZ" or k.kind in ("bhk", "roof", "levels") or k.kind == "Q" and len(words) == 1 for k in tokens(t) if k.start < b and k.end > a) or fittings.item(t[a:b]) or any(a < q and p < b for p, q, _ in swap):
                continue
            swap.append((a, b, t[a:b]))
        for a, b, name in sorted(swap, reverse=True):
            t = t[:a] + token("thing", re.sub(r"(?<=[a-z]{3})s$", "", name)) + t[b:]
        for m in reversed(list(re.finditer(r"(?:(?<=\s)|^)(?:ஒரு|ஒன்று)\s+([\u0b80-\u0bff]+(?:\s+[\u0b80-\u0bff]+)?)\s+(?=வேண்டும்|வேணும்|வைக்க|வை\b|சேர்)", t))):
            if not re.match(r"(?:மாடி|தளம|அறை|வீடு|கதவ|ஜன்னல|பெரிய|சின்ன|நல்ல)", m[1]) and not any(k.kind in "KFNRPZ" or k.kind in ("bhk", "roof", "levels") for k in tokens(m[1])) and not fittings.item(m[1]) and not fittings.choice(m[1]):
                t = t[:m.start(1)] + token("room" if re.search(r"அறை|ரூம்", m[1]) else "thing", m[1]) + t[m.end(1):]
    return t, names


def number(w: str) -> int:
    w = w.strip().lower()
    return NUMBERS.get(w) or int(w)


class Reader:
    def __init__(self, text: str, plan: Plan, selected: str | None, lang: str, fresh: bool, names: dict[str, str] | None = None):
        self.names = names or {}
        self.filled: list[tuple[str, str]] = []                # rooms with a name of their own, and what belongs in them
        self.t, self.plan, self.lang, self.selected, self.fresh = text, plan, lang, selected, fresh
        self.items: list[Item] = []
        self.bhk: int | None = None
        self.levels: int | None = None
        self.unknown: list[str] = []
        self.seen: list[Item] = []            # named, and already in the plan
        self.moved: list[str] = []            # taken from the ground to the terrace
        self.up_room = False
        self.plot: Token | None = None
        self.face: str | None = None
        if not fresh:
            for r in plan.rooms:
                if not r.auto and not r.attached_to:
                    self.items.append(Item(r.style.get("use") or r.type, True, floor=r.floor, known=r.id, ids=[r.id], style=r.label or "" if r.style.get("use") == "custom" else ""))
            for f in plan.features:
                self.items.append(Item(f.kind, False, style=f.label or f.style, known=f.id, ids=[f.id], roof=f.roof))
            if plan.garden:
                self.items.append(Item("garden", False, known="garden", ids=["garden"]))

    # --- from words to things ---

    def read(self) -> None:
        ts = self.ts = tokens(self.t)
        now: Item | None = None               # what "it" and the words after a room are about
        wait: dict = {"has": set(), "links": {}}
        floor: int | None = None              # said before its rooms, so it holds until another one
        count: int | None = None
        fresh_clause, first_place, again = True, False, False
        i = 0
        while i < len(ts):
            k = ts[i]
            nxt = ts[i + 1] if i + 1 < len(ts) else None
            if k.kind in ("stop", "want", "taend"):
                if k.kind != "want":
                    fresh_clause, first_place = True, False
                count = None if k.kind != "want" else count
            elif k.kind == "low":
                self.levels = 1
            elif k.kind in "KFN" and (i and ts[i - 1].kind == "no" and k.start - ts[i - 1].end < 12 or nxt and nxt.kind == "tano" and nxt.start - k.end < 8):
                wait, count, again = {"has": set(), "links": {}}, None, False                  # "no pooja room"
            elif k.kind == "bhk":
                if floor is not None:         # "ground floor 2BHK, upstairs one room"
                    now = self.group(int(k.m["bhkn"]), floor)
                else:
                    self.bhk = int(k.m["bhkn"])
                    now = self.beds()
            elif k.kind == "size":
                self._size(k, now, nxt)
            elif k.kind == "face":
                self.face = next(s for s, w in (("N", "north|வட"), ("S", "south|தெற்"), ("E", "east|கிழ"), ("W", "west|மேற்")) if re.match(w, k.value, re.I))
            elif k.kind == "levels":
                self.levels = self._levels(k.value)
            elif k.kind == "cars":
                n = 3 if re.match(r"3|three|மூ", k.value, re.I) else 4 if re.match(r"4|four", k.value, re.I) else 2
                now = self.thing("parking", True)
                now.spaces = n
            elif k.kind == "count":
                again = again or bool(re.match("another|இன்னொரு", k.value, re.I))
                count = number(k.value) if not again or not re.match("another|இன்னொரு", k.value, re.I) else count
            elif k.kind == "N":
                self.unknown.append(k.value)
                now, wait, count, again, fresh_clause = Item(k.value, False), {"has": set(), "links": {}}, None, False, False        # what is said about it is not about the last room
            elif k.kind == "Z":
                n = int(k.value)
                if self._before(i, fresh_clause):
                    floor = n
                elif now:
                    for x in self._joined(now):
                        x.floor = n
            elif k.kind == "roof":
                there = re.search(ON_ROOF, k.value, re.I)
                joined = [x for x in ts[i + 1:i + 4] if x.kind == "F"]
                if nxt and nxt.kind == "F" and nxt.value == "garden" and now and not now.room and there and now is not self._last("garden"):
                    now = self._lift(now)     # "a fountain in the terrace garden"
                    i += 1
                elif nxt and nxt.kind == "F" or joined and (there and self._before(i, fresh_clause) or nxt.kind == "and" and re.match("with", self.t[nxt.start:nxt.end], re.I)):
                    wait["roof"] = True
                elif now and not now.room and there:
                    for x in self._breath(now):
                        up = self._lift(x)
                        now = up if x is now else now
                elif there and (now and now.room or nxt and nxt.kind == "K" or now is None and re.search(r"\brooms?\b|அறை", self.t[:k.start], re.I)):
                    self.up_room = True
            elif k.kind == "P":
                side = self._side(k.value)
                if side and (self._before(i, fresh_clause) or first_place and nxt and nxt.kind in "KF"):
                    wait["side"], first_place = side, True
                elif side and now:
                    now.side = side
            elif k.kind == "R":
                i = self._relation(i, now, wait)
                continue
            elif k.kind == "Q":
                to = self._ahead(i, k.value)
                if k.value == "lshape" and now and now.kind in ("kitchen", "hall", "sofa"):
                    pass                      # an L-shaped counter
                elif to:
                    wait["has"].add(k.value)
                elif k.value == "master" and (now is None or now.kind != "bedroom"):
                    now = self._quality(self.group(count) if count else self.beds(), "master")
                elif now or k.value in ("bath", "lshape"):
                    fits = {"bath": ("bedroom",), "lshape": ("bedroom",), "master": ("bedroom",), "open": ("kitchen", "stair"), "temple": ("pooja",)}.get(k.value)
                    who = now if fits is None or now and now.kind in fits else next((x for x in reversed(self.items) if x.kind in fits), None)
                    if who is None and k.value in ("bath", "lshape"):
                        who = self.beds()
                    if who and k.value == "bath" and count and count < (who.count or 0):
                        who.links["baths"] = count
                    elif who and count and who.kind == "bedroom" and k.value == "master" and who.count and count < who.count:
                        who = self.group(count)
                        now = who
                    if who:
                        self._quality(who, k.value)
                    if k.value == "open" and who is None:
                        wait["has"].add("open")
                count = None
            elif k.kind == "same":
                if re.match("both|each|every|all|room|இர|ஒவ்", k.value, re.I) and (g := self._last("bedroom")):
                    if count and re.match("room", k.value, re.I):
                        ahead = next((x for x in ts[i + 1:i + 4] if x.kind == "Q" or x.kind == "K" and re.match("master", x.m[0], re.I)), None)
                        g = self.group(count) if ahead and count < (g.count or self.bhk or 0) else g
                    now = g
                count = None
            elif k.kind in "KF":
                now = self._noun(k, i, now, wait, floor, count, again)
                if now.kind != "balcony" or now in self.items:
                    wait = {"has": set(), "links": {}}
                count, again, fresh_clause = None, False, False
            i += 1

    def _side(self, v: str) -> str | None:
        if v in "NSEW":
            return seen_from(self.plan.plot.road_sides[0], v)
        return v

    def _levels(self, w: str) -> int:
        w = w.lower()
        if m := re.search(r"\+\s*(\d)", w):
            return 1 + int(m[1])
        if "plex" in w:
            return 2 if w.startswith("du") else 3
        head = re.match(r"\d|[^\W\d]+", w)[0]
        return {"double": 2, "single": 1}.get(head) or min(4, number(head))

    def _before(self, i: int, fresh: bool) -> bool:
        """Whether a place or floor is said before what it is about."""
        for k in self.ts[i + 1:i + 4]:
            if k.kind == "want":
                return True
            if k.kind in ("P", "count", "same") or k.kind == "Q" or k.kind == "stop" and k.value in ",:":
                continue
            if k.kind in "KF" or k.kind == "bhk":
                back = self.ts[i - 1] if i else None
                return fresh or back is None or back.kind in ("stop", "taend", "and", "want") or k.start - self.ts[i].end < 2 and back.kind not in "KF"
            return False
        return False

    def _breath(self, now: Item) -> list[Item]:
        """The last thing and those said just before it: "a swing and a bench on the terrace"."""
        out = [now]
        for x in reversed(self.items[:self.items.index(now)] if now in self.items else []):
            if x.room or x.known or x.kind == "garden" or x.roof or x.side or x.links.get("clause") != now.links.get("clause") or any(isinstance(v, list) for v in x.links.values()):
                break
            out.append(x)
        return out

    def _lift(self, x: Item) -> Item:
        """The same thing, but on the terrace."""
        if x.roof:
            return x
        if x.kind == "garden":                # a terrace garden is beds of plants, not the ground round the house
            if not x.known:
                self.items.remove(x)
            if got := next((q for q in self.items if q.kind == "planter" and q.roof), None):
                self.seen.append(got)
                return got
            x = Item("planter", False, count=2, roof=True)
            self.items.append(x)
        elif x.known:
            if got := next((q for q in self.items if q.kind == x.kind and q.roof and q.style == x.style), None):
                self.seen = [q for q in self.seen if q is not x] + [got]
                return got
            if re.search(LIFT, self.t, re.I) and not re.search(r"\b(?:an?|another|one)\s*$", self.t[:self.said], re.I):
                self.moved.append(x.known)
            if x in self.seen:
                self.seen.remove(x)
            x = Item(x.kind, False, style=x.style, roof=True)
            self.items.append(x)
        x.roof = True
        return x

    said = 0
    up_to = 0

    def _joined(self, now: Item) -> list[Item]:
        """The last thing and those said in one breath with it, without a floor of their own."""
        out = [now]
        for x in reversed(self.items[:self.items.index(now)] if now in self.items else []):
            if x.floor is not None or x.known or not x.room or x.links.get("clause") != now.links.get("clause"):
                break
            out.append(x)
        return out

    def _ahead(self, i: int, q: str) -> bool:
        """Whether a quality stands right before the room it describes: open kitchen, wooden stairs."""
        fits = {"bath": (), "lshape": ("bedroom",), "master": ("bedroom",), "open": ("kitchen", "stair"), "temple": ("pooja",), "wood": ("stair", "swing"), "glass": ("stair",), "steel": ("stair",), "stone": ("stair",)}.get(q)
        for k in self.ts[i + 1:i + 3]:
            if k.kind == "Q" or k.kind == "count":
                continue
            return k.kind in "KF" and k.start - self.ts[i].end < GROWS and (fits is None or k.value in fits)
        return False

    def _size(self, k: Token, now: Item | None, nxt: Token | None) -> None:
        w, d = float(k.m["sw"]), float(k.m["sd"])
        unit = "m" if k.m["su"] and re.match("m|மீ", k.m["su"], re.I) else "ft"
        around = self.t[max(0, k.start - 25):k.end + 30]
        most = max(w, d) * (1 if unit == "m" else 0.3048)
        if re.search(r"plot|site|land|மனை|house|sq", around, re.I) and most > 7 or most > 9.5 and self.plot is None:
            self.plot = k
        elif nxt and nxt.kind == "K" and nxt.start - k.end < 8:
            self.next_size = (w, d, unit)
        elif nxt and nxt.kind == "F" and nxt.start - k.end < 8:
            self.next_size = (w, d, unit)
        elif now:
            now.size = (w, d, unit)

    next_size = None

    def _last(self, kind: str) -> Item | None:
        return next((x for x in reversed(self.items) if x.kind == kind), None)

    def beds(self) -> Item:
        """The bedrooms nothing more is said about yet."""
        g = next((x for x in self.items if x.kind == "bedroom" and x.links.get("all")), None)
        if g is None:
            g = Item("bedroom", True, count=self.bhk)
            g.links["all"] = True
            self.items.insert(0, g)
        g.count = self.bhk or g.count
        return g

    def group(self, n: int, floor: int | None = None) -> Item:
        g = Item("bedroom", True, count=n, floor=floor)
        self.items.append(g)
        return g

    def thing(self, kind: str, room: bool, style: str = "", another: bool = False) -> Item:
        """What was already named, or something new."""
        got = next((x for x in reversed(self.items) if x.kind == kind and (not style or x.style in ("", style) or kind == "custom" and x.style.lower() == style.lower())), None)
        got = None if another else got
        if got and got.known and got.roof and not room and (green := next((x for x in self.items if x.kind == kind and not x.roof and x.style == got.style), None)):
            got = green
        if got and got.known and got.roof and not room and re.search(r"\bgardens?\b|தோட்ட", self.t, re.I) and not re.search(r"\bterrace|\broof|மொட்டை|mottai", self.t, re.I):
            got = None                        # there is one on the terrace, this one is for the ground
        if got and (kind in ONE or room and kind != "bedroom" or kind == "statue" and style and got.style == style):
            return got
        x = Item(kind, room, style=style)          # new
        x.links["clause"] = self._clause(len(self.items))
        self.items.append(x)
        return x

    def known(self, k: Token) -> Item | None:
        """The room of the plan that a word such as "bedroom 2", "the hall" or "master bathroom" means."""
        same = [x for x in self.items if x.known and x.room and x.kind == k.value and (k.value != "custom" or x.style.lower() == self._style(k).lower())]
        if not same:
            return None
        if n := re.match(r"\s*(\d)(?![\d.]|\s*(?:x|by|ft|feet|m\b))", self.t[k.end:]):
            return next((x for x in same if x.known.endswith(f"_{n[1]}")), same[0])
        if self.selected and (got := next((x for x in same if x.known == self.selected), None)):
            return got
        rooms = {r.id: r for r in self.plan.rooms}
        if re.search(r"master|main|attached", self.t[max(0, k.start - 10):k.end], re.I):
            own = {r.attached_to: r.id for r in self.plan.rooms if r.type == "bathroom" and r.attached_to}
            if k.value == "bedroom":
                return max(same, key=lambda x: (x.known in own, rooms[x.known].w * rooms[x.known].h))
        return same[0]

    def _clause(self, _: int) -> int:
        return getattr(self, "at", 0)

    def _style(self, k: Token) -> str:
        if k.value == "custom":
            return self.names.get(k.m[0], k.m[0])
        return next((s for s, w in STATUES.items() if re.search(w, k.m[0], re.I)), "figure") if k.value == "statue" else ""

    def _quality(self, x: Item, q: str) -> Item:
        x.has.add(q)
        if q == "master":
            x.has.add("bath")
        return x

    def _noun(self, k: Token, i: int, now, wait, floor, count, again) -> Item:
        kind, room = k.value, k.kind == "K"
        self.at = sum(x.kind in ("want", "stop", "taend") for x in self.ts[:i])
        if room and not self.fresh and not again and (re.match(r"\s*\d(?![\d.]|\s*(?:x|by|ft|feet|m\b))", self.t[k.end:]) or re.search(r"\b(?:the|my|our|this|to|for)\s*(?:master\s*)?$", self.t[:k.start], re.I)) and (got := self.known(k)):
            return got
        bed = now if now and now.kind == "bedroom" else self._last("bedroom")
        # a balcony, bathroom or dressing corner of the bedrooms just named
        if kind in ("balcony", "dressing", "bathroom") and bed and not again:
            back = [x for x in self.ts[max(0, i - 4):i] if x.kind in ("same", "and", "count", "stop", "want", "K")]
            its = any(x.kind == "same" for x in back) or back and back[-1].kind == "and" and re.fullmatch("with|உடன்", self.t[back[-1].start:back[-1].end], re.I) and now is bed
            its = its or now is bed and i > 1 and self.ts[i - 1].kind == "and" and (self.ts[i - 2].kind == "Q" and self.ts[i - 2].value == "bath" or self.ts[i - 2].kind == "K" and bed.links.get("sub"))
            many = any(x.kind == "same" and re.match("each|every|all|both|ஒவ்|இர", x.value, re.I) for x in back)
            if kind == "bathroom" and count is None and its and (bed.count == 1 or many) or kind != "bathroom" and (its or kind == "dressing"):
                bed.has.add({"bathroom": "bath", "dressing": "lshape"}.get(kind, kind))
                bed.links["sub"] = kind
                return bed
        if kind == "bedroom" and now and now.kind == "bedroom" and not now.known and re.search(r"(?:should|must|to|will)\s*(?:be|have)\s*(?:an?|the|in)?\s*(?:as\s*)?$|\bas\s*(?:an?\s*)?$", self.t[:k.start], re.I):
            return self._quality(now, "master") if re.match("master", k.m[0], re.I) else now          # "two rooms should be a master bedroom"
        if kind in ("balcony", "dressing") and bed and re.search("உடன்|யுடன்", k.m[0]):
            bed.has.add("lshape" if kind == "dressing" else kind)
            return bed
        if kind == "bedroom":
            many = count or 1
            master = "master" in wait["has"] or re.match("master", k.m[0], re.I)
            if self.bhk and not count and not again and not master and floor is None and not wait["links"] and not wait.get("side"):
                x = self.beds()
            else:
                x = self.group(many, floor)
                x.again = again
                if master and not count and not again and not re.search(r"(?:\b(?:and|plus|an?|with|also)\b|மற்றும்)\s*$", self.t[:k.start], re.I):
                    x.links["part"] = True                       # "4 bedrooms ... master bedroom 14 x 12"
            if master:
                self._quality(x, "master")
        else:
            x = self.thing(kind, room, self._style(k), again and not room and kind != "garden")
            x.floor = x.floor if room or floor is None or x.known else floor
            if count and room and (kind not in ONE):
                x.count = count
            elif count and kind == "parking" and count > 1:
                x.spaces = count
            elif count and not room and kind not in ONE | {"statue"}:
                x.count = count
        x.links.setdefault("clause", self.at)
        x.has |= wait["has"] - {"master"}
        x.links |= wait["links"]
        x.side = wait.get("side") or x.side
        self.said = k.start
        if x.known and not room and not x.links.get("near"):
            self.seen.append(x)
        if not room and (wait.get("roof") or self.up_to and all(q.kind in ("and", "count", "Q") for q in self.ts[self.up_to:i]) and (i + 1 == len(self.ts) or self.ts[i + 1].kind not in "RPZ")):
            x = self._lift(x)                 # also "terrace garden with a swing and a bench"
            self.up_to = i + 1
        if floor is not None and x.floor is None and room and not x.known and kind != "parking":
            x.floor = floor
        if self.next_size:
            x.size, self.next_size = self.next_size, None
        return x

    def _relation(self, i: int, now, wait) -> int:
        """behind X, between X and Y, in the middle of X. Returns where to go on reading."""
        k, ts = self.ts[i], self.ts
        name, back = k.value.removeprefix("T"), k.value.startswith("T")
        if back:                              # in Tamil the things come first
            named = [x for x in ts[max(0, i - 4):i] if x.kind in "KF"][-(2 if name == "between" else 1):]
            anchors, j = [x.kind == "K" and not self.fresh and self.known(x) or self.thing(x.value, x.kind == "K", self._style(x)) for x in named], i + 1
            ahead = any(x.kind in "KF" for x in ts[j:j + 4] if x.kind != "stop")
        else:
            anchors, j = [], i + 1
            if j < len(ts) and ts[j].kind == "alone":
                if name == "opposite" and (bed := self._last("bedroom")) and ("balcony" in bed.has):
                    bed.has.add("opposite")
                return j + 1
            while j < len(ts) and len(anchors) < (2 if name == "between" else 1):
                x = ts[j]
                if x.kind in "KF" and x.start - k.end < 40:
                    anchors.append(x.kind == "K" and not self.fresh and self.known(x) or (self.thing(x.value, x.kind == "K", self._style(x)) if x.value != "bedroom" else self._last("bedroom") or self.beds()))
                elif x.kind == "same" and now and re.match("that|it|this", x.value, re.I):
                    anchors.append(now)
                elif x.kind not in ("and", "count", "Q") or not anchors and x.kind == "Q" and x.value == "bath":
                    break
                j += 1
            ahead = bool(anchors) and any(x.kind == "want" for x in ts[j:j + 1])
            if anchors and not ahead and j < len(ts) and ts[j].kind in ("count", "F", "K") and (i == 0 or ts[i - 1].kind in ("stop", "and", "want")):
                ahead = True                  # "behind the pond a swing"
        if not anchors or name == "between" and len(anchors) < 2:
            return i + 1
        if name == "near" and not back and re.search("front", self.t[k.start:k.end], re.I) and not anchors[0].room:
            name = "front"
        if ahead:
            wait["links"][name] = anchors
        elif now and now not in anchors:
            now.links[name] = anchors
        elif now and name == "within":
            return i + 1
        return j

    # --- from things to operations ---

    def operations(self) -> list[Operation]:
        ops: list[Operation] = []
        self.notes: list[str] = []
        self.why_not: list[str] = []          # what is not possible, said before anything else

        def op(name: str, **p) -> None:
            ops.append(Operation(op=name, params={k: v for k, v in p.items() if v not in (None, False, "", [])}))
        self._plot(op)
        groups = self._bedrooms()
        for x in [x for x in self.items if x.roof and not x.known]:
            if x.kind in ("plant", "tree"):
                x.kind = "planter"
            elif x.kind not in yard.ROOF and x.kind != "custom":
                self.items.remove(x)
                self.notes.append(say("not_on_roof", self.lang, what=say_thing(x.kind, self.lang)))
        for i in self.moved:
            op("remove_feature", target=i)
        new = [x for x in self.items if not x.known]
        top = max([x.floor or 0 for x in self.items] + [0])
        stairs = any(x.kind == "stair" for x in self.items if x.room)
        have = self.plan.floors if not self.fresh else 1
        raised = any(x.kind == "lift" for x in self.items)
        floors = max(self.levels or 1, top + 1, 2 if (stairs or raised) and self.fresh and self.levels is None else 1, self.plan.floors if self.levels is None else 1)
        beds = sum(g.count or 1 for g in groups)
        if self.fresh and self.levels is None and floors == 1 and (beds > 4 or any(x.kind == "balcony" and x.room or "balcony" in x.has for x in self.items)):
            floors = 2                        # a balcony, or many bedrooms
        if floors != self.plan.floors and (floors > have or self.levels) or self.fresh and floors == self.levels == 1:
            op("set_floors", floors=floors)
        self.floors = floors
        if self.fresh and re.search(VASTU, self.t, re.I):
            self._vastu(groups)
        if any(x.kind == "garden" for x in new):
            op("set_garden", on=True)
        if self.fresh:
            self._house(op, groups, floors)
        else:
            self._more(op, groups)
        self._features(op)
        added = [x for x in self.items if not x.known]
        if any(x.roof and (x.kind in ("fountain", "pond", "planter") or x.kind in things.THINGS and things.THINGS[x.kind].heavy) for x in added):
            self.notes.append(say("roof_load", self.lang))
        if any(x.kind == "custom" and not x.room for x in added):
            plain = [x.style for x in added if x.kind == "custom" and not x.room]
            self.notes.append(say("own_thing" if all(x.size for x in added if x.kind == "custom" and not x.room) else "own_thing_size", self.lang, what=", ".join(dict.fromkeys(plain))))
        if any(x.kind == "shop" for x in added):
            self.notes.append(say("shop_rule", self.lang))
        if any(x.kind in ("borewell", "septic", "sump", "rainpit", "solar", "lift") for x in added):
            self.notes.append(say("maker_size", self.lang))
        self._looks(op)
        for word in dict.fromkeys(self.unknown):
            self.why_not.append(say(f"no_{word}", self.lang))
        if self.up_room:
            self.notes.append(say("room_on_roof", self.lang))
        if not ops and not self.notes:
            for x in {x.known: x for x in self.seen if x.known}.values():
                self.notes.append(say("have_it" + "_up" * x.roof, self.lang, what=say_thing(next((s for s in (f"{x.kind}_{x.style}", x.kind) if s in explainer.text(self.lang)["things"]), x.kind), self.lang)))
        return ops

    def _vastu(self, groups: list[Item]) -> None:
        """The usual places, for the rooms the user gave none."""
        for kind, to in (("kitchen", "E"), ("pooja", "N"), ("bedroom", "W")):
            x = next(iter(sorted(groups, key=lambda g: "master" not in g.has)), None) if kind == "bedroom" else self._last(kind)
            if kind == "kitchen" and x is None:
                x = self.thing(kind, True)
            if x and not x.side and not (kind == "bedroom" and (x.count or 1) > 1):
                x.side = seen_from(self.face or self.plan.plot.road_sides[0], to)
        self.notes.append(say("vastu", self.lang))

    def _plot(self, op) -> None:
        p, k = self.plan.plot, self.plot
        if k is None and self.face is None:
            return
        w, d, unit = (float(k.m["sw"]), float(k.m["sd"]), "m" if k.m["su"] and re.match("m|மீ", k.m["su"], re.I) else "ft") if k else (p.width_m, p.depth_m, "m")
        road = re.search(rf"{NUM}\s*{UNIT}?\s*(?:wide\s*)?(?:road|சாலை)", self.t, re.I)
        across = float(road[1]) if road else p.road_width_m if unit == "m" else round(p.road_width_m / 0.3048, 2)
        op("set_plot", width=w, depth=d, unit=unit, road_width=across, road_sides=[self.face or p.road_sides[0]])

    def _bedrooms(self) -> list[Item]:
        """The bedrooms as groups. The number in "3BHK" is all of them, and the ones named later are part of it."""
        groups = [x for x in self.items if x.kind == "bedroom" and x.room and not x.known]
        rest = next((g for g in groups if g.links.get("all")), None)
        named = [g for g in groups if g is not rest]
        placed = [g for g in named if g.floor is not None]
        for g in [g for g in named if g.floor is None and not g.again]:          # "two should be master" and later "two master bedrooms upstairs"
            same = next((q for q in placed if (q.count or 1) == (g.count or 1) and g.has <= q.has | {"master", "bath"} and not g.side), None)
            if same:
                same.has |= g.has
                named.remove(g)
        for g in [g for g in named if g.links.get("part") and not self.bhk]:
            whole = next((q for q in named if q is not g and (q.count or 1) > 1 and (g.floor is None or q.floor in (None, g.floor))), None)
            if whole:
                whole.count -= 1
                g.has, g.floor = g.has | (whole.has - {"master"}), whole.floor if g.floor is None else g.floor
        total = self.bhk or (rest.count if rest and rest.count else 0)
        left = total - sum(g.count or 1 for g in named)
        out = list(named)
        if rest and left > 0:
            rest.count = left
            out.insert(0, rest)
        if self.fresh and not out:
            people = re.search(rf"(?:family|house|home)\s*(?:of|for|with)\s*(\d+|{SMALL_NUM})\b|(\d+|{SMALL_NUM})\s*(?:people|persons|members|family\s*members|பேர்)", self.t, re.I)
            n = number(people[1] or people[2]) if people else 0
            out = [Item("bedroom", True, count=min(6, max(1, (n + 1) // 2)) if n else 2)]
            self.notes_beds = not n
            if n:
                self.people = n, out[0].count
        if self.fresh and rest and self.bhk and named and left > 0 and placed:
            self.read_as = (self.bhk, left, sum(g.count or 1 for g in placed))
        return out

    notes_beds = False
    people = None
    read_as = None

    def _room(self, op, kind: str, floor: int | None, x: Item | None = None, **p) -> str:
        x = x or Item(kind, True)
        type_ = {**{k: "passage" for k in ("balcony", "dressing", "store", "utility", "sitout")}, "study": "bedroom", "library": "bedroom", "office": "bedroom", "gym": "bedroom", "theatre": "hall", "servant": "bedroom", "prayer": "pooja", "courtyard": "passage", "shop": "hall", "custom": "bedroom"}.get(kind, kind)
        n = APART if kind in OTHER else 1
        while f"{type_}_{n}" in self.taken:
            n += 1
        rid = f"{type_}_{n}"
        self.taken.add(rid)
        near = (x.links.get("near") or x.links.get("opposite") or [None])[0]
        beside = near.ids[0] if near and near.room and near.ids and near is not x else None
        size = {"w": x.size[0], "h": x.size[1], "unit": x.size[2]} if x.size else {}
        op("add_room", type=kind, floor=floor or None, side=x.side, beside=beside, **size, big="wide" in x.has and kind != "parking", label=x.style if kind == "custom" else None, **p)
        if kind in ("custom", "shop"):
            self.filled += [(rid, t) for t in things.themed(x.style if kind == "custom" else "shop")]
        x.ids.append(rid)
        return rid

    def _own(self, rid: str, p: dict) -> None:
        """The same names as the core gives to the rooms that come with a bedroom."""
        for kind, on in (("bathroom", p.get("own_bath") or p.get("l_shape")), ("passage", p.get("l_shape")), ("passage", p.get("balcony"))):
            if on:
                n = 1
                while f"{kind}_{n}" in self.taken:
                    n += 1
                self.taken.add(f"{kind}_{n}")

    def _bed(self, op, g: Item, floors: int) -> None:
        baths = g.links.get("baths")
        for i in range(g.count or 1):
            floor = g.floor or 0
            ask = {"own_bath": "bath" in g.has and (baths is None or i < baths), "l_shape": "lshape" in g.has}
            if "balcony" in g.has and floor:
                ask["balcony"] = "opposite" if "opposite" in g.has else "any"
            self._own(self._room(op, "bedroom", floor, g, **ask), ask)
        if "balcony" in g.has and not g.floor and floors == 1:
            self.notes.append(say("balcony_up", self.lang))

    def _house(self, op, groups: list[Item], floors: int) -> None:
        self.taken: set[str] = set()
        by = {x.kind: x for x in self.items if x.room and x.kind != "bedroom"}
        if floors > 1:                        # share out the bedrooms nobody gave a floor
            down = any(g.floor == 0 for g in groups)
            free = [g for g in groups if g.floor is None]
            up = sum(g.count or 1 for g in groups if g.floor)
            for g in free:
                n = g.count or 1
                if "balcony" in g.has or "master" in g.has and len(groups) > 1:
                    g.floor = 1
                elif down or up:
                    g.floor = 1 if down and not up else 0
                elif n > 1:                   # one stays downstairs
                    g.count, rest = 1, Item("bedroom", True, count=n - 1, floor=1, has=set(g.has), side=g.side)
                    g.floor = 0
                    groups.append(rest)
                down = True
        self._room(op, "hall", 0, by.get("hall"))
        self._room(op, "kitchen", 0, by.get("kitchen"), open="open" in (by["kitchen"].has if "kitchen" in by else ()))
        for g in sorted(groups, key=lambda g: g.floor or 0):
            self._bed(op, g, floors)
        for f in range(floors):               # a bathroom for the bedrooms without one, and for guests
            beds = [g for g in groups if (g.floor or 0) == f]
            if "bathroom" not in by and any("bath" not in g.has and "lshape" not in g.has or g.links.get("baths") for g in beds) or f == 0 and not beds and "bathroom" not in by:
                bare = sum(g.count or 1 for g in beds if "bath" not in g.has and "lshape" not in g.has)
                for _ in range(2 if bare > 2 and self.plan.plot.width_m * self.plan.plot.depth_m > 160 else 1):
                    self._room(op, "bathroom", f)
        for x in self.items:
            if not x.room or x.kind in ("bedroom", "hall", "kitchen") or x.known:
                continue
            if x.kind == "stair":
                self._stair(op, x, floors)
            elif x.kind == "parking":
                self._room(op, "parking", 0, x, wide="wide" in x.has, spaces=x.spaces if x.spaces > 1 else None)
            elif x.kind == "bathroom":
                for i in range(x.count or 1):
                    self._room(op, "bathroom", x.floor if x.floor is not None else i % floors, x)
            elif x.kind == "balcony" and not (x.floor or floors > 1):
                self.notes.append(say("balcony_up", self.lang))
            elif x.kind == "balcony":
                self._room(op, "balcony", x.floor or 1, x)
            else:
                for _ in range(x.count or 1):
                    self._room(op, x.kind, x.floor, x, look="temple" if x.kind == "pooja" and "temple" in x.has else None)

    def _stair(self, op, x: Item, floors: int) -> None:
        look = next((q for q in ("wood", "glass", "steel", "stone") if q in x.has), None)
        op("add_room", type="stair", side=x.side, open=True, look=look)
        self.taken.add("stair_1")
        x.ids.append("stair_1")

    def _more(self, op, groups: list[Item]) -> None:
        """Wishes for a house that is already there."""
        self.taken = {r.id for r in self.plan.rooms}
        for x in self.items:
            if not x.room:
                continue
            if x.known:
                ask = {"side": x.side, "l_shape": "lshape" in x.has, "own_bath": "bath" in x.has, "open": "open" in x.has, "wide": "wide" in x.has and x.kind == "parking",
                       "balcony": ("opposite" if "opposite" in x.has else "any") if "balcony" in x.has else None,
                       "look": "temple" if "temple" in x.has and x.kind == "pooja" else next((q for q in ("wood", "glass", "steel", "stone") if q in x.has), None) if x.kind == "stair" else None}
                if x.kind == "bedroom" and self.selected and self.selected != x.known and any(y.known == self.selected for y in self.items) and any(ask.values()):
                    x = next(y for y in self.items if y.known == self.selected)
                if any(ask.values()):
                    op("change_room", target=x.known, **ask)
                near = (x.links.get("near") or [None])[0]
                if near and near.room and near.ids:
                    op("move_room", target=x.known, near=near.ids[0])
            elif x in groups:
                self._bed(op, x, self.plan.floors)
            elif x.kind == "stair":
                self._stair(op, x, self.floors)
            elif x.kind != "bedroom":
                floor = x.floor or (1 if x.kind == "balcony" and self.floors > 1 else None)
                if x.kind == "balcony" and floor and (bed := next((r for r in self.plan.rooms if r.type == "bedroom" and r.floor == floor and not r.style.get("use")
                                                                   and not any(q.attached_to == r.id and q.style.get("use") == "balcony" for q in self.plan.rooms)), None)):
                    op("change_room", target=bed.id, balcony="opposite" if "opposite" in x.links else "any")
                    continue
                for _ in range(x.count or 1):
                    self._room(op, x.kind, floor, x, wide="wide" in x.has and x.kind == "parking", spaces=x.spaces if x.spaces > 1 else None, open="open" in x.has and x.kind == "kitchen",
                               look="temple" if x.kind == "pooja" and "temple" in x.has else None)

    def _features(self, op) -> None:
        kinds = {f.id for f in self.plan.features} if not self.fresh else set()
        green = any(x.kind == "garden" for x in self.items)
        open_air = re.search(r"\bout\s*-?\s*(?:side|doors?)\b|\bopen\s*air\b|வெளியே|வெளியில்", self.t, re.I)
        indoors = re.search(r"\bin\s*-?\s*(?:side|doors?)\b(?:\s*(?:the\s*)?(?:house|home))?|வீட்டுக்குள்|உள்ளே", self.t, re.I)

        def outdoors(x: Item, deep: int = 0) -> bool:
            if x.roof:
                return True
            linked = [y for k in ("within", "behind", "near", "front", "opposite") for y in x.links.get(k, ()) if isinstance(y, Item)]
            rooms = [y for y in linked if y.room and y.kind not in ("sitout", "parking", "balcony", "courtyard")]
            if x.kind in things.THINGS or x.kind == "custom":
                where = things.THINGS[x.kind].where if x.kind in things.THINGS else "io"
                if "o" not in where or "i" not in where:
                    return "i" not in where
                if x.links.get("between") or rooms:
                    return False
                if x.side in ("front", "back") or any(not y.room and (y.kind == "garden" or deep > 3 or outdoors(y, deep + 1)) for y in linked) or any(y.room for y in linked) or open_air:
                    return True
                return where[0] == "o" and not indoors and not x.floor
            if x.kind in ("plant",) or x.links.get("between") or x.kind in ("statue", "swing", "fountain") and rooms:
                return False
            if x.kind in ("statue", "swing", "fountain"):
                return bool(x.side in ("front", "back") or any(not y.room and (y.kind == "garden" or deep > 3 or outdoors(y, deep + 1)) for y in linked) or green or x.kind == "swing" or x.kind == "fountain" and not x.floor)
            return True
        todo = [x for x in self.items if not x.room and not x.known and x.kind != "garden"]
        mine = {id(x) for x in todo}

        def deep(x: Item, seen: int = 0) -> int:
            return max([1 + deep(y, seen + 1) for k in ("within", "behind", "near", "front") for y in x.links.get(k, ()) if id(y) in mine and y is not x and seen < 5] + [0])

        def named(kind: str) -> str:
            n = 1
            while f"{kind}_{n}" in kinds:
                n += 1
            kinds.add(f"{kind}_{n}")
            return f"{kind}_{n}"
        todo.sort(key=deep)                   # what others refer to comes first
        for x in todo:
            if x.kind in things.THINGS and things.THINGS[x.kind].where[0] == "r" and not x.side and not x.links.get("near"):
                x.roof = True                 # solar panels and the water tank
            if x.kind == "lift" and self.floors < 2:
                self.notes.append(say("lift_up", self.lang))
                continue
            out = outdoors(x)
            size = {"w": x.size[0], "d": x.size[1], "unit": x.size[2]} if x.size else {}
            if tall := re.search(rf"{NUM}\s*(?P<u>{UNIT})\s*(?:tall|high|height)", self.t, re.I) if len(todo) == 1 else None:
                high = float(tall[1])
                size = {**size, "h": high, "unit": size.get("unit") or ("m" if re.match("m|மீ", tall["u"], re.I) else "ft")}
            for _ in range(min(x.count or 1, 6)):
                fid = named(x.kind)
                link = {k: x.links[k][0].ids[0] for k in ("behind", "within", "near") if x.links.get(k) and x.links[k][0].ids and x.links[k][0].kind != "garden"}
                if x.kind == "lift":
                    link = {}
                elif not out:
                    inside = x.links.get("within") or x.links.get("near") or x.links.get("behind") or x.links.get("opposite")
                    here = self._upstairs(x) if x.floor is not None and not inside else None
                    if x.links.get("between"):
                        link = {"between": [y.ids[0] for y in x.links["between"] if y.ids]}
                    elif inside and inside[0].ids and inside[0].room:
                        own = x.links.get("within") and (x.kind in things.THINGS or x.kind == "custom" or inside[0].kind in ("hall", "bedroom", "dining", "pooja"))
                        link = {"room": inside[0].ids[0]} if own else {"near": inside[0].ids[0]}
                    else:
                        lounge = next((r.id for r in self.plan.rooms if r.style.get("use") == "lounge"), None) if not self.fresh and re.search(r"\blounge\b|\bfamily\s*(?:room|area)", self.t, re.I) else None
                        its = next((rid for rid, kind in self.filled if kind == x.kind), None)       # the piano goes to the music room
                        link = {"room": here or its or lounge} if here or its or lounge else {}
                elif link.get("within") and any(y.room for y in x.links["within"]):
                    link["near"] = link.pop("within")                        # in the courtyard, on the balcony
                own = x.kind == "custom"
                op("add_feature", kind=x.kind, style="" if own else x.style, label=x.style if own else None, inside=not out, roof=x.roof, side=x.side if out else None, **link, **size)
                x.ids.append(fid)
        for rid, kind in self.filled:         # what makes a music room a music room
            if kind in things.INSIDE and not any(x.kind == kind and not x.room for x in todo):          # "a music room with a piano" has one
                named(kind)
                op("add_feature", kind=kind, inside=True, room=rid)

    def _upstairs(self, x: Item) -> str | None:
        """A room for a thing that the user wants on a certain floor."""
        kinds = things.THINGS[x.kind].rooms if x.kind in things.THINGS else ("hall", "bedroom")
        if self.fresh:
            got = [(y.kind, y.ids[0]) for y in self.items if y.room and y.ids and (y.floor or 0) == x.floor]
        else:
            got = [(r.type, r.id) for r in self.plan.rooms if r.floor == x.floor and not r.style.get("use")]
        return next((i for k in (kinds or ("hall", "bedroom")) for kind, i in got if kind == k), None)

    def _looks(self, op) -> None:
        look = next((k for k, w in LOOK_WORDS.items() if re.search(w, self.t, re.I)), None)
        ask = {}
        for part in re.split(r"[,;.\n]|\band\b", self.t):
            if re.search(fittings.PAINT, part, re.I) or re.search(r"\b\w+\s*(?:house|home)\b", part, re.I):
                if (shade := fittings.hue(part)) and not re.search(LOOK_WORDS["traditional"], part, re.I):
                    ask["paint"] = shade[0]
            if m := re.search(FIT, part, re.I):
                if got := fittings.choice(m[0]):
                    op("set_style", part=got[0], choice=got[1])
        if look or self.fresh or ask:
            if self.fresh and not look:       # so that two houses do not look the same
                water = any(x.kind in ("pond", "fountain", "pool") for x in self.items)
                look = "tropical" if water and any(x.kind == "garden" for x in self.items) else look_for(self.t)
            op("set_finish", look=look, **ask)


def look_for(text: str) -> str:
    """The same words always give the same look, and other words mostly another one."""
    names = list(LOOKS)
    return names[zlib.crc32(re.sub(r"\W+", " ", text.lower()).encode()) % len(names)]


def say_thing(word: str, lang: str) -> str:
    from .explainer import text
    if t := things.THINGS.get(word):
        return t.ta if lang == "ta" else t.en
    return text(lang)["things"].get(word) or kind_name(word, lang)


ANY_NEW = "|".join([*NOT_YET.values(), *OBJECTS.values()])
HERE = (r"\b(?:in|into|inside|of|for|from|at|to|near|beside|behind|on|the|my|our|this)\s+(?:the\s+|my\s+|our\s+|each\s+|every\s+|all\s+(?:the\s+)?|a\s+)?(?:\w+\s+)?(?:" + "|".join([OLD["bedroom"], OLD["bathroom"], OLD["hall"], OLD["kitchen"], OLD["dining"], OLD["pooja"],
        OLD["stair"], OLD["parking"], ROOMS["balcony"]]) + r")(?:\s*\d)?")


def wants(text: str, plan: Plan, named: bool = False) -> str | None:
    """Whether a message is for this reader: "house" for a whole new house, "more" for wishes for the one in the plan, "design" for another design.
    named: it has rooms or things that only the user has a name for."""
    t = tidy(text)
    if plan.rooms and re.search(AGAIN, t, re.I) and len(t) < 90:
        return "design"
    if plan.rooms and not re.search(AFRESH + r"|\d\s*-?\s*bhk", t, re.I):
        mine = bool(named or re.search(ANY_NEW, t, re.I))
        left = re.sub(HERE, " ", t, flags=re.I)                    # "in the master bedroom" says where, it is not a new room
        if fittings.choice(t) and not mine and not re.search("|".join(v for k, v in FEATURES.items() if k != "well"), t, re.I):
            return None
        if mine and not re.search(fittings.TAKE, t, re.I) and not re.search(BUSY, t, re.I):
            return "more"
    else:
        left, mine = t, named
    new = re.search(NEW, left, re.I) or re.search(SIDED, t, re.I) and re.search("|".join(OLD.values()), t, re.I) and not re.search(r"\bdoor|\bwindow|கதவ|ஜன்னல்|\bwall\b|\bbed\b(?!\s*room)|sofa|cupboard|\btv\b|toilet", t, re.I)
    if not plan.rooms:
        beyond = mine or re.search("|".join([ANY_NEW, FEATURES["well"], r"family|\bfirst\s*floor|\bup\s*stairs|\bevery\b|\beach\b|(?:no|only)\s*(?:first|ground)\s*floor|\bvaa?sth?u\b|guest\s*room|\brendu\b|\bvenum\b|vendum\b"]), t, re.I)
        plain = re.search(r"\b(?:house|home|villa|bungalow|veedu)\b|வீடு", t, re.I) and not re.search("|".join(OLD.values()) + r"|bhk|\d", t, re.I)
        return "house" if new or beyond and re.search("|".join(OLD.values()) + r"|bhk|house|home|veedu|family|வீடு|zqroom", t, re.I) or plain or len(t) > 160 and re.search(r"bhk|" + KIND_WORDS["bedroom"], t, re.I) else None
    if re.search(AFRESH, t, re.I) or re.search(r"\d\s*-?\s*bhk", t, re.I) and (new or len(t) > 100):
        return "house"
    if re.search(LIFT, t, re.I) and re.search(ON_ROOF, t, re.I) and (new or mine) and not re.search(r"நீக்|வேண்டாம்|\b(?:remove|delete)\b", t, re.I):
        return "more"
    if re.search(ON_ROOF, t, re.I) and re.search("|".join([*OLD.values(), *ROOMS.values(), r"\brooms?\b|அறை"]), t, re.I) and re.search(WANT, t, re.I) and not re.search(BUSY + "|" + KIND_WORDS["stair"], t, re.I):
        return "more"
    if new and re.search(fittings.PAINT, t, re.I):
        return None
    return "more" if new and not re.search(BUSY, t, re.I) else None


def taken_away(text: str, plan: Plan) -> list[Operation]:
    """Things in the garden, statues, balconies and dressing corners the user no longer wants."""
    t = tidy(text)
    if not plan.rooms or not re.search(fittings.TAKE, t, re.I):
        return []
    out = [f.id for f in plan.features if f.label and re.search(rf"(?<!\\w){re.escape(f.label)}", t, re.I)]
    high = bool(re.search(ON_ROOF + r"|\bterrace\b|\broof", t, re.I))
    for k in tokens(t):
        if k.kind == "F" and high and (up := [f.id for f in plan.features if f.roof and f.kind == ("planter" if k.value in ("garden", "plant") else k.value)]):
            out += up
        elif k.kind == "F":
            style = next((s for s, w in STATUES.items() if re.search(w, k.m[0], re.I)), "") if k.value == "statue" else ""
            out += ["garden"] if k.value == "garden" and plan.garden else [f.id for f in plan.features if f.kind == k.value and style in ("", f.style)]
    ops = [Operation(op="remove_feature", params={"target": i}) for i in dict.fromkeys(out)]
    if re.search(ROOMS["balcony"], t, re.I) and not re.search("rail|glass", t, re.I):
        n = re.search(rf"(?:{KIND_WORDS['bedroom']})\s*(\d)", t, re.I)
        ops += [Operation(op="change_room", params={"target": r.attached_to, "balcony": "none"}) for r in plan.rooms
                if r.style.get("use") == "balcony" and r.attached_to and (not n or r.attached_to == f"bedroom_{n[1]}")]
        ops += [Operation(op="remove_room", params={"target": r.id}) for r in plan.rooms if r.style.get("use") == "balcony" and not r.attached_to and not n]
    return ops


def read(text: str, plan: Plan, selected: str | None, lang: str, fresh: bool, names: dict[str, str] | None = None) -> list[Operation]:
    r = Reader(tidy(text), plan, selected, lang, fresh, names)
    r.read()
    ops = r.operations()
    if fresh and r.notes_beds:
        r.notes.insert(0, say("two_beds", lang))
    if r.people:
        r.notes.insert(0, say("family", lang, n=r.people[0], beds=r.people[1]))
    if r.read_as:
        r.notes.insert(0, say("read_bhk", lang, total=r.read_as[0], down=r.read_as[1], up=r.read_as[2]))
    if fresh and plan.rooms:
        ops.insert(0, Operation(op="start_over", params={}))
    if r.why_not:
        ops.append(Operation(op="note", params={"text": " ".join(r.why_not)[:900], "first": True}))
    if r.notes:
        ops.append(Operation(op="note", params={"text": " ".join(r.notes)[:900]}))
    return ops
