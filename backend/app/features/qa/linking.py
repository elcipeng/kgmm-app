# entity linking, memetakan frasa pertanyaan ke entitas ent: di graf (task 15), pic abid
import difflib
import re
import unicodedata
from dataclasses import dataclass, field

# sinonim bahasa indonesia dan singkatan umum, hanya dipakai jika id entitas ada di graf
# huruf kecil = cocok tanpa peduli kapital, selain itu harus persis (singkatan)
SYNONYMS: dict[str, list[str]] = {
    "Lithium": ["litium", "lithium"],
    "Nickel": ["nikel"],
    "Cobalt": ["kobalt"],
    "Graphite": ["grafit"],
    "Copper": ["tembaga"],
    "Manganese": ["mangan"],
    "China": ["tiongkok", "cina"],
    "UnitedStates": ["amerika serikat", "amerika", "US", "USA", "AS"],
    "EuropeanUnion": ["uni eropa", "eropa", "EU"],
    "Japan": ["jepang"],
    "SouthKorea": ["korea selatan", "korea"],
    "DRCongo": ["kongo", "republik demokratik kongo", "DRC", "dr congo", "congo"],
    "Australia": ["australia"],
    "Chile": ["cile"],
    "Argentina": ["argentina"],
    "Zimbabwe": ["zimbabwe"],
    "Indonesia": ["indonesia", "RI"],
    "India": ["india"],
    "LFP": ["LFP", "lithium iron phosphate", "litium besi fosfat", "besi fosfat"],
    "NMC": ["NMC", "nickel manganese cobalt"],
    "NCA": ["NCA"],
    "SodiumIon": ["sodium-ion", "sodium ion", "natrium-ion", "natrium ion", "baterai natrium", "sodium"],
    "SolidState": ["solid-state", "solid state", "baterai padat"],
    "LithiumIon": ["lithium-ion", "litium-ion", "li-ion", "lithium ion"],
    "ElectricVehicle": ["kendaraan listrik", "EV", "EVs"],
    "ElectricCar": ["mobil listrik", "electric car", "electric cars"],
    "BEV": ["BEV", "battery electric vehicle"],
    "PHEV": ["PHEV", "plug-in hybrid"],
    "Recycling": ["daur ulang", "recycling", "recycle"],
    "IEA": ["IEA"],
    "CATL": ["CATL", "contemporary amperex"],
    "CMOC": ["CMOC"],
    "LGES": ["LGES", "LG Energy", "lg energy solution"],
    "SamsungSDI": ["samsung sdi", "samsung"],
    "SKOn": ["SK On"],
    "BYD": ["BYD"],
    "Huayou": ["huayou"],
    "DRC_CobaltExportBan": ["larangan ekspor kobalt", "larangan ekspor cobalt", "cobalt export ban",
                            "kuota ekspor kobalt", "kuota ekspor cobalt"],
    "Indonesia_NickelOreExportBan": ["larangan ekspor bijih nikel", "nickel ore export ban",
                                     "larangan ekspor nikel"],
    "China_GraphiteExportControls": ["kontrol ekspor grafit", "graphite export controls",
                                     "pembatasan ekspor grafit"],
    "Zimbabwe_LithiumOreExportBan": ["larangan ekspor bijih litium", "lithium ore export ban",
                                     "larangan ekspor litium", "larangan ekspor lithium"],
}

# kata umum yang tidak boleh dicocokkan secara fuzzy
STOPWORDS = {
    "yang", "dan", "atau", "di", "ke", "dari", "pada", "untuk", "dengan", "apa", "apakah", "mana",
    "bagaimana", "mengapa", "kenapa", "siapa", "berapa", "seberapa", "dalam", "ini", "itu", "oleh",
    "the", "of", "and", "or", "in", "on", "for", "to", "a", "an", "is", "are", "what", "which", "how",
    "why", "who", "by", "with", "as", "at", "be", "its", "it", "that", "this", "tahun", "naik", "turun",
    "harga", "baterai", "battery", "batteries", "price", "prices", "ada", "saja", "serta", "juga",
    "lebih", "akan", "tidak", "bisa", "sebagai", "seperti", "antara", "setelah", "sebelum", "hingga",
}

