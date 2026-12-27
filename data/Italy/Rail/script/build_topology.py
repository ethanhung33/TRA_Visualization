"""由推出來的路網圖（feed.py）產生 topology.json。

    py data/Italy/Rail/script/build_topology.py

LINES 只寫起訖與必經站，中間的站與里程都從軌跡推出來；每條邊只屬於一條路線。
境外只收瑞士的 Ticino（Trenord 與 TILO 共同營運）、Brig、Modane、Lienz，其餘列為他社區間。
"""
import json
import re
import sys
import unicodedata
from collections import Counter
from difflib import get_close_matches
from pathlib import Path

from feed import load

sys.stdout.reconfigure(encoding="utf-8")
JSON_DIR = Path(__file__).resolve().parent.parent / "json"

LINES = [
    # ---- 高鐵新線
    ("av_to_mi", "AV Torino–Milano", ["Torino Stura", "Rho Fiera Milano"]),
    ("av_mi_bo", "AV Milano–Bologna", ["Borgolombardo", "Reggio Emilia AV", "Bologna Centrale"]),
    ("av_bo_fi", "AV Bologna–Firenze", ["Bologna Mazzini", "Firenze Castello"]),
    ("dd_nord", "Direttissima (Firenze–Orvieto)", ["Firenze Rovezzano", "Chiusi-Chianciano Terme", "Orvieto"]),
    ("dd_sud", "Direttissima (Orte–Roma)", ["Orte", "Sette Bagni"]),
    ("dd_figline", "Direttissima (Figline)", ["Firenze Rovezzano", "Figline Valdarno"]),
    ("dd_arezzo", "Direttissima (Arezzo)", ["Firenze Rovezzano", "Arezzo"]),
    ("av_rm_na", "AV Roma–Napoli", ["Salone", "Napoli Afragola"]),
    ("av_rm_ce", "AV Roma–Caserta", ["Salone", "Capua"]),
    ("lmv", "Linea a Monte del Vesuvio", ["Traccia", "Salerno"]),
    ("lmv_afragola", "Napoli Afragola–Salerno", ["Casalnuovo", "Salerno"]),
    # ---- 西北
    ("torino_milano", "Torino–Milano", ["Torino Porta Nuova", "Torino Porta Susa", "Torino Stura", "Chivasso", "Santhià",
                                        "Vercelli", "Novara", "Rho", "Rho Fiera Milano", "Milano Villapizzone",
                                        "Milano Porta Garibaldi"]),
    ("torino_genova", "Torino–Genova", ["Torino Porta Nuova", "Torino Lingotto", "Trofarello", "Asti", "Alessandria",
                                        "Novi Ligure", "Arquata Scrivia", "Ronco Scrivia", "Genova Sampierdarena",
                                        "Genova Piazza Principe"]),
    ("torino_link", "Torino Porta Susa–Lingotto", ["Torino Porta Susa", "Torino Lingotto"]),
    ("frejus", "Torino–Modane", ["Torino Porta Nuova", "Bussoleno", "Bardonecchia", "Modane"]),
    ("susa", "Bussoleno–Susa", ["Bussoleno", "Susa"]),
    ("pinerolo", "Torino–Pinerolo", ["Torino Lingotto", "Pinerolo"]),
    ("chieri", "Trofarello–Chieri", ["Trofarello", "Chieri"]),
    ("canavese", "Settimo–Rivarolo", ["Settimo", "Rivarolo Canavese"]),
    ("ceres", "Torino–Ceres", ["Torino Rebaudengo Fossata", "Ceres"]),
    ("ivrea", "Chivasso–Pont-Saint-Martin", ["Chivasso", "Ivrea", "Pont S. Martin"]),
    ("cuneo", "Torino–Cuneo–Ventimiglia", ["Trofarello", "Carmagnola", "Fossano", "Cuneo", "Limone", "Ventimiglia"]),
    ("fossano_savona", "Fossano–Savona", ["Fossano", "Ceva", "S. Giuseppe di Cairo", "Altare", "Savona"]),
    ("santuario", "S. Giuseppe di Cairo–Savona (Santuario)", ["S. Giuseppe di Cairo", "Santuario", "Savona"]),
    ("alba", "Carmagnola–Alba–Asti", ["Carmagnola", "Alba", "Asti"]),
    ("asti_genova", "Asti–Acqui Terme–Genova", ["Asti", "Acqui Terme", "Genova Sampierdarena"]),
    ("alessandria_cairo", "Alessandria–Acqui Terme–S. Giuseppe", ["Alessandria", "Acqui Terme", "S. Giuseppe di Cairo"]),
    ("biella", "Novara–Biella–Santhià", ["Novara", "Biella S. Paolo", "Santhià"]),
    ("casale", "Chivasso–Casale–Valenza", ["Castelrosso", "Casale Monferrato", "Valenza"]),
    ("casale_mortara", "Casale–Mortara", ["Casale Monferrato", "Mortara"]),
    ("arona_novara", "Arona–Novara", ["Arona", "Vignale", "Novara"]),
    ("domodossola_novara", "Domodossola–Novara", ["Cuzzago", "Gozzano", "Vignale"]),
    ("novara_alessandria", "Novara–Mortara–Alessandria", ["Novara", "Mortara", "Torreberetti", "Valenza", "Alessandria"]),
    ("vercelli_pavia", "Vercelli–Mortara–Pavia", ["Vercelli", "Mortara", "Cava Carbonara", "Pavia"]),
    ("pavia_torreberetti", "Pavia–Torreberetti", ["Cava Carbonara", "Sairano Zinasco", "Torreberetti"]),
    ("sairano", "Sairano", ["Sairano Zinasco", "Sairano"]),
    ("alessandria_tortona", "Alessandria–Tortona", ["Alessandria", "Tortona"]),
    ("novi_tortona", "Novi Ligure–Tortona", ["Novi Ligure", "Tortona"]),
    ("milano_genova", "Milano–Tortona–Arquata", ["Milano Rogoredo", "Pavia", "Voghera", "Tortona", "Arquata Scrivia"]),
    ("voghera_piacenza", "Voghera–Piacenza", ["Voghera", "Broni", "Piacenza"]),
    ("bressana_broni", "Bressana–Broni", ["Bressana Bottarone", "Broni"]),
    ("genova_ventimiglia", "Genova–Ventimiglia", ["Genova Sampierdarena", "Savona", "Ventimiglia"]),
    ("genova_pisa", "Genova–La Spezia–Pisa", ["Genova Piazza Principe", "La Spezia Centrale", "Vezzano Ligure", "Arcola",
                                             "Viareggio", "Pisa San Rossore", "Pisa Centrale"]),
    # ---- 倫巴底、Ticino
    ("sempione", "Rho–Domodossola–Brig", ["Rho", "Busto Arsizio", "Gallarate", "Arona", "Cuzzago", "Vogogna Ossola",
                                         "Domodossola", "Brig"]),
    ("domodossola_ovest", "Vogogna–Villadossola–Domodossola", ["Vogogna Ossola", "Villadossola", "Domodossola"]),
    ("porto_ceresio", "Gallarate–Varese–Porto Ceresio", ["Gallarate", "Varese", "Arcisate", "Porto Ceresio"]),
    ("stabio", "Arcisate–Stabio–Mendrisio", ["Arcisate", "Stabio", "Mendrisio"]),
    ("luino", "Gallarate–Luino–Cadenazzo", ["Gallarate", "Luino", "Cadenazzo"]),
    ("locarno", "Bellinzona–Locarno", ["S. Antonino", "Cadenazzo", "Locarno"]),
    ("ceneri", "Lugano–Bellinzona (Ceneri)", ["Lugano", "S. Antonino", "Bellinzona"]),
    ("gottardo", "Milano–Chiasso–Airolo", ["Milano Centrale", "Milano Greco Pirelli", "Monza", "Seregno", "Camnago-Lentate",
                                          "Como S. Giovanni", "Chiasso", "Lugano", "Rivera-Bironico", "Bellinzona", "Biasca",
                                          "Airolo"]),
    ("malpensa", "Saronno–Malpensa–Gallarate", ["Saronno", "Busto Arsizio Nord", "Malpensa Aeroporto T1", "Gallarate"]),
    ("busto", "Busto Arsizio FS–Nord", ["Busto Arsizio", "Busto Arsizio Nord"]),
    ("novara_nord", "Busto Arsizio–Novara Nord", ["Busto Arsizio Nord", "Novara Nord"]),
    ("fn_laveno", "Milano–Saronno–Varese–Laveno", ["Milano Cadorna", "Milano Bovisa Politecnico", "Saronno Sud", "Saronno",
                                                  "Varese Nord", "Laveno Mombello Lago"]),
    ("fn_como", "Saronno–Como Lago", ["Saronno", "Como Camerlata", "Como Lago"]),
    ("fn_asso", "Milano–Seveso–Asso", ["Milano Bovisa Politecnico", "Milano Affori", "Seveso", "Asso"]),
    ("fn_camnago", "Seveso–Camnago", ["Seveso", "Camnago-Lentate"]),
    ("saronno_seregno", "Saronno–Seregno", ["Saronno Sud", "Cesano Maderno", "Seregno"]),
    ("passante", "Passante di Milano", ["Milano Rogoredo", "Milano Forlanini", "Milano Porta Vittoria", "Milano Lancetti",
                                       "Milano Villapizzone"]),
    ("passante_bovisa", "Passante (Bovisa)", ["Milano Lancetti", "Milano Bovisa Politecnico"]),
    ("garibaldi_bovisa", "Porta Garibaldi–Bovisa", ["Milano Porta Garibaldi", "Milano Bovisa Politecnico"]),
    ("passante_est", "Passante (Segrate)", ["Milano Forlanini", "Segrate"]),
    ("milano_lambrate", "Milano Centrale–Lambrate–Forlanini", ["Milano Centrale", "Milano Lambrate", "Milano Forlanini"]),
    ("greco_lambrate", "Milano Greco–Lambrate", ["Milano Greco Pirelli", "Milano Lambrate"]),
    ("greco_garibaldi", "Milano Greco–Porta Garibaldi", ["Milano Greco Pirelli", "Milano Porta Garibaldi"]),
    ("centrale_garibaldi", "Milano Centrale–Porta Garibaldi", ["Milano Centrale", "Milano Porta Garibaldi"]),
    ("centrale_rho", "Milano Centrale–Certosa", ["Milano Centrale", "Milano Certosa"]),
    ("mortara", "Milano–Mortara", ["Milano Rogoredo", "Milano Scalo Romana", "Mortara"]),
    ("forlanini_romana", "Milano Forlanini–Scalo Romana", ["Milano Forlanini", "Milano Scalo Romana"]),
    ("lecco", "Monza–Lecco", ["Monza", "Carnate Usmate", "Calolziocorte Olginate", "Lecco Maggianico", "Lecco"]),
    ("besanino", "Monza–Molteno–Lecco", ["Monza", "Monza Sobborghi", "Villasanta", "Buttafava", "Macherio-Canonica", "Triuggio-Ponte Albiate", "Molteno", "Lecco"]),
    ("seregno_carnate", "Seregno–Carnate", ["Seregno", "Carnate Usmate"]),
    ("ponte_s_pietro", "Calolziocorte–Ponte S. Pietro–Carnate", ["Calolziocorte Olginate", "Ponte S. Pietro",
                                                                "Carnate Usmate"]),
    ("valtellina", "Lecco–Sondrio–Tirano", ["Lecco", "Colico", "Tirano"]),
    ("chiavenna", "Colico–Chiavenna", ["Colico", "Chiavenna"]),
    ("bergamo", "Treviglio–Bergamo–Rovato", ["Treviglio", "Treviglio Ovest", "Bergamo", "Rovato"]),
    ("treviglio_ovest", "Melzo–Treviglio Ovest", ["Melzo", "Treviglio Ovest"]),
    ("edolo", "Brescia–Iseo–Edolo", ["Brescia", "Bornato-Calino", "Edolo"]),
    ("rovato_bornato", "Rovato–Bornato", ["Rovato Fn", "Bornato-Calino"]),
    ("brescia_cremona", "Brescia–Cremona", ["Brescia", "S. Zeno Folzano", "Olmeneta", "Cremona"]),
    ("brescia_parma", "Brescia–Piadena–Parma", ["S. Zeno Folzano", "Piadena", "Parma"]),
    ("treviglio_cremona", "Treviglio–Cremona", ["Treviglio", "Crema", "Olmeneta"]),
    ("codogno_mantova", "Codogno–Cremona–Bozzolo", ["Codogno", "Cremona", "Bozzolo"]),
    ("pavia_codogno", "Pavia–Casalpusterlengo", ["Pavia", "Casalpusterlengo"]),
    ("fidenza_cremona", "Fidenza–Cremona", ["Fidenza", "Cremona"]),
    # ---- 米蘭–威尼斯、東北
    ("milano_venezia", "Milano–Venezia", ["Milano Lambrate", "Segrate", "Melzo", "Treviglio", "Rovato", "Brescia",
                                         "Peschiera del Garda", "Verona Porta Nuova", "Vicenza", "Padova", "Venezia Mestre",
                                         "Venezia S. Lucia"]),
    ("brennero", "Verona–Brennero", ["Verona Porta Nuova", "Rovereto", "Trento", "Bolzano", "Fortezza", "Brennero"]),
    ("merano", "Bolzano–Merano", ["Bolzano", "Merano"]),
    ("pusteria", "Fortezza–San Candido–Lienz", ["Fortezza", "Lienz"]),
    ("valsugana", "Trento–Primolano", ["Trento", "Borgo Valsugana Centro", "Primolano"]),
    ("verona_modena", "Verona–Mantova–Modena", ["Verona Porta Nuova", "Mantova", "Modena"]),
    ("mantova_legnago", "Mantova–Nogara–Cerea", ["Mantova", "Nogara", "Cerea"]),
    ("verona_rovigo", "Isola della Scala–Legnago–Rovigo", ["Isola della Scala", "Cerea", "Legnago", "Rovigo"]),
    ("legnago_monselice", "Legnago–Monselice", ["Legnago", "Monselice"]),
    ("chioggia", "Rovigo–Chioggia", ["Rovigo", "Chioggia"]),
    ("schio", "Vicenza–Schio", ["Vicenza", "Schio"]),
    ("vicenza_treviso", "Vicenza–Castelfranco–Treviso", ["Vicenza", "Cittadella", "S. Martino di Lupari",
                                                       "Castelfranco Veneto", "Treviso Centrale"]),
    ("cittadella_bassano", "Cittadella–Bassano", ["Cittadella", "Bassano del Grappa"]),
    ("castelfranco_bassano", "Venezia–Castelfranco–Bassano", ["Venezia Mestre", "Castelfranco Veneto", "Bassano del Grappa"]),
    ("padova_cittadella", "Camposampiero–Cittadella", ["Camposampiero", "Cittadella"]),
    ("padova_belluno", "Padova–Montebelluna–Belluno", ["Padova", "Camposampiero", "Castelfranco Veneto", "Montebelluna",
                                                      "Belluno", "Ponte nelle Alpi Polpet"]),
    ("treviso_montebelluna", "Treviso–Montebelluna", ["Treviso Centrale", "Montebelluna"]),
    ("calalzo", "Conegliano–Calalzo", ["Conegliano", "Ponte nelle Alpi Polpet", "Calalzo Pieve Cadore Cortina"]),
    ("venezia_tarvisio", "Venezia–Udine–Tarvisio", ["Venezia Mestre", "Treviso Centrale", "Conegliano", "Sacile", "Casarsa",
                                                  "Udine", "Tarvisio Boscoverde"]),
    ("treviso_portogruaro", "Treviso–Portogruaro", ["Treviso Centrale", "Portogruaro Caorle"]),
    ("casarsa_portogruaro", "Casarsa–Portogruaro", ["Casarsa", "Portogruaro Caorle"]),
    ("maniago", "Sacile–Maniago", ["Sacile", "Maniago"]),
    ("venezia_trieste", "Venezia–Trieste", ["Venezia Mestre", "Portogruaro Caorle", "Cervignano-Aquileia-Grado", "Monfalcone",
                                          "Bivio d'Aurisina", "Miramare", "Trieste Centrale"]),
    ("udine_monfalcone", "Udine–Gorizia–Monfalcone", ["Udine", "Gorizia Centrale", "Monfalcone"]),
    ("udine_cervignano", "Udine–Cervignano", ["Udine", "Cervignano-Aquileia-Grado"]),
    ("opicina", "Trieste–Villa Opicina", ["Trieste Centrale", "Villa Opicina"]),
    # ---- 波隆那、托斯卡尼
    ("milano_bologna", "Milano–Bologna", ["Milano Rogoredo", "Borgolombardo", "Lodi", "Casalpusterlengo", "Codogno", "Piacenza",
                                         "Fidenza", "Parma", "Modena", "Bologna Centrale"]),
    ("pontremolese", "Parma–La Spezia", ["Parma", "Fornovo", "Aulla Lunigiana", "S. Stefano di Magra", "Vezzano Ligure"]),
    ("fidenza_fornovo", "Fidenza–Fornovo", ["Fidenza", "Fornovo"]),
    ("arcola", "S. Stefano di Magra–Arcola", ["S. Stefano di Magra", "Arcola"]),
    ("bologna_verona", "Bologna–Verona", ["Bologna Centrale", "Poggio Rusco", "Nogara", "Isola della Scala",
                                         "Verona Porta Nuova"]),
    ("bologna_padova", "Bologna–Padova", ["Bologna Centrale", "Ferrara", "Rovigo", "Monselice", "Padova"]),
    ("bologna_firenze", "Bologna–Prato–Firenze", ["Bologna Centrale", "Bologna S. Vitale", "Bologna Mazzini", "Prato Centrale",
                                                "Firenze Castello", "Firenze Rifredi", "Firenze S. Maria Novella"]),
    ("adriatica_nord", "Bologna–Ancona", ["Bologna S. Vitale", "Faenza", "Rimini", "Falconara Marittima", "Ancona"]),
    ("ravenna", "Faenza–Ravenna–Rimini", ["Faenza", "Ravenna", "Rimini"]),
    ("castelbolognese_russi", "Castelbolognese–Lugo–Russi", ["Castelbolognese", "Solarolo", "Lugo", "Russi"]),
    ("ferrara_ravenna", "Ferrara–Portomaggiore–Ravenna", ["Ferrara", "Portomaggiore", "Lavezzola", "Ravenna"]),
    ("budrio_portomaggiore", "Budrio–Portomaggiore", ["Budrio", "Molinella", "Portomaggiore"]),
    ("bologna_porretta", "Bologna–Porretta Terme", ["Bologna Centrale", "Casalecchio Garibaldi", "Vergato", "Porretta Terme"]),
    ("vignola", "Casalecchio–Vignola", ["Casalecchio Garibaldi", "Bazzano (BO)", "Vignola"]),
    ("modena_sassuolo", "Modena–Sassuolo", ["Modena", "Formigine", "Sassuolo Terminal"]),
    ("reggio_sassuolo", "Reggio Emilia–Sassuolo", ["Reggio Emilia", "Reggio Ospizio", "Scandiano", "Sassuolo Radici"]),
    ("reggio_guastalla", "Reggio Emilia–Guastalla", ["Reggio Emilia", "Reggio Mediopadana", "Novellara", "Guastalla"]),
    ("reggio_ciano", "Reggio Emilia–Ciano d'Enza", ["Reggio Emilia", "Reggio Via Fanti", "Cavriago", "Ciano d'Enza"]),
    ("parma_suzzara", "Parma–Guastalla–Suzzara", ["Parma", "Sorbolo", "Guastalla", "Suzzara"]),
    ("suzzara_ferrara", "Suzzara–Poggio Rusco–Ferrara", ["Suzzara", "Poggio Rusco", "Sermide", "Bondeno", "Ferrara"]),
    ("salsomaggiore", "Fidenza–Salsomaggiore Terme", ["Fidenza", "Salsomaggiore Terme"]),
    ("faentina", "Firenze–Borgo S. Lorenzo–Faenza", ["Firenze S. Marco Vecchio", "Borgo S. Lorenzo", "Faenza"]),
    ("borgo_pontassieve", "Borgo S. Lorenzo–Pontassieve", ["Borgo S. Lorenzo", "Pontassieve"]),
    ("porrettana", "Porretta Terme–Pistoia", ["Porretta Terme", "Pistoia"]),
    ("prato_viareggio", "Prato–Lucca–Viareggio", ["Prato Centrale", "Pistoia", "Lucca", "Viareggio"]),
    ("lucca_pisa", "Lucca–Pisa", ["Lucca", "Pisa San Rossore"]),
    ("garfagnana", "Lucca–Aulla", ["Lucca", "Castelnuovo di Garfagnana", "Piazza al Serchio", "Aulla Lunigiana"]),
    ("firenze_pisa", "Firenze–Pisa", ["Firenze Rifredi", "Le Piagge", "Signa", "Empoli", "Pisa Centrale"]),
    ("rifredi_statuto", "Firenze Rifredi–Statuto", ["Firenze Rifredi", "Firenze Statuto"]),
    ("firenze_roma", "Firenze–Arezzo–Roma", ["Firenze S. Maria Novella", "Firenze Campo Marte", "Firenze Rovezzano",
                                            "Pontassieve", "Figline Valdarno", "Arezzo", "Terontola Cortona",
                                            "Chiusi-Chianciano Terme", "Fabro-Ficulle", "Orvieto", "Orte", "Monterotondo",
                                            "Sette Bagni", "Roma Tiburtina", "Roma Termini"]),
    ("stia", "Arezzo–Stia", ["Arezzo", "Pratovecchio Stia"]),
    ("siena", "Empoli–Siena–Chiusi", ["Empoli", "Siena", "Chiusi-Chianciano Terme"]),
    ("siena_grosseto", "Siena–Grosseto", ["Siena", "Montepescali"]),
    ("tirrenica", "Pisa–Grosseto–Roma", ["Pisa Centrale", "Livorno Centrale", "Campiglia Marittima", "Grosseto",
                                        "Civitavecchia", "Maccarese", "Roma S. Pietro", "Roma Trastevere", "Roma Ostiense",
                                        "Roma Tuscolana", "Roma Termini"]),
    ("piombino", "Campiglia–Piombino", ["Campiglia Marittima", "Piombino Marittima"]),
    # ---- 中部
    ("terontola_foligno", "Terontola–Perugia–Foligno", ["Terontola Cortona", "Perugia", "Foligno"]),
    ("orte_falconara", "Orte–Foligno–Falconara", ["Orte", "Terni", "Foligno", "Fabriano", "Falconara Marittima"]),
    ("civitanova", "Albacina–Civitanova", ["Albacina", "Civitanova Marche"]),
    ("ascoli", "Porto d'Ascoli–Ascoli Piceno", ["Porto d'Ascoli", "Ascoli Piceno"]),
    ("teramo", "Giulianova–Teramo", ["Giulianova", "Teramo"]),
    ("adriatica_centro", "Ancona–Pescara", ["Ancona", "Civitanova Marche", "Porto d'Ascoli", "Giulianova", "Pescara",
                                           "Pescara Porta Nuova"]),
    ("adriatica_sud", "Pescara–Foggia", ["Pescara Porta Nuova", "Termoli", "Foggia"]),
    ("terni_sulmona", "Terni–L'Aquila–Sulmona", ["Terni", "L'Aquila", "Pratola Peligna Superiore", "Sulmona S. Rufina", "Sulmona"]),
    ("sulmona_pescara", "Sulmona–Pescara", ["Sulmona", "Pratola Peligna", "Pescara Porta Nuova"]),
    ("roma_sulmona", "Roma–Avezzano–Sulmona", ["Roma Termini", "Roma Prenestina", "Salone", "Tivoli", "Avezzano", "Sulmona"]),
    ("avezzano_roccasecca", "Avezzano–Roccasecca", ["Avezzano", "Roccasecca"]),
    ("fl1", "Fiumicino Aeroporto–Roma Trastevere", ["Fiumicino Aeroporto", "Ponte Galeria", "Roma Trastevere"]),
    ("maccarese", "Maccarese–Ponte Galeria", ["Maccarese", "Ponte Galeria"]),
    ("tuscolana_tiburtina", "Roma Tuscolana–Tiburtina", ["Roma Tuscolana", "Roma Tiburtina"]),
    ("prenestina_tiburtina", "Roma Prenestina–Tiburtina", ["Roma Prenestina", "Roma Tiburtina"]),
    ("val_d_ala", "Roma Tiburtina–Val d'Ala", ["Roma Tiburtina", "Val d'Ala"]),
    ("viterbo", "Roma–Viterbo–Attigliano", ["Valle Aurelia", "Cesano di Roma", "Viterbo Porta Fiorentina", "Attigliano"]),
    ("vigna_clara", "Valle Aurelia–Vigna Clara", ["Valle Aurelia", "Vigna Clara"]),
    ("frascati", "Ciampino–Frascati", ["Ciampino", "Frascati"]),
    ("velletri", "Ciampino–Velletri", ["Ciampino", "Velletri"]),
    ("albano", "Ciampino–Albano", ["Ciampino", "Albano Laziale"]),
    ("nettuno", "Campoleone–Nettuno", ["Campoleone", "Nettuno"]),
    ("roma_cassino", "Roma–Cassino–Caserta", ["Roma Termini", "Capannelle", "Ciampino", "Frosinone", "Roccasecca", "Cassino",
                                             "Vairano", "Capua", "Caserta"]),
    ("roma_formia", "Roma–Formia–Napoli", ["Roma Termini", "Torricola", "Campoleone", "Formia-Gaeta", "Villa Literno",
                                          "Napoli Campi Flegrei", "Napoli Piazza Garibaldi", "Napoli Gianturco"]),
    # ---- 南部
    ("aversa", "Villa Literno–Aversa–Napoli", ["Villa Literno", "Aversa", "Napoli Gianturco", "Napoli Centrale"]),
    ("caserta_aversa", "Caserta–Aversa", ["Caserta", "Marcianise", "Gricignano", "Aversa"]),
    ("marcianise_afragola", "Marcianise–Napoli Afragola", ["Marcianise", "Napoli Afragola"]),
    ("caserta_napoli", "Caserta–Cancello–Napoli", ["Caserta", "Maddaloni Inferiore", "Cancello", "Napoli Afragola",
                                                  "Casalnuovo", "Napoli Gianturco"]),
    ("nola", "Cancello–Nola–Salerno", ["Cancello", "Sarno", "Codola", "Mercato S. Severino", "Fratte", "Salerno Irno", "Salerno"]),
    ("codola", "Nocera Inferiore–Codola", ["Nocera Inferiore Mercato", "Codola"]),
    ("napoli_salerno", "Napoli–Torre Annunziata–Salerno", ["Napoli Gianturco", "Torre Annunziata Centrale",
                                                         "Nocera Inferiore Mercato", "Vietri sul Mare", "Salerno"]),
    ("santa_lucia", "Nocera Superiore–Salerno", ["Nocera Superiore", "Salerno"]),
    ("castellammare", "Torre Annunziata–Castellammare", ["Torre Annunziata Centrale", "Castellammare di Stabia"]),
    ("salerno_reggio", "Salerno–Reggio di Calabria", ["Salerno", "Battipaglia", "Sapri", "Paola", "Lamezia Terme Centrale",
                                                    "Mileto", "Rosarno", "Villa S. Giovanni",
                                                    "Reggio di Calabria Centrale"]),
    ("tropea", "Lamezia–Tropea–Rosarno", ["Lamezia Terme Centrale", "Tropea", "Rosarno"]),
    ("cosenza", "Paola–Cosenza", ["Paola", "Castiglione Cosentino", "Cosenza"]),
    ("sibari_cosenza", "Sibari–Castiglione Cosentino", ["Sibari", "Castiglione Cosentino"]),
    ("catanzaro", "Lamezia–Catanzaro Lido", ["Lamezia Terme Centrale", "Catanzaro", "Catanzaro Lido"]),
    ("jonica", "Taranto–Sibari–Reggio di Calabria", ["Taranto", "Metaponto", "Sibari", "Catanzaro Lido",
                                                   "Reggio di Calabria Centrale"]),
    ("battipaglia_metaponto", "Battipaglia–Potenza–Metaponto", ["Battipaglia", "Potenza Centrale", "Metaponto"]),
    ("melfi_potenza", "Melfi–Potenza", ["Melfi", "Possidente", "Pietragalla", "Avigliano Lucania", "Potenza Centrale"]),
    ("caserta_foggia", "Caserta–Benevento–Foggia", ["Maddaloni Inferiore", "Benevento", "Foggia"]),
    ("isernia", "Vairano–Isernia–Boiano", ["Vairano", "Venafro", "Isernia", "Boiano"]),
    ("evandro_venafro", "Rocca d'Evandro–Venafro", ["Rocca d'Evandro", "Venafro"]),
    ("foggia_bari", "Foggia–Bari–Lecce", ["Foggia", "Barletta", "Bari Centrale", "Monopoli", "Brindisi", "Lecce"]),
    ("bari_taranto", "Bari–Taranto", ["Bari Centrale", "Bitetto Palo del Colle", "Gioia del Colle", "Taranto"]),
    ("bitritto", "Bari–Bitritto", ["Bari Centrale", "Bitritto"]),
    ("brindisi_taranto", "Taranto–Brindisi", ["Taranto", "Francavilla Fontana", "Brindisi-Perrino"]),
    # ---- 西西里、薩丁尼亞
    ("stretto", "Villa S. Giovanni–Messina（渡輪）", ["Villa S. Giovanni", "Messina Centrale"]),
    ("messina_palermo", "Messina–Palermo", ["Messina Centrale", "Milazzo", "Patti-S. Piero Patti", "Cefalù", "Termini Imerese",
                                           "Palermo Centrale"]),
    ("messina_siracusa", "Messina–Catania–Siracusa", ["Messina Centrale", "Catania Centrale", "Bicocca", "Siracusa"]),
    ("siracusa_canicatti", "Siracusa–Gela–Canicattì", ["Siracusa", "Ragusa", "Gela", "Canicattì"]),
    ("catania_palermo", "Catania–Caltanissetta–Roccapalumba", ["Catania Aeroporto Fontanarossa", "Enna", "Caltanissetta Xirbi",
                                                             "Roccapalumba-Alia"]),
    ("agrigento", "Termini Imerese–Agrigento", ["Termini Imerese", "Roccapalumba-Alia", "Aragona Caldare",
                                               "Agrigento Centrale"]),
    ("canicatti", "Caltanissetta–Canicattì–Aragona", ["Caltanissetta Xirbi", "Caltanissetta Centrale", "Canicattì",
                                                    "Aragona Caldare"]),
    ("caltagirone", "Catania–Caltagirone", ["Catania Aeroporto Fontanarossa", "Caltagirone"]),
    ("palermo_aeroporto", "Palermo–Punta Raisi", ["Palermo Centrale", "Palermo Guadagna", "Palermo Palazzo Reale-Orleans",
                                                 "Palermo Notarbartolo", "Piraineto", "Palermo Aeroporto"]),
    ("palermo_anello", "Anello di Palermo", ["Palermo Notarbartolo", "Palermo Politeama"]),
    ("trapani", "Palermo–Castelvetrano–Trapani", ["Piraineto", "Alcamo Diramazione", "Castelvetrano", "Trapani"]),
    ("sardegna", "Cagliari–Olbia–Golfo Aranci", ["Cagliari", "Oristano", "Ozieri Chilivani", "Olbia", "Golfo Aranci"]),
    ("sassari", "Ozieri–Sassari–Porto Torres", ["Ozieri Chilivani", "Sassari", "Porto Torres Marittima"]),
]

