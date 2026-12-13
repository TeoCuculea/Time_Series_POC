"""Generate docs/POC_ecoul_anomaliilor.docx (Romanian POC status document).

Read from results/<folder>/*.csv when the document is generated: the H1 table (summary2_ci.csv),
the H3 table (h3_summary*.csv), the false-alarm cost paragraph (results/h3/mask_cost/), the
H4 tables (h4_summary.csv, explore_h4_interp_summary.csv) and the whole real-data pilot:
section 5.8 (results/real/real_A_*.csv + summary2_ci.csv; figure figures/real/real_vs_synth.png)
and 5.9 (results/real/real_B_*.csv; figure figures/real/real_B.png). The other numbers in the text
are written by hand (taken from results/<folder>/*.csv on 2 Dec 2026); after new runs, update them
here, regenerate, then check with scripts/check_doc_numbers.py.
Needs python-docx (in requirements-lock.txt). Run from the repo root:
    python scripts/make_doc.py [OUT.docx] [--date YYYY-MM-DD]
  OUT: output path (default docs/POC_ecoul_anomaliilor.docx); --date: the status date in the
  subtitle (default: today).
"""
import argparse
import datetime
import os
import sys
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # repo root
sys.path.insert(0, ROOT)
from echo.models import LABEL, MODELS, NAN_RULE, SHORT  # noqa: E402  (the model registry)
from echo.paths import MODEL_DIRS, RESULT_DIRS, read_results, res_path  # noqa: E402  (results folders: echo/paths.py)
_ap = argparse.ArgumentParser(description="Generate the POC document.")
_ap.add_argument("out", nargs="?", default=os.path.join(ROOT, "docs", "POC_ecoul_anomaliilor.docx"))
_ap.add_argument("--date", type=datetime.date.fromisoformat, default=datetime.date.today(),
                 help="status date in the subtitle, YYYY-MM-DD (default: today)")
_args = _ap.parse_args()
OUT = _args.out
# Romanian month names, 12 values: ianuarie ... decembrie
MONTHS_RO = ("ianuarie", "februarie", "martie", "aprilie", "mai", "iunie", "iulie", "august",
             "septembrie", "octombrie", "noiembrie", "decembrie")
STATUS_DATE = f"{_args.date.day} {MONTHS_RO[_args.date.month - 1]} {_args.date.year}"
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


# The 7 TSFMs in table order: CSV name -> label
NAMES = [(m.name, m.label) for m in MODELS]      # from the registry (echo/models.py)


def f2(v):
    """Two decimals with a decimal comma, without "-0,00"."""
    return f"{v:.2f}".replace("-0.00", "0.00").replace(".", ",")


def read_csvs(*names):
    """results/<folder>/<name>.csv (folder from echo/paths.py) for the names that exist, concatenated;
    a name of MODEL_DIRS (e.g. mask_cost) = all its per-model CSVs (read_results)."""
    import pandas as pd
    if len(names) == 1 and names[0] in MODEL_DIRS:
        return read_results(names[0], root=ROOT)
    files = [f"{ROOT}/{res_path(n + '.csv')}" for n in names]
    return pd.concat([pd.read_csv(f) for f in files if os.path.exists(f)], ignore_index=True)


def h1_rows():
    """Rows of the H1 table, from results/grid/summary2_ci.csv: mean [CI] at P = 24 and 48
    (burst P/2, 5σ, k = 1); the 7 TSFMs + the 2 context parroting variants."""
    s = read_csvs("summary2_ci")
    s = s[(s.cfg == "burst_0.5") & (s.amp == 5) & (s.k == 1) & (s.metric == "echo")].set_index(["model", "period"])
    rows = []
    for key, label in NAMES + [("context_parrot", "context parroting"), ("parrot_fullP", "context parroting fullP")]:
        cell = lambda r: f"{f2(r['mean'])} [{f2(r['ci_lo'])}; {f2(r['ci_hi'])}]"
        rows.append([label] + [cell(s.loc[(key, P)]) for P in (24, 48)])
    return rows


H3_COLS = ("nan_mask", "nan_mask_center50", "interp", "seasonal")   # the 4 repairs of the H3 table


def h3_rows():
    """Rows of the H3 table, from results/h3/h3_summary*.csv: reduction at P = 24 / 48 (burst P/2,
    5σ, k = 1); "—" where the untreated echo is < 0.2 (valid = False, reduction not reported)."""
    s = read_csvs("h3_summary", "h3_summary_moirai", "h3_summary_t5")
    s = s[(s.amp == 5) & (s.k == 1)].set_index(["model", "period", "variant"])
    pct = lambda r: f"{r['reduction'] * 100:.0f}%" if r["valid"] else "—"
    return [[f"{label}, P = 24 / 48"] + [" / ".join(pct(s.loc[(key, P, how)]) for P in (24, 48)) for how in H3_COLS]
            for key, label in NAMES]


def cost_text():
    """The false-alarm cost paragraph, from results/h3/mask_cost/ (one CSV per model; k = 1): % MAE increase
    = mean(mae_<fill>) / mean(mae_full) − 1, per model and P."""
    m = read_csvs("mask_cost")
    m = m[m.k == 1].groupby(["model", "period"]).mean(numeric_only=True)
    c = {how: (m[f"mae_{how}"] / m["mae_full"] - 1) * 100 for how in ("nan_mask", "interp", "seasonal")}
    p0 = lambda v: f"{v:.0f}"
    p1 = lambda v: f"{v:.1f}".replace(".", ",")
    rng = lambda x, f: f"+{f(x.min())}–{f(x.max())}%"
    nan = c["nan_mask"]
    low = nan[nan.index.get_level_values(0).isin(
        NAN_RULE)]
    t5, moi = nan["chronos_t5_small"], nan["moirai_2_small"]
    return ("Costul unei alarme false (mascarea unui segment normal, eroarea MAE pe tot orizontul, k = 1): "
            f"cu NaN (nan_mask), Chronos (inclusiv T5: +{p1(t5[24])}% / +{p1(t5[48])}%) și TiRex pierd puțin "
            f"({rng(low, p0)}), dar TimesFM pierde {rng(nan['timesfm_2p5'], p0)}, "
            "pentru că umple golul intern cu o linie dreaptă. Comportamentul intern al lui TimesFM l-am "
            "dedus experimental, nu din documentație: cu NaN și cu interpolarea liniară făcută explicit "
            "de noi, prognozele sunt identice (diferențe de ordinul 10⁻⁶), deci modelul transformă intern "
            f"golurile în aceeași linie dreaptă. Moirai pierde +{p0(moi[24])}% / +{p0(moi[48])}% (P = 24 / 48). "
            f"Interpolarea liniară (interp) costă la toate modelele ({rng(c['interp'], p0)}). Umplerea cu valorile "
            f"perioadei anterioare (seasonal, y[t−P]) costă doar {rng(c['seasonal'], p1)}.")


# ---------------------------------------------------------------- title
para("Ce lasă o anomalie în urmă:", style="Title")
para("ecoul anomaliilor în contextul TSFM", style="Title")
para(f"Proof of concept: stadiul lucrării la {STATUS_DATE} (predare: 15 decembrie 2026)",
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
     "„artefact sau regim”. Când însă evenimentul se repetă, modelele îl pot deosebi, iar primele "
     "rezultate arată că o fac: fără nicio remediere, toate cele 7 modele urmează o anomalie "
     "prezentă în fiecare perioadă (ecou ≈ 1), în timp ce la un eveniment unic ecoul e mult mai mic, "
     "iar la unele aproape 0. Modelele disting deci evenimentul unic de cel recurent; diferă cât "
     "din evenimentul unic lasă să treacă (secțiunea 5.7). Lucrarea măsoară unde se situează TSFM-urile între cele două extreme, "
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
              "care se repetă.", "F și K, regulă fixată înainte de rulare (docs/H4_design.md)"]],
      [1.2, 9.0, 6.2], bold_first_col=True)
