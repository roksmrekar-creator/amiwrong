import re
import os
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
from reportlab.lib.enums import TA_LEFT, TA_CENTER

POSTS = [
    {
        "id": 1,
        "title": "Ali visoka inflacija res škoduje revnim?",
        "tag": "Inflacija",
        "date": "1. junij 2026",
        "content": [
            ("p", "Inflacija je ena izmed najbolj pogosto omenjenih ekonomskih tem v medijih, politiki in vsakdanjem pogovoru. A ko se vprašamo, kdo inflacija dejansko prizadene, odgovori niso tako enostavni, kot se zdijo."),
            ("h2", "Standardna razlaga"),
            ("p", "Ekonomski učbeniki pogosto poudarjajo, da inflacija deluje kot regresivni davek — tisti z nižjimi dohodki porabijo večji delež svojega prihodka za hrano, energijo in najemnino, ki so kategorije, ki so pogosto med prvimi v inflacijskem kolesju."),
            ("h2", "Toda..."),
            ("p", "Inflacija hkrati erodira vrednost dolga. Tisti, ki imajo hipoteke ali posojila z fiksno obrestno mero, v resničnem smislu plačujejo manj. In kdo ima dolg? Pogosto prav srednji razred, ne premožnejši sloj, ki ima premoženje v realnih sredstvih (nepremičnine, delnice)."),
            ("h2", "Zaključek"),
            ("p", "Inflacija ni enoznačno slaba za revne — odvisno je od strukture njihovega premoženja, dolga in vzorca potrošnje. Preden posplošujemo, se vprašajmo: am I wrong?"),
        ]
    },
    {
        "id": 2,
        "title": "Minimalna plača ubija delovna mesta — mit ali resnica?",
        "tag": "Trg dela",
        "date": "18. maj 2026",
        "content": [
            ("p", "Ko politiki predlagajo dvig minimalne plače, ekonomisti klasičnih usmeritev praviloma opozorijo: to bo uničilo delovna mesta. Logika je preprosta — če cena dela naraste, ga bodo podjetja kupila manj."),
            ("h2", "Klasična teorija"),
            ("p", "V modelu popolne konkurence je minimalna plača, ki je nad ravnotežno ceno, povzroči presežek ponudbe dela — brezposelnost. To je osnova argumenta."),
            ("h2", "Kaj pa podatki?"),
            ("p", "Card in Krueger sta leta 1994 z naravnim eksperimentom med New Jerseyjem in Pennsylvanijo pokazala, da dvig minimalne plače ni povzročil merljivega zmanjšanja zaposlenosti v sektorju hitre prehrane. Od takrat so podobne študije z različnimi rezultati — pogosto brez jasnega negativnega učinka na zaposlenost."),
            ("h2", "Zakaj?"),
            ("p", "Trg dela ni popolnoma konkurenčen. Podjetja imajo monopsonsko moč — delavci ne morejo takoj zamenjati delodajalca. V takem okolju minimalna plača dejansko popravlja tržno napako, ne ustvarja je."),
            ("h2", "Zaključek"),
            ("p", "Argument 'minimalna plača uničuje delovna mesta' je preveč poenostavljen. Am I wrong? Morda — a dokazi tega ne potrjujejo enoznačno."),
        ]
    },
    {
        "id": 3,
        "title": "Zakaj Slovenija ne gradi dovolj stanovanj?",
        "tag": "Nepremičnine",
        "date": "30. april 2026",
        "content": [
            ("p", "Ljubljana je po cenah najema glede na povprečne plače med najdražjimi mesti v regiji. Pa vendar se gradnja ne pospešuje. Zakaj?"),
            ("h2", "Ponudba je zaklenjena"),
            ("p", "Prostorski načrti, dolgi postopki pridobivanja gradbenih dovoljenj in nasprotovanje lokalnih skupnosti (NIMBY — 'not in my backyard') ustvarjajo umetno omejitev ponudbe. Rezultat: cene rastejo, ker povpraševanje prehiteva ponudbo."),
            ("h2", "Spodbude so narobe"),
            ("p", "Lastniki nepremičnin — pogosto politično aktivna in glasna skupina — nimajo interesa za padec cen. Regulatorni okvir pogosto odraža njihove preference, ne potreb najemnikov ali kupcev prvega stanovanja."),
            ("h2", "Rešitev?"),
            ("p", "Liberalizacija prostorske zakonodaje, pospešeni postopki in javna gradnja dostopnih stanovanj. Singapur gradi 80 % svojih stanovanj z javnimi sredstvi — z odličnimi rezultati. Am I wrong, da bi morali razmišljati bolder?"),
        ]
    },
]

ACCENT = colors.HexColor("#1a3a2a")
TAG_COLOR = colors.HexColor("#1a5c35")

def build_pdf(post, output_dir):
    path = os.path.join(output_dir, f"clanek-{post['id']}.pdf")
    doc = SimpleDocTemplate(
        path,
        pagesize=A4,
        leftMargin=3*cm,
        rightMargin=3*cm,
        topMargin=3*cm,
        bottomMargin=3*cm,
    )

    styles = getSampleStyleSheet()

    style_site = ParagraphStyle("site", fontName="Helvetica-Bold", fontSize=11,
                                textColor=colors.white, backColor=ACCENT,
                                spaceAfter=0, leading=20)
    style_tag = ParagraphStyle("tag", fontName="Helvetica-Bold", fontSize=9,
                               textColor=TAG_COLOR, spaceAfter=4)
    style_date = ParagraphStyle("date", fontName="Helvetica", fontSize=10,
                                textColor=colors.HexColor("#6b6b63"), spaceAfter=12)
    style_title = ParagraphStyle("title", fontName="Times-Bold", fontSize=26,
                                 leading=32, textColor=ACCENT, spaceAfter=20)
    style_h2 = ParagraphStyle("h2", fontName="Times-Bold", fontSize=15,
                              leading=20, textColor=ACCENT, spaceBefore=18, spaceAfter=6)
    style_body = ParagraphStyle("body", fontName="Times-Roman", fontSize=12,
                                leading=19, spaceAfter=10, textColor=colors.HexColor("#2a2a28"))

    story = []

    # Header bar
    story.append(Paragraph("Am I Wrong?", style_site))
    story.append(Spacer(1, 0.5*cm))

    # Tag + date
    story.append(Paragraph(post["tag"].upper(), style_tag))
    story.append(Paragraph(post["date"], style_date))

    # Title
    story.append(Paragraph(post["title"], style_title))
    story.append(HRFlowable(width="100%", thickness=1, color=ACCENT, spaceAfter=18))

    # Body
    for kind, text in post["content"]:
        if kind == "h2":
            story.append(Paragraph(text, style_h2))
        else:
            story.append(Paragraph(text, style_body))

    story.append(Spacer(1, 1*cm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#e4e2da")))
    story.append(Spacer(1, 0.3*cm))
    story.append(Paragraph("amiwrong.com", ParagraphStyle("footer", fontName="Helvetica",
                            fontSize=9, textColor=colors.HexColor("#6b6b63"), alignment=TA_CENTER)))

    doc.build(story)
    print(f"Created: {path}")

output_dir = os.path.dirname(os.path.abspath(__file__))
for post in POSTS:
    build_pdf(post, output_dir)

print("Done.")
