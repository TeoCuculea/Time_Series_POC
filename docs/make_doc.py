"""Generate docs/POC_ecoul_anomaliilor.docx (Romanian POC status document).

The numbers in the text are written by hand (taken from results/*.csv on
1 Dec 2026); after new runs, update them here, then regenerate.
Needs python-docx (in requirements-lock.txt). Run from the repo root:
    python docs/make_doc.py
"""
import os
import sys
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # repo root
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "docs", "POC_ecoul_anomaliilor.docx")
INK = RGBColor(0x1F, 0x2A, 0x37)
MUTED = RGBColor(0x5B, 0x67, 0x74)
ACCENT = "DCE8F5"

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21), Cm(29.7)
for side in ("left_margin", "right_margin"):
    setattr(sec, side, Cm(2.3))
sec.top_margin, sec.bottom_margin = Cm(2.2), Cm(2.2)

st = doc.styles
st["Normal"].font.name = "Calibri"
st["Normal"].font.size = Pt(11)
st["Normal"].paragraph_format.space_after = Pt(6)
st["Normal"].paragraph_format.line_spacing = 1.15
for name, size, before in (("Title", 22, 0), ("Heading 1", 15, 16), ("Heading 2", 12.5, 10)):
    s = st[name]
    s.font.name = "Calibri"
    s.font.size = Pt(size)
    s.font.bold = True
    s.font.color.rgb = INK
    s.paragraph_format.space_before = Pt(before)
    s.paragraph_format.space_after = Pt(6)
    s.paragraph_format.keep_with_next = True
    rpr = s.element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        fonts.set(qn(a), "Calibri")
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
        if fonts.get(qn(a)) is not None:
            del fonts.attrib[qn(a)]


def para(text="", bold_lead=None, style=None, size=None, color=None, italic=False, align=None):
    p = doc.add_paragraph(style=style)
    if bold_lead:
        r = p.add_run(bold_lead)
        r.bold = True
    if text:
        r = p.add_run(text)
        r.italic = italic
        if size:
            r.font.size = Pt(size)
        if color:
            r.font.color.rgb = color
    if align:
        p.alignment = align
    return p


def bullet(text, bold_lead=None):
    p = para(text, bold_lead, style="List Bullet")
    p.paragraph_format.space_after = Pt(3)
    return p


def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def table(header, rows, widths, bold_first_col=False):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        r = c.paragraphs[0].add_run(h)
        r.bold = True
        r.font.size = Pt(9.5)
        shade(c, ACCENT)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            r = cells[i].paragraphs[0].add_run(str(v))
            r.font.size = Pt(9.5)
            if bold_first_col and i == 0:
                r.bold = True
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)
            for p in row.cells[i].paragraphs:
                p.paragraph_format.space_after = Pt(1)
                p.paragraph_format.line_spacing = 1.0
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def figure(path, caption, width_cm):
    doc.add_picture(path, width=Cm(width_cm))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    para(caption, size=9.5, color=MUTED, italic=True)


# ---------------------------------------------------------------- title
para("Ce lasă o anomalie în urmă:", style="Title")
para("ecoul anomaliilor în contextul TSFM", style="Title")
para("Proof of concept: stadiul lucrării la 1 decembrie 2026 (predare: 15 decembrie 2026)",
     size=11, color=MUTED)

# ---------------------------------------------------------------- 1
doc.add_heading("1. Tema", level=1)
para("Modelele fundaționale pentru serii de timp (TSFM: Chronos, TimesFM, TiRex, Moirai) "
     "fac prognoze zero-shot: primesc istoricul unei serii (contextul) și prognozează viitorul "
     "fără să fie antrenate pe seria respectivă. Istoricul real conține însă anomalii: defecte "
     "de senzor, pene, evenimente unice.")
para("Dacă anomalia e încă în context, e firesc să influențeze prognoza. Întrebarea lucrării e "
     "cum o tratează modelul: ca pe un eveniment unic, de ignorat, sau ca pe o parte din tipar, "
     "de repetat la aceeași fază a ciclului următor? Numim ecou partea din anomalie care reapare "
     "în prognoză la aceeași fază. Cele două extreme sunt metodele clasice: seasonal naive "
     "copiază anomalia integral (ecou 1), mediana pe fază o ignoră (ecou ≈ 0).")
