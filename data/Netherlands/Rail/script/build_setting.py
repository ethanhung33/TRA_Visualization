"""產生 json/setting.json（視圖、顏色）。視圖只寫「經過哪些路段」，照實際的運行系統拼。"""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "json" / "setting.json"


def cut(seg, start, end):
    return {"id": seg, "start": start, "end": end}


ASD, ASS, UT, AMF = "Amsterdam Centraal", "Amsterdam Sloterdijk", "Utrecht Centraal", "Amersfoort Centraal"
SLOTERDIJK = cut("oude_lijn", ASS, ASD)
FROM_CENTRAAL = cut("oude_lijn", ASD, ASS)
VAARTSCHE = "Utrecht Vaartsche Rijn"

VIEWS = [
    # 幹線
    ("Den Helder–Amsterdam–Utrecht–Nijmegen",
     ["den_helder", SLOTERDIJK, cut("rhijnspoor", ASD, "Arnhem Centraal"), "arnhem_nijmegen"]),
    ("Enkhuizen–Amsterdam–Eindhoven–Maastricht–Luik",
     ["enkhuizen", cut("den_helder", "Zaandam", ASS), SLOTERDIJK, cut("rhijnspoor", ASD, VAARTSCHE), "staatslijn_h",
      "eindhoven_maastricht"]),
    ("Oude Lijn・Zeeland (Amsterdam–Haarlem–Den Haag–Rotterdam–Vlissingen)",
     ["oude_lijn", cut("rotterdam_roosendaal", "Rotterdam Centraal", "Roosendaal"), "zeeuws"]),
    ("Amsterdam–Schiphol–Leiden–Den Haag",
     [FROM_CENTRAAL, "schiphol", cut("oude_lijn", "Leiden Centraal", "Den Haag Laan v NOI"), "den_haag_c"]),
    ("HSL-Zuid (Amsterdam–Schiphol–Rotterdam–Antwerpen)",
     [FROM_CENTRAAL, cut("schiphol", ASS, "Schiphol Airport"), "hsl"]),
    ("HSL–Brabant (Schiphol–Rotterdam–Breda–Eindhoven–Venlo)",
     [cut("hsl", "Schiphol Airport", "Rotterdam Centraal"), "hsl_breda", "breda_boxtel",
      cut("staatslijn_h", "Boxtel", "Eindhoven Centraal"), "eindhoven_venlo"]),
    ("Schiphol–Almere–Zwolle–Groningen",
     ["zuidtak", "flevo", "zwolle_groningen"]),
    ("Schiphol–Utrecht–Arnhem–Emmerich",
     [cut("zuidtak", "Schiphol Airport", "Duivendrecht"), cut("rhijnspoor", "Duivendrecht", "Emmerich")]),
    ("Rotterdam–Utrecht–Zwolle–Leeuwarden",
     ["utrecht_rotterdam", "centraal", cut("zwolle_groningen", "Zwolle", "Meppel"), "meppel_leeuwarden"]),
    ("Den Haag–Utrecht–Amersfoort–Enschede–Gronau",
     ["gouda_den_haag", cut("utrecht_rotterdam", "Gouda", UT), cut("centraal", UT, AMF), "oost"]),
    ("Amsterdam–Hilversum–Deventer–Bad Bentheim",
     [cut("rhijnspoor", ASD, "Amsterdam Muiderpoort"), "gooi", cut("oost", AMF, "Hengelo"), "bentheim"]),
    ("Zwolle–Arnhem–Nijmegen–Breda–Roosendaal",
     ["ijssel", cut("rhijnspoor", "Arnhem Velperpoort", "Arnhem Centraal"), "arnhem_nijmegen", "tilburg_nijmegen",
      cut("breda_boxtel", "Tilburg", "Breda"), "roosendaal_breda"]),
    # 西部、中部
    ("Zandvoort–Haarlem–Amsterdam", ["zandvoort", cut("oude_lijn", "Haarlem", ASD)]),
    ("Kennemerlijn (Haarlem–Alkmaar–Hoorn)",
     ["kennemer", cut("den_helder", "Uitgeest", "Heerhugowaard"), "hoorn_link"]),
    ("Leiden–Alphen–Utrecht", ["leiden_woerden", cut("utrecht_rotterdam", "Woerden", UT)]),
    ("Alphen–Gouda", ["alphen_gouda"]),
    ("Amsterdam–Breukelen–Woerden–Gouda–Rotterdam",
     [cut("rhijnspoor", ASD, "Breukelen"), "breukelen_woerden",
      cut("utrecht_rotterdam", "Woerden", "Rotterdam Centraal")]),
    ("Utrecht–Hilversum–Almere–Lelystad",
     [cut("centraal", UT, "Utrecht Overvecht"), "hilversum_utrecht", cut("gooi", "Hilversum", "Naarden-Bussum"),
      "gooiboog", cut("flevo", "Almere Poort", "Lelystad Centrum")]),
    ("Utrecht–Soest–Baarn", [cut("centraal", UT, "Den Dolder"), "soest"]),
    ("Utrecht–Rhenen", [cut("rhijnspoor", UT, "Driebergen-Zeist"), "rhenen"]),
    ("Valleilijn (Amersfoort–Ede-Wageningen)", ["vallei"]),
    # 南部
    ("Rotterdam–Dordrecht–Breda",
     [cut("rotterdam_roosendaal", "Rotterdam Centraal", "Lage Zwaluwe"), "lage_zwaluwe_breda"]),
    ("Roosendaal–Antwerpen", [cut("rotterdam_roosendaal", "Roosendaal", "Antwerpen-Centraal")]),
    ("Breda–Antwerpen", ["hsl_breda_be", cut("hsl", "Noorderkempen", "Antwerpen-Centraal")]),
    ("Merwede-Lingelijn (Dordrecht–Geldermalsen)", ["merwede"]),
    ("Betuwelijn (Utrecht–Tiel–Arnhem)",
     [cut("rhijnspoor", UT, VAARTSCHE), cut("staatslijn_h", VAARTSCHE, "Geldermalsen"), "betuwe",
      cut("arnhem_nijmegen", "Elst", "Arnhem Centraal")]),
    ("Maaslijn (Nijmegen–Venlo–Roermond)",
     ["maaslijn_noord", cut("eindhoven_venlo", "Blerick", "Venlo"), "maaslijn_zuid"]),
    ("Heuvellandlijn (Maastricht–Heerlen–Aachen)", ["heuvelland"]),
    ("Sittard–Heerlen–Kerkrade",
     ["sittard_heerlen", cut("heuvelland", "Heerlen", "Landgraaf"), "kerkrade"]),
    # 東部
    ("Achterhoek (Arnhem–Winterswijk–Zutphen–Apeldoorn)",
     [cut("rhijnspoor", "Arnhem Centraal", "Zevenaar"), "achterhoek", "apeldoorn_zutphen"]),
    ("Twentekanaallijn (Zutphen–Hengelo)", ["twentekanaal"]),
    ("Zwolle–Almelo–Enschede", ["nijverdal", cut("oost", "Wierden", "Enschede")]),
    ("Almelo–Hardenberg", ["almelo_marienberg", cut("vechtdal", "Mariënberg", "Hardenberg")]),
    ("Vechtdallijn (Zwolle–Emmen)", ["vechtdal"]),
    ("Coevorden–Nordhorn–Bad Bentheim", ["nordhorn"]),
    ("Kamperlijn (Zwolle–Kampen)", ["kampen"]),
    # 北部
    ("Leeuwarden–Groningen–Leer",
     ["leeuwarden_groningen", cut("zwolle_groningen", "Groningen", "Groningen Europapark"), "nieuweschans"]),
    ("Leeuwarden–Harlingen", ["harlingen"]),
    ("Leeuwarden–Sneek–Stavoren", ["stavoren"]),
    ("Groningen–Eemshaven", ["eemshaven"]),
    ("Groningen–Delfzijl", [cut("eemshaven", "Groningen", "Sauwerd"), "delfzijl"]),
    ("Groningen–Veendam",
     [cut("zwolle_groningen", "Groningen", "Groningen Europapark"),
      cut("nieuweschans", "Groningen Europapark", "Zuidbroek"), "veendam"]),
]

