# Lecturi, aplicabilitate și decizii (actualizat 28 dec. 2026)

Fișier de referință: ce citești, de ce, și ce am hotărât pentru fiecare idee din planul de cercetare.

## 1. Ce citești

Legendă: **citit** = am citit textul complet; **rezumat** = am văzut doar rezumatul sau o pagină de prezentare, deci verifică cifrele în lucrare înainte să le folosești.

| # | Lucrare | Link | Ce îți dă | Stare |
|---|---|---|---|---|
| 1 | „Time-Series Foundation Models Anchor to Corrupted Context” (ICLR 2027, submisie anonimă în evaluare) | PDF-ul pe care îl ai; nu intră în repo | protocolul cu care te compari: defecte, degradation / recovery / clean cost, 9 seturi, L = 336, H = 96 | citit |
| 2 | Zhu et al. 2026, „When Foundation Models Are One-Liners” (ICLR 2026) | https://openreview.net/forum?id=H27kvyG4qf | detecția anomaliilor prin eroarea de prognoză (Chronos-Bolt, TimesFM, Time-MoE) nu bate detectori de un rând; cauza: cu orizont de 1 pas, fereastra conține deja anomalia, iar modelul o prognozează ușor (vezi secțiunea 7) | citit integral |
| 3 | Yu et al. 2025, implicit biases în TSFM | https://doi.org/10.48550/arXiv.2510.19236 | secțiunea 5: vârfuri punctuale aleatoare pe o sinusoidă, măsurate cu MSE. Chronos T5 micșorează vârfurile prin cuantizare, dar uneori prezice el însuși un vârf. La Bolt, vârfurile mari domină embedding-ul și prognoza se strică progresiv. Patch-ul de 16 netezește vârfurile mai bine decât patch-ul de 1. Nu măsoară nimic la aceeași fază și nu testează anomalii lungi. | secțiunea 5 citită (rezumat automat al textului complet; cifrele sunt doar în figura 8) |
| 4 | Pandey et al. 2026, GITCO (workshop ICML 2026) | https://doi.org/10.48550/arXiv.2606.05332 | numește fenomenul „context poisoning”; câștig mic (1,95% MASE) pe TimesFM 2.5 | rezumat automat al textului complet |
| 5 | Zhang & Gilpin 2025, context parroting | https://doi.org/10.48550/arXiv.2505.11349 | mecanismul de copiere din context | rezumat |
| 6 | CARE-TSFM (ICLR 2027, submisie anonimă în evaluare) | PDF-ul pe care îl ai | intervenția potrivită asupra contextului depinde de model (GIFT-Eval, MASE, CRPS) | citit parțial |
| 7 | Olsson et al. 2022, „In-context Learning and Induction Heads” | https://arxiv.org/abs/2209.11895 | mecanismul de copiere la LLM-uri (induction heads) | din cunoștințe generale, necitit aici |
| 8 | Shchur et al. 2025, fev-bench | https://doi.org/10.48550/arXiv.2509.26468 | definițiile MASE, WQL și skill score | rezumat |
| 9 | Aksu et al. 2024, GIFT-Eval | https://doi.org/10.48550/arXiv.2410.10393 | MASE și CRPS, cum le-ai calculat în T1 | rezumat |
| 10 | Meyer et al. 2025, scurgerea datelor de test în preantrenare | https://doi.org/10.48550/arXiv.2510.13654 | de ce valorează datele SMARD din 2026 | rezumat |

Ordinea de citit: 1, 2, 3, 4, 5. Restul doar dacă rămâne timp.

**De făcut de tine:** descarcă PDF-urile lucrărilor 2 și 3 (gratuite pe OpenReview și arXiv) și pune-le în chat. Le citesc integral și confirm cifrele pe care se sprijină planul.

## 2. „Coverage”: ce înseamnă

- Lucrările 1 și 6 le-am citit din PDF-urile tale. Pe celelalte le-am citit doar din rezumate. **Înainte să pui o cifră din ele în document sau în prezentare, deschide lucrarea și verific-o.**
- Linkurile `doi.org/10.48550/arXiv...` sunt DOI-urile oficiale arXiv. Am verificat că lucrările există (titlu, autori, an) prin înregistrarea lor arXiv, nu prin Crossref, care era aglomerat.
- Lucrările din ultimele câteva săptămâni pot lipsi din căutare. Nu e o problemă pentru 13 ianuarie.

## 3. Argumentul „inofensiv în medie, mare la orele de fază”: e măsurat

Da, T1 și proba T2 au măsurat asta:

- **SMARD (orizont 24 h, T1):** la toate cele 6 modele cu ecou, degradarea pe fereastra de fază e mai mare decât pe toată ziua. De exemplu, Bolt small are 4,71 față de 3,25.
- **SMARD la 1σ (T1b):** pe toată ziua degradarea e între 1,09 și 1,58, iar pe fază ajunge până la 1,97.
- **ETTh1 (orizont 96, proba T2, doar 10 ferestre):** la burst 5σ, Chronos-2 are degradarea 1,16 pe tot orizontul și 1,77 pe fereastra de fază. Bolt base are 1,36 față de 1,84.