para("Niciuna dintre extreme nu e corectă mereu. Un eveniment unic (o pană, un defect de senzor) "
     "nu ar trebui repetat, dar un eveniment recurent sau o schimbare de regim ar trebui urmat. "
     "Dintr-o singură apariție modelul nu le poate deosebi: e varianta sezonieră a dilemei "
     "„artefact sau regim”. Lucrarea măsoară unde se situează TSFM-urile între cele două extreme, "
     "de ce depinde (durata și mărimea anomaliei, distanța până la prognoză, arhitectura) și "
     "ce remediu elimină ecoul evenimentelor unice fără să șteargă tiparele care se repetă.")
para("Contează în practică: în monitorizare, după un incident, o prognoză care „așteaptă” "
     "incidentul din nou mută pragurile de alarmă exact când nu trebuie.")

# ---------------------------------------------------------------- 2
doc.add_heading("2. Lucrări înrudite", level=1)
table(["Lucrare", "Ce face", "Ce lipsește față de lucrarea de față"],
      [["Zhang & Gilpin, Context parroting (ICLR 2026)",
        "O metodă care doar copiază din context continuarea celui mai asemănător fragment bate "
        "TSFM-urile pe contexte lungi; TSFM-urile par să facă, în parte, același lucru.",
        "Explică de ce ar putea apărea ecoul, dar nu studiază anomalii."],
       ["Yu et al., arXiv 2510.19236 (2025)",
        "Outlieri scurți într-un context sinusoidal, Chronos vs. Chronos-Bolt; la Bolt, "
        "valorile mari domină contextul („norm bias”).",
        "Măsoară doar eroarea totală, cu spike-uri scurte; nu verifică dacă anomalia reapare la aceeași fază."],
       ["Varverakis et al., Future Internet 18(10):550 (2026)",
        "Chronos-2, TimesFM 2.5, TiRex cu spike-uri și goluri: spike-urile costă puțin, golurile "
        "lungi mult, TimesFM e cel mai expus.",
        "Nu analizează sezonalitatea. Testul de cost din secțiunea 5.5 le confirmă rezultatul."],
       ["CARE-TSFM (submisie ICLR 2027, anonimă)",
        "Alege pentru fiecare serie o intervenție asupra contextului (sau niciuna); la sezonalitate "
        "puternică, contextul e mai bine lăsat neatins.",
        "Optimizează eroarea totală; nu măsoară ecoul unei anomalii."],
       ["„TSFMs Anchor to Corrupted Context” (submisie ICLR 2027, anonimă)",
        "Defecte la capătul contextului; un defect scurt și o schimbare de regim arată la fel "
        "(dilema artefact–regim); propune un „sanitizer” fără antrenare.",
        "Se uită la capătul contextului, nu la ce se repetă o perioadă mai târziu."]],
      [4.4, 6.2, 5.8], bold_first_col=True)
para("Niciuna dintre aceste lucrări nu măsoară dacă o anomalie din context reapare în prognoză "
     "la aceeași fază, k perioade mai târziu, și nici nu folosește gemeni contrafactuali pentru asta.")

doc.add_heading("3. Ipoteze", level=1)
table(["", "Ipoteza", "Criteriu"],
      [["H1", "TSFM-urile repetă anomaliile din context la aceeași fază (ecou).",
        "ecou ≥ 0,3 la cel puțin 2 din 5 TSFM"],
       ["H2", "Ecoul diferă între familiile de modele; unele copiază bucăți din context "
              "(context parroting).", "diferențe între familii; distribuția ecoului pe serii"],
       ["H3", "Mascarea anomaliei (valori lipsă, NaN) reduce ecoul.", "reducere ≥ 50%"],
       ["H4", "Un remediu bun elimină ecoul evenimentelor unice fără să șteargă evenimentele "
              "care se repetă.", "de fixat înainte de rulare (experiment planificat)"]],
      [1.2, 9.0, 6.2], bold_first_col=True)

# ---------------------------------------------------------------- 3
doc.add_heading("4. Metoda", level=1)
doc.add_heading("4.1 Serii gemene", level=2)
para("Pentru fiecare serie sintetică generăm doi gemeni identici: unul curat și unul cu o anomalie "
     "injectată cu k perioade înainte de originea prognozei. Ambii sunt prognozați de același "
     "model. Singura diferență dintre ei este anomalia, deci orice diferență între prognoze "
     "îi aparține.")