PALETTE = [["#4CAF50", "#2E7D32"], ["#2196F3", "#1565C0"], ["#FF5722", "#BF360C"], ["#9C27B0", "#7B1FA2"],
           ["#E91E63", "#C2185B"], ["#009688", "#00796B"], ["#FF9800", "#F57C00"], ["#3F51B5", "#303F9F"]]

COLORS = {      # [深色模式, 淺色模式]
    "國內長途": {
        "Intercity": ["#FFCA5F", "#EF6C00"],
        "Intercity direct": ["#FF7B7B", "#C62828"],
    },
    "區間車": {
        "Sprinter": ["#8FC9FF", "#1565C0"],
        "Sneltrein": ["#86D98A", "#2E7D32"],
        "Stoptrein": ["#B0B0B0", "#6E6E6E"],
        "Nachttrein": ["#A1887F", "#5D4037"],
    },
    "國際列車": {
        "Eurostar": ["#FF6E9C", "#AD1457"],
        "ICE": ["#FFFFFF", "#212121"],
        "EuroCity Direct": ["#FFAB91", "#D84315"],
        "EuroCity": ["#5BD1C4", "#00796B"],
        "Nightjet": ["#B98EFF", "#6A1B9A"],
        "European Sleeper": ["#9FA8DA", "#283593"],
        "GoVolta": ["#DCE775", "#827717"],
    },
}

setting = {
    "system_id": "Rail",
    "system_name": "荷蘭鐵路",
    "short_name": "荷鐵",
    "search_example": "Amsterdam Centraal~Utrecht Centraal",
    "data_fetch_strategy": "SINGLE_FILE",
    "calendar_type": "WEEKDAY_BITMAP",
    "service_calendar": "service_calendar.json",
    "timezone": "Europe/Amsterdam",
    "timezone_offset": 1,
    "view_presets": {
        f"v{i:02d}": {"name": name, "lines": lines, "view_type": "LINEAR", "button_color": PALETTE[i % len(PALETTE)]}
        for i, (name, lines) in enumerate(VIEWS, 1)
    },
    "train_color": COLORS,
}
OUT.write_text(json.dumps(setting, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"✅ {len(VIEWS)} 個視圖")