SAFE_ID = re.compile(r"^[A-Za-z0-9_.\-]+$")


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def tokens(text: str) -> list[str]:
    return norm(text).split()


def split_camel(eid: str) -> str:
    return re.sub(r"(?<=[a-z])(?=[A-Z])|_", " ", eid)


@dataclass
class Entity:
    id: str
    label: str
    type: str
    alts: list[str] = field(default_factory=list)
    description: str = ""
    wikidata: str = ""
    mentions: int = 0


@dataclass
class Link:
    id: str
    label: str
    type: str
    matched: str
    method: str  # exact, synonym, fuzzy
    score: float


class Linker:
    def __init__(self, entities: dict[str, Entity]):
        self.entities = entities
        self.ci_forms: dict[str, str] = {}  # bentuk ternormalisasi -> id
        self.cs_forms: dict[str, str] = {}  # singkatan persis -> id
        for e in entities.values():
            if not SAFE_ID.match(e.id):
                continue
            for name in [e.label, *e.alts, split_camel(e.id)]:
                self._add(name, e.id, origin="label")
            for name in SYNONYMS.get(e.id, []):
                self._add(name, e.id, origin="synonym")
        self.single_words = {f: eid for f, eid in self.ci_forms.items() if " " not in f and len(f) >= 5}

    def _add(self, name: str, eid: str, origin: str) -> None:
        if not name:
            return
        is_acronym = name.isupper() or (len(name) <= 4 and any(c.isupper() for c in name[1:]))
        if is_acronym and " " not in name:
            self.cs_forms.setdefault(name, eid)
            return
        n = norm(name)
        if n and n not in STOPWORDS:
            self.ci_forms.setdefault(n, eid)

    def link(self, question: str, limit: int = 6) -> list[Link]:
        found: dict[str, Link] = {}
        nq = " " + norm(question) + " "
        taken: list[tuple[int, int]] = []

        # 1, frasa terpanjang lebih dulu, tanpa tumpang tindih
        for form in sorted(self.ci_forms, key=len, reverse=True):
            needle = f" {form} "
            start = nq.find(needle)
            if start < 0:
                continue
            span = (start, start + len(needle))
            if any(not (span[1] <= a or span[0] >= b) for a, b in taken):
                continue
            taken.append(span)
            eid = self.ci_forms[form]
            self._keep(found, eid, form, "synonym" if form in self._synonym_norms(eid) else "exact", 1.0)

        # 2, singkatan, harus persis termasuk kapital
        raw_tokens = re.findall(r"[A-Za-z][A-Za-z0-9\-]*", question)
        for i, tok in enumerate(raw_tokens):
            for cand in (tok, " ".join(raw_tokens[i:i + 2])):
                if cand in self.cs_forms:
                    self._keep(found, self.cs_forms[cand], cand, "exact", 1.0)

        # 3, fuzzy untuk salah ketik, hanya kata panjang yang belum tercakup
        covered = {t for link in found.values() for t in norm(link.matched).split()}
        for tok in tokens(question):
            if len(tok) < 5 or tok in STOPWORDS or tok in covered:
                continue
            close = difflib.get_close_matches(tok, self.single_words.keys(), n=1, cutoff=0.86)
            if close:
                self._keep(found, self.single_words[close[0]], tok, "fuzzy", 0.7)

        links = sorted(found.values(), key=lambda link: (-link.score, self.entities[link.id].mentions))
        return links[:limit]

    def _synonym_norms(self, eid: str) -> set[str]:
        return {norm(s) for s in SYNONYMS.get(eid, [])}

    def _keep(self, found: dict[str, Link], eid: str, matched: str, method: str, score: float) -> None:
        e = self.entities.get(eid)
        if e is None:
            return
        if eid not in found or found[eid].score < score:
            found[eid] = Link(eid, e.label, e.type, matched, method, score)
