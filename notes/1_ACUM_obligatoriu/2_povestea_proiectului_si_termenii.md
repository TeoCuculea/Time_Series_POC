# Povestea proiectului, pe înțelesul tuturor

Actualizat pe 2 ianuarie 2027. Partea 1 e povestea, partea 2 sunt termenii, partea 3 concluziile, partea 4 prezentarea.

---

## Partea 1. Povestea

### Întrebarea

Un model de prognoză preantrenat (un TSFM: Chronos, TimesFM, TiRex, Moirai) primește ultimele 8 zile de consum de energie și prezice ziua de mâine. **Dacă ieri a fost o anomalie (de exemplu o pană care a crescut consumul la prânz), ce face modelul cu ea? O uită sau o repetă mâine, la aceeași oră?** Cât din anomalie repetă modelul se numește **ecou**.

### Până pe 16 decembrie: POC-ul

- Am construit **gemeni**: aceeași serie, o dată curată și o dată cu anomalia adăugată de noi. Diferența dintre cele două prognoze arată exact efectul anomaliei, fără zgomot.
- Am definit **ecoul**: cât din anomalie apare în prognoză la aceeași oră, a doua zi. 1 înseamnă copie completă, 0 înseamnă nicio urmă.
- Am testat pe 100 de serii sintetice și pe 100 de ferestre reale de consum din Germania (SMARD, 2026). Rezultat: unele modele copiază mult (Moirai, Chronos T5, Bolt), TiRex aproape deloc.
- Am încercat **remedii**: anomalia e ascunsă (NaN), înlocuită printr-o linie (interp) sau înlocuită cu mediana ultimelor 3 zile (seasonal_med3). Am măsurat și **costul**: cât strică remediul dacă detectorul greșește și „repară” o zi normală.

**Nota: 2,5 din 5.** Profesorii au spus că evaluarea nu e clară și că lipsește comparația cu alte lucrări. Pe scurt, ecoul era o măsură inventată de mine, fără legătură cu ce cunoaște toată lumea.

### După 16 decembrie: legăm ecoul de măsurile standard

Planul nou are trei părți. Folosim măsurile pe care le folosește toată lumea (MAE, MASE, CRPS). Arătăm că ecoul **explică** de ce cresc ele. Ne comparăm cu o lucrare recentă („Anchor to Corrupted Context”), pe protocolul ei. Munca e împărțită în sarcini, T1–T5, pe care le rulează Claude Code.

| Sarcina | Ce face, pe înțeles | Stare |
|---|---|---|
| **T1** | Pe aceleași 100 de ferestre SMARD, măsoară cât de proastă devine prognoza față de realitate când anomalia e în context (MAE, MASE, CRPS), cu și fără remediu | gata și verificată |
| **T1b** | Același lucru pentru anomalii mai mici: 1σ și 3σ, pe lângă 5σ | gata și verificată |
| **T2** | Implementează protocolul din „Anchor” pe seturile standard (ETTh1, electricity, traffic, exchange-rate) și face o probă pe 10 ferestre | gata și verificată; a găsit o problemă la detector |
| **T3** | Rularea completă T2: 4 seturi × 100 de ferestre × 7 modele, cu oracol și cu detectorul MAD | gata și verificată; vezi fișierul 5 |
| **T4** | Monitorizarea: o alarmă pornește când consumul real iese din intervalul prognozei. Câte incidente repetate prinde și câte alarme false dă, cu și fără remediu | gata și verificată |
| **T5** | Figurile și tabelul final pentru prezentare | urmează |

### Cum s-au verificat rezultatele

Fiecare rezultat a trecut prin trei verificări:
1. **Claude Code își verifică singur munca.** Rulările noi trebuie să reproducă exact rezultatele vechi pe aceleași date (de exemplu, 119 din 119 potriviri la T1). Are și teste automate pentru fiecare formulă: peste 180 de teste trec.
2. **Predicțiile sunt scrise înainte de rulare.** Când o predicție iese greșită, o scrie deschis. Asta împiedică „ajustarea” poveștii după rezultate.
3. **Eu recalculez independent** cifrele din fișierele CSV, fereastră cu fereastră. La T1, T1b, T2, T3 și T4 s-au potrivit. O singură abatere, fără efect asupra concluziilor: la T4, corelația dintre ecou și alarmele pierdute la 1σ îmi iese 0,67, nu 0,71, din cauza unei egalități între două modele.

