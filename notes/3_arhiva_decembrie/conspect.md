# Conspect: ce am făcut în POC și de ce

Sursa principală e `docs/POC_ecoul_anomaliilor.docx` (versiunea din 6 dec. 2026). Fiecare cifră de rezultat are lângă ea secțiunea din docx între paranteze drepte, de exemplu [5.2]. Explicațiile „de ce” vin din docx, din documentele de design (`docs/H4_design.md`, `docs/REAL_design.md`) și din cod. Termenii tehnici sunt în engleză; definițiile sunt în `02_glosar.md`.

---

## 1. Motivația și întrebarea de cercetare

**Contextul.** Un *Time Series Foundation Model* (TSFM: Chronos, TimesFM, TiRex, Moirai) face prognoze *zero-shot*. Primește istoricul unei serii (*context*) și prognozează viitorul (*forecast horizon*), fără să fie antrenat pe seria respectivă [1]. Istoricul real conține însă anomalii: defecte de senzor, pene, evenimente unice.

**Problema.** Dacă anomalia e încă în context, e firesc să influențeze prognoza. Asta a fost și critica profesorului la prima formulare. Întrebarea bună nu e *dacă* o influențează, ci **cum o tratează modelul** [1]:
- ca pe un **eveniment unic**, de ignorat;
- sau ca pe o **parte din tipar**, de repetat la aceeași fază (*phase*) a ciclului următor.

**Ecoul** (*echo*) e partea din anomalie care reapare în prognoză la aceeași fază [1]. Cele două extreme sunt metodele clasice [1]:
- *seasonal naive* copiază anomalia integral: ecou 1;
- mediana pe fază o ignoră: ecou ≈ 0.

**De ce nu e trivial.** Niciuna dintre extreme nu e corectă mereu. O pană nu trebuie repetată, dar un eveniment recurent sau o schimbare de regim trebuie urmat. Dintr-o singură apariție, modelul nu le poate deosebi: e varianta sezonieră a dilemei *artefact vs. regim* din lucrarea ICLR 2027 [1, 2].

**De ce contează în practică.** În monitorizare, după un incident, o prognoză care „așteaptă” incidentul din nou mută pragurile de alarmă exact când nu trebuie [1]. Notițele tale au aceeași idee: ecoul produce alarme false în detecția prin prognoză.

**Cerința profesorului** (1 dec.): modelul să nu mai repete anomaliile, dar să nu-și piardă capacitatea de a prezice tiparele care se repetă. Asta e H4 și experimentul B.

**Ce aduce nou lucrarea** [2]: niciuna dintre lucrările înrudite nu măsoară dacă o anomalie din context reapare **la aceeași fază, k perioade mai târziu**, și niciuna nu folosește **gemeni contrafactuali** (*counterfactual twins*) pentru asta.

---

## 2. Seriile gemene (clean / anomaly)

**Ce** [4.1]: pentru fiecare serie sintetică generăm doi gemeni identici. Unul e curat; celălalt are o anomalie injectată cu k perioade înainte de originea prognozei (*forecast origin*). Ambii sunt prognozați de același model.

**De ce:** singura diferență dintre gemeni e anomalia, deci orice diferență între prognoze îi aparține [4.1]. Comparăm prognoza cu prognoza, nu cu valoarea reală. Măsurăm reacția modelului, nu eroarea lui.

**Alternativa respinsă:** compararea cu valoarea reală (MAE, MASE), ca în lucrările înrudite [2]. Aceea amestecă reacția la anomalie cu eroarea obișnuită a modelului și nu poate spune *unde* în orizont apare efectul.

**Seriile** [4.1]:
- sinusoidă + armonică (0,3) + zgomot (0,1);
- perioada P = 24 sau 48, context de 8 perioade, orizont de o perioadă;
- 100 de serii, cu seed fix.

**De ce date sintetice:** știi sigur că modelul nu le-a văzut la preantrenare (*leakage*), iar tiparul e perfect cunoscut (notițele, poza 3). Pe date reale nu ai geamăn curat. Pilotul ocolește problema: injectează anomalia într-o fereastră reală curată [5.8].

