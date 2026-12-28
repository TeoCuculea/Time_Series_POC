# Prezentarea POC, versiunea 4 (7 minute)

Fișierul: `POC_ecoul_anomaliilor_7min_v4.pptx` (9 slide-uri + 6 de rezervă). Textul de spus e același cu notițele din PowerPoint (View → Notes). E scris pornind de la textul tău (`prezentare_poc.txt`), cu exprimarea strânsă și cifrele verificate.

## 1. Cronometrul

| # | Slide | Timp | Cumulat | Cifra de reținut |
|---|---|---|---|---|
| 1 | Titlul și întrebarea | 0:20 | 0:20 | — |
| 2 | După un incident, prognoza de mâine îl poate repeta | 0:50 | 1:10 | Bolt 34% vs TiRex 2% (date reale) |
| 3 | Ecoul și cum îl măsor | 1:00 | 2:10 | 1 = copie, 0 = nicio urmă; naive 1, media 1/8, mediana ≈ 0 |
| 4 | Cele 7 modele, toate zero-shot | 0:25 | 2:35 | 7 modele, 5 cu NaN nativ |
| 5 | Modelele diferă: unele repetă, altele filtrează (H1, H2) | 0:50 | 3:25 | 0,52 / 0,44 / 0,11 / 0,02; H1: 2 din 5 ≥ 0,3 |
| 6 | Demonstrație: o serie, trei rulări | 1:00 | 4:25 | 0,47 → 0,01 → 0,99 vs 0,55 |
| 7 | Remediul: NaN merge doar dacă modelul îl înțelege (H3, H4) | 0:50 | 5:15 | 97–99%; F 14/14 (7 modele × 2 perioade); K pică în 4 |
| 8 | Se replică pe date reale, iar remediul are un preț | 1:00 | 6:15 | 100 ferestre, 35 săptămâni; 6 din 6; 0,92–0,99; NaN +1–7% / +31–121%; mediana +5–11% |
| 9 | Pași următori (contribuția și limita) | 0:40 | 6:55 | ecou 0,02–0,52; detector simulat |

**Total: 6:55.** Cu pauze, realist 7:00–7:15. Dacă depășești, scurtează slide-ul 3 (spune doar formula și verificarea) și slide-ul 5 (sari peste treapta de nivel).

## 2. Ce spui pe fiecare slide

**Slide 1 — Titlul și întrebarea (0:20).** Bună seara, sunt Cuculea Teodor. În POC am studiat ce se întâmplă cu o anomalie după ce s-a terminat, dar e încă în contextul unui foundation model pentru serii de timp. Întrebarea are trei părți: cât din anomalie reapare în prognoză (ecoul), cum o elimin fără să pierd tiparele reale (remediul) și cât costă remedierea când detectorul greșește (prețul).

**Slide 2 — După un incident, prognoza de mâine îl poate repeta (0:50).** Pe scurt: după un incident, prognoza de mâine îl poate repeta. Un exemplu pe date reale: consumul orar de electricitate din Germania, din 2026, de pe SMARD. Iau o fereastră reală și adaug eu o anomalie de tip burst, de 5 abateri standard (cu roșu în figură). Am și varianta fără anomalie, deci văd exact ce se schimbă în prognoză. Chronos-Bolt repetă cam o treime din anomalie a doua zi, la aceeași oră; TiRex aproape nu reacționează. De ce contează: un sistem de monitorizare, de exemplu în Grafana, dă alarmă când valoarea reală iese din intervalul prognozei. Dacă prognoza «așteaptă» incidentul, un incident real care se repetă trece neobservat, iar o zi normală poate părea anormală.

**Slide 3 — Ecoul și cum îl măsor (1:00).** Înainte de datele reale am lucrat pe 100 de serii sintetice: o sinusoidă cu o armonică și puțin zgomot. Fiecare serie are doi gemeni: unul curat și unul cu anomalia adăugată în ultima perioadă a contextului de 8 perioade. În figură, linia verticală e momentul prognozei, iar zona hașurată e fereastra de fază: locul unde ar reapărea anomalia, o perioadă mai târziu. Ecoul e media, pe fereastra asta, a diferenței dintre prognoza cu anomalie și cea fără, împărțită la mărimea medie a anomaliei: media copiată supra media adăugată. 1 înseamnă copie perfectă, 0 nicio urmă. Am verificat metrica pe metode clasice cu răspuns cunoscut: seasonal naive, care copiază ziua de ieri, dă 1; media pe 8 zile dă 1/8; mediana dă aproape 0. Ce aduc nou: arăt unde reapare anomalia în prognoză, nu doar cât crește eroarea; separ anomalia unică de cea care se repetă zilnic, adică de un tipar; și măsor cât costă remediul pe fiecare model când detectorul greșește.