---

## Partea 2. Termenii

### Măsuri ale erorii

**MAE (Mean Absolute Error, eroarea absolută medie).** La fiecare oră te uiți cât de departe e prognoza de realitate, fără semn, și faci media. Dacă MAE = 600 MWh, prognoza greșește în medie cu 600 MWh pe oră. Se uită doar la o valoare: mediana prognozei.

**MASE (Mean Absolute Scaled Error).** Este MAE împărțit la MAE-ul metodei celei mai simple, „copiază ziua de ieri” (seasonal naive). MASE = 0,5 înseamnă că modelul e de două ori mai bun decât copierea zilei de ieri. MASE = 1 înseamnă că e la fel de bun. Avantajul: nu depinde de unități (MWh, grade, mașini), deci poți compara seturi de date diferite.

**Cuantile și interval.** Modelul nu dă un singur număr, ci un interval. **q10** e valoarea sub care realitatea cade cu 10% șanse, **q90** cu 90% șanse, iar **q50 (mediana)** e prognoza principală. Banda q10–q90 e zona umbrită din figuri: modelul spune „sunt 80% sigur că realitatea e aici”.

**Cum știm cât de sigur e un model? Din lățimea intervalului.** Modelul nu spune în cuvinte „sunt sigur”: o arată prin cuantile.
- Interval **îngust** (q10 = 98, q90 = 102): modelul e foarte sigur.
- Interval **lat** (q10 = 60, q90 = 140): modelul e nesigur.

Siguranța e însă **cinstită** doar dacă se confirmă în timp. Dacă modelul spune „80% sigur că e între q10 și q90”, realitatea trebuie să cadă în interval cam 8 zile din 10. Când cade mai rar, modelul e prea sigur pe el. Când cade aproape mereu, deși intervalul e foarte lat, e prea prudent. Asta se numește **calibrare**. CRPS le pedepsește pe amândouă: și intervalul greșit, și pe cel lat degeaba.

**CRPS (Continuous Ranked Probability Score).** Notează tot intervalul, nu doar mediana. Gândește-te la un meteorolog. Unul care spune „mâine 20 de grade, ±1” și nimerește e foarte bun. Unul care spune „între 0 și 40 de grade” are dreptate, dar nu e de folos. Unul care spune „sigur 30 de grade, ±1” și sunt de fapt 20 e cel mai rău. CRPS dă scorul în exact ordinea asta. Mai mic înseamnă mai bine. Exemplu, cu realitatea 100:

| Prognoză | q10 | q50 | q90 | Ce e | CRPS |
|---|---|---|---|---|---|
| A | 95 | 100 | 105 | corectă și strânsă | 0,67 (cel mai bun) |
| B | 60 | 100 | 140 | corectă, dar prea lată, nesigură fără motiv | 5,33 |
| D | 110 | 110 | 110 | un singur număr, greșit cu 10 | 10 (= MAE) |
| C | 115 | 120 | 125 | sigură pe ea și greșită | 17,33 (cel mai rău) |

A și B au aceeași mediană, deci același MAE, dar CRPS-ul lui B e de 8 ori mai mare: CRPS vede că intervalul e degeaba de lat. La o prognoză cu un singur număr (D), CRPS e chiar MAE-ul. CRPS e deci „MAE-ul pentru prognoze cu interval”. Calculul pas cu pas, inclusiv de unde vine ponderea 0,1, e în `2_pentru_intelegere/teorie_transformer_TSFM.md`, secțiunea 5.1.

**De ce contează la noi:** la TiRex, după anomalie, MAE-ul abia crește (1,10×), dar CRPS-ul crește cu 23% pe zi și cu 35% la orele anomaliei. Mediana stă pe loc, dar intervalul se lărgește: modelul devine nesigur fără motiv. MAE nu vede asta, CRPS da.