Aici e argumentul față de „Anchor”. Pe orizontul de 96 de pași, raportat ca medie, burst-ul arată ca o pagubă mică, cum spun ei despre vârfuri. La orele în care reapare însă, eroarea e aproape dublă. **Cifrele finale vin din T3, cu 100 de ferestre.** Cele de mai sus sunt orientative.

## 4. Cât e suficient ca să fie cuantificabil: unde suntem

| Criteriu | Stare |
|---|---|
| Metrici standard: MAE, MASE, CRPS ca raport față de contextul curat | gata pe SMARD (T1, T1b); la seturile standard în T3 |
| Interval de încredere din bootstrap pereche | gata pe SMARD (cluster pe 35 de săptămâni); în T3 pe ferestre |
| Comparație cu seasonal naive | gata (`baselines.csv`) |
| Comparație cu cifrele din „Anchor” | în T3; la saltul de nivel nu e direct comparabil, pentru că nu avem corecția lor de nivel |
| 5–7 modele | 7 |
| ETTh1, electricity, traffic, exchange-rate + SMARD | da |
| 100 de ferestre pe set | da |
| Defecte: vârf, salt de nivel, burst | da (burst la 1σ, 3σ și 5σ) |
| Remedii: al lor, NaN, mediana sezonieră | da, plus detector oracol față de detectorul MAD |

## 5. Exchange-rate ca serie de control: da, dar cu un rol mic

Cursul valutar n-are ciclu zilnic, deci „aceeași oră de ieri” nu există, iar ecoul nu se poate defini. Pe exchange-rate rulăm doar saltul de nivel și vârfurile.

Rolul lui într-o frază: *„Ecoul e o proprietate a seriilor sezoniere. Pe o serie fără sezon, ca un curs valutar, efectul unei anomalii e doar unul de nivel, cum îl descrie Anchor.”* Pe slide e un singur rând, nu un rezultat principal.

## 6. Aplicabilitatea: „anomaliile sunt rare”

Răspunsul are trei părți.

**a) O anomalie rară rămâne în context zile întregi.** Cu un context de 8 zile, o singură zi anormală apare în contextul următoarelor 8 prognoze zilnice. Dacă 1 zi din 50 e anormală, aproape 15% din prognoze au o anomalie în context: 1 − 0,98⁸ ≈ 0,15. Rar pe oră nu înseamnă rar pe prognoză.

**b) Cea mai frecventă „anomalie” din consumul de energie sunt sărbătorile.** Germania are în jur de 10 sărbători legale pe an, plus zilele-punte. O sărbătoare din context trage în jos prognoza pentru următoarea zi lucrătoare. E o problemă cunoscută în prognoza consumului și nu e deloc rară. Poți arăta pe datele tale:
- **Test natural, fără injecție:** Paștele 2026 (Vinerea Mare 3 aprilie, Lunea Paștelui 6 aprilie). Prognoza pentru marți 7 aprilie are ambele sărbători în context. Compari MAE-ul față de realitate fără remediu și cu `seasonal_med3` aplicat pe zilele de sărbătoare, pe cele 5 regiuni.
- Ferestrele din pilot au exclus intenționat sărbătorile, deci acesta e un experiment separat, mic, de ilustrare.
- Exemplul de azi: prognozele din 28–29 decembrie au Crăciunul în context.

**c) Erorile de date sunt frecvente în monitorizare.** Contoare blocate, zerouri, goluri, valori duble: de aici pornesc benchmark-urile de defecte de senzor citate în fișierul de literatură. Iar detecția prin prognoză e chiar felul în care se folosesc TSFM-urile în monitorizare (lucrarea 2).

**Fraza pentru profesor:** *„O anomalie e rară, dar odată apărută rămâne în context o săptămână și influențează toate prognozele din săptămâna aceea. În energie, cazul cel mai frecvent sunt sărbătorile: zeci de zile pe an cu o zi atipică în context. Am măsurat ce face fiecare model cu ele și cât costă remedierea.”*

## 7. Ce facem cu Zhu et al. (lucrarea 2), după citirea integrală

**Ce au făcut:** 350 de serii din benchmark-ul TSB-AD-U, cu ferestre de context de 64, 256 și 512 puncte. Scorul de anomalie e eroarea prognozei pentru **un singur pas înainte**, iar măsura de detecție e VUS-PR, un fel de arie sub curba precizie–recall. Modelele testate: Chronos-Bolt small/base, TimesFM 1.0/2.0, Time-MoE, MOMENT și TSPulse.

**Ce au găsit:** niciun model nu bate detectorul de un rând „media ultimelor 3 puncte minus valoarea curentă, la pătrat”. Corelația cu el e cel puțin 0,90, iar diferența de scor e mică (VUS-PR 0,297 la Bolt base față de 0,284).

