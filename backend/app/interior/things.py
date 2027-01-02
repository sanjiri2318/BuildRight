"""Things people ask for beside rooms and the usual furniture: what they are called, how large they usually are and where they can stand.

The sizes are usual ones for planning, not taken from a rule or a maker. The user can give another size in the chat.
Something that is not in this list is drawn as a plain shape with the name the user gave it.
"""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Thing:
    en: str
    ta: str
    words: str                                # how people say it
    sizes: tuple[tuple[int, int], ...]        # width and depth to try, mm, the usual size first
    h: int
    where: str                                # letters: i inside, o on the ground outside, r on the terrace. The first is the usual place
    rooms: tuple[str, ...] = ()               # where it stands when the user does not say
    front: int = 500                          # free floor in front of it
    mount: str = ""                           # wall: hangs on a wall. flat: lies on the floor. top: hangs from the ceiling
    z: int = 0                                # height of its lowest part, when it hangs
    heavy: bool = False                       # an engineer has to check the slab under it


H, B, L = ("hall",), ("bedroom",), ("hall", "bedroom")
THINGS: dict[str, Thing] = {
    # on the ground round the house
    "solar": Thing("Solar panels", "சோலார் பேனல்கள்", r"solar(?:\s*(?:power|energy|panels?|system|plant|roof\w*|electricity|water\s*heaters?))*|சோலார்\S*(?:\s*பேனல்\S*)?|சூரிய\s*\S*", ((4200, 2000), (3200, 2000), (2100, 2000), (2100, 1100)), 1300, "ro"),
    "borewell": Thing("Borewell", "ஆழ்துளைக் கிணறு", r"bore\s*-?\s*(?:wells?|holes?)|ஆழ்துளை\S*(?:\s*கிண\S*)?|போர்வெல்\S*", ((900, 700),), 1000, "o"),
    "sump": Thing("Water sump", "நீர்த்தொட்டி (சம்ப்)", r"(?:water\s*|under\s*ground\s*)?sumps?(?:\s*tanks?)?|under\s*ground\s*(?:water\s*)?tanks?|சம்ப்\S*", ((2400, 1800), (1800, 1500), (1500, 1200)), 200, "o"),
    "septic": Thing("Septic tank", "கழிவுநீர்த் தொட்டி", r"septic(?:\s*tanks?)?|செப்டிக்\S*(?:\s*டேங்க்\S*)?|கழிவுநீர்\S*(?:\s*தொட்டி\S*)?", ((2400, 1200), (1800, 1000)), 200, "o"),
    "rainpit": Thing("Rainwater pit", "மழைநீர் சேமிப்புக் குழி", r"rain\s*-?\s*water(?:\s*(?:harvest\w*|pits?|tanks?|storage|collection|system))*|\brwh\b|மழை\s*நீர்\S*(?:\s*(?:சேமிப்பு|சேகரிப்பு|குழி|தொட்டி)\S*)*", ((1200, 1200), (1000, 1000)), 250, "o"),
    "watertank": Thing("Water tank", "தண்ணீர்த் தொட்டி", r"(?:over\s*head\s*|sintex\s*)?water\s*tanks?|over\s*head\s*tanks?|sintex|தண்ணீர்\s*(?:தொட்டி|டேங்க்)\S*", ((1300, 1300), (1100, 1100)), 1500, "ro"),
    "shed": Thing("Shed", "கொட்டகை", r"(?:garden|tool|storage|bike)?\s*\bsheds?\b|கொட்டகை\S*", ((2700, 2100), (2100, 1800), (1800, 1500)), 2300, "o"),
    "cowshed": Thing("Cow shed", "மாட்டுக் கொட்டகை", r"(?:cow|cattle|goat|buffalo|animal)\s*(?:sheds?|houses?)|மாட்டு\S*\s*\S*|ஆட்டு\S*\s*\S*", ((4000, 3000), (3200, 2600), (2600, 2200)), 2500, "o"),
    "coop": Thing("Hen house", "கோழிக் கூண்டு", r"(?:chicken|hen|poultry|pigeon|bird|rabbit)\s*(?:coops?|cages?|houses?|sheds?|huts?)|aviary|கோழி\S*(?:\s*கூ\S*)?", ((1600, 1000), (1200, 800)), 1500, "or"),
    "doghouse": Thing("Pet house", "செல்லப்பிராணி வீடு", r"(?:dog|pet|puppy|cat)\s*(?:houses?|kennels?|huts?|homes?|rooms?|cages?)|kennels?|நாய்\s*(?:வீடு|கூண்டு)\S*", ((1100, 900), (900, 800)), 1000, "or"),
    "waterfall": Thing("Waterfall", "செயற்கை அருவி", r"water\s*-?\s*falls?|water\s*(?:wall|cascade)s?|cascades?|அருவி\S*|நீர்வீழ்ச்சி\S*", ((2400, 1300), (1800, 1000), (1400, 800)), 1900, "oi", ("hall",), 500),
    "barbecue": Thing("Barbecue", "பார்பிக்யூ அடுப்பு", r"bar\s*-?\s*b\w*q\w*|\bbbq\b|outdoor\s*(?:kitchen|grill)|\bgrill\s*(?:station|area)", ((1500, 750), (1100, 700)), 1100, "or"),
    "firepit": Thing("Fire pit", "நெருப்புக் குழி", r"(?:camp|bon)\s*fires?|fire\s*pits?", ((1400, 1400), (1100, 1100)), 450, "o"),
    "party": Thing("Party area", "விருந்து இடம்", r"party\s*(?:areas?|space|place|zone|deck|spot)|(?:sitting|seating|dining|lounge)\s*(?:area|space|place)\s*(?=(?:outside|outdoor|in\s*the\s*garden|on\s*(?:the\s*)?(?:terrace|roof)))|out\s*door\s*(?:seating|sitting|dining|lounge)(?:\s*area)?|pergolas?", ((4500, 3400), (3600, 3000), (3000, 2400)), 2600, "ro"),
    "umbrella": Thing("Table with umbrella", "குடையுடன் மேசை", r"(?:garden|patio|outdoor)\s*(?:tables?|furniture|umbrellas?)(?:\s*(?:set|with\s*(?:chairs?|umbrellas?)))?|umbrellas?(?:\s*tables?)?", ((2200, 2200), (1900, 1900)), 2400, "or"),
    "basketball": Thing("Basketball hoop and court", "கூடைப்பந்து இடம்", r"basket\s*-?\s*ball(?:\s*(?:courts?|hoops?|area|post|ground))*", ((5600, 4600), (4600, 3600), (3600, 2800)), 3600, "or"),
    "badminton": Thing("Badminton court", "பேட்மிண்டன் களம்", r"(?:badminton|shuttle(?:\s*cock)?)(?:\s*(?:courts?|ground|area))*|volley\s*-?\s*ball(?:\s*(?:courts?|ground|area))*", ((13400, 6100), (11900, 5200)), 1550, "or"),
    "tennis": Thing("Tennis court", "டென்னிஸ் களம்", r"(?<!table )\btennis(?:\s*(?:courts?|ground))+", ((23770, 10970), (23770, 8230)), 1070, "o"),
    "cricket": Thing("Cricket net", "கிரிக்கெட் வலை", r"cricket(?:\s*(?:nets?|pitch\w*|ground|practice|area))*|கிரிக்கெட்\S*", ((20000, 3000), (12000, 3000), (8000, 2600)), 3000, "or"),
    "cycles": Thing("Cycle stand", "சைக்கிள் நிறுத்தம்", r"(?:bi)?cycles?\s*(?:stands?|parking|racks?|space|area)|சைக்கிள்\S*(?:\s*(?:ஸ்டாண்ட்|நிறுத்த)\S*)?", ((1900, 1800), (1800, 1200)), 1050, "o"),
    "bikes": Thing("Two-wheeler parking", "இருசக்கர வாகன நிறுத்தம்", r"(?:motor\s*)?(?:bikes?|scooters?|scooty|two\s*-?\s*wheelers?|2\s*-?\s*wheelers?|motor\s*cycles?)(?:\s*(?:parking|stands?|space|area|shed))*|parking\s*(?:for|of)\s*(?:\d|two|three|one)?\s*(?:bikes?|scooters?|two\s*-?\s*wheelers?)|(?:பைக்|ஸ்கூட்டர்|இருசக்கர)\S*(?:\s*\S*நிறுத்த\S*)?", ((2200, 2200), (2000, 1100)), 1150, "o"),
    "generator": Thing("Generator", "ஜெனரேட்டர்", r"generators?|gen\s*-?\s*sets?|ஜெனரேட்டர்\S*", ((1700, 900), (1300, 800)), 1200, "o"),
    "evcharger": Thing("Car charger", "கார் சார்ஜர்", r"(?:ev|electric|car)\s*-?\s*(?:car\s*|vehicle\s*)?charg\w*(?:\s*(?:points?|stations?))?", ((500, 400),), 1450, "o"),
    "hammock": Thing("Hammock", "தொங்கு படுக்கை", r"hammocks?", ((3200, 1100), (2800, 1000)), 1350, "or"),
    "trampoline": Thing("Trampoline", "டிராம்போலின்", r"trampolines?", ((3000, 3000), (2400, 2400), (1800, 1800)), 2300, "or"),
    "seesaw": Thing("See-saw", "ஏற்ற இறக்கப் பலகை", r"see\s*-?\s*saws?", ((2600, 800),), 900, "or"),
    "sandpit": Thing("Sand pit", "மணல் தொட்டி", r"sand\s*(?:pits?|box(?:es)?|play)", ((2200, 1800), (1600, 1400)), 250, "o"),
    "treehouse": Thing("Tree house", "மர வீடு", r"tree\s*houses?|மர\s*வீடு\S*", ((2600, 2400), (2200, 2000)), 4600, "o"),
    "greenhouse": Thing("Greenhouse", "பசுமைக் குடில்", r"green\s*-?\s*houses?|poly\s*houses?|shade\s*nets?|பசுமைக்?\s*குடில்\S*", ((3400, 2400), (2600, 2000), (2000, 1600)), 2400, "or"),
    "tent": Thing("Tent", "கூடாரம்", r"tents?|கூடார\S*", ((2400, 2000), (2000, 1700)), 1700, "or"),
    "hut": Thing("Thatched hut", "ஓலைக் குடிசை", r"(?:thatch\w*\s*)?(?:huts?|cottages?)|குடிசை\S*", ((3600, 3200), (3000, 2600), (2400, 2200)), 3000, "or"),
    "flagpole": Thing("Flag pole", "கொடிக் கம்பம்", r"flag\s*(?:poles?|posts?|staff)|கொடிக்?\s*கம்ப\S*", ((500, 500),), 6000, "or"),
    "mailbox": Thing("Letter box", "அஞ்சல் பெட்டி", r"(?:letter|mail|post)\s*-?\s*box(?:es)?", ((400, 350),), 1300, "o"),
    "clothesline": Thing("Clothes drying line", "துணி உலர்த்தும் கம்பி", r"cloth(?:e?s)?\s*(?:drying|lines?|dryer|hang\w*)(?:\s*(?:area|lines?|place|stands?|racks?|space))?|drying\s*(?:area|yard|lines?|place|space)|துணி\s*(?:காய|உலர்)\S*(?:\s*\S*(?:இடம்|கம்பி|கொடி))?", ((2600, 900), (1900, 800)), 1750, "ro"),
    "jacuzzi": Thing("Jacuzzi", "ஜக்குஸி", r"jacuzz?is?|hot\s*tubs?|spa\s*tubs?", ((2100, 2100), (1800, 1700)), 900, "or", heavy=True),
    "camera": Thing("CCTV camera", "சிசிடிவி கேமரா", r"(?:cc\s*-?\s*tv|security|surveillance)(?:\s*cameras?)*|cameras?|சிசிடிவி\S*(?:\s*கேமரா\S*)?|கேமரா\S*", ((300, 300),), 3000, "o"),
    "arch": Thing("Entrance arch", "நுழைவு வளைவு", r"(?:entrance|garden|gate|welcome)?\s*\barch(?:es)?\b|வளைவு\S*", ((2600, 500), (2000, 450)), 3000, "o"),
    "bridge": Thing("Small bridge", "சிறிய பாலம்", r"(?:small|wooden|garden)?\s*\bbridges?\b|பால(?:ம்|த்)\S*", ((2400, 1000), (1800, 900)), 1100, "o"),
    "windmill": Thing("Windmill", "காற்றாலை", r"wind\s*(?:mills?|turbines?)|காற்றாலை\S*", ((1300, 1300),), 6000, "or"),
    "telescope": Thing("Telescope", "தொலைநோக்கி", r"telescopes?|தொலைநோக்கி\S*", ((800, 800),), 1600, "rio", ("hall",)),
    "compost": Thing("Compost bin", "உரக் குழி", r"compost(?:\s*(?:bins?|pits?))?|உரக்?\s*குழி\S*", ((1000, 800),), 900, "or"),
    "dustbin": Thing("Dustbin", "குப்பைத் தொட்டி", r"dust\s*bins?|garbage(?:\s*(?:bins?|area))?|trash(?:\s*cans?)?|குப்பை\S*(?:\s*\S*தொட்டி\S*)?", ((450, 450),), 900, "oir", ("kitchen",), 300),
    "birdbath": Thing("Bird bath", "பறவைக் குளியல் தொட்டி", r"bird\s*(?:baths?|feeders?)", ((600, 600),), 950, "or"),
    "stage": Thing("Stage", "மேடை", r"\bstages?\b|மேடை\S*", ((4000, 2600), (3000, 2000), (2200, 1500)), 450, "ori", ("hall",)),
    "rocks": Thing("Rock garden", "பாறைத் தோட்டம்", r"rock(?:ery|s|\s*garden)|boulders?|பாறை\S*", ((2200, 1400), (1500, 1100)), 750, "or"),
    "scarecrow": Thing("Scarecrow", "சோளக்கொல்லை பொம்மை", r"scare\s*crows?", ((700, 500),), 1800, "o"),
    "helipad": Thing("Helipad", "ஹெலிபேட்", r"heli\s*-?\s*pads?", ((15000, 15000),), 50, "o"),
    # inside the house
    "lift": Thing("Lift", "லிஃப்ட்", r"(?:home\s*)?(?:lifts?|elevators?)|லிஃ?ப்ட்\S*", ((1500, 1500), (1400, 1350), (1300, 1200)), 2400, "i"),
    "aquarium": Thing("Aquarium", "மீன் தொட்டி", r"aquari(?:um|am)s?|fish\s*(?:tanks?|bowls?)|மீன்\s*தொட்டி\S*", ((1500, 450), (1200, 400), (900, 350)), 1450, "i", H),
    "fireplace": Thing("Fireplace", "கணப்பு அடுப்பு", r"fire\s*-?\s*places?", ((1600, 450), (1300, 400)), 2300, "i", L),
    "bar": Thing("Bar counter", "பார் கவுண்டர்", r"(?:mini\s*|home\s*)?\bbars?\b(?:\s*(?:counters?|units?|area|cabinets?))?|breakfast\s*counters?", ((1900, 1200), (1500, 1100), (1200, 1000)), 1100, "ir", ("hall", "dining"), 400),
    "bathtub": Thing("Bathtub", "குளியல் தொட்டி", r"bath\s*-?\s*tubs?|குளியல்\s*தொட்டி\S*|பாத்\s*டப்\S*", ((1700, 750), (1500, 700), (1400, 700)), 600, "i", ("bathroom",), 450),
    "sauna": Thing("Sauna cabin", "நீராவிக் குளியல் அறை", r"saunas?|steam\s*(?:baths?|rooms?)", ((1600, 1300), (1200, 1000)), 2100, "io", ("bathroom", "bedroom", "hall"), 500),
    "island": Thing("Kitchen island", "சமையலறை நடு மேடை", r"(?:kitchen\s*)?islands?(?:\s*(?:counters?|tables?))?", ((1800, 850), (1500, 750), (1200, 600)), 900, "i", ("kitchen", "dining"), 600),
    "piano": Thing("Piano", "பியானோ", r"(?:grand\s*)?pianos?|key\s*-?\s*boards?\s*piano|பியானோ\S*", ((1500, 1200), (1450, 1050)), 1300, "i", L, 300),
    "drums": Thing("Drum set", "டிரம்ஸ்", r"drums?(?:\s*(?:sets?|kits?))?|டிரம்ஸ்\S*", ((1700, 1400), (1400, 1200)), 1200, "i", L, 300),
    "guitar": Thing("Guitar stand", "கிட்டார்", r"guitars?|veenas?|violins?|கிட்டார்\S*|வீணை\S*", ((450, 400),), 1100, "i", L, 300),
    "pooltable": Thing("Pool table", "பில்லியர்ட்ஸ் மேசை", r"(?:pool|billiards?|snooker)\s*tables?|billiards?|snooker", ((2400, 1350), (2100, 1200), (1850, 1050)), 820, "ir", H, 700),
    "tabletennis": Thing("Table tennis table", "டேபிள் டென்னிஸ் மேசை", r"table\s*tennis(?:\s*tables?)?|ping\s*-?\s*pong(?:\s*tables?)?|டேபிள்\s*டென்னிஸ்\S*", ((2740, 1525),), 920, "ior", H, 700),
    "carrom": Thing("Carrom board", "கேரம் பலகை", r"carr?om(?:\s*(?:boards?|tables?))?|chess(?:\s*(?:boards?|tables?))?|board\s*games?|கேரம்\S*", ((1500, 1500), (900, 900)), 700, "ior", L, 300),
    "foosball": Thing("Football table", "கால்பந்து மேசை", r"foos\s*ball(?:\s*tables?)?|(?:table\s*football|football\s*tables?)|air\s*hockey(?:\s*tables?)?", ((1450, 1100), (1400, 760)), 920, "ir", H, 450),
    "arcade": Thing("Game machine", "விளையாட்டு இயந்திரம்", r"arcade(?:\s*(?:machines?|games?))?|(?:video\s*)?game\s*(?:machines?|consoles?)|play\s*stations?|\bps\s*5\b|x\s*-?\s*box", ((750, 850),), 1750, "i", L, 600),
    "gamingdesk": Thing("Gaming desk", "கேமிங் மேசை", r"gaming\s*(?:desks?|tables?|pcs?|computers?|set\s*ups?|chairs?)|computer\s*set\s*ups?", ((1500, 1300), (1200, 1200)), 1300, "i", ("bedroom", "hall"), 300),
    "treadmill": Thing("Treadmill", "டிரெட்மில்", r"tread\s*mills?|running\s*machines?|டிரெட்மில்\S*", ((850, 1900), (750, 1600)), 1400, "ir", L, 500),
    "exercisebike": Thing("Exercise cycle", "உடற்பயிற்சி சைக்கிள்", r"(?:exercise|spin|gym|stationary)\s*-?\s*(?:bikes?|cycles?)", ((550, 1200),), 1300, "ir", L, 400),
    "weights": Thing("Weights bench", "எடைப் பயிற்சி பெஞ்சு", r"dumb\s*bells?(?:\s*(?:racks?|sets?))?|weights?\s*(?:bench|lifting|racks?|training)(?:\s*(?:area|set))?|bar\s*bells?|bench\s*press|gym\s*(?:equipments?|machines?|items?)|multi\s*gym", ((1600, 1900), (1400, 1500)), 1300, "ir", L, 300),
    "yogamat": Thing("Yoga mat", "யோகா விரிப்பு", r"yoga\s*mats?|meditation\s*(?:mats?|cushions?|seats?)", ((700, 1850),), 120, "ior", L, 0, "flat"),
    "punchbag": Thing("Punching bag", "குத்துச்சண்டை பை", r"(?:punch(?:ing)?|boxing)\s*bags?", ((700, 700),), 2200, "ir", L, 500),
    "bookshelf": Thing("Bookshelf", "புத்தக அலமாரி", r"book\s*-?\s*(?:shel(?:f|ves)|racks?|cases?|cupboards?)|புத்தக\s*(?:அலமாரி|ஷெல்ஃ?ப்)\S*", ((1500, 320), (1200, 320), (900, 300)), 2000, "i", L),
    "showcase": Thing("Showcase", "காட்சி அலமாரி", r"show\s*-?\s*cases?|display\s*(?:units?|cabinets?|shel(?:f|ves))|crockery\s*(?:units?|cabinets?|shel\w*)|trophy\s*(?:cabinets?|shel\w*)|ஷோகேஸ்\S*", ((1500, 400), (1200, 380), (900, 350)), 2000, "i", ("hall", "dining")),
    "cabinet": Thing("Cabinet", "அலமாரி", r"chests?\s*of\s*drawers|side\s*boards?|(?:storage|filing|medicine)\s*(?:cabinets?|units?|box\w*)|drawers?", ((1200, 450), (900, 450)), 900, "i", ("bedroom", "hall")),
    "safe": Thing("Safe locker", "பாதுகாப்புப் பெட்டகம்", r"(?:safe|locker|bank)\s*(?:lockers?|box(?:es)?|vaults?)?(?<!bank)|strong\s*(?:room|box)|லாக்கர்\S*", ((600, 550),), 1000, "i", B, 600),
    "sewing": Thing("Sewing machine", "தையல் இயந்திரம்", r"(?:sewing|stitching|tailor\w*)\s*machines?|தையல்\s*(?:இயந்திர|மெஷின்)\S*", ((1000, 950), (850, 900)), 1050, "i", ("bedroom", "hall"), 300),
    "crib": Thing("Baby cot", "குழந்தைக் கட்டில்", r"(?:baby|infant)\s*(?:cots?|cribs?|beds?|cradles?)|cribs?|cradles?|thottil|தொட்டில்\S*", ((1300, 700), (1000, 600)), 1000, "i", B, 500),
    "bunkbed": Thing("Bunk bed", "இரட்டை அடுக்குக் கட்டில்", r"(?:bunk|double\s*deck\w*)\s*(?:beds?|cots?)|அடுக்குக்?\s*கட்டில்\S*", ((2050, 1050), (2000, 950)), 1750, "i", B, 500),
    "sofabed": Thing("Day bed", "திவான்", r"sofa\s*(?:cum\s*)?beds?|day\s*beds?|diw?[av]+ns?|திவான்\S*", ((2000, 900), (1850, 800)), 750, "i", L, 500),
    "recliner": Thing("Recliner", "சாய்வு நாற்காலி", r"recliners?|massage\s*chairs?|easy\s*chairs?|சாய்வு\s*நாற்காலி\S*", ((950, 1000), (850, 900)), 1050, "i", L, 500),
    "rocking": Thing("Rocking chair", "ஆடும் நாற்காலி", r"rocking\s*(?:chairs?|horses?)|ஆடும்\s*நாற்காலி\S*", ((700, 1000), (650, 900)), 1100, "iro", L, 400),
    "armchair": Thing("Armchair", "கை நாற்காலி", r"arm\s*-?\s*chairs?|single\s*seat\w*(?:\s*sofas?)?|accent\s*chairs?", ((850, 850), (750, 750)), 850, "i", L, 450),
    "chair": Thing("Chair", "நாற்காலி", r"(?:plastic|wooden|office|extra)?\s*\bchairs?\b|stools?|நாற்காலி\S*", ((480, 520),), 880, "iro", L, 300),
    "beanbag": Thing("Bean bag", "பீன் பேக்", r"bean\s*-?\s*bags?|floor\s*cushions?", ((900, 900), (750, 750)), 750, "ir", L, 300),
    "sidetable": Thing("Small table", "சிறிய மேசை", r"(?:small|corner|console|side|folding|play|craft|work|drawing|round|wooden|glass)\s*tables?|work\s*bench(?:es)?|மேசை\S*", ((1200, 600), (900, 450), (600, 450)), 750, "iro", L, 400),
    "oven": Thing("Oven", "அவன்", r"(?:built\s*-?\s*in\s*)?(?:ovens?|micro\s*-?\s*waves?(?:\s*ovens?)?|tandoors?)|அவன்\b", ((600, 600),), 1500, "i", ("kitchen",), 600),
    "dishwasher": Thing("Dishwasher", "பாத்திரம் கழுவும் இயந்திரம்", r"dish\s*-?\s*washers?|பாத்திர\S*\s*கழுவ\S*(?:\s*\S*இயந்திர\S*)?", ((600, 600),), 850, "i", ("kitchen",), 600),
    "freezer": Thing("Freezer", "உறைவிப்பான்", r"(?:deep\s*)?freezers?|ice\s*-?\s*(?:cream\s*)?(?:machines?|box(?:es)?)", ((1100, 650), (800, 600)), 850, "i", ("kitchen", "dining", "hall"), 500),
    "watercooler": Thing("Water purifier", "நீர் சுத்திகரிப்பான்", r"water\s*(?:coolers?|dispensers?|purifiers?|filters?)|\bro\s*(?:purifiers?|water|systems?)|aqua\s*guard|வாட்டர்\s*(?:ஃ?பில்டர்|கூலர்)\S*", ((350, 350),), 1100, "i", ("kitchen", "dining", "hall"), 400),
    "grinder": Thing("Wet grinder", "கிரைண்டர்", r"(?:wet\s*)?grinders?|ammi\b|aattukal|flour\s*mill|கிரைண்டர்\S*|ஆட்டுக்கல்\S*|அம்மிக்?கல்\S*", ((600, 500),), 900, "io", ("kitchen",), 400),
    "floorlamp": Thing("Floor lamp", "நிற்கும் விளக்கு", r"(?:floor|standing|corner|table)\s*lamps?|lava\s*lamps?|lanterns?", ((400, 400),), 1600, "ir", L, 300),
    "oillamp": Thing("Kuthu vilakku", "குத்து விளக்கு", r"(?:kuthu\s*)?vil+ak+u|oil\s*lamps?|brass\s*lamps?|குத்து\s*விளக்கு\S*", ((450, 450),), 1100, "io", ("pooja", "hall"), 300),
    "bell": Thing("Temple bell", "கோவில் மணி", r"temple\s*bells?|(?:big|brass|hanging)\s*bells?|கோவில்\s*மணி\S*", ((350, 350),), 600, "i", ("pooja", "hall"), 0, "top", 1900),
    "chandelier": Thing("Chandelier", "சரவிளக்கு", r"chandeliers?|jhumars?|hanging\s*(?:lights?|lamps?)|pendant\s*(?:lights?|lamps?)|சரவிளக்கு\S*", ((900, 900), (600, 600)), 750, "i", ("hall", "dining"), 0, "top", 2050),
    "projector": Thing("Projector screen", "புரொஜெக்டர் திரை", r"projectors?(?:\s*screens?)?|(?:cinema|movie|big)\s*screens?|புரொஜெக்டர்\S*", ((2400, 90), (1900, 90), (1500, 90)), 1400, "i", ("hall", "bedroom"), 0, "wall", 800),
    "mirror": Thing("Mirror", "கண்ணாடி", r"(?:full\s*length\s*|big\s*|large\s*|wall\s*)*mirrors?|முகம்\s*பார்க்கும்\s*கண்ணாடி\S*", ((800, 40), (600, 40)), 1700, "i", ("bedroom", "hall"), 0, "wall", 300),
    "walltv": Thing("Wall TV", "சுவர் டிவி", r"wall\s*(?:mounted\s*)?tv", ((1250, 90), (970, 90)), 720, "i", ("bedroom", "dining", "kitchen"), 600, "wall", 1000),
    "handbasin": Thing("Wash basin", "வாஷ் பேசின்", r"hand\s*wash(?:\s*(?:area|basin|sink))?", ((560, 430), (450, 360)), 850, "i", ("hall", "dining", "passage"), 550),
    "painting": Thing("Painting", "ஓவியம்", r"paintings?|photo\s*(?:frames?|walls?)|pictures?|posters?|wall\s*(?:art|hangings?|decor\w*)|ஓவிய\S*|படங்கள்\S*", ((1200, 40), (800, 40), (600, 40)), 800, "i", L, 0, "wall", 1250),
    "clock": Thing("Wall clock", "சுவர் கடிகாரம்", r"(?:wall\s*|grand\s*father\s*)?clocks?|கடிகார\S*", ((450, 50),), 450, "i", L, 0, "wall", 1750),
    "board": Thing("Writing board", "எழுதும் பலகை", r"(?:white|black|writing|notice|chalk)\s*-?\s*boards?|கரும்பலகை\S*", ((1800, 50), (1200, 50)), 1200, "i", ("bedroom", "hall"), 0, "wall", 900),
    "wallshelf": Thing("Wall shelf", "சுவர் அலமாரி", r"(?:wall|floating|hanging|corner)\s*shel(?:f|ves)|\bshel(?:f|ves)\b|\bracks?\b", ((1200, 250), (900, 250)), 900, "i", L, 0, "wall", 1100),
    "rug": Thing("Carpet", "கம்பளம்", r"carpets?|rugs?|floor\s*mats?|கம்பள\S*|கார்பெட்\S*", ((2400, 1700), (1800, 1200), (1400, 900)), 15, "i", L, 0, "flat"),
    "kolam": Thing("Kolam", "கோலம்", r"kolams?|rangolis?|கோல(?:ம்|ங்)\S*", ((1500, 1500), (1100, 1100)), 10, "oi", ("hall",), 0, "flat"),
    "partition": Thing("Partition screen", "தடுப்புத் திரை", r"partitions?(?:\s*(?:walls?|screens?))?|(?:room\s*)?dividers?|(?:folding|jali)\s*screens?|தடுப்பு\S*", ((1800, 120), (1500, 120), (1200, 120)), 2100, "i", ("hall", "dining"), 500),
    "christmastree": Thing("Christmas tree", "கிறிஸ்துமஸ் மரம்", r"(?:christmas|xmas)\s*trees?|கிறிஸ்துமஸ்\s*மர\S*", ((1100, 1100), (800, 800)), 2000, "io", H, 300),
    "golu": Thing("Golu steps", "கொலுப் படிகள்", r"(?:navarat\w*\s*)?(?:golu|kolu)(?:\s*(?:steps?|stands?|padi))?|கொலு\S*(?:\s*படி\S*)?", ((1800, 1300), (1400, 1000)), 1300, "i", ("hall", "pooja"), 400),
    "podium": Thing("Reception desk", "வரவேற்பு மேசை", r"reception(?:\s*(?:desks?|counters?|tables?))?|cash\s*counters?|billing\s*counters?", ((1600, 900), (1300, 800)), 1100, "i", ("hall",), 400),
    "racks": Thing("Goods racks", "பொருள் அடுக்குகள்", r"(?:goods|shop|store|display|steel)\s*racks?", ((1800, 450), (1200, 450), (900, 400)), 1900, "i", ("hall",), 600),
    "humanoid": Thing("Robot", "ரோபோ", r"robots?|ரோபோ\S*", ((600, 500),), 1700, "io", H, 400),
}
GROUND = {k for k, t in THINGS.items() if "o" in t.where}
ROOF = {k for k, t in THINGS.items() if "r" in t.where}
INSIDE = {k for k, t in THINGS.items() if "i" in t.where}
CUSTOM = "custom"                             # a thing that only the user has a name for
CUSTOM_SIZES, CUSTOM_H = ((1000, 700), (800, 600), (600, 500)), 1000
LID = {"sump", "septic", "rainpit", "sandpit", "kolam", "yogamat", "stage", "rug", "badminton", "basketball", "tennis"}       # people can walk on or over these