> **Pentru prezentare:** „MAE măsoară dacă prognoza e în locul bun. CRPS măsoară și cât de bine își estimează modelul nesiguranța. La TiRex mediana aproape nu se mișcă, dar intervalul devine de două ori mai lat. MAE nu vede asta, CRPS da.”

**GIFT-Eval: „examenul național” al modelelor de prognoză.** Gândește-te la bacalaureat: toți elevii primesc aceleași subiecte, cu același barem, ca notele să fie comparabile. GIFT-Eval face asta pentru TSFM-uri:
- **subiectele:** 97 de sarcini de prognoză, din 55 de seturi de date (energie, trafic, vreme, vânzări), adunate de Salesforce în 2024;
- **regulile:** care parte din fiecare serie e de test, cât de departe se prognozează, câte cuantile se dau;
- **baremul:** cum se calculează MASE și CRPS și cum se compară cu „copiază ziua de ieri” (seasonal naive);
- **clasamentul:** un tabel public în care fiecare model nou își trece notele.

**fev-bench** e un examen asemănător, făcut de Amazon (100 de sarcini).

**Ce am luat noi de la GIFT-Eval:** doar baremul, adică formula CRPS-ului. Nu i-am folosit datele. Așa, un CRPS calculat de noi se citește la fel ca unul din lucrările care raportează pe GIFT-Eval.

### Măsurile din lucrarea „Anchor”

**Degradare = MAE cu anomalie ÷ MAE curat.** 1 înseamnă că anomalia nu strică nimic, iar 3 înseamnă că prognoza e de 3 ori mai proastă.

**Recovery (recuperare)** arată ce parte din stricăciune repară remediul. 1 înseamnă că a reparat tot, 0 că n-a reparat nimic, iar o valoare negativă că a stricat mai rău.

**Clean cost (costul pe o zi normală)** arată cât strică remediul dacă e aplicat pe o zi fără nicio anomalie, adică o alarmă falsă. +5% înseamnă că prognoza e cu 5% mai proastă degeaba.

### De ce recovery „explodează” și de ce raportăm costul

Remediul șterge ziua marcată și pune altceva în loc: NaN, o linie sau mediana pe 3 zile. După ștergere, contextul arată **la fel**, fie că ziua conținea o anomalie, fie că era normală. Modelul primește deci același context și dă **aceeași prognoză** în ambele cazuri.

De aici, două consecințe:
1. **Costul pe zi normală se poate calcula și din ziua cu anomalie.** Când l-am recalculat așa, am obținut exact cifrele vechi din B1 (NaN: Moirai +121%, TimesFM +51%, Chronos-2 +1%). Asta confirmă că raționamentul e corect.
2. **Recovery nu aduce informație nouă:** recovery = 1 − cost / (degradare − 1). Când degradarea e aproape de 1, împarți la ceva aproape de 0 și rezultatul explodează. Se întâmplă în două situații:
   - **anomalia e mică.** La 1σ, anomalia crește eroarea lui Bolt base cu doar 9%, iar interp, aplicat pe o zi normală, o crește cu 55%. Recovery = 1 − 0,547 / 0,091 ≈ −5,0;
   - **modelul ignoră anomalia, oricât de mare e ea.** La TiRex degradarea e 1,10–1,12 la toate mărimile, iar recovery cu interp iese −9,8 la 1σ, −9,4 la 3σ și −11,6 la 5σ.

   Un „−9,8” spune că paguba făcută de remediu e de aproape 11 ori mai mare decât cea făcută de anomalie. Dar anomalia nu strica aproape nimic, deci comparația nu descrie cât de rău e remediul. De aceea regula e: **recovery se raportează doar unde degradarea e clar peste 1, iar altfel scriem „n/a”.** Măsura care separă cu adevărat remediile e **costul pe o zi normală**.

### Detectorul, recall și oracolul

În realitate, nimeni nu-ți spune unde e anomalia. Ai nevoie de un **detector** care s-o găsească, iar remediul se aplică doar acolo unde a marcat detectorul.

**Detectorul MAD**, cel simplu din „Anchor”: un punct e marcat dacă e foarte departe de valoarea tipică a contextului, adică mai departe de 5 MAD de mediană. MAD e „abaterea tipică”, varianta robustă a lui σ.