**Slide 4 — Cele 7 modele, toate zero-shot (0:25).** Am testat 7 foundation models, toate zero-shot, adică fără antrenare pe datele mele: patru de la Amazon din familia Chronos, Moirai de la Salesforce, TimesFM de la Google și TiRex de la NX-AI, singurul recurent. Diferența care va conta la remediu e ultima coloană: cum tratează valorile lipsă.

**Slide 5 — Modelele diferă: unele repetă, altele filtrează (H1, H2) (0:50).** Modelele diferă mult. Am variat perioada (24 sau 48 de pași), amplitudinea (3, 5 și 10 abateri standard) și durata anomaliei: un sfert, jumătate sau o perioadă întreagă, plus o treaptă de nivel. În chenar e cazul principal: Bolt base copiază 0,52, Moirai 0,44, TimesFM 0,11, TiRex 0,02. La Bolt și Moirai ecoul crește cu durata anomaliei; modelele noi filtrează mai mult anomaliile mari. Prima ipoteză cerea ecou de cel puțin 0,3 la cel puțin 2 din 5 modele: e îndeplinită. Treapta de nivel, o zi întreagă mutată, e copiată de toate: acolo modelul urmărește un nivel nou, nu repetă o anomalie.

**Slide 6 — Demonstrație: o serie, trei rulări (1:00).** Demonstrația, pe o singură serie. 1) O anomalie unică, fără remediu: Bolt o repetă, ecou 0,47. 2) Aceeași anomalie, ascunsă cu NaN: NaN îi spune modelului «nu știu ce a fost aici», iar ecoul dispare: 0,01. 3) Acum anomalia apare în fiecare zi, deci e un tipar real, iar eu ascund doar ultima apariție, ca un detector care greșește. Asta răspunde cerinței dumneavoastră: modelul să nu repete anomalia, dar să nu piardă tiparele. Bolt păstrează tiparul: 0,99. TimesFM nu acceptă NaN nativ: umple golul intern cu o linie dreaptă, care taie clopotul anomaliei, așa că păstrează doar cam jumătate: 0,55. Asta am descoperit experimental; nu scrie în documentația modelului.

**Slide 7 — Remediul: NaN merge doar dacă modelul îl înțelege (H3, H4) (0:50).** Ce ați văzut pe o serie ține pe 100 de serii și la toate modelele. Figura arată ecoul în funcție de câte ori apare anomalia: fără remediu, cu NaN și, explorator, cu mediana ultimelor 3 zile. Am fixat dinainte două teste. F: evenimentul unic e șters, adică ecoul cu remediu e practic 0. K: tiparul e păstrat cel puțin 80%. NaN șterge 97–99% din ecoul unic, deci F trece în toate cele 14 cazuri: 7 modele, fiecare la perioada 24 și 48. K pică în 4 din 14: TimesFM și Moirai, la ambele perioade. TimesFM umple golul cu o linie dreaptă, iar la Moirai biblioteca îl umple cu media valorilor anterioare.

**Slide 8 — Se replică pe date reale, iar remediul are un preț (1:00).** Exemplul de la început era o fereastră din cele 100: 5 regiuni, câte 2 zile în fiecare din cele 10 luni. Ferestrele cad în 35 de săptămâni diferite, iar intervalele de încredere le grupează pe săptămâni, pentru că regiunile din aceeași săptămână se mișcă împreună. Acum, pe toate, pe consumul real din 2026, nevăzut de modele, cu regulile fixate dinainte. Ecoul se replică la toate cele 6 modele din regulă (T5 e raportat separat). Remediul se replică la toate cele 5 modele care înțeleg NaN: tiparul păstrat 92–99%. Apoi prețul, explorator: aplic remediul degeaba pe o zi normală, ca o alarmă falsă, și compar eroarea prognozei cu și fără el. Cu NaN, eroarea crește cu 1–7% la Bolt, Chronos-2 și T5, dar cu 31–121% la TiRex, TimesFM și Moirai. Mediana pe 3 zile costă 5–11% la toate. Deci remediul se alege după model.

**Slide 9 — Pași următori (contribuția și limita) (0:40).** Pe scurt, contribuția mea: o măsură a ecoului cu gemeni contrafactuali, care arată unde reapare anomalia, nu doar cât crește eroarea. Modelele diferă mult (ecou 0,02–0,52), dar toate deosebesc evenimentul unic de tipar. NaN șterge ecoul și păstrează tiparul doar la modelele care înțeleg NaN nativ, iar remedierea are un preț care depinde de model. Limita principală: am simulat detectorul. De aceea pasul următor e pragul de precizie al detectorului de la care remediul merită, apoi un detector real și un al doilea domeniu, monitorizarea serviciilor.