para("Pragul de 0,3 din H1 e o convenție fixată înainte de prima rulare, nu o valoare derivată teoretic.")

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
para("Comportament comun tuturor modelelor (H4): fără remediere, toate copiază o anomalie care "
     "apare în fiecare perioadă (ecou ≈ 1, ca un tipar), dar la o anomalie unică ecoul e mult mai "
     "mic. Diferențele dintre modele de mai jos sunt deci diferențe în cât de mult din evenimentul "
     "unic trece în prognoză, nu în capacitatea de a urma un tipar.")

# ---------------------------------------------------------------- 4
doc.add_heading("5. Rezultate până acum", level=1)
doc.add_heading("5.1 Metrica funcționează", level=2)
para("Baseline-urile dau exact valorile așteptate: seasonal naive 1,00, media pe fază 0,12, "
     "mediana pe fază ≈ 0,01. Rezultatele sunt deterministe (rerularea dă aceleași numere).")

doc.add_heading("5.2 Ecoul (H1)", level=2)
para("Burst de P/2, amplitudine 5σ, k = 1 (media pe 100 de serii, IC 95%):")
table(["Model", "P = 24", "P = 48"], h1_rows(),
      [5.5, 4.5, 4.5], bold_first_col=True)
bullet("anomaliile de P/4 au ecou ≤ 0,21 la toate modelele, cu excepția Moirai la P = 48, 3σ (0,33); de la P/2 în sus, "
       "Chronos-Bolt are ecou 0,3–0,6, iar la burst P 0,4–1,1.",
       "Durata contează mai mult decât amplitudinea: ")
bullet("ecou 0,27–0,59 la P = 24, dar ≈ 0 la P = 48. La P = 24 ecoul e bimodal: "
       "31% dintre serii au ecou > 0,5, restul aproape 0.", "Chronos-2: ")
bullet("ecou 0,44 la P = 24, peste prag, și 0,26 la P = 48; la burst P 0,57 / 0,05. Ecoul e "
       "bimodal: la burst P, P = 24, 70% dintre serii au ecou > 0,5. La k = 2, ecoul e 0,00 la "
       "P = 24, dar 0,08–0,10 la P = 48 (burst P/2 și P, 5σ).", "Moirai 2.0: ")
bullet("sub prag la burst P/2 (0,24 / 0,05), peste el doar la burst P, P = 24 (0,34).",
       "Chronos T5: ")
bullet("ecou ≤ 0,22 la burst P/2, indiferent de amplitudine.", "TimesFM și TiRex: ")
bullet("dacă bimodalitatea ar veni din context parroting, modelul ar trebui să copieze pe aceleași "
       "serii ca parroting-ul. Nu se întâmplă: corelația Spearman serie cu serie (burst P/2 și P, 5σ, "
       "k = 1) e în mare parte aproape de 0, cu intervale care includ 0 (câteva valori pozitive slabe, "
       "de exemplu Chronos-2 la P = 24: 0,28 [0,10; 0,45]). Iar dintre seriile pe care un model copiază "
       "(ecou > 0,5), parroting-ul copiază cam la fel de des ca în toate seriile "
       f"({res_path('parrot_agreement.csv')}). Ipoteza „parroting” nu e susținută.",
       "Verificare pe context parroting: ")
