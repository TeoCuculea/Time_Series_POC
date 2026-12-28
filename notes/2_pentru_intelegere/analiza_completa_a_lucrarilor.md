# Ecoul anomaliilor: ce există și ce aduci în plus

Tema ta e acum într-o zonă aglomerată, nu goală. În 2026 au apărut cel puțin trei lucrări care măsoară cum un context stricat strică prognoza unui TSFM. Lucrarea „Anchor to Corrupted Context” (ICLR 2027, în evaluare) are deja un protocol complet: defecte injectate, trei metrici și un remediu. De aceea nu mai poți prezenta ecoul ca descoperire izolată. Îl poți prezenta ca **măsurătoarea locală care lipsește din aceste lucrări**: ele raportează eroarea medie pe tot orizontul, iar media ascunde exact locul unde anomalia reapare. Ce e cu adevărat al tău sunt patru lucruri: măsurarea aliniată pe fază, separarea anomaliei unice de tipar, alegerea remediului după model, cu prețul lui, și datele reale din 2026, nevăzute de modele.

## Ce s-a publicat deja

### Contextul stricat strică prognoza

Cea mai apropiată lucrare și etalonul de comparație este „Time-Series Foundation Models Anchor to Corrupted Context”, trimisă anonim la ICLR 2027 și aflată în evaluare.
- **Setup:** 8 TSFM-uri (Chronos-T5, Chronos-2, TimesFM 1.0 și 2.0, Moirai 1.1 și MoE, TS-ICL, TimeMoE), 9 seturi standard (ETTh1/2, ETTm1/2, weather, electricity, traffic, exchange-rate, solar), câte 100 de momente de prognoză pe set, context de 336 de pași și orizont de 96.
- **Defecte:** în principal un salt de nivel de 3σ pe ultimele 20% din context. Mai testează vârfuri de ±8σ pe 5% din puncte, valori-santinelă, goluri completate cu ultima valoare, derivă, eroare de câștig, senzor blocat și dropout.
- **Metrici:**
  - degradarea, adică MAE cu defect ÷ MAE curat;
  - recuperarea, adică ce parte din pagubă repară remediul;
  - costul pe date curate, adică cât strică remediul când nu era niciun defect. Ăsta e exact costul alarmei false din experimentul tău B1.
- **Rezultate:**
  - saltul de nivel crește MAE de 4,6–5,9 ori la toate modelele;
  - vârfurile și golurile completate costă cel mult 6%;
  - modelele mai mari nu sunt mai robuste;
  - remediul lor (tăierea valorilor extreme la un prag bazat pe MAD, înlocuirea lor prin interpolare liniară și o corecție de nivel cu poartă) recuperează 70–92% din pagubă.
- **Ce spun despre mecanism:** prognoza urmează valorile recente pe care modelul le citește, iar înghețarea statisticilor de normalizare păstrează 72–99% din reacție.
- **Cea mai importantă pentru tine:** ideea celor „două lumi”. Același context cu salt de nivel poate continua cu un defect trecător sau cu un regim nou, iar contextul singur nu le poate deosebi.