### Rezerve (doar dacă te întreabă)

- **Slide 10 — Ce e nou față de lucrările recente.** Notă pentru tine: formularea e după rezumatele lucrărilor; verific-o după citirea integrală. În 20 de secunde: lucrările recente arată că un context corupt strică prognoza și propun cum să-l curețe. Eu măsor dacă anomalia reapare la aceeași oră a ciclului următor, dacă remediul o șterge fără să șteargă un tipar real și cât costă remediul când detectorul greșește. Răspunsul depinde de model.
- **Slide 11 — Pragul de 0,3 și alegerea lui σ.** Am verificat și pragurile 0,2 și 0,4 (explorator): cu σ std, verdictul pe clase ține la 0,2 și 0,3, dar nu la 0,4 (Bolt base contrazice); cu MAD nu ține la niciun prag. D rămâne pozitiv peste tot: 0,29 cu std, 0,20 cu MAD. σ std e varianta fixată dinainte; MAD e verificarea de robustețe, raportată alături.
- **Slide 12 — Copiere de fază, nu inerție.** Dacă ar fi inerție (persistență), efectul ar sta lipit de începutul orizontului și s-ar micșora cu distanța. În schimb, curba se mută cu fereastra de fază. Figura completă, cu toate modelele, e în docx (persist_dh).
- **Slide 13 — Cât costă o alarmă falsă pe date reale.** Mediana pe 3 zile e cea mai ieftină la alarmă falsă, dar nu știm încă dacă păstrează un tipar abia început (B2). TiRex acceptă NaN, dar costă 31%; pentru TiRex, care aproape nu are ecou, cel mai bun remediu e niciunul. Panoul din dreapta: intervalul 10–90% e zona în care modelul crede că va cădea valoarea; în monitorizare alarma pornește când valoarea iese din interval, deci un interval mai lat înseamnă incidente reale ratate. La Moirai cu NaN, după o alarmă falsă, intervalul se lărgește cu 166%.
- **Slide 14 — Plauzibilitatea nu contează, mărimea da.** Ipoteza era că modelele copiază doar anomaliile plauzibile, adică cele care rămân în intervalul normal al seriei. Am pus aceeași anomalie în vale, pe pantă și la vârf și am crescut amplitudinea. Curbele aproape se suprapun: nu contează unde e anomalia, ci cât de mare e. Seriile unde anomalia «în interval» ar fi sub 0,5σ sunt excluse dinainte, la toate modelele, pentru că acolo ecoul e dominat de zgomot.
- **Slide 15 — Ecoul nu e context parroting.** Dacă modelele ar face parroting, ar copia anomalia pe aceleași serii ca parroting-ul. Corelația serie cu serie e practic zero; câteva combinații au o legătură slabă, nesistematică. Asta nu înseamnă că modelele nu au un mecanism de copiere, doar că nu e acest algoritm.

## 3. Ce am schimbat față de textul tău și față de v2

- **Slide 2 (15 dec.):** în dreapta a rămas o singură casetă, „De ce contează”; figura e mai mare. Am scos „își lărgește intervalul” de pe slide și din text (vezi secțiunea 6). Fraza cu alarmele, rescrisă: „un sistem de monitorizare dă alarmă când valoarea reală iese din intervalul prognozei; dacă prognoza «așteaptă» incidentul, un incident real care se repetă trece neobservat, iar o zi normală poate părea anormală”. Am scos „indiferent că e un model TSFM sau Grafana”: Grafana e sistemul de monitorizare, TSFM-ul e cel care face prognoza din spatele lui.
- **Slide 3:** am pus pe slide cum sunt făcute datele sintetice și **verificarea metricii**. Pe slide scrie „Date sintetice” și „Verificarea metricii”, iar formula spune explicit „mediat pe fereastra de fază”.
- **Slide 4:** acum e **tabelul cu cele 7 modele**: cine le-a făcut, anul, arhitectura, parametrii și cum tratează NaN. Datele SMARD apar într-un singur rând dedesubt, pentru că le-ai explicat deja pe slide-ul 2. Fostul slide de rezervă cu modelele a fost scos, ca să nu fie de două ori.
- **Slide 5:** a rămas cu H1 (îndeplinită) și cu treapta de nivel. Copierea de fază și plauzibilitatea au trecut la rezervă, cum ai propus.
- **Slide 7:** apar **testele F și K** și criteriul lui H3 (≥ 50 %), pentru că profesorii vor să vadă metoda, nu doar rezultatul.
- **Slide 8:** **prețul cu NaN e acum lângă mediană**, într-o casetă, cu formula costului dedesubt. „6 din 6” are precizarea „T5 raportat separat”.
- **Rezerve:** cea cu copierea de fază explică acum axa x, nu „cum citești figura”. Cea cu costul spune cum s-a calculat. Am adăugat două rezerve noi: **plauzibilitatea** (cu figura doză–răspuns) și **parroting** (Spearman).