bullet("toate modelele dau ecou ≈ 1, dar asta înseamnă urmărirea unui nivel nou, "
       "nu memorie de fază; folosit ca referință. Confirmare: parroting-ul original dă și el ≈ 1 "
       "aici (0,99–1,00 la 5σ și 10σ; 0,70–0,78 la 3σ), pentru că găsește fragmentul cel mai "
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
para("Chronos T5 are la P = 24 un ecou în fereastra de fază de 0,15–0,27 la toate cele patru "
     "distanțe, iar la P = 48 practic nu are ecou (≈ 0,03). T5 nu împarte seria în patch-uri, deci "
     "testul de patch nu se aplică la fel; ecoul variază între 0,18 și 0,41 la mutări de ±3 pași.")
para("Adăugat după rezultatele de persistență, nepre-înregistrat. La T5 (P = 24), ecoul crește cu "
     "distanța față de origine (0,15 la gap 0, 0,23 la gap P/2), invers decât la Bolt. Testul exclude "
     "explicația prin eșantionare: ecoul calculat pe media celor 20 de traiectorii arată aceeași tendință, "
     "iar împrăștierea traiectoriilor în fereastra de fază nu diferă între gap-uri. Diferența vine din "
     "ponderea seriilor care copiază anomalia (7% la gap 0 față de 19% la gap P/2, cu ecou > 0,5). "
     f"Cauza rămâne deschisă ({res_path('explore_t5_samples*.csv')}, figures/persistence/t5_samples.png).",
     bold_lead="Exploratoriu. ")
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
para("Reducerea ecoului față de anomalia netratată (burst P/2, 5σ, k = 1; „—” = ecoul fără remediere e sub 0,2, deci reducerea nu se raportează):")
table(["Model", "NaN (nan_mask)", "NaN pe jumătatea centrală (nan_mask_center50)",
       "Interpolare liniară (interp)", "Perioada anterioară, y[t−P] (seasonal)"], h3_rows(),
      [4.4, 2.4, 3.3, 2.8, 3.5], bold_first_col=True)
para("Umplerea cu perioada anterioară (seasonal) elimină practic tot ecoul, dar pe serii sintetice perfect "
     "periodice asta e aproape garantat: perioada anterioară e aproape identică cu segmentul pierdut. "
     "Pe date reale, avantajul ei trebuie verificat.")
para("La Moirai, masca NaN (nan_mask) reduce ecoul cu mai mult de 100%: după mascare, prognoza coboară "
     "sub cea a geamănului curat (ecou −0,03 la P = 24 și −0,10 la P = 48). Nu e o reparare "
     "„prea bună”, ci costul golului: Moirai umple prost un segment lipsă, la fel cum se vede "
     "la costul unei alarme false, mai jos.")
para("Reducerea se raportează doar unde există ecou. La modelele cu ecou ≈ 0 "
     "(TimesFM, TiRex, Chronos-2 și Chronos T5 la P = 48) raportul are numitorul aproape de zero "
     "și nu are sens. Chronos T5 primește NaN nativ și se comportă ca Bolt.")
figure(f"{ROOT}/figures/h3/h3_echo_remedy.png",
       "Figura 3. Ecoul după fiecare remediere, pe modele (burst P/2, k = 1; coloane: P = 24 / 48, "
       "rânduri: amplitudine 3σ / 5σ / 10σ; media pe 100 de serii ± IC 95%; liniile: 0, pragul 0,3 "
       "și copia completă 1). La modelele marcate cu † nan_mask nu e NaN nativ: TimesFM umple golul "
       "intern prin interpolare liniară, Moirai cu media cauzală. Seasonal naive e referința (ecou 1 "
       "fără remediere) și nu acceptă NaN (figures/h3/h3_echo_remedy.png).", 16)
para(cost_text())


POS_RO = {"trough": "pe vale", "slope": "pe pantă"}
RULE_FIRST = ("tirex", 48, "slope")      # the cell named by the hand evaluation of 22 Nov, named first


def plaus_rule_text():
    """5.6: the decision rule from plaus_rule.csv (docs/PLAUS_design.md). The models meeting it must be 0 in
    both readings (another verdict needs new wording); cells meeting all 3 conditions with CI, named, and
    the count when only condition 3 is read on the mean."""
    r = read_csvs("plaus_rule")
    yes = lambda col: r[col].astype(str) == "True"
    cells, models = r["level"] == "cell", r["level"] == "model"
    n_mod = {rd: int((models & yes(f"met_{rd}")).sum()) for rd in ("mean", "ci")}
    assert n_mod == {"mean": 0, "ci": 0}, f"plausibility rule met by {n_mod} models: 5.6 needs new wording"
    ci = r[cells & yes("met_ci")]
    keys = sorted(((m, int(P), lab) for m, P, lab in zip(ci.model, ci.period, ci.label)), key=lambda k: k != RULE_FIRST)
    assert len(keys) == 2 and keys[0] == RULE_FIRST, f"cells {keys}: the erratum sentence names 2, {RULE_FIRST} first"
    named = "; ".join(f"{SHORT[m]}, P = {P}, {POS_RO[lab]}" for m, P, lab in keys)
    n3 = int((cells & yes("cond1") & yes("cond2_ci") & yes("cond3_mean")).sum())
    return (f"Regula de decizie, fixată înainte de rulare (docs/PLAUS_design.md), nu e îndeplinită de niciun "
            f"model, deci ipoteza e respinsă. Pe celule individuale, toate trei condițiile țin în {len(keys)} din "
            f"{int(cells.sum())} ({named}), sau în {n3} dacă condiția 3 se citește doar pe medie. Evaluarea "
            f"inițială, făcută de mână, omisese al doilea caz (erată, 6 dec.). ")


def plaus_reported_text():
    """7: the plausibility rule on the 5 base models; T5 and Moirai, run later, reported apart (reported_* rows
    of plaus_rule.csv). Neither may meet the rule in any cell, in either reading (other results need new
    wording)."""
    r = read_csvs("plaus_rule")
    yes = lambda col: r[col].astype(str) == "True"
    rep_m, rep_c = r["level"] == "reported_model", r["level"] == "reported_cell"
    assert set(r[rep_m].model) == {"chronos_t5_small", "moirai_2_small"}, set(r[rep_m].model)
    met = lambda sel: int((sel & (yes("met_mean") | yes("met_ci"))).sum())
    assert met(rep_m) == 0 and met(rep_c) == 0, "T5 / Moirai meet the plausibility rule: section 7 needs new wording"
    n_base = int((r["level"] == "model").sum())
    return (f"Regula de plauzibilitate a fost fixată și evaluată pe cele {n_base} modele de bază; Chronos T5 și Moirai "
            "au fost rulate ulterior (9 dec.) și raportate separat, în afara verdictului: nici ele nu îndeplinesc "
            "regula, în nicio celulă (docs/PLAUS_design.md, secțiunea 5).")


def plaus_excluded():
    """The series excluded before the 5.6 contrasts (a_in < min_amp σ, the same for every model), from
    plausibility_excluded.csv: per position, labelled by its mean level as in position_shift. Returns
    (min_amp, n series, (min, max) excluded at the trough positions, (min, max) at the slope positions)."""
    import inspect
    from echo.plausibility import level_label, plausibility_summary
    x = read_csvs("plausibility_excluded")
    lab = x["level"].map(level_label)
    assert x["n"].nunique() == 1, "positions with different numbers of series"
    rng = lambda l: (int(x.loc[lab == l, "up_excluded"].min()), int(x.loc[lab == l, "up_excluded"].max()))
    return (inspect.signature(plausibility_summary).parameters["min_amp"].default, int(x["n"].iloc[0]),
            rng("trough"), rng("slope"))


def plaus_excluded_text():
    """5.6, after the decision rule: the series excluded before the contrasts (plaus_excluded)."""
    amp, n, (t0, t1), (s0, s1) = plaus_excluded()
    a = f"{amp:g}".replace(".", ",")
    return (f"Seriile în care anomalia „în interval” ar fi sub {a}σ (a_in < {a}σ) sunt excluse înainte de calcul, "
            "aceleași pentru toate modelele, pentru că ecoul unei anomalii atât de mici e dominat de zgomot; "
            f"excluderea a fost fixată odată cu regula. Se pierd {t0}–{t1} din {n} de serii în vale și {s0}–{s1} "
            "pe pantă (docs/PLAUS_design.md). ")


doc.add_heading("5.6 Plauzibilitatea anomaliei", level=2)
para("Ipoteză testată: modelele copiază anomaliile care rămân în intervalul normal al seriei "
     "și le ignoră pe cele care ies din el. " + plaus_rule_text() + plaus_excluded_text() +
     "După ce se ține cont de amplitudine, poziția în ciclu "
     "explică foarte puțin (ΔR² = 0,004–0,07): ecoul depinde de mărimea anomaliei, "
     "nu de faptul că iese din interval.")
para("Adăugat după rezultate. Pragul brusc e respins, dar la amplitudine fixă corelația "
     "ecou–exceed_frac (Spearman, media pe 3σ, 5σ, 10σ; burst P/2, k = 1) e negativă în unele celule: "
     "TiRex P = 48 (−0,76), Moirai P = 48 (−0,53), TimesFM P = 24 (−0,48), Bolt small P = 24 (−0,39). "
     "Semnul nu se păstrează între P la același model (TiRex P = 24: −0,01; Bolt small P = 48: +0,38; "
     "Bolt base P = 24: +0,38), iar la amplitudine fixă exceed_frac depinde și de poziția în ciclu. "
     "O formă treptată a plauzibilității nu poate fi exclusă în aceste celule, dar nu e o proprietate "
     "stabilă a vreunui model.", bold_lead="Exploratoriu. ")
para("Nu am testat de ce modelele noi filtrează mai tare anomaliile mari. Două explicații plauzibile "
     "din literatură: TiRex e antrenat cu vârfuri adăugate artificial (spike augmentation), iar Chronos-2 "
     "își transformă intrarea cu arcsinh, care atenuează valorile foarte mari.", bold_lead="Ipoteză. ")

doc.add_heading("5.7 Evenimente unice vs. recurente (H4)", level=2)
para("Aceeași anomalie (burst P/2, 5σ, la aceeași fază) apare în ultimele m perioade ale "
     "contextului: m = 1 (eveniment unic), 2, 4 sau 8 (în fiecare perioadă, deci parte din tipar). "
     "Ecoul se raportează la mărimea unei singure apariții, așa că un model care urmează tiparul "
     "ar trebui să dea ecou ≈ 1 la m = 8. Remedierea se aplică doar pe cea mai recentă apariție, "
     "chiar și la m = 8, ca un detector care dă o alarmă falsă pe un eveniment recurent. "
     "Designul, valorile teoretice ale baseline-urilor și regula de decizie au fost fixate înainte "
     "de rulare (docs/H4_design.md, cu un amendament scris tot înainte de rularea TSFM-urilor, "
     "care corectează valorile teoretice ale medianelor). Toate verificările de dinainte au trecut: "
     "baseline-urile dau valorile teoretice, iar la m = 1 rezultatele coincid serie cu serie cu "
     "grila și cu H3.")
para("E_m = ecoul mediu pe 100 de serii când aceeași anomalie apare în ultimele m perioade ale contextului, "
     "la aceeași fază (m = 1: eveniment unic; m = 8: în fiecare perioadă, deci tipar); remedierea se aplică "
     "doar ultimei apariții.")
para("Regula de decizie: F (filtrează evenimentul unic) = intervalul de încredere al ecoului la "
     "m = 1 cu remediere stă în [−0,15; 0,15]; K (păstrează tiparul) = limita de jos a intervalului "
     "pentru raportul E8(cu remediere) / E8(fără remediere) e cel puțin 0,8. O remediere „distruge "
     "tiparul” dacă K pică în cel puțin jumătate din celulele model × P în care F e îndeplinit.")


def h4_rows():
    """Rows of the H4 table, read from results/h4/h4_summary.csv (E1 / E2 / E4 / E8)."""
    import pandas as pd
    s = pd.read_csv(f"{ROOT}/{res_path('h4_summary.csv')}").set_index(["model", "period", "remedy"])
    f = f2
    rows = []
    for key, label in NAMES:
        for P in (24, 48):
            u, n = s.loc[(key, P, "untreated")], s.loc[(key, P, "nan_mask")]
            e = lambda r: " / ".join(f(r[f"E{m}"]) for m in (1, 2, 4, 8))
            rows.append([f"{label}, P = {P}", e(u), e(n),
                         f"{f(n['ratio8'])} [{f(n['ratio8_lo'])}; {f(n['ratio8_hi'])}]",
                         "da" if n["K"] else "nu"])
    return rows


para("Ecoul la m = 1 / 2 / 4 / 8 (media pe 100 de serii; intervalele de încredere sunt în "
     f"{res_path('h4_summary.csv')}):")
def h4_m2_text():
    """Sentence on m = 2, read from results/h4/h4_summary.csv over the 14 TSFM cells (7 models × P = 24, 48):
    E2 untreated range, cells with E2 ≥ 0.5 (the 'follows the pattern' bar of rule B) and their
    exceptions, largest E2 with seasonal_med3."""
    import pandas as pd
    s = pd.read_csv(f"{ROOT}/{res_path('h4_summary.csv')}").set_index(["model", "period", "remedy"])
    cells = [(key, label, P) for key, label in NAMES for P in (24, 48)]
    e2 = [s.loc[(key, P, "untreated"), "E2"] for key, _, P in cells]
    low = [f"{label} la P = {P}" for (key, label, P), v in zip(cells, e2) if v < 0.5]
    med3 = max(s.loc[(key, P, "seasonal_med3"), "E2"] for key, _, P in cells)
    exc = f" (excepția: {', '.join(low)})" if low else ""
    return (f"Majoritatea modelelor tratează deja m = 2 ca tipar: fără remediere, E2 e între {f2(min(e2))} și "
            f"{f2(max(e2))}, cu E2 ≥ 0,5 (pragul „urmează tiparul” din regula B) în {len(e2) - len(low)} din {len(e2)} celule{exc}. "
            f"Cu seasonal_med3, E2 rămâne cel mult {f2(med3)}.")


table(["Model", "Fără remediere", "nan_mask", "Raport K (IC 95%)", "K"], h4_rows(),
      [4.2, 3.9, 3.9, 3.0, 0.9], bold_first_col=True)
para("Fără remediere, toate cele 7 modele copiază tiparul recurent (E8 = 0,99–1,01), iar unele "
     "filtrează deja evenimentul unic (E1 ≤ 0,05 la TiRex la P = 24, la Chronos-2 și T5 la P = 48; "
     "TimesFM 0,11 la ambele). "
     "Modelele disting deci evenimentul unic de cel recurent; diferă doar cât de mult din "
     "evenimentul unic lasă să treacă. " + h4_m2_text())
bullet("F e îndeplinit în toate cele 14 celule (Moirai la P = 48 la limită: E1 = −0,10). "
       "După regula pre-înregistrată, nan_mask păstrează tiparul (K pică în 4 din 14 celule), "
       "dar toate eșecurile sunt la modelele care umplu NaN intern: TimesFM (interpolare liniară, "
       "raport 0,54 / 0,74) și Moirai (media cauzală, 0,61 / 0,14). Cu NaN nativ, raportul e 0,92–1,00.",
       "nan_mask: ")
bullet("F și K îndeplinite în 14 din 14 celule, dar pe date sintetice asta e prin construcție: "
       "când apar anomalii și în perioadele anterioare, mediana lor e chiar anomalia, deci "
       "repararea nu schimbă nimic. Partea informativă e m = 2, unde rămâne apariția de acum două "
       "perioade (ecou 0,01–0,14).", "seasonal_med3: ")
figure(f"{ROOT}/figures/h4/h4_echo_m.png",
       "Figura 4. Ecoul în funcție de m, pe remedieri (figures/h4/h4_echo_m.png).", 15.5)
para("Adăugat după rezultatele H4, nepre-înregistrat. Întrebarea: pierderea de la "
     "TimesFM și Moirai vine din umplerea golului sau din model? Pe cele 5 modele cu NaN nativ am "
     "umplut ultima apariție cu aceeași linie dreaptă pe care TimesFM o trasează intern (interp), "
     "la m = 1 și m = 8:", bold_lead="Exploratoriu. ")


def explore_rows():
    """Rows of the exploratory interp table (results/h4/explore_h4_interp_summary.csv)."""
    import pandas as pd
    s = pd.read_csv(f"{ROOT}/{res_path('explore_h4_interp_summary.csv')}").set_index(["model", "period"])
    h4 = pd.read_csv(f"{ROOT}/{res_path('h4_summary.csv')}").set_index(["model", "period", "remedy"])
    f = lambda v: f"{v:.2f}".replace("-0.00", "0.00").replace(".", ",")
    rows = []
    for key, label in ((m, LABEL[m]) for m in NAN_RULE):
        for P in (24, 48):
            r = s.loc[(key, P)]
            rows.append([f"{label}, P = {P}", f"{f(r['E1'])} [{f(r['E1_lo'])}; {f(r['E1_hi'])}]",
                         f"{f(r['ratio8'])} [{f(r['ratio8_lo'])}; {f(r['ratio8_hi'])}]",
                         f(h4.loc[(key, P, "nan_mask"), "ratio8"])])
    return rows


table(["Model", "E1 cu interp (IC 95%)", "Raport K cu interp (IC 95%)", "Raport K cu nan_mask"],
      explore_rows(), [4.4, 3.8, 4.2, 3.4], bold_first_col=True)
para("Două lucruri reies din tabel. (1) Evenimentul unic e eliminat de interp aproape la fel de "
     "bine ca de NaN: E1 ≈ 0 (≤ 0,05) la 9 din 10 celule. Excepția e TiRex la P = 48 (0,14; fără "
     "remediere 0,12, cu NaN 0,00). Diferența dintre NaN și interp se vede deci la tiparul recurent, "
     "nu la evenimentul unic. (2) Cu aceeași umplere liniară, modelele cu NaN nativ pierd o mare "
     "parte din tipar (raport 0,05–0,85, față de 0,92–1,00 cu NaN). Pierderea lui TimesFM cu "
     "nan_mask (0,54 / 0,74) cade în acest interval, ceea ce susține explicația cu interpolarea "
     "internă: pierderea vine din umplere, nu din model. Linia înlocuiește apariția cea mai "
     "recentă, iar modelul vede un tipar care sare o perioadă. Cu NaN, modelul știe că valoarea lipsește și se sprijină pe celelalte 7 apariții. "
     "La Moirai, care umple cu media cauzală, testul e doar indirect. Rezultat descriptiv, fără regulă "
     "de decizie.")

# ---------------------------------------------------------------- 5.8 real-data pilot
REAL = f"{ROOT}/{RESULT_DIRS['real']}"          # pilot outputs (results/real/real_A_*.csv)
# Verdict A order: high group, low group (docs/REAL_design.md, section 7), then T5 (reported only)
REAL_ORDER = ("moirai_2_small", "chronos_bolt_base", "chronos_2", "chronos_bolt_small",
              "timesfm_2p5", "tirex", "chronos_t5_small")
CLASS_RO = {"above": "peste", "below": "sub", "undecided": "nedecisă"}   # class vs. 0.3, 3 values


def real_tables():
    """The pilot CSVs: summary (cluster CIs), verdict std / mad, D per σ, gate; + synthetic H1 row."""
    import pandas as pd
    s = pd.read_csv(f"{REAL}/real_A_summary.csv")
    v = {sd: pd.read_csv(f"{REAL}/real_A_verdict{'' if sd == 'std' else '_mad'}.csv").set_index("model")
         for sd in ("std", "mad")}
    g = pd.read_csv(f"{REAL}/real_A_group.csv").set_index("sd_method")
    gate = pd.read_csv(f"{REAL}/real_A_gate.csv")
    syn = read_csvs("summary2_ci")
    syn = syn[(syn.cfg == "burst_0.5") & (syn.amp == 5) & (syn.k == 1) & (syn.period == 24)
              & (syn.metric == "echo")].set_index("model")
    return s, v, g, gate, syn


def real_echo(s, model, sd="std", amp=5, k=1, len_frac=0.5, metric="echo"):
    """One row of real_A_summary.csv (mean, ci_lo, ci_hi, n_clusters)."""
    r = s[(s.model == model) & (s.sd_method == sd) & (s.len_frac == len_frac) & (s.amp == amp)
          & (s.k == k) & (s.metric == metric)]
    return r.iloc[0]


def ci(r):
    return f"{f2(r['mean'])} [{f2(r['ci_lo'])}; {f2(r['ci_hi'])}]"


def real_rows():
    """Rows of the pilot table: synthetic (P = 24) | real σ std | class synthetic → real | real σ mad."""
    s, v, _, _, syn = real_tables()
    label = dict(NAMES)
    rows = []
    for m in REAL_ORDER:
        cls = (f"{CLASS_RO[v['std'].loc[m, 'synthetic']]} → {CLASS_RO[v['std'].loc[m, 'real']]}"
               if m in v["std"].index else "— (raportat)")
        rows.append([label[m], ci(syn.loc[m]), ci(real_echo(s, m)), cls, ci(real_echo(s, m, "mad"))])
    return rows


def real_texts():
    """The pilot paragraphs whose numbers come from the CSVs."""
    s, v, g, gate, _ = real_tables()
    n_cl = int(real_echo(s, "tirex")["n_clusters"])
    cnt = lambda sd, col: int(v[sd][col].sum())
    D = lambda sd: f"{f2(g.loc[sd, 'D'])} [{f2(g.loc[sd, 'ci_lo'])}; {f2(g.loc[sd, 'ci_hi'])}]"
    contra = v["mad"][v["mad"]["contradicts"]].index
    label = dict(NAMES)
    mae = s[s.metric == "mae_clean"].set_index("model")["mean"]
    ratio = (mae / mae["seasonal_naive"])[[m for m in REAL_ORDER]]
    bb = [real_echo(s, "chronos_bolt_base", amp=a)["mean"] for a in (3, 5)]
    tf = [real_echo(s, "timesfm_2p5", amp=a)["mean"] for a in (3, 5)]
    p1, p2 = real_echo(s, "context_parrot"), real_echo(s, "context_parrot", k=2)
    c1 = real_echo(s, "context_parrot", metric="control")
    intro = ("Întrebarea: ecoul măsurat pe date sintetice apare și pe o serie reală? Date: consumul orar "
             "de electricitate din rețea (SMARD, seria 410, Bundesnetzagentur, CC BY 4.0) pentru Germania și "
             "cele 4 zone ale operatorilor de transport, ianuarie–noiembrie 2026. Am ales 100 de ferestre "
             "(8 zile de context, prognoză pe ziua următoare, P = 24), câte 2 pe regiune și lună, fără "
             "sărbători, zile cu schimbarea orei și valori extreme. Fereastra reală e geamăna curată; "
             "anomalia se injectează în ea. Intervalele de încredere sunt bootstrap pe săptămâni ISO "
             f"({n_cl} de clustere), pentru că regiunile se suprapun (Germania e suma zonelor). Designul și "
             "regula de decizie au fost fixate înainte de rulare (docs/REAL_design.md, cu un amendament "
             "scris tot înainte de rularea modelelor). Poarta de dinainte a trecut: baseline-urile dau "
             f"valorile exacte ({int(gate.ok.sum())} din {len(gate)} de verificări).")
    rule = ("Regula, pe celula burst P/2, 5σ, k = 1: fiecare model primește o clasă față de pragul 0,3 "
            "(peste sau sub dacă tot intervalul de încredere e de acea parte, altfel nedecisă). Un model "
            "contrazice dacă intervalul real e în întregime de partea opusă clasei sintetice; replică dacă "
            "media reală e de aceeași parte și nu contrazice. Pentru Bolt small (nedecis pe sintetic) "
            "contează doar să nu fie în întregime sub prag. A replică dacă niciun model nu contrazice și "
            "cel puțin 5 din 6 replică. Chronos T5 e raportat, dar nu intră în regulă.")
    verdict = (f"{cnt('std', 'replicates')} din 6 modele replică și {cnt('std', 'contradicts')} din 6 contrazic. "
               "Diferența dintre grupul mare (Bolt small, Bolt base, Moirai, Chronos-2) și cel mic (TiRex, "
               f"TimesFM) e D = {D('std')}. Ordinea grupurilor se păstrează, dar valorile se mută: Bolt base și "
               "Chronos-2 coboară spre prag (Chronos-2 devine nedecis), iar Moirai și T5 urcă.")
    mad = ("σ calculat din MAD (diferențe sezoniere) e mai mic decât abaterea standard a contextului, deci "
           f"anomaliile sunt mai mici în valoare absolută. Cu aceeași regulă: {cnt('mad', 'replicates')} din 6 "
           f"replică și {cnt('mad', 'contradicts')} din 6 contrazic ("
           + ", ".join(f"{label[m]} {ci(real_echo(s, m, 'mad'))}" for m in contra)
           + f"); D = {D('mad')}. Își schimbă clasa exact modelele de lângă prag: la Bolt base ecoul crește "
           f"cu amplitudinea ({f2(bb[0])} la 3σ, {f2(bb[1])} la 5σ), la TimesFM scade ({f2(tf[0])} la 3σ, "
           f"{f2(tf[1])} la 5σ). Verdictul A depinde deci, la aceste două modele, de mărimea absolută a "
           "anomaliei, ca și pe sintetic (5.6).")
    other = (f"Toate TSFM-urile prognozează mai bine decât seasonal naive pe aceste ferestre (MAE-ul "
             f"prognozei curate e {f2(ratio.min())}–{f2(ratio.max())} din cel al seasonal naive), deci ecoul "
             "nu vine din prognoze slabe. Context parroting nu e o referință bună aici: interogarea lui "
             "(ultimele 10 ore ale contextului) conține la k = 1 coada anomaliei, care mută potrivirea, așa "
             f"că ecoul devine diferența dintre două zile reale ({ci(p1)}, cu o abatere de {f2(c1['mean'])} și în afara "
             "ferestrei de fază). La k = 2, potrivirea alunecă spre ziua cu anomalia "
             f"({ci(p2)}).")
    ok = cnt("std", "contradicts") == 0 and cnt("std", "replicates") >= 5       # rule A, design section 7
    lead = f"Verdict (pre-înregistrat, σ std): A {'replică' if ok else 'nu replică'}. "
    return intro, rule, lead, verdict, mad, other


def real_status():
    """Section 6 row and the section 7 limitation, from the pilot CSVs: (A replicates?, row text,
    the models that change class under σ = mad)."""
    s, v, g, _, _ = real_tables()
    label = SHORT
    cnt = lambda sd, col: int(v[sd][col].sum())
    ok = cnt("std", "contradicts") == 0 and cnt("std", "replicates") >= 5       # rule A, design section 7
    flip = " și ".join(label[m] for m in v["mad"][v["mad"]["contradicts"]].index)
    D = lambda sd: f"{f2(g.loc[sd, 'D'])} [{f2(g.loc[sd, 'ci_lo'])}; {f2(g.loc[sd, 'ci_hi'])}]"
    n_win = int(real_echo(s, "tirex")["n"])
    n_cl = int(real_echo(s, "tirex")["n_clusters"])
    text = (f"Consumul din Germania ({n_win} de ferestre, {n_cl} de clustere), burst P/2, 5σ, k = 1: "
            f"{cnt('std', 'replicates')} din 6 modele replică, {cnt('std', 'contradicts')} din 6 contrazic; "
            f"D = {D('std')}. Robustețe cu σ din MAD: {cnt('mad', 'replicates')} din 6 replică, "
            f"{flip} trec de partea cealaltă a pragului.")
    return ok, text, flip


_real_ok, _status_real, _mad_flip = real_status()

doc.add_heading("5.8 Date reale: pilot pe consumul de electricitate din Germania", level=2)
_intro, _rule, _lead, _verdict, _mad, _other = real_texts()
para("Experimentul A repetă H1 pe date reale (o anomalie unică: o copiază modelele și aici?); experimentul B "
     "repetă pe scurt H4 (eveniment unic vs. tipar zilnic, cu remediile nan_mask și interp).")
para(_intro)
para(_rule)
para("Ecoul la burst P/2, 5σ, k = 1 (media și IC 95%; pe sintetic peste 100 de serii, pe real "
     "bootstrap pe clustere):")
table(["Model", "Sintetic, P = 24", "Real, σ std", "Clasa (sintetic → real)", "Real, σ MAD"], real_rows(),
      [3.6, 3.2, 3.2, 3.2, 3.2], bold_first_col=True)
para(_verdict, bold_lead=_lead)
para(_mad, bold_lead="Robustețe (raportată, nu intră în verdict). ")
figure(f"{ROOT}/figures/real/real_vs_synth.png",
       "Figura 5. Ecoul pe date reale lângă cel sintetic (P = 24), burst P/2, 5σ, k = 1, cu IC 95%: "
       "stânga σ std (verdictul), dreapta σ MAD (robustețe) (figures/real/real_vs_synth.png).", 16)
para(_other)


# ---------------------------------------------------------------- 5.9 real-data pilot, experiment B
B_NATIVE_ORDER = NAN_RULE      # chronos_bolt_small, chronos_bolt_base, chronos_2, tirex, chronos_t5_small
B_REPORTED = ("moirai_2_small", "timesfm_2p5")      # reported only: no native NaN


def real_B_tables():
    """The experiment B CSVs: summary (indexed by model, remedy), verdict, gate, explore."""
    import pandas as pd
    s = pd.read_csv(f"{REAL}/real_B_summary.csv").set_index(["model", "remedy"])
    v = pd.read_csv(f"{REAL}/real_B_verdict.csv").set_index("model")
    gate = pd.read_csv(f"{REAL}/real_B_gate.csv")
    ex = pd.read_csv(f"{REAL}/real_B_explore.csv")
    return s, v, gate, ex


def ex_val(ex, kind, model, cell):
    """One row of real_B_explore.csv."""
    return ex[(ex.kind == kind) & (ex.model == model) & (ex.cell == cell)].iloc[0]


def rng2(values):
    """'lo–hi' of a set of values, two decimals."""
    return f"{f2(min(values))}–{f2(max(values))}"


def real_B_rows_doc():
    """Rows of the B table: E8 untreated | E1 nan_mask | K nan_mask [CI] | K interp [CI] | (ii) [CI] | passes."""
    s, v, _, _ = real_B_tables()
    label = dict(NAMES)
    rows = []
    for m in B_NATIVE_ORDER + B_REPORTED:
        n, i = s.loc[(m, "nan_mask")], s.loc[(m, "interp")]
        kci = lambda r: f"{f2(r['ratio8'])} [{f2(r['ratio8_lo'])}; {f2(r['ratio8_hi'])}]"
        ok = ("da" if v.loc[m, "passes"] else "nu") if m in v.index else "— (raportat)"
        rows.append([label[m] + (" (raportat)" if m in B_REPORTED else ""), f2(s.loc[(m, "untreated"), "E8"]),
                     f2(n["E1"]), kci(n), kci(i), f"{f2(n['diff_interp'])} [{f2(n['diff_lo'])}; {f2(n['diff_hi'])}]", ok])
    return rows


def real_B_explore_rows():
    """Rows of the exploratory table: E2 untreated | E2 nan_mask | E2 med3 | E1 med3 Thursday / Friday."""
    _, _, _, ex = real_B_tables()
    label = dict(NAMES)
    e = lambda m, cell: f2(ex_val(ex, "E", m, cell)["mean"])
    d = lambda m, day: f2(ex_val(ex, "E1 med3 by origin", m, f"E1 seasonal_med3, {day}")["mean"])
    return [[label[m], e(m, "E2 untreated"), e(m, "E2 nan_mask"), e(m, "E2 seasonal_med3"),
             f"{d(m, 'Thursday')} / {d(m, 'Friday')}"] for m in B_NATIVE_ORDER + B_REPORTED]


def real_B_texts():
    """The 5.9 paragraphs (and the B part of the section 6 row), numbers from the CSVs."""
    import pandas as pd
    s, v, gate, ex = real_B_tables()
    app = v[v.applicable]
    n_app, n_pass = len(app), int(app.passes.sum())
    ok = n_app >= 3 and n_app - n_pass <= 1                         # Amendment 1, item 3
    word = "replică" if ok else ("e neconcludent" if n_app < 3 else "nu replică")
    k_nan = [s.loc[(m, "nan_mask"), "ratio8"] for m in B_NATIVE_ORDER]
    k_int = [s.loc[(m, "interp"), "ratio8"] for m in B_NATIVE_ORDER]
    base = pd.read_csv(f"{REAL}/real_B_summary.csv")
    naive_interp = base[(base.model == "seasonal_naive") & (base.remedy == "interp")].iloc[0]
    tf = s.loc[("timesfm_2p5", "nan_mask")]
    mo = s.loc[("moirai_2_small", "nan_mask")]
    ev = lambda m, cell: ex_val(ex, "E", m, cell)["mean"]
    intro = ("Aceleași 100 de ferestre. Același burst (P/2, 5σ, orele 05–16) apare în ultimele m zile ale "
             "contextului: m = 1 (eveniment unic) sau m = 8 (în fiecare zi, deci un tipar). Remedierea se aplică "
             "doar pe ultima apariție (ziua −1), ca o alarmă falsă a unui detector la m = 8: fără remediere "
             "(untreated), NaN (nan_mask) sau o linie dreaptă între capete (interp). Designul și regula au fost "
             "fixate înainte de rulare (docs/REAL_design.md, secțiunea 8, amendamentele 1 și 2). Poarta de dinainte "
             "a trecut: baseline-urile dau valorile așteptate, iar la m = 1 fără remediere rezultatele coincid "
             f"fereastră cu fereastră cu experimentul A ({int(gate.ok.sum())} din {len(gate)} de verificări).")
    rule = ("Regula: intră modelele cu NaN nativ (Bolt small, Bolt base, Chronos-2, TiRex, T5) care urmează "
            "tiparul fără remediere (E8 ≥ 0,5). Pentru fiecare: (i) K, limita de jos a raportului "
            "E8(nan_mask) / E8(untreated) e cel puțin 0,8; (ii) raportul cu nan_mask e mai mare decât cel cu "
            "interp (limita de jos a diferenței peste 0). Intervalele sunt bootstrap pereche pe săptămâni ISO. "
            "B replică dacă pică cel mult un model aplicabil și e neconcludent dacă sunt mai puțin de 3 aplicabile.")
    verdict = (f"{n_app} din 5 modele cu NaN nativ sunt aplicabile și {n_pass} din {n_app} trec (i) și (ii): "
               f"raportul K e {rng2(k_nan)} cu nan_mask și între {f2(min(k_int))} și {f2(max(k_int))} cu interp.")
    lead = f"Verdict (pre-înregistrat): B {word}. "
    amend = ("Fixat înainte de rularea modelelor (amendamentul 2): pe consumul real, interp taie și profilul "
             "zilnic normal, pentru că linia dreaptă dintre orele 04 și 17 elimină cocoașa de zi (seasonal naive "
             f"dă {f2(naive_interp['E1'])} cu interp la m = 1 și {f2(naive_interp['E8'])} la m = 8). Condiția (ii) "
             "favorizează deci nan_mask și din acest motiv, nu doar pentru că NaN îi spune modelului că valoarea lipsește.")
    reported = ("Moirai și TimesFM sunt raportate, fără rol în verdict, pentru că nu primesc golul ca NaN. TimesFM "
                "(biblioteca timesfm) înlocuiește intern NaN cu o interpolare liniară, deci nan_mask dă exact "
                f"rezultatul lui interp (diferență {f2(tf['diff_interp'])}; raport {f2(tf['ratio8'])}). La Moirai, "
                "biblioteca uni2ts umple NaN cu media cauzală (media valorilor dinainte, ca la pre-antrenare) și "
                "îi dă modelului și masca valorilor observate. Raportul de "
                f"{f2(mo['ratio8'])} e deci al lui Moirai cu umplerea din uni2ts, nu poate fi atribuit separat "
                "umplerii sau modelului.")
    limit = ("Remediile bazate pe NaN au funcționat aici doar la modelele care primesc NaN nativ. "
             "Pentru celelalte două, brațul explorator arată că umplerea cu mediana celor 3 zile anterioare "
             f"(seasonal_med3) șterge ecoul unei anomalii unice (E1: Moirai {f2(ev('moirai_2_small', 'E1 seasonal_med3'))}, "
             f"TimesFM {f2(ev('timesfm_2p5', 'E1 seasonal_med3'))}; E2: {f2(ev('moirai_2_small', 'E2 seasonal_med3'))} / "
             f"{f2(ev('timesfm_2p5', 'E2 seasonal_med3'))}), dar fără un test K real (la m = 8 mediana e chiar "
             "anomalia) și fără un cost al alarmelor false măsurat pe date reale.")
    nat = list(B_NATIVE_ORDER)
    allm = nat + list(B_REPORTED)
    thu = [ex_val(ex, "E1 med3 by origin", m, "E1 seasonal_med3, Thursday")["mean"] for m in allm]
    fri = [ex_val(ex, "E1 med3 by origin", m, "E1 seasonal_med3, Friday")["mean"] for m in allm]
    explore = ("La m = 2 (anomalia ieri și alaltăieri, doar ziua −1 remediată), fără remediere modelele copiază "
               f"{rng2([ev(m, 'E2 untreated') for m in allm])}. Cu nan_mask, ecoul scade la "
               f"{rng2([ev(m, 'E2 nan_mask') for m in nat])} la modelele cu NaN nativ, iar cu med3 la "
               f"{rng2([ev(m, 'E2 seasonal_med3') for m in allm])} la toate cele 7. Med3 la m = 1: la originile de joi, "
               "zilele −2…−4 includ o duminică, iar E1 e între "
               f"{f2(min(thu))} și {f2(max(thu))} la toate modelele, față de {f2(min(fri))} și {f2(max(fri))} "
               "la originile de vineri. Rezultat descriptiv, fără regulă de decizie.")
    status = (f"B (evenimente recurente): {n_app} din 5 modele cu NaN nativ aplicabile, {n_pass} din {n_app} trec; "
              f"raportul K e {rng2(k_nan)} cu nan_mask și între {f2(min(k_int))} și {f2(max(k_int))} cu interp.")
    return ok, word, intro, rule, lead, verdict, amend, reported, limit, explore, status


(_B_ok, _B_word, _B_intro, _B_rule, _B_lead, _B_verdict, _B_amend, _B_reported, _B_limit, _B_explore,
 _status_B) = real_B_texts()
doc.add_heading("5.9 Date reale: evenimente unice vs. recurente (experimentul B)", level=2)
para(_B_intro)
para(_B_rule)
para("Raportul K (E8 cu remediere / E8 fără remediere) și condiția (ii), cu IC 95%:")
table(["Model", "E8 fără remediere", "E1 cu nan_mask", "K cu nan_mask", "K cu interp", "(ii) nan_mask − interp",
       "Trece"], real_B_rows_doc(), [3.0, 1.5, 1.5, 2.8, 2.8, 2.8, 1.6], bold_first_col=True)
para(_B_verdict, bold_lead=_B_lead)
para(_B_amend)
para(_B_reported)
para(_B_limit)
figure(f"{ROOT}/figures/real/real_B.png",
       "Figura 6. Raportul K pe model, nan_mask lângă interp, cu IC 95% și linia 0,8; jos, modelele raportate "
       "(figures/real/real_B.png).", 15)
para("E2 = ecoul la m = 2; E1 cu med3 separat pe ziua originii:", bold_lead="Explorator, nu intră în verdict "
     "(amendamentul 2). ")
table(["Model", "E2 fără remediere", "E2 nan_mask", "E2 med3", "E1 med3, joi / vineri"], real_B_explore_rows(),
      [3.6, 2.6, 2.4, 2.4, 3.6], bold_first_col=True)
para(_B_explore)

# ---------------------------------------------------------------- 5
doc.add_heading("6. Stadiul ipotezelor", level=1)
table(["", "Stadiu", "Pe scurt"],
      [["H1", "îndeplinită în două familii (Chronos-Bolt, Moirai 2.0)",
        "La burst P/2, 5σ (P = 24 / 48): Bolt base 0,52 / 0,42, Bolt small 0,30 / 0,54 "
        "(la P = 24 exact la prag), Moirai 0,44 / 0,26 (peste prag doar la P = 24); Chronos-2 "
        "0,44 / 0,01. Chronos T5 (0,24 / 0,05), TimesFM și TiRex rămân sub 0,3."],
       ["H2", "susținută (diferențe între familii); parroting nesusținut",
        "Bolt copiază faza, cu un ecou moderat pe majoritatea seriilor (doar 16% peste 0,5); Chronos-2 e bimodal și depinde de perioadă; "
        "Moirai și T5 sunt și ele bimodale; TimesFM și TiRex sunt robuste. Verificarea directă nu leagă "
        "bimodalitatea de context parroting: seriile copiate de model nu sunt cele copiate de parroting "
        "(Spearman în mare parte ≈ 0)."],
       ["H3", "îndeplinită unde există ecou",
        "Masca NaN (nan_mask) reduce ecoul cu 97–99%, masca parțială (nan_mask_center50) cu "
        "71–88%, umplerea cu perioada anterioară (seasonal) ~100% (pe sintetic); la fel la Chronos T5. NaN e mai bun decât interpolarea, dar o alarmă falsă "
        "e scumpă pentru TimesFM și Moirai."],
       ["H4", "testată; nan_mask păstrează tiparul (regula pre-înregistrată)",
        "Fără remediere, toate modelele urmează tiparul recurent (E8 ≈ 1). nan_mask filtrează evenimentul "
        "unic peste tot și păstrează tiparul la modelele cu NaN nativ (raport 0,92–1,00); K pică în 4 din 14 "
        "celule, toate la modelele care umplu golul intern (TimesFM, Moirai). seasonal_med3 trece prin "
        "construcție pe sintetic. Exploratoriu: aceeași pierdere apare la orice model dacă golul e umplut "
        "cu o linie dreaptă."],
       ["Pilot", f"A {'replică' if _real_ok else 'nu replică'}, B {_B_word} pe date reale (reguli pre-înregistrate)",
        _status_real + " " + _status_B]],
      [1.2, 4.2, 11.0], bold_first_col=True)

# ---------------------------------------------------------------- 6
doc.add_heading("7. Limitări", level=1)
bullet("Pe sintetic, o singură formă sezonieră și un singur nivel de zgomot. Pe date reale, un singur set "
       "(consumul de electricitate din Germania) și verdictul pe o singură configurație (burst P/2, 5σ, "
       "k = 1); clasa față de pragul 0,3 depinde de alegerea lui σ: cu σ din MAD, "
       f"{_mad_flip} trec de partea cealaltă a pragului (5.8).")
bullet("Context fix (8 perioade) și o singură origine de prognoză per serie.")
bullet("Pentru anomaliile de lungime P nu există control în afara ferestrei.")
bullet("H4: detectorul simulat marchează mereu ultima apariție, iar seasonal_med3 trece testul "
       "tiparului prin construcție pe date sintetice; pe date reale, perioadele dinaintea unui "
       "eveniment unic pot fi și ele perturbate.")
bullet(plaus_reported_text())
bullet("Moirai rulează într-un mediu separat, cu versiuni de pachete netestate de autori; "
       "verificările de dinainte de grilă au trecut (eroare sub seasonal naive, cuantile "
       "ordonate, rezultat determinist).")
bullet("Chronos T5 este stocastic (20 de eșantioane): media ecoului variază cu cel mult ±0,01 între "
       "seed-uri (P = 24; ±0,001 la P = 48), iar o serie individuală cu ~0,03.")

# ---------------------------------------------------------------- 7
def p24_48_text():
    """8: the P = 24 / P = 48 difference, H1 cell of summary2_ci.csv (burst P/2, 5σ, k = 1). The wording needs:
    Chronos-2 and T5 below 0.1 at P = 48 ("aproape deloc") and lower than at P = 24; Moirai lower at P = 48 but
    not below 0.1 ("doar scade"); Bolt small higher at P = 48 ("crește"). Chronos-2: patches of 16 steps
    (input_patch_size in its config), so a day at P = 48 is exactly 3 patches."""
    s = read_csvs("summary2_ci")
    s = s[(s.cfg == "burst_0.5") & (s.amp == 5) & (s.k == 1) & (s.metric == "echo")].set_index(["model", "period"])["mean"]
    e = {m: (s[m, 24], s[m, 48]) for m in ("chronos_2", "chronos_t5_small", "moirai_2_small", "chronos_bolt_small")}
    for m in ("chronos_2", "chronos_t5_small"):
        assert e[m][1] < 0.1 < e[m][0], f"{m}: {e[m]}, 'aproape deloc la P = 48' needs new wording"
    assert 0.1 <= e["moirai_2_small"][1] < e["moirai_2_small"][0], f"Moirai {e['moirai_2_small']}: 'doar scade'"
    assert e["chronos_bolt_small"][1] > e["chronos_bolt_small"][0], f"Bolt small {e['chronos_bolt_small']}: 'crește'"
    arrow = lambda m: f"{f2(e[m][0])} → {f2(e[m][1])}"
    return (f"Chronos-2 și T5 copiază anomalia la P = 24, dar aproape deloc la P = 48 (Chronos-2: {arrow('chronos_2')}; "
            f"T5: {arrow('chronos_t5_small')}). La Moirai ecoul doar scade ({arrow('moirai_2_small')}), iar la Bolt "
            f"small crește ({arrow('chronos_bolt_small')}), deci efectul depinde de model, nu doar de perioadă. De "
            "investigat de ce: alinierea perioadei cu patch-urile (la P = 48 o zi are exact 3 patch-uri de 16), "
            "scalarea intrării sau modul în care modelul recunoaște perioada.")


doc.add_heading("8. Pași următori", level=1)
bullet("pilotul (anomalii injectate în consumul orar de electricitate din Germania, nevăzut de "
       "modele la antrenare) e făcut: experimentul A (5.8) și experimentul B (5.9). Rămân alte regiuni "
       "sau țări (partea fără suprapunere din GIFT-Eval sau date publicate după antrenarea modelelor) și "
       "seturile cu anomalii etichetate (UCR / TSB-AD).", "Date reale: ")
bullet("NaN, umplere sezonieră, curățare robustă clasică (tsclean) și „sanitizer”-ul din lucrarea "
       "ICLR 2027, evaluate pe trei axe: ecoul eliminat, tiparele păstrate, costul unei alarme false.",
       "Compararea remediilor: ")
bullet(p24_48_text(), "Diferența P = 24 / P = 48: ")
bullet("explicarea mecanismului (scalarea intrării, capetele de atenție care copiază) și "
       "testarea unui remediu pe date live, în TS-Arena.", "După POC: ")

doc.add_heading("Reproducere", level=2)
para("Cod: pachetul echo/ (punct de intrare echo_poc.py); comenzile sunt în docs/COMMANDS.md, "
     "jurnalul pașilor în docs/LOG.md, versiunile și licențele în docs/MODELS.md. Exemple: "
     "python echo_poc.py grid2 --tsfm --n 100 (grila, GPU) și "
     "python echo_poc.py main2 (figurile, fără GPU); python echo_poc.py rebuild reface fără GPU "
     "figurile, sumarele, acest document și verificările. Figurile sunt etichetate în engleză.",
     size=10, color=MUTED)



def save_fixed(doc, out, date):
    """Save the docx so that the same content and the same --date give the same bytes: created / modified
    in docProps/core.xml and the time stamps of the zip entries = date, 00:00 (UTC); entries in the same
    order, deflated, with fixed attributes."""
    import io
    import zipfile
    stamp = datetime.datetime(date.year, date.month, date.day, tzinfo=datetime.timezone.utc)
    doc.core_properties.created = doc.core_properties.modified = stamp
    buf = io.BytesIO()
    doc.save(buf)
    with zipfile.ZipFile(buf) as src, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            info = zipfile.ZipInfo(item.filename, date_time=(date.year, date.month, date.day, 0, 0, 0))
            info.compress_type, info.create_system, info.external_attr = zipfile.ZIP_DEFLATED, 0, 0o600 << 16
            dst.writestr(info, src.read(item.filename))


save_fixed(doc, OUT, _args.date)
print("saved", OUT)
