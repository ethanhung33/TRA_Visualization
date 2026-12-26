"""由 GTFS 推出的路網圖產生 topology.json 與 stations_geo.json 的來源座標。

    py data/Netherlands/Rail/script/build_topology.py

LINES 只寫起訖與必經站，中間的站與里程都從班表推出來；每條邊只屬於一條路線。
境外只收到第一個交會站（荷蘭的班表裡，再過去的當地列車不完整），其餘列為他社區間。
"""
import json
import sys
from collections import Counter

from feed import Feed

sys.stdout.reconfigure(encoding="utf-8")

LINES = [
    # 西部
    ("den_helder", "Den Helder–Amsterdam", ["Den Helder", "Alkmaar", "Uitgeest", "Zaandam", "Amsterdam Sloterdijk"]),
    ("enkhuizen", "Zaandam–Enkhuizen", ["Zaandam", "Hoorn", "Enkhuizen"]),
    ("hoorn_link", "Heerhugowaard–Hoorn", ["Heerhugowaard", "Hoorn"]),
    ("kennemer", "Haarlem–Uitgeest", ["Haarlem", "Beverwijk", "Uitgeest"]),
    ("zandvoort", "Haarlem–Zandvoort", ["Zandvoort aan Zee", "Haarlem"]),
    ("oude_lijn", "Oude Lijn", ["Amsterdam Centraal", "Amsterdam Sloterdijk", "Haarlem", "Leiden Centraal",
                                "Den Haag Laan v NOI", "Den Haag HS", "Rotterdam Centraal"]),
    ("den_haag_c", "Den Haag Centraal", ["Den Haag Laan v NOI", "Den Haag Centraal"]),
    ("den_haag_link", "Den Haag HS–Centraal", ["Den Haag HS", "Den Haag Centraal"]),
    ("schiphol", "Schiphollijn", ["Amsterdam Sloterdijk", "Schiphol Airport", "Hoofddorp", "Leiden Centraal"]),
    ("zuidtak", "Zuidtak", ["Schiphol Airport", "Amsterdam Zuid", "Duivendrecht", "Weesp"]),
    ("hsl", "HSL-Zuid", ["Schiphol Airport", "Rotterdam Centraal", "Noorderkempen", "Antwerpen-Centraal"]),
    ("hsl_breda", "HSL-Zuid (Breda)", ["Rotterdam Centraal", "Breda"]),
    ("hsl_breda_be", "Breda–Noorderkempen", ["Breda", "Noorderkempen"]),
    ("gouda_den_haag", "Gouda–Den Haag", ["Gouda", "Zoetermeer", "Den Haag Centraal"]),
    ("utrecht_rotterdam", "Utrecht–Rotterdam", ["Utrecht Centraal", "Woerden", "Gouda", "Rotterdam Centraal"]),
    ("breukelen_woerden", "Breukelen–Woerden", ["Breukelen", "Woerden"]),
    ("leiden_woerden", "Leiden–Woerden", ["Leiden Centraal", "Alphen a/d Rijn", "Bodegraven", "Woerden"]),
    ("alphen_gouda", "Alphen–Gouda", ["Alphen a/d Rijn", "Boskoop", "Gouda"]),
    # 中部
    ("rhijnspoor", "Rhijnspoorweg", ["Amsterdam Centraal", "Amsterdam Muiderpoort", "Duivendrecht", "Breukelen",
                                     "Utrecht Centraal", "Driebergen-Zeist", "Ede-Wageningen", "Arnhem Centraal",
                                     "Zevenaar", "Emmerich"]),
    ("gooi", "Gooilijn", ["Amsterdam Muiderpoort", "Weesp", "Naarden-Bussum", "Hilversum", "Baarn",
                          "Amersfoort Centraal"]),
    ("hilversum_utrecht", "Hilversum–Utrecht", ["Hilversum", "Hollandsche Rading", "Utrecht Overvecht"]),
    ("maliebaan", "Utrecht Maliebaan", ["Utrecht Overvecht", "Utrecht Maliebaan"]),
    ("centraal", "Centraalspoorweg", ["Utrecht Centraal", "Den Dolder", "Amersfoort Centraal", "Harderwijk", "Zwolle"]),
    ("soest", "Den Dolder–Baarn", ["Den Dolder", "Soest", "Baarn"]),
    ("flevo", "Flevo-/Hanzelijn", ["Weesp", "Almere Centrum", "Lelystad Centrum", "Zwolle"]),
    ("gooiboog", "Gooiboog", ["Naarden-Bussum", "Almere Poort"]),
    ("vallei", "Valleilijn", ["Amersfoort Centraal", "Barneveld Noord", "Ede-Wageningen"]),
    ("rhenen", "Driebergen–Rhenen", ["Driebergen-Zeist", "Rhenen"]),
    # 南部
    ("staatslijn_h", "Utrecht–Eindhoven", ["Utrecht Vaartsche Rijn", "Geldermalsen", "'s-Hertogenbosch", "Boxtel",
                                           "Eindhoven Centraal"]),
    ("rotterdam_roosendaal", "Rotterdam–Roosendaal–Antwerpen", ["Rotterdam Centraal", "Dordrecht", "Lage Zwaluwe",
                                                               "Roosendaal", "Essen", "Antwerpen-Centraal"]),
    ("zeeuws", "Zeeuwse Lijn", ["Vlissingen", "Goes", "Roosendaal"]),
    ("roosendaal_breda", "Roosendaal–Breda", ["Roosendaal", "Breda"]),
    ("lage_zwaluwe_breda", "Lage Zwaluwe–Breda", ["Lage Zwaluwe", "Breda"]),
    ("breda_boxtel", "Breda–Tilburg–Boxtel", ["Breda", "Tilburg", "Boxtel"]),
    ("tilburg_nijmegen", "Tilburg–Nijmegen", ["Tilburg", "'s-Hertogenbosch", "Oss", "Nijmegen"]),
    ("eindhoven_maastricht", "Eindhoven–Maastricht–Luik", ["Eindhoven Centraal", "Weert", "Roermond", "Sittard",
                                                          "Maastricht", "Eijsden", "Liège-Guillemins"]),
    ("sittard_heerlen", "Sittard–Heerlen", ["Sittard", "Heerlen"]),
    ("heuvelland", "Maastricht–Heerlen–Aachen", ["Maastricht", "Valkenburg", "Heerlen", "Landgraaf", "Herzogenrath",
                                                "Aachen Hbf"]),
    ("kerkrade", "Landgraaf–Kerkrade", ["Landgraaf", "Kerkrade Centrum"]),
    ("eindhoven_venlo", "Eindhoven–Venlo–Kaldenkirchen", ["Eindhoven Centraal", "Helmond", "Blerick", "Venlo",
                                                         "Kaldenkirchen"]),
    ("maaslijn_noord", "Maaslijn (Nijmegen–Blerick)", ["Nijmegen", "Venray", "Blerick"]),
    ("maaslijn_zuid", "Maaslijn (Venlo–Roermond)", ["Venlo", "Roermond"]),
    # 東部
    ("arnhem_nijmegen", "Arnhem–Nijmegen", ["Arnhem Centraal", "Elst", "Nijmegen"]),
    ("betuwe", "Elst–Geldermalsen", ["Elst", "Tiel", "Geldermalsen"]),
    ("merwede", "Merwede-Lingelijn", ["Geldermalsen", "Gorinchem", "Dordrecht"]),
    ("ijssel", "IJssellijn", ["Arnhem Velperpoort", "Zutphen", "Deventer", "Zwolle"]),
    ("achterhoek", "Zevenaar–Winterswijk–Zutphen", ["Zevenaar", "Doetinchem", "Winterswijk", "Zutphen"]),
    ("apeldoorn_zutphen", "Apeldoorn–Zutphen", ["Apeldoorn", "Klarenbeek", "Zutphen"]),
    ("twentekanaal", "Zutphen–Hengelo", ["Zutphen", "Lochem", "Hengelo"]),
    ("oost", "Amersfoort–Enschede–Gronau", ["Amersfoort Centraal", "Apeldoorn", "Deventer", "Wierden", "Almelo",
                                           "Hengelo", "Enschede", "Gronau (Westf.)"]),
    ("bentheim", "Hengelo–Bad Bentheim", ["Hengelo", "Oldenzaal", "Bad Bentheim"]),
    ("nijverdal", "Zwolle–Wierden", ["Zwolle", "Nijverdal", "Wierden"]),
    ("almelo_marienberg", "Almelo–Mariënberg", ["Almelo", "Mariënberg"]),
    ("vechtdal", "Zwolle–Emmen", ["Zwolle", "Ommen", "Mariënberg", "Coevorden", "Emmen"]),
    ("nordhorn", "Coevorden–Bad Bentheim", ["Coevorden", "Nordhorn", "Bad Bentheim"]),
    ("kampen", "Zwolle–Kampen", ["Zwolle", "Kampen"]),
    # 北部
    ("zwolle_groningen", "Zwolle–Groningen", ["Zwolle", "Meppel", "Assen", "Groningen"]),
    ("meppel_leeuwarden", "Meppel–Leeuwarden", ["Meppel", "Heerenveen", "Leeuwarden"]),
    ("leeuwarden_groningen", "Leeuwarden–Groningen", ["Leeuwarden", "Buitenpost", "Groningen"]),
    ("harlingen", "Leeuwarden–Harlingen", ["Leeuwarden", "Harlingen Haven"]),
    ("stavoren", "Leeuwarden–Stavoren", ["Leeuwarden", "Sneek", "Stavoren"]),
    ("eemshaven", "Groningen–Eemshaven", ["Groningen", "Sauwerd", "Eemshaven"]),
    ("delfzijl", "Sauwerd–Delfzijl", ["Sauwerd", "Delfzijl"]),
    ("nieuweschans", "Groningen–Leer", ["Groningen Europapark", "Zuidbroek", "Bad Nieuweschans", "Leer (Ostfriesl)"]),
    ("veendam", "Zuidbroek–Veendam", ["Zuidbroek", "Veendam"]),
]