**Anomaliile** [4.1]:
- *burst* în formă de clopot (fereastră Hann), de lungime P/4, P/2, P;
- o treaptă de nivel (*level shift*) de lungime P;
- amplitudine 3, 5 sau 10σ;
- k = 1 sau 2 perioade;
- poziția în ciclu 0,2·P.

**De ce amplitudinea în σ:** o anomalie de „5σ” înseamnă același lucru relativ pe orice serie, indiferent de scară. σ e abaterea standard a contextului curat (în pilot există și varianta cu σ din MAD [5.8]).

**De ce clopot Hann:** pornește și se termină în 0, deci nu introduce salturi bruște la margini (notițele, poza 11). Un salt brusc ar fi alt tip de anomalie.

**Poziția anomaliei** (din cod și notițe): start = C − k·P + offset, unde C e lungimea contextului și offset = faza. Fereastra de ecou e la exact P pași după anomalie, deci la aceeași fază.

---

## 3. Metrica de ecou

**Definiția** [4.2]:

> d(h) = [prognoza cu anomalie(h) − prognoza curată(h)] / mărimea medie a anomaliei injectate
>
> **Ecou** = media lui d în fereastra în care anomalia s-ar repeta. 1 = copie completă (ca seasonal naive), 0 = nicio urmă.

**De ce împărțim la media anomaliei, nu la vârf.** Ecoul e o medie pe fereastră, deci și numitorul trebuie să fie o medie pe aceiași pași (notițele, poza 11). La o copie perfectă, media diferenței în fereastră e egală cu media anomaliei, deci ecoul iese exact 1, indiferent de forma clopotului. Dacă am împărți la vârf, o copie perfectă ar da mai puțin de 1, pentru că media unui clopot e mai mică decât vârful lui. Consecință: d(h) **la vârf** poate trece de 1 chiar la o copie perfectă. Ecoul, care e o medie, nu trece.

**Controlul** [4.2]: media lui |d| în afara ferestrei. Arată dacă anomalia a contaminat toată prognoza, nu doar faza ei. Nu se poate calcula când anomalia are lungimea P, pentru că atunci fereastra acoperă tot orizontul. Cum se citesc împreună (notițele, poza 12):

| Ce face modelul | ecou (în fereastră) | control (în afară) |
|---|---|---|
| repetă anomalia la faza ei | mare | ≈ 0 |
| ridică toată prognoza | moderat | moderat (cam egal) |
| ignoră anomalia | ≈ 0 | ≈ 0 |

**De ce controlul folosește |d|:** pozitivele și negativele s-ar anula. Ne interesează cât s-a schimbat prognoza, nu în ce direcție.

**Alte metrici** [4.2]:
- **lărgirea intervalului** (*prediction interval* q0,1–q0,9), pe aceeași scară ca ecoul;
- **frac_high**: proporția seriilor cu ecou > 0,5. Deosebește un ecou mic și uniform de copierea completă pe o parte din serii (bimodalitate);
- **incertitudinea**: interval de încredere 95% prin *bootstrap*, cu 5000 de reeșantionări ale seriilor.

**De ce mediana prognozei:** TSFM-urile dau cuantile (q0,1, mediana, q0,9); baseline-urile dau doar o valoare (notițele, poza 12). Ecoul se calculează pe mediană.

---

## 4. Baseline-urile (referințele)

Ele verifică metrica, pentru că au valori de ecou cunoscute dinainte [4.3, 5.1]:

- **Seasonal naive**: copiază ultima perioadă, deci ecou 1 prin construcție.
- **Media pe fază** (8 perioade): anomalia intră într-una din cele 8 valori, deci ecou 1/8 = 0,125.
- **Mediana pe fază**: o singură valoare extremă nu mută mediana, deci ecou ≈ 0.
- **Context parroting** (Zhang & Gilpin, Algorithm 1): caută în context fragmentul cel mai asemănător cu ultimele 10 puncte și copiază ce a urmat după el.
- **Parroting fullP**: varianta noastră, care copiază mereu o perioadă întreagă [4.3].

**Rezultat** [5.1]: seasonal naive 1,00, media pe fază 0,12, mediana pe fază ≈ 0,01. Rezultatele sunt deterministe.

