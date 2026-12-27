"""產生 json/setting.json（視圖、顏色）。視圖只寫「經過哪些路段」，照實際的運行系統拼。"""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JSON_DIR = Path(__file__).resolve().parent.parent / "json"


def cut(seg, start, end):
    return {"id": seg, "start": start, "end": end}


FI, MI, BO, RM, NA = "Firenze S. Maria Novella", "Milano Centrale", "Bologna Centrale", "Roma Termini", "Napoli Centrale"
ROG, LAM, FOR, GRE = "Milano Rogoredo", "Milano Lambrate", "Milano Forlanini", "Milano Greco Pirelli"
PG, BOV, VIL, RHF = "Milano Porta Garibaldi", "Milano Bovisa Politecnico", "Milano Villapizzone", "Rho Fiera Milano"
VR, VM, PD, TV = "Verona Porta Nuova", "Venezia Mestre", "Padova", "Treviso Centrale"
SV, MZ, CAS, RIF, ROV = "Bologna S. Vitale", "Bologna Mazzini", "Firenze Castello", "Firenze Rifredi", "Firenze Rovezzano"
SMV, PSR, GIA, TOR = "Firenze S. Marco Vecchio", "Pisa San Rossore", "Napoli Gianturco", "Torre Annunziata Centrale"
GE, SAM, TPN, TPS, LIN = "Genova Piazza Principe", "Genova Sampierdarena", "Torino Porta Nuova", "Torino Porta Susa", "Torino Lingotto"
AFR, SAL, TUS, OST, TRA = "Napoli Afragola", "Salerno", "Roma Tuscolana", "Roma Ostiense", "Roma Trastevere"

MI_ROG = ["milano_lambrate", cut("passante", FOR, ROG)]                                  # Milano Centrale → Rogoredo
MI_BO_AV = MI_ROG + [cut("milano_bologna", ROG, "Borgolombardo"), "av_mi_bo"]
BO_FI_AV = [cut("bologna_firenze", BO, MZ), "av_bo_fi", cut("bologna_firenze", CAS, FI)]
FI_RM_AV = [cut("firenze_roma", FI, ROV), "dd_nord", cut("firenze_roma", "Orvieto", "Orte"), "dd_sud",
            cut("firenze_roma", "Sette Bagni", RM)]
RM_SALONE = cut("roma_sulmona", RM, "Salone")
AFR_NA = [cut("caserta_napoli", AFR, GIA), cut("aversa", GIA, NA)]
TPN_TROF = cut("torino_genova", TPN, "Trofarello")
MI_MONZA = cut("gottardo", MI, "Monza")
FN = lambda end: cut("fn_laveno", "Milano Cadorna", end)