bullet("sinusoidă + armonică (0,3) + zgomot (0,1); perioada P = 24 sau 48; "
       "context de 8 perioade; orizont de o perioadă; 100 de serii (seed fix).", "Serii: ")
bullet("burst în formă de clopot (fereastră Hann) de lungime P/4, P/2, P și o treaptă de nivel "
       "de lungime P; amplitudine 3, 5, 10σ; k = 1 sau 2 perioade; poziția în ciclu: 0,2·P.",
       "Anomalii: ")

doc.add_heading("4.2 Metrici", level=2)
para("d(h) = [prognoza cu anomalie(h) − prognoza curată(h)] / mărimea medie a anomaliei injectate",
     italic=True, align=WD_ALIGN_PARAGRAPH.CENTER)
bullet("media lui d în fereastra în care anomalia s-ar repeta. 1 = copie completă "
       "(ca seasonal naive), 0 = nicio urmă.", "Ecou: ")
bullet("media lui |d| în afara ferestrei; arată dacă anomalia a contaminat toată prognoza. "
       "Nu se poate calcula când anomalia are lungimea P (fereastra acoperă tot orizontul).",
       "Control: ")
bullet("cât s-a lărgit intervalul q0,1–q0,9, pe aceeași scară ca ecoul.", "Lărgirea intervalului: ")
bullet("proporția seriilor cu ecou > 0,5; separă un ecou mic și uniform de copierea completă "
       "a anomaliei pe o parte din serii.", "frac_high: ")
bullet("interval de încredere 95% prin bootstrap (5000 de reeșantionări ale seriilor).", "Incertitudine: ")

doc.add_heading("4.3 Modele", level=2)
table(["Model", "Familie / arhitectură", "Licență", "Stadiu"],
      [["Chronos-Bolt small, base", "Amazon, T5 encoder-decoder, prognoză directă de cuantile",
        "Apache-2.0", "rulat"],
       ["Chronos-2", "Amazon, encoder", "Apache-2.0", "rulat"],
       ["TimesFM 2.5 (200M)", "Google, decoder", "Apache-2.0", "rulat"],
       ["TiRex", "NX-AI, xLSTM (nu transformer)", "NXAI Community License", "rulat"],
       ["Chronos T5 small", "Amazon, tokeni + eșantionare", "Apache-2.0", "rulat"],
       ["Moirai 2.0 small", "Salesforce", "CC BY-NC 4.0 (ponderi)", "rulat"]],
      [4.0, 6.0, 3.6, 2.4], bold_first_col=True)
para("Referințe (baseline-uri): seasonal naive (ecou 1 prin construcție), media pe fază (0,125), "
     "mediana pe fază (≈ 0) și context parroting, exact algoritmul original (Zhang & Gilpin, "
     "Algorithm 1): caută în context fragmentul cel mai asemănător cu ultimele 10 puncte, fără "
     "suprapunere cu ele, și copiază ce a urmat, repetat dacă e mai scurt decât orizontul. "
     "Rulăm și o variantă proprie, parroting fullP, care acceptă doar potriviri urmate de cel "
     "puțin o perioadă întreagă, deci copiază mereu un ciclu complet, nu un fragment repetat.")

# ---------------------------------------------------------------- 4
doc.add_heading("5. Rezultate până acum", level=1)
doc.add_heading("5.1 Metrica funcționează", level=2)
para("Baseline-urile dau exact valorile așteptate: seasonal naive 1,00, media pe fază 0,12, "
     "mediana pe fază ≈ 0,01. Rezultatele sunt deterministe (rerularea dă aceleași numere).")

doc.add_heading("5.2 Ecoul (H1)", level=2)
para("Burst de P/2, amplitudine 5σ, k = 1 (media pe 100 de serii, IC 95%):")
table(["Model", "P = 24", "P = 48"],
      [["Chronos-Bolt small", "0,30 [0,26; 0,33]", "0,54 [0,48; 0,61]"],
       ["Chronos-Bolt base", "0,52 [0,46; 0,58]", "0,42 [0,39; 0,45]"],
       ["Chronos-2", "0,44 [0,34; 0,54]", "0,01 [0,00; 0,03]"],
       ["TimesFM 2.5", "0,11 [0,10; 0,12]", "0,11 [0,11; 0,12]"],
       ["TiRex", "0,02 [0,01; 0,03]", "0,12 [0,08; 0,17]"],
       ["Chronos T5 small", "0,24 [0,17; 0,31]", "0,05 [0,03; 0,07]"],
       ["Moirai 2.0 small", "0,44 [0,40; 0,47]", "0,26 [0,21; 0,30]"],
       ["context parroting", "0,20 [0,14; 0,27]", "0,17 [0,10; 0,25]"],
       ["context parroting fullP", "0,15 [0,10; 0,20]", "0,14 [0,08; 0,21]"]],
      [5.5, 4.5, 4.5], bold_first_col=True)