**De ce contează:** dacă un baseline cu valoare cunoscută nu dă acea valoare, greșeala e în cod, nu în model. Această verificare e **poarta** (*gate*): o rulăm pe CPU înainte de orice rulare de TSFM.

---

## 5. Modelele

7 TSFM-uri, din familii diferite [4.3]:

| Model | Familie / arhitectură |
|---|---|
| Chronos-Bolt small, base | Amazon, T5 encoder-decoder, prognoză directă de cuantile |
| Chronos-2 | Amazon, encoder |
| TimesFM 2.5 (200M) | Google, decoder |
| TiRex | NX-AI, xLSTM (nu transformer) |
| Chronos T5 small | Amazon, tokeni + eșantionare (20 de traiectorii) |
| Moirai 2.0 small | Salesforce |

**De ce mai multe familii:** H2 întreabă dacă ecoul diferă între arhitecturi.

**Licențele** sunt verificate: TiRex are NXAI Community License, iar ponderile Moirai sunt CC BY-NC 4.0, deci nu stau în repo.

---

## 6. Ipotezele și rezultatele

Pragurile și regulile au fost fixate înainte de rulare (**pre-registration**). Pragul de 0,3 din H1 e o convenție, fixată înainte de prima rulare, nu o valoare derivată teoretic [3].

### H1: ecoul există [3, 5.2]
**Criteriul:** ecou ≥ 0,3 la cel puțin 2 din 5 TSFM. Când a fost scris criteriul erau 5 modele; acum sunt 7.

Rezultate la burst P/2, 5σ, k = 1 (P = 24 / P = 48) [5.2]:

| Model | P = 24 | P = 48 |
|---|---|---|
| Bolt small | 0,30 | 0,54 |
| Bolt base | 0,52 | 0,42 |
| Chronos-2 | 0,44 | 0,01 |
| TimesFM | 0,11 | 0,11 |
| TiRex | 0,02 | 0,12 |
| T5 | 0,24 | 0,05 |
| Moirai | 0,44 | 0,26 |

**Concluzia** [6]: H1 e **îndeplinită în două familii** (Chronos-Bolt, Moirai 2.0).

Observații [5.2]:
- **Durata contează mai mult decât amplitudinea.** Anomaliile de P/4 au ecou ≤ 0,21, cu o excepție: Moirai la P = 48, 3σ (0,33). De la P/2 în sus, Bolt dă 0,3–0,6, iar la burst P 0,4–1,1.
- **Bimodalitatea.** Unele serii copiază, altele nu. Chronos-2 la P = 24: 31% dintre serii au ecou > 0,5. Moirai la burst P, P = 24: 70%.
- **Treapta de nivel** dă ecou ≈ 1 la toate modelele. Asta înseamnă urmărirea unui nivel nou, nu memorie de fază, așa că o folosim doar ca referință.

### H2: ecoul diferă între familii; e parroting? [3, 5.2, 5.3, 6]
- **Diferențe între familii: da.** Bolt copiază faza pe majoritatea seriilor, cu un ecou moderat. Chronos-2, Moirai și T5 sunt bimodale. TimesFM și TiRex sunt robuste [6].
- **Parroting: nesusținut.** Dacă bimodalitatea ar veni din parroting, modelul ar copia pe aceleași serii ca algoritmul de parroting. Corelația Spearman serie cu serie e însă în mare parte ≈ 0 [5.2].
  - *De ce testul:* Zhang & Gilpin arată că TSFM-urile fac în parte parroting pe sisteme haotice (notițele, pozele 3–4). La noi nu se confirmă.