## 4. Răspunsuri la întrebările din textul tău

**„La slide-ul 3 e ok să menționez ce aduc nou?”** Da. Profesorul trebuie să știe de la început ce e al tău, iar slide-ul cu ecoul e locul firesc. Am rescris lista fără notația m = 1 / m = 8, care apare abia pe slide-ul 7: (1) unde reapare anomalia în prognoză, nu doar cât crește eroarea; (2) anomalia unică față de tipar: remediul o șterge doar pe prima; (3) cât costă remediul când detectorul greșește, pe fiecare model. Spus: *„Ce aduc nou: arăt unde reapare anomalia, nu doar cât crește eroarea; separ anomalia unică de una care se repetă zilnic; și măsor cât costă remediul pe fiecare model.”*

**„Prima ipoteză… măcar 0,3 din anomalie să ajungă în ecou?”** Aproape. H1 cerea **ecou ≥ 0,3 la cel puțin 2 din cele 5 modele de bază**, în cazul principal (burst P/2, 5σ, P = 24). E îndeplinită: Bolt base 0,52 și Chronos-2 0,44. Am mutat-o pe slide-ul 5, unde apar cifrele.

**„seasonal naive dă 1, media 1/P, mediana aproape de 0 – help cu exprimarea”.** Media dă **1/8**, nu 1/P: e media pe cele 8 zile din context, iar anomalia e într-o singură zi. Formularea: *„Am verificat metrica pe metode clasice cu răspuns cunoscut: seasonal naive, care copiază ziua de ieri, dă 1; media pe 8 zile dă 1/8; mediana dă aproape 0.”*

**„Amplitudinea 3, 5, 7?”** Sunt **3, 5 și 10** abateri standard.

**„Nivelul… tipar ar fi level care ține cât durata P?”** Nu. Treapta de nivel înseamnă că toată ultima zi e mutată mai sus. Toate modelele o copiază (≈ 1), pentru că pare un **nivel nou** al seriei, nu o anomalie care se repetă. În docx e folosită doar ca referință. „Evenimentul unic față de tipar” e altceva: e H4, cu anomalia care apare o dată (m = 1) sau în fiecare zi (m = 8).

**„Care e a doua ipoteză?”** H2: **ecoul diferă între familiile de modele, iar unele copiază bucăți din context (context parroting)**. Diferențele dintre familii sunt pe slide-ul 5. Partea cu parroting e pe rezerva nouă: ecoul nu e parroting. Copierea de fază nu e o ipoteză separată, ci o verificare la H1. E la rezervă.

**„Care sunt cele 6 modele? Toate fără TiRex?”** Toate **în afară de T5**: Bolt small, Bolt base, Chronos-2, TimesFM, TiRex și Moirai. TiRex e inclus. T5 e raportat separat pentru că a fost adăugat după ce regula cu cele 6 modele fusese fixată (în figură scrie „not in the rule”). Faptul că e stocastic nu e motivul: media lui variază cu cel mult ±0,01 de la o rulare la alta. La B (remediul), cele 5 sunt modelele care înțeleg NaN: Bolt small, Bolt base, Chronos-2, TiRex și T5.

**„Cum se calculează costul?”** Pe aceleași 100 de ferestre reale, **fără nicio anomalie**, marchez greșit orele 05–16 din ziua dinainte ca anomalie (o alarmă falsă) și aplic remediul. Apoi compar eroarea prognozei față de ziua reală: **cost = MAE cu remediu ÷ MAE fără remediu − 1**. +31 % înseamnă că alarma falsă a făcut prognoza cu 31 % mai proastă.

**„Un tabel cu ecoul pe modele în slide-ul 4?”** L-am lăsat fără coloana de ecou, cum ai bănuit și tu: ar fi amestecat sintetic cu real. Ecoul sintetic e pe slide-ul 5, iar cel real pe rezerva cu pragul.

## 5. Imaginile