VIEWS = [
    # ---- 高鐵
    ("AV Torino–Milano–Bologna–Firenze–Roma–Napoli",
     [cut("torino_milano", TPN, "Torino Stura"), "av_to_mi", cut("torino_milano", RHF, "Milano Certosa"), "centrale_rho"]
     + MI_BO_AV + BO_FI_AV + FI_RM_AV + [RM_SALONE, "av_rm_na"] + AFR_NA),
    ("AV Roma–Napoli–Salerno–Reggio di Calabria–Sicilia",
     [RM_SALONE, "av_rm_na", cut("caserta_napoli", AFR, "Casalnuovo"), "lmv_afragola",
      cut("salerno_reggio", SAL, "Villa S. Giovanni"), "stretto"]),
    ("Roma–Caserta–Benevento–Foggia–Bari–Lecce",
     [RM_SALONE, "av_rm_ce", cut("roma_cassino", "Capua", "Caserta"), cut("caserta_napoli", "Caserta", "Maddaloni Inferiore"),
      "caserta_foggia", "foggia_bari"]),
    ("Napoli–Salerno（Linea a Monte del Vesuvio）",
     [cut("aversa", NA, GIA), cut("caserta_napoli", GIA, "Traccia"), "lmv"]),
    # ---- 南北幹線
    ("Milano–Verona–Venezia–Trieste",
     [cut("milano_lambrate", MI, LAM), cut("milano_venezia", LAM, VM), "venezia_trieste"]),
    ("Venezia–Padova–Bologna–Firenze",
     [cut("milano_venezia", "Venezia S. Lucia", PD), "bologna_padova", "bologna_firenze"]),
    ("Brennero–Verona–Bologna–Firenze", ["brennero", "bologna_verona"] + BO_FI_AV),
    ("Milano–Piacenza–Bologna–Rimini–Ancona–Pescara",
     MI_ROG + ["milano_bologna", cut("bologna_firenze", BO, SV), "adriatica_nord", "adriatica_centro"]),
    ("Ancona–Pescara–Foggia–Bari", ["adriatica_centro", "adriatica_sud", cut("foggia_bari", "Foggia", "Bari Centrale")]),
    ("Firenze–Arezzo–Chiusi–Roma", ["firenze_roma"]),
    ("Firenze–Arezzo（Direttissima）", [cut("firenze_roma", FI, ROV), "dd_arezzo"]),
    ("Firenze–Figline–Arezzo（Direttissima）",
     [cut("firenze_roma", FI, ROV), "dd_figline", cut("firenze_roma", "Figline Valdarno", "Terontola Cortona")]),
    ("Torino–Genova–Pisa–Roma（Tirrenica）",
     ["torino_genova", "genova_pisa", "tirrenica"]),
    ("Milano–Genova–La Spezia",
     MI_ROG + ["milano_genova", cut("torino_genova", "Arquata Scrivia", GE), cut("genova_pisa", GE, "La Spezia Centrale")]),
    ("Milano–Genova–Ventimiglia",
     MI_ROG + ["milano_genova", cut("torino_genova", "Arquata Scrivia", SAM), "genova_ventimiglia"]),
    ("Roma–Formia–Napoli–Salerno–Reggio di Calabria",
     ["roma_formia", "napoli_salerno", "salerno_reggio"]),
    ("Roma–Cassino–Caserta–Napoli", ["roma_cassino", "caserta_napoli", cut("aversa", GIA, NA)]),
    ("Roma–Aversa–Napoli Centrale", [cut("roma_formia", RM, "Villa Literno"), "aversa"]),
    # ---- 皮埃蒙特、利古里亞
    ("Torino–Novara–Milano", ["torino_milano"]),
    ("Torino–Modane", ["frejus"]),
    ("Torino–Susa", [cut("frejus", TPN, "Bussoleno"), "susa"]),
    ("Torino–Cuneo–Ventimiglia", [TPN_TROF, "cuneo"]),
    ("Torino–Fossano–Savona", [TPN_TROF, cut("cuneo", "Trofarello", "Fossano"), "fossano_savona"]),
    ("Pinerolo–Torino–Chivasso", ["pinerolo", "torino_link", cut("torino_milano", TPS, "Chivasso")]),
    ("Chieri–Torino–Rivarolo（SFM1）",
     ["chieri", cut("torino_genova", "Trofarello", LIN), "torino_link", cut("torino_milano", TPS, "Settimo"), "canavese"]),
    ("Bra–Torino–Ceres（SFM4・SFM6・SFM7）",
     [cut("alba", "Bra", "Carmagnola"), cut("cuneo", "Carmagnola", "Trofarello"), cut("torino_genova", "Trofarello", LIN),
      "torino_link", cut("torino_milano", TPS, "Torino Rebaudengo Fossata"), "ceres"]),
    ("Torino–Ivrea–Pont-Saint-Martin", [cut("torino_milano", TPN, "Chivasso"), "ivrea"]),
    ("Carmagnola–Alba–Asti–Genova", ["alba", "asti_genova"]),
    ("Alessandria–Acqui Terme–Savona", ["alessandria_cairo", "santuario"]),
    ("Novara–Biella–Santhià", ["biella"]),
    ("Chivasso–Casale–Alessandria",
     [cut("torino_milano", "Chivasso", "Castelrosso"), "casale", cut("novara_alessandria", "Valenza", "Alessandria")]),
    ("Casale–Mortara–Milano", ["casale_mortara", "mortara"]),
    ("Novara–Mortara–Alessandria", ["novara_alessandria"]),
    ("Novara–Arona", ["arona_novara"]),
    ("Novara–Domodossola",
     [cut("arona_novara", "Novara", "Vignale"), "domodossola_novara", cut("sempione", "Cuzzago", "Vogogna Ossola"),
      "domodossola_ovest"]),
    ("Vercelli–Mortara–Pavia–Codogno", ["vercelli_pavia", "pavia_codogno"]),
    ("Pavia–Torreberetti–Alessandria",
     [cut("vercelli_pavia", "Pavia", "Cava Carbonara"), "pavia_torreberetti",
      cut("novara_alessandria", "Torreberetti", "Alessandria")]),
    ("Sairano–Pavia", ["sairano", cut("pavia_torreberetti", "Sairano Zinasco", "Cava Carbonara"),
                       cut("vercelli_pavia", "Cava Carbonara", "Pavia")]),
    ("Asti–Alessandria–Tortona–Piacenza",
     [cut("torino_genova", "Asti", "Alessandria"), "alessandria_tortona", cut("milano_genova", "Tortona", "Voghera"),
      "voghera_piacenza"]),
    ("Novi Ligure–Tortona", ["novi_tortona"]),
    # ---- 倫巴底
    ("Milano–Domodossola–Brig", ["centrale_rho", cut("torino_milano", "Milano Certosa", "Rho"), "sempione"]),
    ("Milano–Varese–Porto Ceresio",
     [cut("torino_milano", PG, "Rho"), cut("sempione", "Rho", "Gallarate"), "porto_ceresio"]),
    ("Milano–Como–Lugano–Airolo", ["gottardo"]),
    ("Milano–Lugano–Bellinzona–Locarno（Ceneri）", [cut("gottardo", MI, "Lugano"), cut("ceneri", "Lugano", "S. Antonino"), "locarno"]),
    ("Como–Varese–Malpensa（S40・S50）",
     [cut("gottardo", "Como S. Giovanni", "Mendrisio"), "stabio", cut("porto_ceresio", "Arcisate", "Gallarate"),
      cut("sempione", "Gallarate", "Busto Arsizio"), "busto", cut("malpensa", "Busto Arsizio Nord", "Malpensa Aeroporto T2")]),
    ("Bellinzona–Lugano–Varese（S50）",
     [cut("gottardo", "Biasca", "Bellinzona"), "ceneri", cut("gottardo", "Lugano", "Mendrisio"), "stabio",
      cut("porto_ceresio", "Arcisate", "Varese")]),
    ("Gallarate–Luino–Bellinzona", ["luino", cut("locarno", "Cadenazzo", "S. Antonino"), cut("ceneri", "S. Antonino", "Bellinzona")]),
    ("Malpensa Express（Milano Cadorna–Malpensa）", [FN("Saronno"), "malpensa"]),
    ("Malpensa Express（Milano Centrale–Malpensa）",
     ["centrale_garibaldi", "garibaldi_bovisa", cut("fn_laveno", BOV, "Saronno"),
      cut("malpensa", "Saronno", "Malpensa Aeroporto T2")]),
    ("Milano Cadorna–Varese–Laveno", ["fn_laveno"]),
    ("Milano Cadorna–Como Lago", [FN("Saronno"), "fn_como"]),
    ("Milano Cadorna–Novara Nord", [FN("Saronno"), cut("malpensa", "Saronno", "Busto Arsizio Nord"), "novara_nord"]),
    ("Milano Cadorna–Asso", [FN(BOV), "fn_asso"]),
    ("Milano–Seveso–Camnago（S2・S4）",
     [cut("passante", ROG, "Milano Lancetti"), "passante_bovisa", cut("fn_asso", BOV, "Seveso"), "fn_camnago"]),
    ("S1・S13 Saronno–Passante–Lodi",
     [cut("fn_laveno", "Saronno", BOV), "passante_bovisa", cut("passante", "Milano Lancetti", ROG),
      cut("milano_bologna", ROG, "Lodi")]),
    ("S5 Varese–Passante–Treviglio",
     [cut("porto_ceresio", "Varese", "Gallarate"), cut("sempione", "Gallarate", "Rho"), cut("torino_milano", "Rho", VIL),
      cut("passante", VIL, FOR), "passante_est", cut("milano_venezia", "Segrate", "Treviglio")]),
    ("S6 Novara–Passante–Pioltello",
     [cut("torino_milano", "Novara", VIL), cut("passante", VIL, FOR), "passante_est",
      cut("milano_venezia", "Segrate", "Pioltello Limito")]),
    ("S9 Saronno–Seregno–Milano–Albairate",
     ["saronno_seregno", cut("gottardo", "Seregno", GRE), "greco_lambrate", cut("milano_lambrate", LAM, FOR),
      "forlanini_romana", cut("mortara", "Milano Scalo Romana", "Albairate")]),
    ("S8・S11 Milano Porta Garibaldi–Monza–Lecco", ["greco_garibaldi", cut("gottardo", GRE, "Monza"), "lecco"]),
    ("S11 Como–Monza–Milano–Rho",
     [cut("gottardo", "Chiasso", GRE), "greco_garibaldi", cut("torino_milano", PG, "Rho")]),
    ("S7 Milano–Molteno–Lecco", ["greco_garibaldi", cut("gottardo", GRE, "Monza"), "besanino"]),
    ("Milano–Lecco–Sondrio–Tirano", [MI_MONZA, "lecco", "valtellina"]),
    ("Lecco–Colico–Chiavenna", [cut("valtellina", "Lecco", "Colico"), "chiavenna"]),
    ("Seregno–Carnate–Bergamasca", ["seregno_carnate", "ponte_s_pietro"]),
    ("Milano–Treviglio Ovest–Bergamo–Rovato",
     [cut("milano_lambrate", MI, LAM), cut("milano_venezia", LAM, "Melzo"), "treviglio_ovest",
      cut("bergamo", "Treviglio Ovest", "Rovato")]),
    ("Treviglio–Bergamo–Brescia", ["bergamo", cut("milano_venezia", "Rovato", "Brescia")]),
    ("Brescia–Iseo–Edolo", ["edolo"]),
    ("Rovato–Iseo", ["rovato_bornato", cut("edolo", "Bornato-Calino", "Iseo")]),
    ("Brescia–Cremona–Fidenza", ["brescia_cremona", "fidenza_cremona"]),
    ("Brescia–Parma", [cut("brescia_cremona", "Brescia", "S. Zeno Folzano"), "brescia_parma"]),
    ("Milano–Treviglio–Cremona",
     [cut("milano_lambrate", MI, LAM), cut("milano_venezia", LAM, "Treviglio"), "treviglio_cremona",
      cut("brescia_cremona", "Olmeneta", "Cremona")]),
    ("Milano–Codogno–Cremona–Bozzolo", MI_ROG + [cut("milano_bologna", ROG, "Codogno"), "codogno_mantova"]),
    ("Milano–Pavia–Stradella–Piacenza",
     [cut("passante", "Milano Lancetti", ROG), cut("milano_genova", ROG, "Bressana Bottarone"), "bressana_broni",
      cut("voghera_piacenza", "Broni", "Piacenza")]),
    # ---- 東北
    ("Bolzano–Merano", ["merano"]),
    ("Fortezza–San Candido–Lienz", ["pusteria"]),
    ("Trento–Primolano（Valsugana）", ["valsugana"]),
    ("Verona–Mantova–Modena", ["verona_modena"]),
    ("Mantova–Legnago–Monselice",
     ["mantova_legnago", cut("verona_rovigo", "Cerea", "Legnago"), "legnago_monselice"]),
    ("Verona–Legnago–Rovigo–Chioggia", [cut("bologna_verona", VR, "Isola della Scala"), "verona_rovigo", "chioggia"]),
    ("Schio–Vicenza–Castelfranco–Treviso", ["schio", "vicenza_treviso"]),
    ("Venezia–Castelfranco–Bassano", [cut("milano_venezia", "Venezia S. Lucia", VM), "castelfranco_bassano"]),
    ("Padova–Cittadella–Bassano", [cut("padova_belluno", PD, "Camposampiero"), "padova_cittadella", "cittadella_bassano"]),
    ("Padova–Montebelluna–Belluno", ["padova_belluno"]),
    ("Venezia–Treviso–Montebelluna–Belluno",
     [cut("milano_venezia", "Venezia S. Lucia", VM), cut("venezia_tarvisio", VM, TV), "treviso_montebelluna",
      cut("padova_belluno", "Montebelluna", "Ponte nelle Alpi Polpet")]),
    ("Venezia–Conegliano–Calalzo",
     [cut("milano_venezia", "Venezia S. Lucia", VM), cut("venezia_tarvisio", VM, "Conegliano"), "calalzo"]),
    ("Venezia–Udine–Tarvisio", [cut("milano_venezia", "Venezia S. Lucia", VM), "venezia_tarvisio"]),
    ("Venezia–Udine–Trieste",
     [cut("venezia_tarvisio", VM, "Udine"), "udine_monfalcone", cut("venezia_trieste", "Monfalcone", "Trieste Centrale")]),
    ("Treviso–Portogruaro–Casarsa", ["treviso_portogruaro", "casarsa_portogruaro"]),
    ("Udine–Cervignano–Trieste", ["udine_cervignano", cut("venezia_trieste", "Cervignano-Aquileia-Grado", "Trieste Centrale")]),
    ("Sacile–Maniago", ["maniago"]),
    ("Trieste–Villa Opicina", ["opicina"]),
    # ---- 艾米利亞、托斯卡尼
    ("Parma–La Spezia（Pontremolese）", ["pontremolese", cut("genova_pisa", "Vezzano Ligure", "La Spezia Centrale")]),
    ("Fidenza–Fornovo–Pisa",
     ["fidenza_fornovo", cut("pontremolese", "Fornovo", "S. Stefano di Magra"), "arcola", cut("genova_pisa", "Arcola", "Pisa Centrale")]),
    ("Firenze–Faenza–Ravenna–Rimini", [cut("firenze_roma", FI, SMV), "faentina", "ravenna"]),
    ("Firenze–Pontassieve–Borgo S. Lorenzo", [cut("firenze_roma", FI, "Pontassieve"), "borgo_pontassieve"]),
    ("Bologna–Porretta Terme–Pistoia", ["bologna_porretta", "porrettana"]),
    ("Bologna–Vignola", [cut("bologna_porretta", BO, "Casalecchio Garibaldi"), "vignola"]),
    ("Budrio–Portomaggiore", ["budrio_portomaggiore"]),
    ("Ferrara–Portomaggiore–Ravenna–Rimini", ["ferrara_ravenna", cut("ravenna", "Ravenna", "Rimini")]),
    ("Bologna–Castelbolognese–Lugo–Ravenna",
     [cut("bologna_firenze", BO, SV), cut("adriatica_nord", SV, "Castelbolognese"), "castelbolognese_russi",
      cut("ravenna", "Russi", "Ravenna")]),
    ("Parma–Guastalla–Suzzara–Ferrara", ["parma_suzzara", "suzzara_ferrara"]),
    ("Reggio Emilia–Guastalla", ["reggio_guastalla"]),
    ("Reggio Emilia–Sassuolo", ["reggio_sassuolo"]),
    ("Reggio Emilia–Ciano d'Enza", ["reggio_ciano"]),
    ("Modena–Sassuolo", ["modena_sassuolo"]),
    ("Fidenza–Salsomaggiore Terme", ["salsomaggiore"]),
    ("Firenze–Prato–Lucca–Viareggio", [cut("bologna_firenze", FI, "Prato Centrale"), "prato_viareggio"]),
    ("Firenze–Empoli–Pisa–Livorno",
     [cut("bologna_firenze", FI, RIF), "firenze_pisa", cut("tirrenica", "Pisa Centrale", "Livorno Centrale")]),
    ("Pontassieve–Firenze–Empoli（Rifredi–Statuto）",
     [cut("firenze_roma", "Pontassieve", "Firenze Statuto"), "rifredi_statuto", cut("firenze_pisa", RIF, "Empoli")]),
    ("Lucca–Pisa", ["lucca_pisa", cut("genova_pisa", PSR, "Pisa Centrale")]),
    ("Lucca–Aulla（Garfagnana）", ["garfagnana"]),
    ("Firenze–Siena–Chiusi",
     [cut("bologna_firenze", FI, RIF), cut("firenze_pisa", RIF, "Empoli"), "siena"]),
    ("Siena–Grosseto", ["siena_grosseto", cut("tirrenica", "Montepescali", "Grosseto")]),
    ("Campiglia–Piombino", ["piombino"]),
    ("Arezzo–Stia", ["stia"]),
    # ---- 中部
    ("Roma–Foligno–Ancona",
     [cut("firenze_roma", RM, "Sette Bagni"), "dd_sud", "orte_falconara", cut("adriatica_nord", "Falconara Marittima", "Ancona")]),
    ("Arezzo–Perugia–Foligno–Terni",
     [cut("firenze_roma", "Arezzo", "Terontola Cortona"), "terontola_foligno", cut("orte_falconara", "Foligno", "Terni")]),
    ("Fabriano–Civitanova Marche", [cut("orte_falconara", "Fabriano", "Albacina"), "civitanova"]),
    ("Ascoli Piceno–Porto d'Ascoli", ["ascoli"]),
    ("Teramo–Giulianova", ["teramo"]),
    ("Terni–L'Aquila–Sulmona", ["terni_sulmona"]),
    ("Roma–Avezzano–Sulmona–Pescara", ["roma_sulmona", "sulmona_pescara"]),
    ("Avezzano–Cassino", ["avezzano_roccasecca", cut("roma_cassino", "Roccasecca", "Cassino")]),
    ("FL1 Orte–Roma–Fiumicino Aeroporto",
     [cut("firenze_roma", "Orte", "Roma Tiburtina"), "tuscolana_tiburtina", cut("tirrenica", TUS, TRA), "fl1"]),
    ("Leonardo Express（Roma Termini–Fiumicino）", [cut("tirrenica", RM, TRA), "fl1"]),
    ("FL2 Roma Tiburtina–Tivoli",
     ["prenestina_tiburtina", cut("roma_sulmona", "Roma Prenestina", "Avezzano")]),
    ("FL3 Roma–Viterbo–Attigliano", [cut("tirrenica", TUS, "Valle Aurelia"), "viterbo"]),
    ("Roma Ostiense–Vigna Clara", [cut("tirrenica", OST, "Valle Aurelia"), "vigna_clara"]),
    ("FL4 Roma–Frascati", [cut("roma_cassino", RM, "Ciampino"), "frascati"]),
    ("FL4 Roma–Velletri", [cut("roma_cassino", RM, "Ciampino"), "velletri"]),
    ("FL4 Roma–Albano", [cut("roma_cassino", RM, "Ciampino"), "albano"]),
    ("Roma–Nettuno", [cut("roma_formia", RM, "Campoleone"), "nettuno"]),
    ("Maccarese–Ponte Galeria", ["maccarese"]),
    ("Roma Tiburtina–Val d'Ala", ["val_d_ala"]),
    # ---- 南部
    ("Napoli–Aversa–Caserta", [cut("aversa", NA, "Aversa"), "caserta_aversa"]),
    ("Caserta–Marcianise–Napoli Afragola", [cut("caserta_aversa", "Caserta", "Marcianise"), "marcianise_afragola"] + AFR_NA),
    ("Caserta–Nola–Salerno", [cut("caserta_napoli", "Caserta", "Cancello"), "nola"]),
    ("Nocera Inferiore–Mercato S. Severino–Salerno", ["codola", cut("nola", "Codola", SAL)]),
    ("Napoli–Nocera–Salerno（Santa Lucia）",
     [cut("aversa", NA, GIA), cut("napoli_salerno", GIA, "Nocera Superiore"), "santa_lucia"]),
    ("Torre Annunziata–Castellammare", ["castellammare"]),
    ("Roma–Cassino–Isernia–Boiano",
     [cut("roma_cassino", RM, "Rocca d'Evandro"), "evandro_venafro", cut("isernia", "Venafro", "Boiano")]),
    ("Caserta–Isernia", [cut("roma_cassino", "Caserta", "Vairano"), "isernia"]),
    ("Napoli–Potenza–Taranto",
     [cut("aversa", NA, GIA), cut("napoli_salerno", GIA, SAL), cut("salerno_reggio", SAL, "Battipaglia"),
      "battipaglia_metaponto", cut("jonica", "Metaponto", "Taranto")]),
    ("Melfi–Potenza", ["melfi_potenza"]),
    ("Bari–Taranto–Brindisi", ["bari_taranto", "brindisi_taranto", cut("foggia_bari", "Brindisi-Perrino", "Lecce")]),
    ("Bari–Bitritto", ["bitritto"]),
    ("Taranto–Sibari–Catanzaro Lido–Reggio di Calabria（Jonica）", ["jonica"]),
    ("Paola–Cosenza", ["cosenza"]),
    ("Sibari–Cosenza", ["sibari_cosenza", cut("cosenza", "Castiglione Cosentino", "Cosenza")]),
    ("Lamezia–Catanzaro Lido", ["catanzaro"]),
    ("Lamezia–Tropea–Rosarno", ["tropea"]),
    # ---- 西西里、薩丁尼亞
    ("Messina–Palermo", ["messina_palermo"]),
    ("Messina–Catania–Siracusa", ["messina_siracusa"]),
    ("Siracusa–Ragusa–Gela–Canicattì", ["siracusa_canicatti"]),
    ("Catania–Enna–Palermo",
     [cut("messina_siracusa", "Catania Centrale", "Catania Aeroporto Fontanarossa"), "catania_palermo",
      cut("agrigento", "Roccapalumba-Alia", "Termini Imerese"), cut("messina_palermo", "Termini Imerese", "Palermo Centrale")]),
    ("Palermo–Agrigento", [cut("messina_palermo", "Palermo Centrale", "Termini Imerese"), "agrigento"]),
    ("Caltanissetta–Canicattì–Agrigento", ["canicatti", cut("agrigento", "Aragona Caldare", "Agrigento Centrale")]),
    ("Catania–Caltagirone",
     [cut("messina_siracusa", "Catania Centrale", "Catania Aeroporto Fontanarossa"), "caltagirone"]),
    ("Palermo–Punta Raisi", ["palermo_aeroporto"]),
    ("Palermo–Castelvetrano–Trapani", [cut("palermo_aeroporto", "Palermo Centrale", "Piraineto"), "trapani"]),
    ("Anello ferroviario di Palermo", ["palermo_anello"]),
    ("Cagliari–Oristano–Olbia–Golfo Aranci", ["sardegna"]),
    ("Cagliari–Sassari–Porto Torres", [cut("sardegna", "Cagliari", "Ozieri Chilivani"), "sassari"]),
]

