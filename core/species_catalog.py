import re
from typing import Dict, Set, Tuple

EUROPEAN_BIRDS_PL: Dict[str, str] = {
    "parus major": "Sikora bogatka",
    "cyanistes caeruleus": "Sikora modraszka",
    "cyanistes cyanus": "Sikora lazurowa",
    "periparus ater": "Sikora sosnówka",
    "lophophanes cristatus": "Sikora czubatka",
    "poecile palustris": "Sikora uboga",
    "poecile montanus": "Sikora czarnogłówka",
    "aegithalos caudatus": "Raniuszek",
    "passer domesticus": "Wróbel",
    "passer montanus": "Mazurek",
    "chloris chloris": "Dzwoniec",
    "carduelis carduelis": "Szczygieł",
    "spinus spinus": "Czyż",
    "fringilla coelebs": "Zięba",
    "fringilla montifringilla": "Jer",
    "pyrrhula pyrrhula": "Gil",
    "coccothraustes coccothraustes": "Grubodziób",
    "acanthis flammea": "Czeczotka",
    "linaria cannabina": "Makolągwa",
    "serinus serinus": "Kulczyk",
    "loxia curvirostra": "Krzyżodziób świerkowy",
    "carpodacus erythrinus": "Dziwonia",
    "erithacus rubecula": "Rudzik",
    "turdus merula": "Kos",
    "turdus pilaris": "Kwiczoł",
    "turdus philomelos": "Śpiewak",
    "turdus iliacus": "Droździk",
    "turdus viscivorus": "Paszkot",
    "sturnus vulgaris": "Szpak",
    "sturnus unicolor": "Szpak jednobarwny",
    "troglodytes troglodytes": "Strzyżyk",
    "prunella modularis": "Pokrzywnica",
    "prunella collaris": "Płochacz halny",
    "phoenicurus ochruros": "Kopciuszek",
    "phoenicurus phoenicurus": "Pleszka",
    "regulus regulus": "Mysikrólik",
    "regulus ignicapilla": "Zniczek",
    "sylvia atricapilla": "Kapturka",
    "phylloscopus collybita": "Pierwiosnek",
    "ficedula hypoleuca": "Muchołówka żałobna",
    "muscicapa striata": "Muchołówka szara",
    "bombycilla garrulus": "Jemiołuszka",
    "sitta europaea": "Kowalik",
    "certhia familiaris": "Pełzacz leśny",
    "certhia brachydactyla": "Pełzacz ogrodowy",
    "dendrocopos major": "Dzięcioł duży",
    "dendrocopos leucotos": "Dzięcioł białogrzbiety",
    "dendrocopos medius": "Dzięcioł średni",
    "dryobates minor": "Dzięciołek",
    "dryocopus martius": "Dzięcioł czarny",
    "picus viridis": "Dzięcioł zielony",
    "picus canus": "Dzięcioł zielonosiwy",
    "jynx torquilla": "Krętogłów",
    "garrulus glandarius": "Sójka",
    "pica pica": "Sroka",
    "corvus monedula": "Kawka",
    "coloeus monedula": "Kawka",
    "corvus frugilegus": "Gawron",
    "corvus cornix": "Wrona siwa",
    "corvus corone": "Czarnowron",
    "corvus corax": "Kruk",
    "nucifraga caryocatactes": "Orzechówka",
    "columba palumbus": "Grzywacz",
    "columba livia": "Gołąb miejski",
    "columba oenas": "Siniak",
    "streptopelia decaocto": "Sierpówka",
    "streptopelia turtur": "Turkawka",
    "emberiza citrinella": "Trznadel",
    "emberiza schoeniclus": "Potrzos",
    "emberiza calandra": "Potrzeszcz",
    "emberiza cia": "Głuszek",
    "emberiza cirlus": "Cierlik",
    "motacilla alba": "Pliszka siwa",
    "motacilla cinerea": "Pliszka górska",
    "motacilla flava": "Pliszka żółta",
    "alauda arvensis": "Skowronek",
    "hirundo rustica": "Dymówka",
    "delichon urbicum": "Oknówka",
    "riparia riparia": "Brzegówka",
    "upupa epops": "Dudek",
    "alcedo atthis": "Zimorodek",
    "lanius collurio": "Gąsiorek",
    "lanius excubitor": "Srokosz",
    "tichodroma muraria": "Pomurnik",
    "perdix perdix": "Kuropatwa",
    "phasianus colchicus": "Bażant",
    "accipiter nisus": "Krogulec",
    "accipiter gentilis": "Jastrząb",
    "buteo buteo": "Myszołów",
    "buteo lagopus": "Myszołów włochaty",
    "falco tinnunculus": "Pustułka",
    "falco peregrinus": "Sokół wędrowny",
    "falco columbarius": "Drzemlik",
    "strix aluco": "Puszczyk",
    "asio otus": "Uszatka",
    "asio flammeus": "Uszatka błotna",
    "athene noctua": "Pójdźka",
    "tyto alba": "Płomykówka",
    "anas platyrhynchos": "Krzyżówka",
    "anas crecca": "Cyraneczka",
    "anas acuta": "Rożeniec",
    "anas clypeata": "Płaskonos",
    "aix galericulata": "Mandarynka",
    "alopochen aegyptiaca": "Gęsiówka egipska",
    "cygnus olor": "Łabędź niemy",
    "ardea cinerea": "Czapla siwa",
    "ciconia ciconia": "Bocian biały",
    "fulica atra": "Łyska",
    "gallinula chloropus": "Kokoszka",
    "actitis hypoleucos": "Brodziec piskliwy",
    "psittacula krameri": "Aleksandretta obrożna",
}