**Recall** = ce parte din punctele cu adevărat afectate prinde detectorul. Recall 40% înseamnă că a prins 4 din 10 puncte stricate.

**Problema găsită în proba T2.** Consumul urcă și coboară mult în fiecare zi, așa că „valoarea tipică ± 5 MAD” e o bandă foarte lată.
- **Vârfurile de 8σ** ies din bandă, deci sunt prinse 100%. Dar ele aproape nu strică prognoza.
- **Burst-ul (clopotul) de 1σ–5σ** rămâne în mare parte în bandă. Doar vârful clopotului iese, uneori. Recall: 0% la 1σ, 10% la 3σ, 40% la 5σ.
- **Saltul de nivel** mută ultimele 20% din context cu 3σ, dar valorile rămân în intervalul normal al zilei, deci recall-ul e 11%.

Așadar, tocmai la anomaliile care strică prognoza, remediul primește o mască aproape goală și nu repară aproape nimic. Dacă rulam așa, măsuram cât de slab e detectorul, nu cât de bun e remediul.

**Oracolul.** În învățarea automată, un **oracol** e o componentă imaginară care știe răspunsul corect. Aici: un detector perfect, care știe exact unde e anomalia. Îl putem avea pentru că anomalia am pus-o noi, deci știm unde e. E exact ce făceam în POC („detector simulat”). De aceea rulăm ambele variante:
- **cu oracol:** cât de bun e remediul dacă detecția e perfectă (cel mai bun caz posibil);
- **cu detectorul MAD:** cât rămâne în practică, cu un detector simplu și real;
- **diferența dintre ele** e **prețul detecției**: cât pierzi pentru că detectorul nu e perfect.

Asta răspunde și la limita pe care o aveam: „detectorul e simulat”. Acum arătăm ambele cazuri.

### Alți termeni

- **σ (sigma, abaterea standard):** cât variază de obicei seria. O anomalie de 5σ e foarte mare, una de 1σ e mică.
- **Fereastra de fază:** orele la care ar reapărea anomalia, adică aceleași ore, a doua zi.
- **Bootstrap pereche:** aceeași tragere la sorți e folosită pentru ambele variante comparate, ca diferențele dintre zile să se anuleze. Din tragerile repetate rezultă intervalul de încredere (de exemplu, 95%: [2,86; 3,70]).
- **Spearman (ρ):** cât de bine se potrivește ordinea a două lucruri. ρ = 1 înseamnă că ordinea e identică.

---

## Partea 3. Concluziile de până acum

1. **Ecoul explică eroarea.** Cu cât un model copiază mai mult anomalia, cu atât îi crește mai mult eroarea. Ordinea ecoului coincide exact cu ordinea degradării la cele 7 modele (ρ = 1,00). Pe SMARD, cu anomalie de 5σ, degradarea pe toată ziua merge de la 1,10× (TiRex) la 4,80× (Moirai).
2. **Media ascunde o parte din efect.** La orele în care reapare anomalia, eroarea e mai mare decât arată media. Pe SMARD, Bolt small are 4,71× la orele de fază și 3,25× pe toată ziua. Pe protocolul „Anchor” (T3, 96 de ore), la 5σ, Moirai are 1,37× pe tot orizontul și 2,51× la orele de fază.
3. **Mărimea anomaliei contează, dar diferit de la un model la altul.** Ecoul (ce parte din anomalie e copiată) pe datele reale SMARD și, în paranteză, media pe seturile standard din T3:

   | Model | 1σ | 3σ | 5σ | Pe SMARD |
   |---|---|---|---|---|
   | TiRex | 0,14 (0,25) | 0,00 (0,10) | 0,01 (0,04) | copiază puțin anomaliile mici, le ignoră pe cele mari |
   | TimesFM | 0,37 (0,25) | 0,34 (0,16) | 0,18 (0,10) | la 5σ ecoul e jumătate din cel de la 1σ |
   | Chronos-2 | 0,43 (0,24) | 0,33 (0,19) | 0,31 (0,20) | scade puțin |
   | Bolt small | 0,38 (0,28) | 0,32 (0,23) | 0,32 (0,21) | scade puțin |
   | Chronos T5 | 0,53 (0,21) | 0,47 (0,11) | 0,47 (0,06) | scade puțin |
   | Bolt base | 0,24 (0,27) | 0,29 (0,20) | 0,36 (0,19) | crește |
   | Moirai | 0,47 (0,32) | 0,50 (0,27) | 0,55 (0,25) | crește |

   **Nu spune „modelele noi filtrează anomaliile mari”.** Pe SMARD filtrează clar TiRex și TimesFM. Moirai 2.0, tot din 2025, copiază chiar mai mult. Pe seturile standard ecoul la 5σ e mai mic decât la 1σ la toate modelele, cel mai mult la TiRex, T5 și TimesFM.