# 不同站碼、走路就能換車的；同一個車站的地下與地面月台視為同一站（不寫 walk）
TRANSFERS = [("Milano Porta Garibaldi", "Milano Porta Garibaldi Passante"), ("Napoli Centrale", "Napoli Piazza Garibaldi"),
             ("Rovato", "Rovato Fn"), ("Novara", "Novara Nord", "walk"), ("Varese", "Varese Nord", "walk"),
             ("Reggio Emilia AV", "Reggio Mediopadana", "walk"), ("Sassuolo Radici", "Sassuolo Terminal", "walk")]

PALETTE = [["#4CAF50", "#2E7D32"], ["#2196F3", "#1565C0"], ["#FF5722", "#BF360C"], ["#9C27B0", "#7B1FA2"],
           ["#E91E63", "#C2185B"], ["#009688", "#00796B"], ["#FF9800", "#F57C00"], ["#3F51B5", "#303F9F"]]

COLORS = {      # [深色模式, 淺色模式]
    "高速列車": {
        "Frecciarossa": ["#FF7B7B", "#C62828"],
        "Frecciargento": ["#CFD8DC", "#546E7A"],
        "Frecciabianca": ["#FFFFFF", "#212121"],
        "Italo": ["#E67CFF", "#8E24AA"],
    },
    "長途": {
        "Intercity": ["#8FC9FF", "#1565C0"],
        "Intercity Notte": ["#9FA8DA", "#283593"],
        "EuroCity": ["#5BD1C4", "#00796B"],
        "EuroNight": ["#B98EFF", "#6A1B9A"],
        "Espresso": ["#A1887F", "#5D4037"],
    },
    "區間車": {
        "Regionale Veloce": ["#FFCA5F", "#EF6C00"],
        "RegioExpress": ["#FF9472", "#D84315"],
        "Regionale": ["#B0B0B0", "#6E6E6E"],
        "Suburbano": ["#86D98A", "#2E7D32"],
        "SFM": ["#DCE775", "#827717"],
        "Metropolitano": ["#81D4FA", "#0277BD"],
    },
}