Le-am păstrat pe toate cele principale, pentru că fiecare susține exact fraza de pe slide:
- **slide 2:** figura cu consumul real (motivația);
- **slide 3:** figura explicativă cu gemenii și fereastra de fază;
- **slide 5:** ecoul pe durate și amplitudini, cu chenar pe cazul principal;
- **slide 6:** cele 3 figuri din demo;
- **slide 7:** ecoul în funcție de m;
- **slide 8:** raportul K pe date reale.

Două variante, dacă vrei altceva:
- **Slide 7:** figura H3 (`h3_echo_remedy.png`) e mai simplă: doar „cu și fără NaN”. Dar pierzi tiparul (m = 8), care e exact cerința profesorului. Eu aș rămâne la figura cu m.
- **Slide 8:** figura sintetic vs. real (`real_vs_synth.png`) arată A (ecoul) în loc de B (remediul). E deja pe rezerva cu pragul. Pe slide-ul 8 am păstrat B, pentru că arată și remediul.

Figura de pe rezerva de plauzibilitate e cea din docx, cu cele 5 modele din regulă.

## 6. Întrebări din 15 dec.

**Ce înseamnă „F: 14 din 14”?** Da, exact cum ai bănuit: **7 modele × 2 perioade (P = 24 și P = 48) = 14 cazuri**. F trece în toate. K pică în 4 din 14: TimesFM și Moirai, fiecare la ambele perioade. Am scris asta pe slide-ul 7.

**100 de ferestre sau 35 de săptămâni?** Amândouă, dar înseamnă lucruri diferite:
- **100 de ferestre** = datele: 5 regiuni × 10 luni × 2 zile de prognoză. Pe ele se calculează ecoul.
- **35 de săptămâni ISO** = cum se calculează intervalul de încredere. Cele 100 de ferestre cad în 35 de săptămâni diferite. Ferestrele din aceeași săptămână (de exemplu, 5 regiuni în aceeași zi) nu sunt independente: au aceeași vreme, aceleași zile. Bootstrap-ul trage deci săptămâni întregi, nu ferestre una câte una. Altfel intervalul ar ieși prea îngust.

Pe slide-ul 8 scrie acum ambele. Spus: *„100 de ferestre, care cad în 35 de săptămâni; intervalele de încredere le grupează pe săptămâni.”*

**Lărgirea intervalului.** Am scos-o de pe slide-ul 2, pentru că nu e o măsurătoare principală a POC-ului. Dacă te întreabă cineva de zona umbrită din figură:

> *„Da, la Bolt intervalul 10–90% se lărgește după anomalie: modelul devine mai nesigur. N-am măsurat sistematic asta. Am două observații: și TiRex, care nu are ecou, își lărgește puțin intervalul; iar în testul cu alarma falsă (rezerva cu costul), NaN-ul la Moirai lărgește intervalul cu 166%.”*

**Cum se calculează MAD și de ce e mai robust.**
- **σ (abaterea standard)** = rădăcina mediei pătratelor abaterilor față de medie.
- **MAD (median absolute deviation)** = mediana abaterilor absolute față de mediană. Concret:
  1. calculezi mediana seriei, m;
  2. pentru fiecare punct calculezi |xᵢ − m|;
  3. MAD = mediana acestor valori.
  
  De obicei se înmulțește cu 1,4826, ca să fie egal cu σ la date normale. Dacă vrei să spui cifra exactă, verifică în cod dacă e înmulțit (caută `mad` în repo).

Exemplu: valorile 10, 11, 9, 10, 12, 10.
- σ ≈ 1, MAD = 0,5.
- Adaug un singur vârf, 50: σ sare la ≈ 15 (de 15 ori mai mare), dar MAD rămâne 1. Abaterile față de mediana 10 sunt 0, 1, 1, 0, 2, 0, 40, iar mediana lor e 1.

De ce: σ ridică abaterile la pătrat, așa că o singură valoare extremă îl umflă. Mediana ignoră valorile extreme cât timp sunt mai puțin de jumătate din date.

La noi contează pentru că σ fixează **mărimea anomaliei** adăugate (5σ). Ecoul e un raport, deci σ nu intră direct în el. Dar mărimea anomaliei contează (modelele noi filtrează anomaliile mari), așa că alt σ dă alt ecou. De aceea rezultatele diferă puțin:
- cu σ: 6 din 6 modele replică, D = 0,29;
- cu MAD: 4 din 6, D = 0,20.

Ordinea modelelor rămâne aceeași. Spus: *„σ e alegerea fixată dinainte; MAD e verificarea de robustețe. Clasamentul modelelor nu se schimbă, doar câte trec pragul.”*