**Explicația lor (secțiunea 5.2, figura 6):** cu orizont de 1 pas, fereastra glisantă conține deja începutul anomaliei, iar modelul „continuă” ce vede, deci anomalia nu mai pare neașteptată. Cu orizont lung (64 de pași), prognoza nu mai depinde de valorile anormale și anomalia lungă e detectată. Propun deci combinarea orizonturilor scurte și lungi.

**Legătura cu tine:** ei descriu copierea **în interiorul aceleiași anomalii**, pe termen scurt. Tu arăți copierea **de la o perioadă la alta**: anomalia de ieri e repetată azi, la aceeași oră. Am testat dacă soluția lor, orizontul lung, rezistă în cazul acesta. Cu orizont de 24 h, prognoza pentru ziua de mâine e făcută înainte să înceapă anomalia de mâine, dar o conține deja, copiată din ziua de ieri. T4 a măsurat ce se întâmplă cu detecția, iar răspunsul depinde de cum o faci:
- **cu alarmă pe interval** (valoarea reală iese din q10–q90), orizontul de o zi nu te salvează: la 5σ, la Bolt, Chronos-2, T5 și Moirai, orele prinse scad de la 87–91% la 22–34%;
- **cu scorul lor** (eroarea la pătrat), pierderea e mică: cel mult 0,13 AUC-PR la 1σ și 0,07 la 3σ și 5σ.

**Fraza pentru prezentare:** *„Zhu et al. arată că detecția prin prognoză eșuează pentru că modelul continuă anomalia pe care o vede, și propun orizonturi lungi. Eu arăt că și cu orizont de o zi, dacă aceeași anomalie a fost și ieri, alarma bazată pe intervalul prognozei o ratează în mare parte. Dacă repar ziua de ieri în context, alarma o prinde din nou.”*

Ei arată că detecția prin eroarea de prognoză funcționează slab și spun că anomaliile nu sunt mai greu de prognozat. **Experimentul T4 (monitorizarea) testează direct o explicație pentru asta:**
- predicție: dacă anomalia de ieri se repetă azi, modelele cu ecou mare (Moirai, T5, Bolt) o prind mai rar decât TiRex, pentru că au prognozat-o deja;
- remediul aplicat pe apariția din context ar trebui să readucă recall-ul.

**Rezultatul (28 dec.): confirmat în mare parte.** Remediul cu mediana pe 3 zile readuce detecția la nivelul inițial. La eroarea la pătrat, pierderea urmează aproape exact ordinea ecoului (ρ = 0,96–1,00). La alarma pe interval nu o urmează sigur, pentru că acolo contează și lărgirea intervalului: TiRex pierde 11–28 de puncte procentuale, deși ecoul lui e aproape 0 la 3σ și 5σ.

## 8. Mecanismul (induction heads): după 13 ianuarie

**Corectură importantă din T1b:** TiRex, care n-are atenție, copiază parțial anomaliile mici (ecou 0,14 la 1σ, față de 0,24 la Bolt base). Ipoteza „doar atenția copiază” e deci mai slabă decât părea. TiRex pare să filtreze anomaliile mari, nu să nu copieze deloc. Fraza corectă: *„Modelele cu atenție copiază și anomaliile mari; TiRex le filtrează pe cele mari, dar copiază parțial unele mici. Mecanismul rămâne de verificat.”*

**Experimentul, mai târziu:** la Chronos-Bolt (bazat pe T5, din biblioteca transformers), extragi ponderile de atenție și măsori cât din atenția patch-ului prognozat merge spre patch-ul de acum 24 de ore, cu și fără anomalie. Dacă ponderea crește când anomalia e acolo, ai un argument pentru „atenția la aceeași fază copiază”. Pentru Claude Code sunt cam 1–2 zile. Nu intră înainte de 13 ianuarie: codul se îngheață pe 6 ianuarie, iar T3 și T4 au prioritate. Îl prezinți ca pas următor.

## 9. Ce intră în prezentarea din 13 ianuarie

1. Problema: o anomalie din context reapare a doua zi, la aceeași oră.
2. Ce măsor: eroarea standard (MAE, CRPS) și ecoul, care arată unde crește eroarea.
3. Rezultat 1: ecoul explică degradarea (ρ = 1,00 pe modele; 0,73 pe ferestre).
4. Rezultat 2: la orele de fază eroarea e mult mai mare decât arată media pe orizont, inclusiv pe protocolul „Anchor” (T3).
5. Rezultat 3: costul remediului pe o zi normală; mediana pe 3 zile e ieftină la toate modelele; NaN e bun doar unde modelul îl înțelege; prețul detecției (oracol față de MAD).
6. Aplicabilitate (sărbători, monitorizare, T4) și pași următori: mecanismul și TS-Arena.