def main():
    topology = json.loads((JSON_DIR / "topology.json").read_text(encoding="utf-8"))
    names = {s["id"]: [x["name"] for x in s["stations"]] for s in topology["segments"]}
    ids = {x["name"]: x["id"] for s in topology["segments"] for x in s["stations"]}
    edges = {s: {frozenset(e) for e in zip(n, n[1:])} for s, n in names.items()}
    bad = []
    for title, lines in VIEWS:
        end = None
        for x in lines:
            sid, a, b = (x["id"], x["start"], x["end"]) if isinstance(x, dict) else (x, None, None)
            if sid not in names or (a and not {a, b} <= set(names[sid])):
                bad.append(f"{title}：{sid} 沒有 {a}／{b}")
                continue
            i, j = sorted(map(names[sid].index, (a, b))) if a else (0, len(names[sid]) - 1)
            edges[sid] -= {frozenset(e) for e in zip(names[sid][i:j + 1], names[sid][i + 1:j + 1])}
            ends = {a, b} if a else {names[sid][0], names[sid][-1]}
            if end is not None and not end & ends:
                bad.append(f"{title}：{sid} {ends} 接不上 {end}")
            end = ends - (end or set()) or ends
    if bad:
        sys.exit("❌ " + "\n❌ ".join(bad))
    for sid, left in edges.items():
        if left:
            print(f"⚠️ {sid} 有路段不在任何視圖：{[tuple(e) for e in left]}")
    setting = {
        "system_id": "Rail",
        "system_name": "義大利鐵路",
        "short_name": "義鐵",
        "search_example": "Milano Centrale~Roma Termini",
        "data_fetch_strategy": "SINGLE_FILE",
        "calendar_type": "WEEKDAY_BITMAP",
        "service_calendar": "service_calendar.json",
        "map_transfers": [[ids[a], ids[b], *kind] for a, b, *kind in TRANSFERS],
        "timezone": "Europe/Rome",
        "timezone_offset": 1,
        "view_presets": {
            f"v{i:03d}": {"name": name, "lines": lines, "view_type": "LINEAR", "button_color": PALETTE[i % len(PALETTE)]}
            for i, (name, lines) in enumerate(VIEWS, 1)
        },
        "train_color": COLORS,
    }
    (JSON_DIR / "setting.json").write_text(json.dumps(setting, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✅ {len(VIEWS)} 個視圖")


if __name__ == "__main__":
    main()