4. **Remediul trebuie ales după model.** Mediana pe 3 zile e ieftină la toate modelele (+5% până la +11% pe o zi normală). NaN e foarte bun doar la modelele care îl înțeleg nativ (+1% la Chronos-2), dar scump la Moirai (+121%) și TimesFM (+51%). Interpolarea e scumpă peste tot.
5. **Detecția e veriga slabă (T3).** Pe seturile standard, la clopotul de 3σ, mediana pe 3 zile repară 0,91–1,00 din pagubă dacă știe exact unde e anomalia (la modelele unde paguba e destul de mare ca să fie măsurată). Cu detectorul MAD repară doar între −0,31 și 0,24.
6. **O anomalie care a fost și ieri scapă de alarmă (T4).** O oră dă alarmă dacă valoarea reală iese din intervalul q10–q90. La 5σ, pe SMARD:

   | Situația | Ore din anomalie prinse |
   |---|---|
   | anomalia apare prima dată | 87–91% |
   | a fost și ieri, fără remediu | 22–34% (Bolt, Chronos-2, T5, Moirai); 71% TimesFM; 79% TiRex |
   | a fost și ieri, context reparat cu mediana pe 3 zile | 89–92% |

   Cauzele sunt două: modelul copiază anomalia, iar intervalul lui devine de 2,2–5,7 ori mai lat. Dacă în loc de interval folosești eroarea la pătrat (ca Zhu et al.), pierderea e mică: cel mult 0,13 AUC-PR la 1σ și 0,07 la 3σ și 5σ. Limite: a doua apariție e identică cu prima, iar remediul știe exact unde a fost anomalia.

---

## Partea 4. Cum arată prezentarea

Conceptul, apoi câteva concluzii, fiecare cu o cifră:

1. **Problema** (o figură): o anomalie de ieri reapare în prognoza de azi, la aceeași oră.
2. **Ce măsor:** eroarea standard (MAE, CRPS) și ecoul, care arată unde și de ce crește eroarea.
3. **Concluzia 1:** ecoul explică eroarea (ρ = 1,00; degradare de la 1,1× la 4,8×).
4. **Concluzia 2:** la orele anomaliei eroarea e mult mai mare decât arată media, inclusiv pe protocolul „Anchor” (T3).
5. **Concluzia 3:** remediul se alege după model; mediana pe 3 zile e ieftină peste tot; prețul detecției (oracol față de MAD).
6. **Aplicabilitate și pași următori:** alarma ratată din T4, sărbătorile, mecanismul, TS-Arena.

---

## Anexă: idei de mecanism, pentru după 13 ianuarie

Pentru înțelegere sunt utile, dar nu intră în planul până pe 13 ianuarie:
- **Scalarea și arcsinh la Chronos-2.** Ipoteză: comprimarea valorilor mari ar explica de ce Chronos-2 filtrează anomaliile mari. Detaliul exact al transformării trebuie verificat în articolul Chronos-2 înainte să-l spui.
- **Patch-ul de 16.** Ipoteza „anomaliile mai scurte decât un patch se pierd” e slabă la noi. Burst-ul P/2 are 12 ore, deci e tot mai scurt decât un patch, și totuși e copiat. Testul cu mutarea peste granițele patch-urilor a arătat deja că nu e un efect de patch. **Nu o folosi ca explicație.**
- **Atenția la aceeași fază (induction heads).** E cel mai bun candidat. Experimentul cu ponderile de atenție la Bolt e pasul următor după prezentare.