- **Copiere de fază, nu persistență** [5.3]:
  - *Testul:* mutăm anomalia mai aproape sau mai departe de origine (gap 0, P/8, P/4, P/2). La persistență (inerție), efectul ar rămâne la începutul orizontului. La copiere de fază, se mută odată cu fereastra.
  - *Rezultatul la Bolt:* copiere de fază. Ecoul scade cu distanța: la Bolt small, P = 48, 1,00 → 0,92 → 0,59 → 0,31.
  - *De ce contează:* testul ăsta justifică termenul de ecou. Fără el, efectul ar putea fi simplă inerție [5.3].
  - *Testul de patch:* mutarea cu ±3 pași peste granițele dintre patch-uri (16 pași la Chronos) nu face ecoul să sară, deci nu e un artefact al *patching*-ului [5.3].
  - *Moirai* copiază doar ultima perioadă: ecoul nu scade cu distanța, dar la k = 2 e 0,00 la P = 24 [5.3].
- **Incertitudinea crește și fără ecou** [5.4]. TiRex nu mută mediana, dar își lărgește intervalul (0,43 / 0,47 unități de anomalie). Anomalia lasă urme în incertitudine chiar și acolo unde nu apare în prognoza punctuală.

### H3: mascarea reduce ecoul [3, 5.5, 6]
**Criteriul:** reducere ≥ 50%. Remediile testate:
- **nan_mask:** anomalia devine NaN, adică „valoare lipsă”;
- **nan_mask_center50:** NaN doar pe jumătatea centrală;
- **interp:** linie dreaptă peste anomalie;
- **seasonal:** valorile perioadei anterioare, y[t−P].

**Rezultate** [5.5, 6]:

| Remediu | Reducerea ecoului |
|---|---|
| nan_mask | 97–99% (Bolt, Chronos-2, T5) |
| nan_mask_center50 | 71–88% |
| seasonal | ~100% |

- **Raportul se calculează doar unde există ecou.** La modelele cu ecou ≈ 0 numitorul e aproape 0, deci raportul nu are sens [5.5].
- **La Moirai, nan_mask dă peste 100%** (106% / 139%). Prognoza coboară sub cea curată: e costul golului, nu o reparare „prea bună” [5.5].
- **Avertisment:** pe sintetic, umplerea seasonal e aproape garantată să meargă, pentru că perioada anterioară e aproape identică [5.5].
- **Costul unei alarme false, pe sintetic** (mascarea unui segment normal, MAE pe orizont) [5.5]:
  - Chronos și TiRex pierd puțin (+1–11%);
  - **TimesFM pierde +127–131%**, pentru că umple golul intern cu o linie dreaptă. Am dedus asta experimental: cu NaN și cu interpolarea făcută de noi, prognozele sunt identice;
  - Moirai pierde +59% / +176%;
  - interp costă la toate modelele (+56–272%);
  - seasonal costă doar +0,4–2,2%.
- **Pe date reale** (B1, explorator, după POC, nu e în docx; 13 dec.): aceleași 100 de ferestre SMARD, remediul pus degeaba pe o zi normală (orele 05–16), eroarea în plus pe ziua prognozei. NaN: +1–7% la Bolt, Chronos-2 și T5, dar TiRex +31%, TimesFM +51%, Moirai +121%. Linia dreaptă: +20–126%. Mediana pe 3 zile (med3): +5–11% la toate. **Spune mereu sursa:** pe sintetic, TimesFM pierde +127–131% și TiRex +1–11%; pe real, 51% și 31%.
- **De ce testul de alarmă falsă:** un remediu se aplică în practică după un detector, iar detectorul greșește. Un remediu care costă mult la o alarmă falsă e periculos.

**Concluzia** [6]: H3 e îndeplinită unde există ecou.