bullet("anomaliile de P/4 au ecou ≤ 0,21 la toate modelele; de la P/2 în sus, "
       "Chronos-Bolt are ecou 0,3–0,6, iar la burst P 0,6–1,1.",
       "Durata contează mai mult decât amplitudinea: ")
bullet("ecou 0,27–0,59 la P = 24, dar ≈ 0 la P = 48. La P = 24 ecoul e bimodal: "
       "31% dintre serii au ecou > 0,5, restul aproape 0.", "Chronos-2: ")
bullet("ecou 0,44 la P = 24, peste prag, și 0,26 la P = 48; la burst P 0,57 / 0,05. Ecoul e "
       "bimodal: la burst P, P = 24, 70% dintre serii au ecou > 0,5. La k = 2, ecoul e 0,00 la "
       "P = 24, dar 0,08–0,10 la P = 48 (burst P/2 și P, 5σ).", "Moirai 2.0: ")
bullet("sub prag la burst P/2 (0,24 / 0,05), peste el doar la burst P, P = 24 (0,34).",
       "Chronos T5: ")
bullet("ecou ≤ 0,22 la burst P/2, indiferent de amplitudine.", "TimesFM și TiRex: ")
bullet("toate modelele dau ecou ≈ 1, dar asta înseamnă urmărirea unui nivel nou, "
       "nu memorie de fază; folosit ca referință. Confirmare: parroting-ul original dă și el ≈ 1 "
       "aici (0,99–1,01 la 5σ și 10σ; 0,70–0,78 la 3σ), pentru că găsește fragmentul cel mai "
       "asemănător în interiorul anomaliei și o continuă; varianta fullP, obligată să copieze o "
       "perioadă întreagă de dinaintea anomaliei, dă ≈ 0,08.", "Treapta de nivel de lungime P: ")
figure(f"{ROOT}/figures/grid/bylen_echo_k1.png",
       "Figura 1. Ecoul pe lungimi de anomalie, k = 1, cele 7 modele (figures/grid/bylen_echo_k1.png). "
       "Linia întreruptă = pragul H1 (0,3).", 15.5)

doc.add_heading("5.3 Copiere de fază, nu persistență", level=2)
para("Test de control: același burst de P/2, mutat astfel încât între sfârșitul lui și origine "
     "să rămână 0, P/8, P/4 sau P/2 pași. Dacă modelul doar continuă ultimele valori "
     "(persistență), efectul rămâne la începutul orizontului. Dacă copiază faza, efectul "
     "se mută odată cu fereastra.")
para("Rezultat: la Chronos-Bolt efectul urmează fereastra de fază, deci este copiere de fază. "
     "Anomaliile recente cântăresc mai mult: la Bolt small, P = 48, ecoul scade "
     "1,00 → 0,92 → 0,59 → 0,31 pe măsură ce anomalia se îndepărtează de origine. "
     "Testul e cel care justifică termenul de ecou: fără el, efectul ar putea fi simplă inerție. "
     "Un test suplimentar a mutat anomalia cu ±3 pași, peste granițele dintre patch-uri "
     "(16 pași la Chronos); ecoul nu sare la aceste granițe, deci nu e un artefact al "
     "împărțirii seriei în patch-uri.")
para("Moirai 2.0 copiază și el faza, dar altfel: copiază doar ultima perioadă. Ecoul nu scade "
     "cu distanța față de origine (0,41–0,46 la P = 24, 0,18–0,24 la P = 48, pentru toate cele "
     "patru distanțe), dar la k = 2, când anomalia e cu două perioade în urmă, e 0,00 la P = 24.")
figure(f"{ROOT}/figures/persistence/persist_dh.png",
       "Figura 2. d(h) pe tot orizontul pentru patru distanțe față de origine "
       "(figures/persistence/persist_dh.png). Barele de sus marchează fereastra de fază a fiecărei distanțe.",
       13.0)