Celelalte lucrări din zonă:
- [Pandey et al. 2026](https://doi.org/10.48550/arXiv.2606.05332) (workshop ICML 2026) numește fenomenul *context poisoning*: patch-urile anormale ar atrage atenția disproporționat. Pe TimesFM 2.5 și 53 de seturi GIFT-Eval, netezirea unui singur patch, ales de un clasificator, scade MASE cu 1,95% în medie. Pe Chronos-2 metoda nu găsește o poartă utilizabilă. Afirmația despre atenție nu e măsurată în lucrare, iar ecoul la aceeași fază nu e discutat.
- Lucrarea CARE-TSFM (ICLR 2027, în evaluare) (not read in full) tratează alegerea contextului ca decizie. Un controler antrenat alege una din 24 de intervenții, iar rezultatele pe GIFT-Eval, cu MASE și CRPS, arată că intervenția potrivită depinde de model.
- [Varverakis et al. 2026](https://doi.org/10.3390/fi18100550) (not read in full) găsesc pe senzori industriali că golurile contigue sunt modul dominant de eșec, iar vârfurile rare costă puțin.
- [Windmann et al. 2026](https://doi.org/10.48550/arXiv.2605.10822) (not read in full) propun un benchmark de defecte de senzor în care Chronos-2 are cea mai mare degradare în cel mai rău scenariu pe ETTh1 și Traffic.

Concluzia comună a acestor lucrări: în medie, vârfurile scurte sunt inofensive, iar defectele persistente sunt grave.

### Copierea din context și mecanismul

Mecanismul de copiere e documentat, dar nu pentru anomalii.
- [Zhang & Gilpin 2025](https://doi.org/10.48550/arXiv.2505.11349) (not read in full) arată că TSFM-urile prognozează adesea copiind continuarea celui mai asemănător segment din context (*context parroting*).
- [Bao et al. 2026](https://doi.org/10.48550/arXiv.2602.01605) (not read in full) leagă această copiere de capete de atenție foarte ascuțite.
- [Yu et al. 2025](https://doi.org/10.48550/arXiv.2510.19236) (not read in full) injectează valori extreme într-o sinusoidă. Chronos le reproduce uneori, Chronos-Bolt în general le evită, iar patch-urile mari netezesc valorile extreme scurte.
- [Yehya et al. 2026](https://doi.org/10.48550/arXiv.2611.02750) (not read in full) studiază mărimea patch-ului pe 97 de sarcini GIFT-Eval. Merită citită pentru ipoteza ta că durata anomaliei față de patch decide dacă e copiată.

Lucrarea ta e compatibilă cu Yu et al.: și la tine anomaliile scurte (P/4) sunt filtrate de toate modelele. Diferența apare la anomaliile lungi, pe care ei nu le testează.

### Detecția anomaliilor cu TSFM

Aici ai cea mai bună aplicabilitate. [Zhu et al. 2026](https://openreview.net/forum?id=H27kvyG4qf) (ICLR 2026; not read in full) arată că detecția prin eroarea de prognoză, cu Chronos, TimesFM și alte trei familii, nu bate doi detectori de un rând: varianța pe fereastră mobilă și diferența la pătrat. Motivul dat de autori e că anomaliile nu sunt în mod constant mai greu de prognozat decât datele normale. Ecoul e o explicație măsurabilă pentru asta: dacă modelul copiază o anomalie văzută ieri, repetarea ei azi nu mai produce o eroare mare și nu mai e detectată. Lucrarea nu are DOI, iar textul complet nu s-a deschis aici.

[Wen et al. 2026](https://doi.org/10.48550/arXiv.2608.22968) (not read in full) evaluează TSFM-urile pentru monitorizare industrială cu reziduuri de prognoză, inclusiv pe date de energie (BDG2). Au praguri fixate pe date de antrenare și baseline-uri simple, ca prognoza de ieri la aceeași oră (lag-24).

### Remedii și evaluare standard

- **Remedii aplicate contextului:** [Qiu et al. 2026](https://doi.org/10.48550/arXiv.2603.00629) (ICLR 2026; not read in full) adaptează datele, nu modelul, inclusiv prin corectarea valorilor extreme.
- **Valori lipsă:** raportul tehnic t₀ ([Meyer et al. 2026](https://doi.org/10.48550/arXiv.2609.24559), not read in full) dă CRPS-ul relativ față de contextul nemodificat sub diferite rate de lipsă, pentru Chronos-2 și TiRex. E același format ca degradarea din „Anchor”.
- **Metrici:** standardul pentru TSFM-uri e fixat de [Shchur et al. 2025](https://doi.org/10.48550/arXiv.2509.26468) (fev-bench, NeurIPS 2026; not read in full) și [Aksu et al. 2024](https://doi.org/10.48550/arXiv.2410.10393) (GIFT-Eval; not read in full). Ambele folosesc MASE pentru prognoza punctuală și CRPS sau WQL pentru intervale, raportate ca *skill score* față de seasonal naive.
- **Scurgerea datelor de test în preantrenare:** [Meyer et al. 2025](https://doi.org/10.48550/arXiv.2510.13654) (not read in full) arată că seturile clasice au ajuns în preantrenarea multor TSFM-uri. Asta face ca datele tale din 2026 să valoreze mai mult.
- **Fundamentul clasic:** [Chen & Liu 1993](https://doi.org/10.1080/01621459.1993.10594321) (not read in full) arată că prognozele sunt foarte sensibile la valorile extreme de lângă momentul prognozei.

## Ce aduci în plus

Comparat cu „Anchor”, care e etalonul, contribuția ta se sprijină pe patru diferențe:

| Aspect | „Anchor to Corrupted Context” | Lucrarea ta |
|---|---|---|
| Unde măsoară | MAE mediat pe 96 de pași | eroarea locală, la aceeași fază, o perioadă mai târziu (ecoul), plus MAE pe toată ziua |
| Defectul principal | salt de nivel 3σ, vârfuri scurte | burst de P/4…P, la 3–10σ: o anomalie trecătoare, dar lungă |
| Unic sau recurent | „două lumi”: contextul nu le poate deosebi | m = 1 față de m = 8: contextul conține dovada repetării, iar modelele o folosesc (E8 ≥ 0,99) |
| Remediul | tăiere plus interpolare, același pentru toate modelele | NaN, interpolare sau mediană sezonieră, ales după cum tratează modelul NaN, cu cost pe zi normală |
| Date | 9 seturi standard, probabil văzute în preantrenare | aceleași seturi, plus consum SMARD din 2026, nevăzut de modele |

Cel mai solid argument e primul rând. „Anchor” raportează că vârfurile costă cel mult 6% din MAE mediu, iar Varverakis găsește la fel. Dacă arăți că un burst P/2 dă o degradare mică pe orizont, dar mare la orele de fază, ai un rezultat pe care metodologia lor nu îl poate vedea. Asta trebuie măsurat, nu presupus.

Al doilea argument e complementar cu teorema lor. Ei arată că, fără informație în plus, niciun remediu nu poate alege între cele „două lumi”. Tu arăți că, atunci când contextul conține repetiția, modelele chiar fac diferența. Remediul trebuie deci să o păstreze, iar testul K măsoară exact asta.

## Cât e suficient ca să fie cuantificabil

Pentru o disertație și un eventual workshop, cuantificabil înseamnă că fiecare afirmație are trei lucruri:
1. **o cifră într-o metrică standard** (MAE, MASE sau CRPS, ca raport față de contextul curat);
2. **un interval de încredere** (bootstrap pe perechi);
3. **o referință cu care se compară**:
   - fie un baseline clasic cu răspuns cunoscut (seasonal naive, mediana sezonieră);
   - fie cifra din lucrarea de comparație, pe același set și cu același tip de defect.

Mărimea studiului din „Anchor” e etalonul. O versiune redusă, dar credibilă, arată așa:
- **modele:** 5–7;
- **seturi:** 3–4 seturi standard cu tipar zilnic (ETTh1, electricity, traffic), plus exchange-rate drept control fără sezonalitate și SMARD drept set nevăzut;
- **momente de prognoză:** 100 pe set;
- **defecte:** vârful și saltul lor, plus burst-ul tău;
- **remedii:** niciunul, tăierea cu interpolare (ca a lor), NaN și mediana sezonieră.

Pentru aplicabilitate, măsoară pe aceleași ferestre ce se întâmplă cu un detector bazat pe intervalul prognozei când anomalia se repetă a doua zi:
- câte repetări detectează, cu și fără remediu;
- câte alarme false apar într-o zi normală.

Asta leagă ecoul direct de rezultatul lui Zhu et al.

## Ce să citești și în ce ordine

1. **„Anchor to Corrupted Context”**, integral. E protocolul pe care îl reproduci și cu care te compari: secțiunile 2 (definiții), 4 (rezultate și mecanism) și tabelele 1–2.
2. **[Zhu et al. 2026](https://openreview.net/forum?id=H27kvyG4qf)** (not read in full). Aplicabilitatea: de ce detecția prin prognoză eșuează.
3. **[Yu et al. 2025](https://doi.org/10.48550/arXiv.2510.19236)** (not read in full), secțiunea despre valori extreme. E cea mai apropiată de rezultatul tău pe Bolt.
4. **[Pandey et al. 2026](https://doi.org/10.48550/arXiv.2606.05332).** Scurtă. Afirmă un mecanism pe care nu îl măsoară, deci trebuie citată și deosebită de tine.
5. **[Zhang & Gilpin 2025](https://doi.org/10.48550/arXiv.2505.11349)** (not read in full). Mecanismul de copiere; îl folosești deja în rezerva cu parroting.
6. **[Shchur et al. 2025](https://doi.org/10.48550/arXiv.2509.26468)** (not read in full), doar secțiunea de metrici. Te ajută să explici MASE, WQL și skill score.
7. **Opțional, dacă rămâne timp:** CARE-TSFM (not read in full), [Varverakis et al. 2026](https://doi.org/10.3390/fi18100550) (not read in full) și [Meyer et al. 2025](https://doi.org/10.48550/arXiv.2510.13654) (not read in full).

Coverage: Excepție fac cele două lucrări ICLR 2027 pe care mi le-ai dat. Celelalte le-am citit din înregistrările arXiv și din rezumate automate ale paginilor, iar GITCO dintr-un rezumat automat al textului complet. Verifică orice cifră în lucrare înainte s-o refolosești. Crossref a fost aglomerat, așa că am confirmat lucrările arXiv după înregistrarea lor arXiv (titlu, autori, an), iar Varverakis și Chen & Liu după înregistrarea Crossref. Preprinturile din ultimele câteva săptămâni pot lipsi; pot căuta direct în arXiv dacă ai nevoie de ele.