### Plauzibilitatea (test fără număr de ipoteză) [5.6]
- **Ipoteza:** modelele copiază doar anomaliile care rămân în intervalul normal al seriei.
- **Testul:** aceeași anomalie, mutată în mai multe puncte ale ciclului, cu amplitudini variate. Regula de decizie are trei condiții, fixate înainte de rulare.
- **Rezultat: respinsă.** Regula (unitatea e modelul: ambele perioade, vale și pantă) nu e îndeplinită de niciun model. Pe celule individuale, toate trei condițiile țin doar în 2 din 20 (TiRex, P = 48, pe pantă; TimesFM, P = 24, pe vale), sau în 3 dacă condiția 3 se citește doar pe medie. Evaluarea inițială, făcută de mână, omisese al doilea caz (erată, 6 dec.; `docs/PLAUS_design.md`). După ce se ține cont de amplitudine, poziția explică foarte puțin (ΔR² = 0,004–0,07). Ecoul depinde de **mărimea** anomaliei, nu de faptul că iese din interval.
- **Exploratoriu:** la amplitudine fixă, corelația e negativă în câteva celule (TiRex P = 48: −0,76), dar semnul nu se păstrează între perioade. O formă treptată a plauzibilității nu poate fi exclusă, dar nu e o proprietate stabilă a vreunui model.
- **Ipoteză netestată** [5.6]: TiRex e antrenat cu vârfuri adăugate artificial (*spike augmentation*), iar Chronos-2 își transformă intrarea cu arcsinh. Ar putea explica de ce modelele noi filtrează anomaliile mari.
- **T5 și Moirai** (rulate pe 9 dec., raportate separat, nu intră în verdict): niciunul nu îndeplinește regula, nici pe model, nici în vreo celulă, în ambele citiri (`docs/PLAUS_design.md`, secțiunea 5). Verdictul rămâne pe cele 5 modele.

### H4: evenimente unice vs. recurente [3, 5.7, 6]
- **Designul:** aceeași anomalie apare în ultimele m perioade: m = 1 (unică), 2, 4 sau 8 (în fiecare perioadă, deci tipar). Remedierea se aplică doar pe **ultima** apariție, ca un detector care dă o alarmă falsă pe un eveniment recurent [5.7].
- **Regula, fixată înainte de rulare** [5.7]:
  - **F** (filtrează evenimentul unic): intervalul de încredere al lui E1 cu remediere stă în [−0,15; 0,15].
  - **K** (păstrează tiparul): limita de jos a raportului E8(cu remediere) / E8(fără remediere) e ≥ 0,8. K se aplică doar dacă E8(fără remediere) ≥ 0,5, adică modelul urma deja tiparul.
  - **Verdictul:** remedierea „distruge tiparul” dacă K pică în cel puțin jumătate din celulele în care F e îndeplinit.
- **Rezultat cheie** [5.7]:
  - Fără remediere, toate cele 7 modele urmează tiparul: E8 = 0,99–1,01.
  - Unele filtrează deja evenimentul unic. **Modelele disting deci unicul de recurent; diferă doar cât din evenimentul unic lasă să treacă.**
  - Majoritatea tratează deja m = 2 ca tipar: E2 0,47–1,05, cu E2 ≥ 0,5 în 13 din 14 celule.
- **nan_mask** [5.7]:
  - F e îndeplinit în toate cele 14 celule.
  - K pică în 4 din 14, toate la modelele care umplu NaN intern: TimesFM (0,54 / 0,74) și Moirai (0,61 / 0,14).
  - Cu NaN nativ, raportul e 0,92–1,00.
- **seasonal_med3** (mediana celor 3 perioade anterioare) trece 14/14, dar **prin construcție**: la m = 8, mediana perioadelor anterioare e chiar anomalia. Partea informativă e la m = 2, unde E2 e 0,01–0,14 [5.7].
- **Exploratoriu, cu interp pe modelele cu NaN nativ** [5.7]:
  - evenimentul unic e eliminat aproape la fel de bine (E1 ≤ 0,05 în 9 din 10 celule);
  - dar tiparul se pierde: raport 0,05–0,85;
  - pierderea lui TimesFM (0,54 / 0,74) cade în acest interval. Deci **pierderea vine din umplerea cu linie dreaptă, nu din model**.
- **De ce NaN e mai bun:** NaN îi spune modelului „nu știu ce a fost ieri”, așa că modelul se sprijină pe celelalte 7 apariții. Linia dreaptă îi spune „ieri n-a fost nimic”, așa că modelul vede un tipar care tocmai s-a oprit (notițele, poza 17; [5.7]).

---

## 7. Pilotul pe date reale

**Datele și designul** [5.8]:
- consumul orar de electricitate din Germania (SMARD, seria 410), Germania și cele 4 zone ale operatorilor de transport, ian.–nov. 2026;
- 100 de ferestre: 8 zile de context, prognoză pe ziua următoare, P = 24, câte 2 pe regiune și lună, fără sărbători, zile cu schimbarea orei și valori extreme;
- **fereastra reală e geamăna curată**, iar anomalia se injectează în ea.