doc.add_heading("5.4 Incertitudinea crește și fără ecou", level=2)
para("Lărgirea intervalului q0,1–q0,9 în fereastră (burst P/2, 5σ, k = 1), în unități de "
     "anomalie: Bolt base 2,16 / 1,38, Bolt small 1,25 / 0,92, Chronos-2 1,19 / 0,07, "
     "TiRex 0,43 / 0,47, TimesFM 0,31 / 0,23 (P = 24 / P = 48). TiRex nu mută mediana, "
     "dar își lărgește intervalul: anomalia lasă urme în incertitudine chiar și acolo unde "
     "nu apare în prognoza punctuală.")

doc.add_heading("5.5 Mascarea anomaliei (H3)", level=2)
para("Reducerea ecoului față de anomalia netratată (burst P/2, 5σ, k = 1):")
table(["Model", "NaN (nan_mask)", "NaN pe jumătatea centrală (nan_mask_center50)",
       "Interpolare liniară (interp)", "Perioada anterioară, y[t−P] (seasonal)"],
      [["Chronos-Bolt small, P = 24 / 48", "97% / 98%", "71% / 71%", "93% / 94%", "100% / 100%"],
       ["Chronos-Bolt base, P = 24 / 48", "99% / 99%", "83% / 71%", "90% / 87%", "100% / 100%"],
       ["Chronos-2, P = 24", "99%", "88%", "93%", "100%"],
       ["Moirai 2.0, P = 24 / 48", "106% / 139%", "89% / 66%", "94% / 85%", "100% / 100%"]],
      [4.4, 2.4, 3.3, 2.8, 3.5], bold_first_col=True)
para("Umplerea cu perioada anterioară (seasonal) elimină practic tot ecoul, dar pe serii sintetice perfect "
     "periodice asta e aproape garantat: perioada anterioară e aproape identică cu segmentul pierdut. "
     "Pe date reale, avantajul ei trebuie verificat.")
para("La Moirai, masca NaN (nan_mask) reduce ecoul cu mai mult de 100%: după mascare, prognoza coboară "
     "sub cea a geamănului curat (ecou −0,03 la P = 24 și −0,10 la P = 48). Nu e o reparare "
     "„prea bună”, ci costul golului: Moirai umple prost un segment lipsă, la fel cum se vede "
     "la costul unei alarme false, mai jos.")
para("Reducerea se raportează doar unde există ecou. La modelele cu ecou ≈ 0 "
     "(TimesFM, TiRex, Chronos-2 la P = 48) raportul are numitorul aproape de zero și nu are sens.")
para("Costul unei alarme false (mascarea unui segment normal, eroarea MAE pe tot orizontul, k = 1): "
     "cu NaN (nan_mask), Chronos și TiRex pierd puțin (+1–11%), dar TimesFM pierde +127–131%, "
     "pentru că umple golul intern cu o linie dreaptă. Comportamentul intern al lui TimesFM l-am "
     "dedus experimental, nu din documentație: cu NaN și cu interpolarea liniară făcută explicit "
     "de noi, prognozele sunt identice (diferențe de ordinul 10⁻⁶), deci modelul transformă intern "
     "golurile în aceeași linie dreaptă. Moirai pierde +59% / +176% (P = 24 / 48). Interpolarea "
     "liniară (interp) costă la toate modelele (+65–272%). Umplerea cu valorile perioadei "
     "anterioare (seasonal, y[t−P]) costă doar +0,4–2,2%.")

doc.add_heading("5.6 Plauzibilitatea anomaliei", level=2)
para("Ipoteză testată: modelele copiază anomaliile care rămân în intervalul normal al seriei "
     "și le ignoră pe cele care ies din el. Regula de decizie, cu trei condiții, a fost fixată "
     "înainte de rulare și a fost îndeplinită într-un singur caz (TiRex, P = 48, pe pantă). "
     "După ce se ține cont de amplitudine, poziția în ciclu "
     "explică foarte puțin (ΔR² = 0,004–0,07): ecoul depinde de mărimea anomaliei, "
     "nu de faptul că iese din interval.")

