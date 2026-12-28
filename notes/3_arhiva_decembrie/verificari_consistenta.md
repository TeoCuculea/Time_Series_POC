# Consistența materialelor cu docx-ul

Comparația s-a făcut între docx (versiunea din 6 dec. 2026), notițele din poze (`00_notite_poze.md`) și conspect (`01_conspect.md`). Lista doar semnalează; **nu s-a corectat nimic în docx**. Coloana „Gravitate”:
- **mică**: formulare sau nuanță;
- **medie**: poate induce în eroare la prezentare;
- **mare**: contradicție de fond.

Rezultatul pe scurt: **nicio contradicție mare.** Notițele tale sunt corecte în fond. Diferențele țin de nuanțe și de câteva lucruri din docx pe care e bine să știi să le explici.

---

## A. Notițele tale față de docx sau cod

| # | Unde (notițe) | Ce scrie | Ce spune docx-ul / realitatea | Gravitate |
|---|---|---|---|---|
| A1 | poza 1, tokenizare | „pe intervale (Chronos): împarți la media seriei, 4096 de sertare” | E adevărat doar pentru **Chronos T5** (originalul). Chronos-Bolt și Chronos-2 folosesc **patch-uri**, ca TimesFM și Moirai (docx 4.3: Bolt e „prognoză directă de cuantile”; 5.3: „patch-uri, 16 pași la Chronos”). Iar scalarea e la media valorilor **absolute** din context, nu la media seriei. | medie |
| A2 | poza 2, metrici | „CRPS: ca MASE, dar pentru prognoze probabilistice” | CRPS e un scor pentru **toată distribuția** prognozată, nu o eroare scalată la seasonal naive. Există variante scalate, dar definiția de bază nu e „MASE probabilistic”. Docx-ul nu folosește CRPS. | mică |
| A3 | poza 14, masking | „NaN elimină 95–100% din ecou” | Docx 5.5 / 6: **97–99%** la Bolt, Chronos-2 și T5. La Moirai reducerea e **106% / 139%** (prognoza coboară sub cea curată). La TimesFM și TiRex nu se raportează, pentru că nu există ecou. | mică |
| A4 | poza 13, bootstrap | „reeșantionare 100 valori” | Docx 4.2: **5000 de reeșantionări** ale celor **100 de serii**. 100 e numărul de serii dintr-o reeșantionare, nu numărul de reeșantionări. | mică |
| A5 | pozele 3–4, Zhang & Gilpin | „Chronos folosește context parroting” | E rezultatul lor pe **sisteme haotice**. La noi, ipoteza că parroting-ul explică ecoul/bimodalitatea **nu e susținută** (docx 5.2, 6: Spearman în mare parte ≈ 0). Nu e o contradicție, ci contexte diferite; e bine să o spui explicit la prezentare. | medie |
| A6 | poza 5, anomalie | „modelul ține minte perturbarea și o reproduce ca și cum ar face parte din atractor” | E o intuiție bună, dar docx-ul arată că modelele **disting** unicul de recurent (5.7): toate urmează tiparul la m = 8, dar la m = 1 ecoul e mult mai mic. Formularea din notițe e prea generală. | mică |
| A7 | poza 14, plauzibilitate | „anomalia mutată în 8 puncte ale ciclului” | Docx 5.6 nu spune câte poziții. Cifra 8 vine din cod sau design; e corectă, dar nu e în docx. | mică |
| A8 | poza 17, MAD | „MAD măsoară cât diferă o zi de ziua precedentă la aceeași oră” | E corect pentru varianta din pilot: MAD pe diferențe sezoniere (docx 5.8). Dar MAD în general e mediana abaterilor absolute de la mediană. | mică |
| A9 | poza 15 | „Momentul prognozei: ultimele 2 perioade din 8” | Se referă la **figura explicativă**, care arată doar ultimele 2 perioade. Modelul primește toate cele 8 (docx 4.1). | mică |
| A10 | poza 16, teza în 3 pași | „1. ecoul există; 2. se poate repara cu NaN; 3. repararea nu strică ce e real” | Consecventă cu docx-ul. O precizare la punctul 2: NaN repară bine **doar la modelele care primesc NaN nativ** (docx 5.7, 5.9). | mică |

---