**De ce consumul din Germania:** e public, are sezonalitate zilnică puternică, iar datele sunt publicate după antrenarea modelelor, deci modelele nu le-au văzut [8]. E și sursa folosită de TS-Arena.

**De ce bootstrap pe săptămâni ISO** (35 de clustere) [5.8]: regiunile se suprapun (Germania e suma zonelor), deci ferestrele din aceeași săptămână nu sunt independente. Un bootstrap simplu pe ferestre ar da intervale prea înguste. Reeșantionăm săptămâni întregi (*cluster bootstrap*).

### Experimentul A: există ecoul și pe date reale? [5.8]
- **Regula:** fiecare model primește o clasă față de pragul 0,3 (peste, sub sau nedecis). A replică dacă niciun model nu contrazice și cel puțin 5 din 6 replică. T5 e raportat, dar nu intră în regulă.
- **Verdict: A replică.** 6 din 6 modele replică, 0 contrazic. Diferența dintre grupul mare și cel mic e D = 0,29 [0,26; 0,32].
  - Exemple, cu media reală: Moirai 0,55, Bolt base 0,36, Bolt small 0,32, Chronos-2 0,31, TimesFM 0,18, TiRex 0,01, iar T5 0,47 (raportat).
- **Robustețea cu σ din MAD:** 4 din 6 replică. Bolt base și TimesFM trec de partea cealaltă a pragului, iar D = 0,20 [0,17; 0,22]. **Ordinea grupurilor rezistă; clasa față de pragul fix e fragilă**, pentru că depinde de mărimea absolută a anomaliei, ca și pe sintetic.
- **Controale:**
  - toate TSFM-urile bat seasonal naive (MAE 0,73–0,86 din al lui), deci ecoul nu vine din prognoze slabe;
  - parroting-ul nu e o referință bună aici: interogarea lui conține coada anomaliei.

### Experimentul B: H4 pe date reale [5.9]
- **Designul:** același burst, la m = 1 sau m = 8. Remedierea e pe ziua −1: untreated, nan_mask sau interp.
- **Regula:**
  - intră modelele cu NaN nativ care urmează tiparul (E8 ≥ 0,5);
  - (i) K cu nan_mask ≥ 0,8;
  - (ii) raportul cu nan_mask e mai mare decât cel cu interp.
- **Verdict: B replică.** 5 din 5 modele aplicabile trec. K e 0,92–0,99 cu nan_mask și între −0,22 și 0,50 cu interp.
- **Fixat înainte de rulare (amendamentul 2):** pe date reale, interp taie și cocoașa normală a zilei (seasonal naive dă −0,29 cu interp). Deci (ii) favorizează NaN și din acest motiv.
- **Moirai și TimesFM sunt doar raportate:**
  - TimesFM interpolează intern, deci nan_mask = interp (raport 0,58);
  - la Moirai, biblioteca uni2ts umple NaN cu media cauzală și îi dă modelului și masca. Raportul de 0,18 nu poate fi atribuit separat umplerii sau modelului.
- **Explorator:**
  - la m = 2, modelele copiază 0,63–0,89 fără remediere;
  - cu nan_mask ecoul scade la 0,02–0,31 (la modelele cu NaN nativ);
  - cu med3 scade la 0,02–0,08 la toate 7;
  - med3 la m = 1 e ușor negativ la originile de joi (−0,05…−0,03), pentru că între cele 3 zile anterioare e o duminică.

---

## 8. Remediile, pe scurt