# ---------------------------------------------------------------- 5
doc.add_heading("6. Stadiul ipotezelor", level=1)
table(["", "Stadiu", "Pe scurt"],
      [["H1", "îndeplinită în două familii (Chronos-Bolt, Moirai 2.0)",
        "La burst P/2, 5σ (P = 24 / 48): Bolt base 0,52 / 0,42, Bolt small 0,30 / 0,54 "
        "(la P = 24 exact la prag), Moirai 0,44 / 0,26 (peste prag doar la P = 24); Chronos-2 "
        "0,44 / 0,01. Chronos T5 (0,24 / 0,05), TimesFM și TiRex rămân sub 0,3."],
       ["H2", "susținută",
        "Bolt copiază faza, cu un ecou moderat pe majoritatea seriilor (doar 16% peste 0,5); Chronos-2 e bimodal și depinde de perioadă; "
        "Moirai și T5 sunt și ele bimodale; TimesFM și TiRex sunt robuste. Bimodalitatea e compatibilă cu context "
        "parroting pe o parte din serii; de verificat direct."],
       ["H3", "îndeplinită unde există ecou",
        "Masca NaN (nan_mask) reduce ecoul cu 97–99%, masca parțială (nan_mask_center50) cu "
        "71–88%, umplerea cu perioada anterioară (seasonal) ~100% (pe sintetic). NaN e mai bun decât interpolarea, dar o alarmă falsă "
        "e scumpă pentru TimesFM și Moirai."],
       ["H4", "netestată", "Experimentul cu evenimente recurente e planificat (secțiunea 8)."]],
      [1.2, 4.2, 11.0], bold_first_col=True)

# ---------------------------------------------------------------- 6
doc.add_heading("7. Limitări", level=1)
bullet("Doar date sintetice, cu o singură formă sezonieră și un singur nivel de zgomot.")
bullet("Context fix (8 perioade) și o singură origine de prognoză per serie.")
bullet("Pentru anomaliile de lungime P nu există control în afara ferestrei.")
bullet("Nu am testat încă evenimente care se repetă, deci nu știm cât din tiparele utile "
       "pierde un model sau un remediu care filtrează anomaliile.")
bullet("Moirai rulează într-un mediu separat, cu versiuni de pachete netestate de autori; "
       "verificările de dinainte de grilă au trecut (eroare sub seasonal naive, cuantile "
       "ordonate, rezultat determinist).")
bullet("Chronos T5 este stocastic (20 de eșantioane): media ecoului e stabilă (±0,002), "
       "dar o serie individuală variază cu ~0,03.")

# ---------------------------------------------------------------- 7
doc.add_heading("8. Pași următori", level=1)
bullet("aceeași anomalie o singură dată vs. în fiecare perioadă. Un model sau un remediu bun ar "
       "trebui să filtreze primul caz și să copieze al doilea; măsurăm ambele, pentru fiecare model "
       "și fiecare remediu.", "Evenimente unice vs. recurente (H4): ")
bullet("anomalii injectate în serii reale curate, pe care modelele nu le-au văzut la antrenare "
       "(partea fără suprapunere din GIFT-Eval sau date publicate după antrenarea modelelor), "
       "apoi anomalii etichetate (UCR / TSB-AD).", "Date reale: ")
bullet("NaN, umplere sezonieră, curățare robustă clasică (tsclean) și „sanitizer”-ul din lucrarea "
       "ICLR 2027, evaluate pe trei axe: ecoul eliminat, tiparele păstrate, costul unei alarme false.",
       "Compararea remediilor: ")
bullet("Chronos-2, T5 și Moirai copiază anomalia la P = 24, dar aproape deloc la P = 48. "
       "De investigat de ce: lungimea contextului în patch-uri, scalarea intrării sau modul "
       "în care modelul recunoaște perioada.", "Diferența P = 24 / P = 48: ")
bullet("explicarea mecanismului (scalarea intrării, capetele de atenție care copiază) și "
       "testarea unui remediu pe date live, în TS-Arena.", "După POC: ")

doc.add_heading("Reproducere", level=2)
para("Cod: pachetul echo/ (punct de intrare echo_poc.py); comenzile și jurnalul pașilor sunt în "
     "README.md, versiunile și licențele în NOTES.md. Exemple: "
     "python echo_poc.py --grid2 --tsfm --n 100 (grila, GPU) și "
     "python echo_poc.py --main2 (figurile, fără GPU). Figurile sunt etichetate în engleză.",
     size=10, color=MUTED)

doc.save(OUT)
print("saved", OUT)