# 國界：(義大利最後一站, 境外第一站)；LINES 往外寫，之後的站都標上 area
ABROAD = {"85": "瑞士", "81": "奧地利", "87": "法國"}
FRENCH_TENDA = {"Vievola", "Tende", "La Brigue", "St-Dalmas-de-Tende", "Fontan-Saorge", "Breil-sur-Roya", "Modane"}
SWISS = {"Chiasso", "Mendrisio", "Mendrisio S. Martino", "Stabio"}      # 在瑞士境內，但用義大利的站碼


def key(text):
    text = unicodedata.normalize("NFD", text.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", text)


def main():
    feed = load()
    index = {}
    for n, ids in feed.by_name.items():
        index.setdefault(key(n), []).extend(ids)

    errors, clash = [], {}

    def find(text):
        got = index.get(key(text), [])
        if len(got) != 1:
            near = get_close_matches(key(text), index, 5, 0.6) + [k for k in index if key(text)[:6] in k][:8]
            errors.append(f"{text} → {len(got)} 站；相近：{sorted({feed.name[index[k][0]] for k in near})}")
            return None
        return got[0]

    segments, owner = [], {}
    for sid, title, via in LINES:
        ids = [find(n) for n in via]
        if None in ids:
            continue
        path, taken = [ids[0]], set(ids)
        for a, b in zip(ids, ids[1:]):
            step = (0, (a, b)) if b in feed.adj[a] else feed.shortest(a, b)
            if not step:
                errors.append(f"{title}：{feed.name[a]} 到 {feed.name[b]} 沒有路")
                break
            path += step[1][1:]
        if len(set(path)) != len(path):
            errors.append(f"{title} 重複經過：{sorted({feed.name[x] for x in path if path.count(x) > 1})}")
        km, stations = 0.0, []
        for i, x in enumerate(path):
            if i:
                edge = frozenset((path[i - 1], x))
                if edge in owner:
                    clash.setdefault((title, owner[edge]), []).append(" – ".join(feed.name[y] for y in edge))
                owner[edge] = title
                km += feed.adj[path[i - 1]][x] / 1000
            area = "法國" if feed.name[x] in FRENCH_TENDA else "瑞士" if feed.name[x] in SWISS else abroad(x, feed)
            stations.append({"id": x, "name": feed.name[x], "km": round(km, 1), **({"area": area} if area else {})})
        fast = {"map_color": ["#FF7B7B", "#C62828"], "map_style": "thick"} if sid.startswith(("av_", "dd_")) else {}
        segments.append({"id": sid, "name": title, **fast, "stations": stations})

    errors += [f"{a} 與 {b} 重疊 {len(v)} 段：{v[0]} … {v[-1]}" for (a, b), v in clash.items()]
    if errors:
        print("\n".join("❌ " + e for e in errors))
    ids = {s["id"] for seg in segments for s in seg["stations"]}
    lost = sorted(((feed.name[a], feed.name[b], round(d / 1000, 1)) for a in feed.adj for b, d in feed.adj[a].items()
                   if a < b and frozenset((a, b)) not in owner and not (foreign(a) or foreign(b))), key=str)
    print(f"{len(segments)} 條路線、{len(ids)} 站；沒有路線收的邊 {len(lost)}：", lost)
    print("未收的車站：", "、".join(sorted(feed.name[x] for x in feed.name if x not in ids)))
    if errors:
        sys.exit(1)
    (JSON_DIR / "topology.json").write_text(
        json.dumps({"operator_id": "Rail", "segments": segments}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("✅ topology.json")
    if "-v" in sys.argv:
        for s in segments:
            print(f"{s['name']}（{s['stations'][-1]['km']} km）：{'、'.join(x['name'] for x in s['stations'])}")


def foreign(sid):
    return abroad(sid, None) is not None


def abroad(sid, feed):
    """站代碼 → 境外國名。Trenitalia 的境外站是 UIC 九碼；Trenord 的瑞士站是 S05xxx／Z05xxx。"""
    if len(sid) == 9 and sid.isdigit():
        return ABROAD.get(sid[:2], "境外")
    if re.match(r"[SZ]05[23456]", sid):
        return "瑞士"
    return None


if __name__ == "__main__":
    main()