| Remediu | Șterge evenimentul unic | Păstrează tiparul | Cost la alarmă falsă | Observații |
|---|---|---|---|---|
| nan_mask | da [5.5, 5.7, 5.9] | da, cu NaN nativ (0,92–1,00) | sintetic: mic la Chronos/TiRex, mare la TimesFM, Moirai [5.5]; real (B1): 1–7% la Bolt, Chronos-2, T5, dar TiRex 31%, TimesFM 51%, Moirai 121% | funcționează doar dacă modelul primește NaN nativ |
| interp | aproape [5.7] | nu (0,05–0,85 sintetic; ≤ 0,50 real) | sintetic +56–272% [5.5]; real (B1) +20–126% | taie și profilul zilnic pe date reale [5.9] |
| seasonal (y[t−P]) | da (~100% pe sintetic) | — | +0,4–2,2% [5.5] | pe sintetic e aproape garantat |
| seasonal_med3 | da | trece prin construcție [5.7]; nu știm încă ce face cu un tipar abia început | real (B1): +5–11% la toate, cel mai ieftin | singurul uniform pe toate 7 la m = 2 real |

**Esența pentru propunerea către profesor:** alegerea remediului, și a ferestrei lui, decide unde e linia dintre anomalie și tipar. Remediul trebuie potrivit cu felul în care modelul tratează valorile lipsă.

---

## 9. Limitările [7]
- Pe sintetic: o singură formă sezonieră și un singur nivel de zgomot.
- Pe real: un singur set de date și verdictul pe o singură configurație. Clasa față de 0,3 depinde de σ.
- Context fix (8 perioade) și o singură origine de prognoză per serie.
- Pentru anomaliile de lungime P nu există control în afara ferestrei.
- **Detectorul e simulat:** remediile folosesc poziția cunoscută a anomaliei. În practică trebuie un detector, iar el greșește.
- Plauzibilitatea: verdictul e pe 5 modele; T5 și Moirai sunt doar raportate (niciunul nu îndeplinește regula).
- Moirai rulează într-un mediu separat.
- T5 e stocastic: ±0,01 pe medie între seed-uri.

## 10. Pașii următori [8]
- Alte regiuni sau țări; seturi cu anomalii etichetate (UCR / TSB-AD).
- Compararea remediilor pe trei axe (ecoul eliminat, tiparele păstrate, costul unei alarme false): NaN, umplere sezonieră, curățare robustă clasică, *sanitizer*-ul din lucrarea ICLR 2027.
- De ce diferă P = 24 de P = 48: Chronos-2 și T5 copiază aproape deloc la P = 48 (0,44 → 0,01; 0,24 → 0,05), Moirai doar scade (0,44 → 0,26), iar Bolt small crește (0,30 → 0,54). Efectul depinde de model, nu doar de perioadă.
- Mecanismul: scalarea intrării, capetele de atenție care copiază (*induction heads*).
- Un remediu cu detector, pe date live, în TS-Arena.

---

## 11. Firul roșu (de spus în 30 de secunde)

> Anomaliile dintr-un context nu dispar doar pentru că s-au terminat. Unele TSFM-uri le repetă la aceeași fază a ciclului următor; asta e ecoul. Îl măsor cu gemeni contrafactuali: aceeași serie, cu și fără anomalie, prognozată de același model. Ecoul există la Chronos-Bolt și Moirai, e copiere de fază, nu inerție, și depinde de durata și mărimea anomaliei. Mascarea cu NaN îl șterge, și, la modelele care primesc NaN nativ, nu șterge tiparele care se repetă. Pilotul pe consumul de electricitate din Germania replică ambele rezultate, cu reguli fixate dinainte.

**Varianta actualizată (13 dec., aliniată cu prezentarea v2, ~35 de secunde):**

> Anomaliile dintr-un context nu dispar doar pentru că s-au terminat. Unele TSFM-uri le repetă la aceeași fază a ciclului următor; asta e ecoul. Îl măsor cu gemeni contrafactuali: aceeași serie, cu și fără anomalie. Modelele diferă mult: Chronos-Bolt și Moirai repetă o parte vizibilă, TiRex și TimesFM aproape nimic, dar dacă aceeași anomalie apare în fiecare zi, toate o tratează ca tipar și o prezic și pentru ziua următoare. Mascarea cu NaN șterge ecoul și păstrează tiparul doar la modelele care înțeleg NaN nativ. Pe consumul real din Germania, ambele rezultate se replică cu reguli fixate dinainte, iar remedierea are un preț care depinde de model: o alarmă falsă costă între 1% și 121% eroare în plus. Deci remediul se alege după model.