# 國界：(荷蘭最後一站, 境外第一站)。LINES 都由荷蘭往外寫，所以之後的站都在境外，標上 area
BORDERS = [
    ("Rotterdam Centraal", "Noorderkempen"), ("Breda", "Noorderkempen"), ("Roosendaal", "Essen"),
    ("Eijsden", "Visé"), ("Eygelshoven Markt", "Herzogenrath"), ("Venlo", "Kaldenkirchen"),
    ("Zevenaar", "Emmerich-Elten"), ("Glanerbrug", "Gronau (Westf.)"), ("Oldenzaal", "Bad Bentheim"),
    ("Coevorden", "Laarwald"), ("Bad Nieuweschans", "Bunde (D)"),
]


def main():
    feed = Feed()
    borders = {(feed.by_name[a], feed.by_name[b]) for a, b in BORDERS}
    segments, owner = [], {}
    for sid, name, via in LINES:
        ids = [feed.by_name[n] for n in via]
        path = [ids[0]]
        for a, b in zip(ids, ids[1:]):
            step = feed.shortest(a, b)
            if not step:
                sys.exit(f"❌ {name}：{feed.name[a]} 到 {feed.name[b]} 沒有路")
            path += step[1][1:]
        if len(set(path)) != len(path):
            sys.exit(f"❌ {name} 重複經過：{[feed.name[x] for x in path if path.count(x) > 1]}")
        km, stations, abroad = 0.0, [], False
        for i, x in enumerate(path):
            if i:
                edge = frozenset((path[i - 1], x))
                if edge in owner:
                    sys.exit(f"❌ {name} 與 {owner[edge]} 都有 {' – '.join(feed.name[y] for y in edge)}")
                owner[edge] = name
                km += feed.adj[path[i - 1]][x] / 1000
                if (path[i - 1], x) in borders:
                    abroad = True
                    borders.discard((path[i - 1], x))
            stations.append({"id": x, "name": feed.name[x], "km": round(km, 1), **({"area": "境外"} if abroad else {})})
        segments.append({"id": sid, "name": name, "stations": stations})
        print(f"{name}（{km:.1f} km）：{'、'.join(s['name'] for s in stations)}")

    if borders:
        sys.exit(f"❌ 沒有路線經過的國界：{[(feed.name[a], feed.name[b]) for a, b in borders]}")
    out = RAIL_JSON / "topology.json"
    out.write_text(json.dumps({"operator_id": "Rail", "segments": segments}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    ids = {s["id"] for seg in segments for s in seg["stations"]}
    print(f"\n✅ {len(segments)} 條路線、{len(ids)} 站")

    # 漏掉的荷蘭路段：兩端都在拓樸裡卻沒有路線收；境外的只列出來供確認
    lost = [(feed.name[a], feed.name[b], round(d / 1000, 1)) for a in feed.adj for b, d in feed.adj[a].items()
            if a < b and a in ids and b in ids and frozenset((a, b)) not in owner]
    print("⚠️ 兩端都收了、但沒有路線的邊：", lost or "無")
    used = Counter(c[1] for calls in feed.calls.values() for c in calls)
    print("未收的車站：", "、".join(sorted(feed.name[x] for x in used if x not in ids)))


if __name__ == "__main__":
    from pathlib import Path
    RAIL_JSON = Path(__file__).resolve().parent.parent / "json"
    main()