## B. Lucruri din docx pe care e bine să le poți explica (nu sunt greșeli, dar pot ridica întrebări)

| # | Unde în docx | Ce poate părea ciudat | Cum îl explici | Gravitate |
|---|---|---|---|---|
| B1 | 3 (H1) | Criteriul spune „cel puțin 2 din **5** TSFM”, dar acum sunt **7** modele. | Criteriul a fost fixat când erau 5 modele (pre-înregistrare). T5 și Moirai s-au adăugat după; criteriul nu s-a schimbat. | medie |
| B2 | 5.5 și 5.7 față de 5.9 | 5.5 spune „Moirai umple prost un segment lipsă”, iar 5.7 „Moirai (media cauzală)”. Asta atribuie efectul **modelului**. 5.9 e mai precis: biblioteca **uni2ts** umple NaN cu media cauzală și transmite masca, iar efectul nu se poate atribui separat. | La prezentare folosește formularea din 5.9. Eventual, de aliniat și 5.5 / 5.7 la ea (decizia ta). | medie |
| B3 | 5.8 față de 5.9 | La A, T5 e „raportat, nu intră în regulă”; la B, T5 **intră** în regulă. | La B intră modelele cu NaN nativ, iar T5 e unul dintre ele. Ambele reguli sunt pre-înregistrate în `REAL_design.md` (secțiunile 7 și 8). Motivul pentru A, din `REAL_design.md` §7: T5 eșantionează, iar pe sintetic ecoul lui depindea de distanța față de origine (exploratoriu), deci clasa lui sintetică nu era o referință stabilă. Docx-ul nu spune motivul. | mică |
| B4 | 6 (H2) | „doar 16% peste 0,5” la Bolt apare doar în tabelul din 6, nu și în 5.2. | Cifra e verificată automat de `check_doc_numbers`, dar nu e comentată în secțiunea de rezultate. Fii pregătit să spui ce înseamnă: frac_high la Bolt. | mică |
| B5 | 6 (H3) | „97–99%” omite Moirai (106% / 139%). | În 6 se dau intervalele pentru modelele cu NaN nativ. Moirai e explicat separat în 5.5. | mică |
| B6 | 5.2 | Bolt small la P = 24: 0,30 [0,26; 0,33], „exact la prag”. | Media e la prag, dar intervalul îl traversează. De aceea Bolt small e „nedecis” în regula A (5.8). | mică |
| B7 | 5.7 | Pragul de 0,5 pentru E2 vine din regula B, nu e fixat dinainte pentru H4. | E scris explicit în docx („pragul «urmează tiparul» din regula B”). Numărătoarea 13 din 14 e descriptivă. | mică |
| B8 | 3 | „Pragul de 0,3 e o convenție fixată înainte de prima rulare” | Dovada care se poate cita e tabul „Runda 2 — reevaluare” din documentul de proiect (H1 și GO/NO-GO pe 22 nov.), nu istoricul git. | mică |
| B9 | Reproducere | Comenzile `--grid2 --tsfm --n 100` și `--main2` | **Rezolvat:** refactorizarea CLI e terminată; forma nouă (subcomenzi, de ex. `python echo_poc.py grid2`) e în `docs/COMMANDS.md`, flag-urile vechi rămân alias-uri. | — |
| B10 | 7 | „Plauzibilitatea a fost rulată doar pe 5 modele” | **Rezolvat (9 dec.):** T5 și Moirai au fost rulate, raportate separat (nu intră în verdict); niciunul nu îndeplinește regula. Limitarea din docx a fost înlocuită cu această propoziție, generată din `plaus_rule.csv`. | — |

---

## C. Conspectul față de docx

Conspectul a fost scris din docx, iar toate cifrele de rezultat au secțiunea alături. Adaosuri care **nu** sunt în docx (explicații, nu rezultate):
- explicația de ce împărțim la medie, nu la vârf (conspect §3; din notițe și cod);
- formula poziției, start = C − k·P + offset (din cod și notițe);
- motivația pentru Hann și pentru amplitudinea în σ (§2);
- legătura cu TS-Arena (sursa SMARD) în §7 (din jurnal, nu din docx);
- „esența pentru propunere” din §8 (o sinteză, nu un rezultat).

Nicio cifră din conspect nu contrazice docx-ul.