# What a room that has a name of its own gets, by the words in its name
THEMES: list[tuple[str, tuple[str, ...]]] = [
    (r"^(?:tv|media|television|family)\b", ("walltv", "armchair", "armchair", "rug")), (r"^(?:extra|spare|empty|secret|hidden) room", ()), (r"music|band|jam|sing|dance|recording|இசை", ("piano", "drums", "guitar")), (r"gam(?:e|ing)|play\s*station|விளையாட்டு", ("gamingdesk", "carrom", "arcade", "beanbag")),
    (r"billiard|snooker|\bpool\b", ("pooltable",)), (r"play|kids|child|toy", ("carrom", "beanbag", "cabinet")), (r"meditat|yoga|dhyan|prayer|silent|தியான", ("yogamat", "oillamp", "rug")),
    (r"sew|stitch|tailor|craft|தையல்", ("sewing", "sidetable", "cabinet")), (r"\bart\b|paint|draw|studio|ஓவிய", ("sidetable", "painting", "wallshelf")), (r"class|tuition|teach|coaching|school|வகுப்பு", ("board", "sidetable", "chair", "chair", "chair")),
    (r"baby|nursery|infant|new\s*born", ("crib", "cabinet", "rocking")), (r"party|function|reception|banquet|event", ("bar", "rug", "chandelier")), (r"meeting|conference|discussion|client", ("sidetable", "chair", "chair", "board")),
    (r"clinic|doctor|hospital|dispensary|medical", ("podium", "sofabed", "cabinet")), (r"saloon|salon|parlou?r|beauty|spa\b|make\s*-?\s*up", ("mirror", "recliner", "cabinet")), (r"bar\b|wine|drink", ("bar", "showcase")),
    (r"shop|store|super\s*market|bakery|medical|pharmacy|stationery|கடை", ("racks", "podium", "racks")), (r"workshop|repair|tool|carpent|pottery", ("sidetable", "racks", "cabinet")), (r"guest|waiting|visitor|sitting|lounge|drawing|family", ("armchair", "armchair", "sidetable", "rug")),
    (r"trophy|award|museum|collect|antique", ("showcase", "showcase", "painting")), (r"server|electric|battery|inverter|control|security|watch", ("cabinet", "chair")), (r"sauna|steam", ("sauna",)),
    (r"locker|safe|strong|jewel|gold|money", ("safe", "cabinet")), (r"reading|book", ("bookshelf", "armchair")), (r"wash|laundry|iron", ("sidetable", "cabinet")),
]


def named(f) -> bool:
    """Whether a thing in a room needs its name on the plan, because from above it is only a block."""
    if not f.inside or not f.w or f.kind == "lift":
        return False
    t = THINGS.get(f.kind)
    return f.kind == CUSTOM or t is not None and not t.mount and f.w >= 0.5 and f.w * f.h >= 0.35 and len(t.en) * 0.054 <= f.w + 0.3


def themed(name: str) -> tuple[str, ...]:
    return next((things for words, things in THEMES if re.search(words, name, re.I)), ("sidetable", "chair"))