FEEDER_PRIORITY_SPECIES: Set[str] = {
    "parus major",
    "cyanistes caeruleus",
    "periparus ater",
    "lophophanes cristatus",
    "poecile palustris",
    "poecile montanus",
    "aegithalos caudatus",
    "passer domesticus",
    "passer montanus",
    "chloris chloris",
    "carduelis carduelis",
    "spinus spinus",
    "fringilla coelebs",
    "fringilla montifringilla",
    "pyrrhula pyrrhula",
    "coccothraustes coccothraustes",
    "acanthis flammea",
    "linaria cannabina",
    "serinus serinus",
    "erithacus rubecula",
    "turdus merula",
    "turdus pilaris",
    "turdus philomelos",
    "sturnus vulgaris",
    "troglodytes troglodytes",
    "prunella modularis",
    "phoenicurus ochruros",
    "phoenicurus phoenicurus",
    "regulus regulus",
    "bombycilla garrulus",
    "sitta europaea",
    "certhia familiaris",
    "certhia brachydactyla",
    "dendrocopos major",
    "dendrocopos medius",
    "dryobates minor",
    "picus viridis",
    "picus canus",
    "garrulus glandarius",
    "pica pica",
    "corvus monedula",
    "corvus frugilegus",
    "corvus cornix",
    "columba palumbus",
    "columba livia",
    "streptopelia decaocto",
    "emberiza citrinella",
    "motacilla alba",
    "accipiter nisus",
}

RAW_LABEL_ALIASES: Dict[str, str] = {
    "PARUS_MAJOR": "parus major",
    "ROCK_DOVE": "columba livia",
    "MALLARD_DUCK": "anas platyrhynchos",
    "MANDRIN_DUCK": "aix galericulata",
    "HOOPOES": "upupa epops",
    "SAND_MARTIN": "riparia riparia",
    "WALL_CREAPER": "tichodroma muraria",
    "GRAY_PARTRIDGE": "perdix perdix",
    "ROUGH_LEG_BUZZARD": "buteo lagopus",
    "GYRFALCON": "falco rusticolus",
}

ANIMALS_PL: Dict[str, str] = {
    "bird": "Ptak (nieokreślony)",
    "cat": "Kot",
    "dog": "Pies",
    "horse": "Koń",
    "sheep": "Owca",
    "cow": "Krowa",
    "bear": "Niedźwiedź",
    "squirrel": "Wiewiórka",
    "fox": "Lis",
    "marten": "Kuna",
    "hedgehog": "Jeż",
    "deer": "Sarna / Jeleń",
    "rabbit": "Zając / Królik",
    "hare": "Zając",
    "mouse": "Mysz",
    "rat": "Szczur",
    "raccoon": "Szop pracz",
    "badger": "Borsuk",
    "boar": "Dzik",
    "wild boar": "Dzik",
    "weasel": "Łasica",
}

COCO_ANIMAL_NAMES: Set[str] = {
    "bird", "cat", "dog", "horse", "sheep", "cow",
    "elephant", "bear", "zebra", "giraffe",
}

DEFAULT_YOLOE_ANIMALS = [
    "bird", "squirrel", "cat", "dog", "marten", "fox", "hedgehog", "rabbit",
]


def normalize_classifier_label(raw_label: str) -> Tuple[str, str, str]:
    """Maps raw model class name to (scientific_lower, polish_name, scientific_display)."""
    raw = (raw_label or "").strip()
    if not raw:
        return ("unknown", "Ptak (nieokreślony)", "")

    alias_key = raw.upper().replace(" ", "_")
    if alias_key in RAW_LABEL_ALIASES:
        sci = RAW_LABEL_ALIASES[alias_key]
        return (sci, EUROPEAN_BIRDS_PL.get(sci, sci.capitalize()), sci.capitalize())

    match = re.match(r"^([A-Za-z]+(?:\s+[a-z]+){1,2})\s*\((.+)\)$", raw)
    if match:
        parts = match.group(1).strip().lower().split()
        binomial = " ".join(parts[:2]) if len(parts) >= 2 else parts[0]
        pl = EUROPEAN_BIRDS_PL.get(binomial)
        if pl:
            return (binomial, pl, binomial.capitalize())
        eng = match.group(2).strip()
        return (binomial, f"{eng} ({binomial.capitalize()})", binomial.capitalize())

    match_sci = re.match(r"^([A-Za-z]+)\s+([a-z]+)(?:\s+[a-z]+)?$", raw)
    if match_sci:
        binomial = f"{match_sci.group(1).lower()} {match_sci.group(2).lower()}"
        pl = EUROPEAN_BIRDS_PL.get(binomial, binomial.capitalize())
        return (binomial, pl, binomial.capitalize())

    return (raw.lower(), raw.replace("_", " ").title(), "")


def is_european_species(canonical_sci_lower: str) -> bool:
    return canonical_sci_lower in EUROPEAN_BIRDS_PL


def translate_animal_label(label: str) -> str:
    key = (label or "").strip().lower()
    return ANIMALS_PL.get(key, label.capitalize() if label else "Zwierzę")
