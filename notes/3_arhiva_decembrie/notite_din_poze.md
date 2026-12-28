# Notițele din poze, transcrise

Sursa: cele 17 poze din `Downloads/TSFM Theory` (6 dec. 2026), în ordinea fotografiilor. Textul e transcris fidel, cu ortografia îndreptată. Pasajele marcate **⚠** diferă de docx sau de cod, sau sunt imprecise; explicația e în `verificari_consistenta.md`.

---

## Poza 1 (17:57:05): Time Series Foundation Models (TSFM)

- Modele de AI preantrenate pe volume mari de date secvențiale în timp, capabile să facă prognoze generalizate (zero-shot sau few-shot), fără să fie nevoie de antrenare separată de la 0 pentru fiecare serie.
- Se folosesc la: prognoza vânzărilor/cererii, mentenanță predictivă, energie, finanțe.
- Exemple: Chronos, TimesFM, Moirai, IBM Granite TTM, Toto, TimesFM (bis).
- Serie temporală = numere măsurate la rând în timp.
- Foundation model = model mare, antrenat o singură dată pe foarte multe date, pe care apoi îl folosești la sarcini noi fără să-l mai antrenezi.
- Antrenat pe milioane de serii din tot felul de domenii, a învățat cum arată în general seriile: că urcă și coboară, că au cicluri și trenduri. Primește o serie nouă, pe care n-a văzut-o niciodată, și îți spune cum va continua; nu mai trebuie antrenat pe ea.
- Se face scalare și tokenizare. Două moduri de tokenizare:
  - **⚠** pe intervale (Chronos): împarți fiecare valoare la media seriei; fiecare număr e pus în unul din 4096 de „sertare” (categorii), iar numărul sertarului devine token;
  - pe bucăți (patching; TimesFM, Moirai): tai seria în bucăți de câteva valori, de exemplu 16; fiecare bucată devine un singur token, sub forma unui vector de numere. E mai eficient: mai puține tokene.

## Poza 2 (17:57:20)

- Dacă în serie apare un vârf de 200, media crește brusc, deci și valorile normale sunt împărțite la alt număr și ajung în alte sertare. Anomalia poate schimba felul în care modelul „vede” toată seria, nu doar punctul anormal.
1. **Normalizare**: modelul împarte seria la medie sau o scalează înainte de tokenizare.
2. **Prognoză pe mai mulți pași**:
   - autoregresiv: prezice un pas, îl adaugă la context, continuă; refolosește propriile prognoze ca intrare;
   - direct: prezice tot orizontul deodată.
   (Notă pe margine: „reacționează diferit la anomalii”.)
3. **Atenția, la nivel intuitiv**: fiecare token „se uită” la celelalte și decide cât de relevante sunt → poate găsi o perioadă asemănătoare din trecut și o copiază → parroting.
4. **Prognoză probabilistică**: cuantile, intervale, acoperire (cât de des cade valoarea reală în interval).
5. **Metrici**: MAE (eroarea medie absolută); MASE (eroarea împărțită la cea a lui seasonal naive; < 1 = mai bun decât referința, > 1 = mai slab); **⚠** CRPS („ca MASE, dar pentru prognoze probabilistice”).
6. **Detectarea anomaliilor prin prognoză**: prognozezi, compari cu realitatea, iar o eroare mare devine alarmă. Ecoul produce alarme false: modelul prezice o anomalie care nu mai vine.

## Poza 3 (17:57:35)

7. **Tipuri de anomalii**: punctuală (un vârf); colectivă (o secvență ciudată); contextuală (o valoare normală în general, dar nu în acel moment).
8. **Evaluare corectă și leakage**: un TSFM poate să fi văzut la preantrenare datele de test. De aceea începi cu date sintetice: știi că nu le-a văzut.
- **Metodă naivă (baseline)**: cea mai simplă prognoză posibilă; nu învață nimic și doar repetă o valoare din trecut („mâine va fi ca azi”, seasonal naive).
- **Zhang & Gilpin**:
  - zero-shot forecasts: predictions generated for a new time series without training or fine-tuning the model on that specific dataset;
  1. pre-training: models learn temporal patterns, seasonality and trends across large collections of real and synthetic time series;
  2. inference-only rollout: no gradient updates, per-series training loops or manual hyperparameter tuning are required for a new target series;
  3. generalization: temporal patterns learned during pretraining are applied out of the box on unseen domains, frequencies or series.
  - TSFMs outperform classical deep learning models in forecasting chaotic dynamical systems.

## Poza 4 (17:57:58): Why?

- Chronos employs a simple strategy when forecasting chaotic systems → context parroting. The other models perform comparatively poorly and all exhibit a tendency to underestimate the oscillation by quickly converging towards the mean.
- **Context parroting**: scans the context for nearly repeating motifs and copies the part of the context following the best-matching motif as its prediction ⇔ an in-context nearest-neighbor algorithm, which is easy to implement during in-context computation.
- Current TSFMs do not fully utilize information in the context data, and thus have significant room for improvement.
  1. context parroting for zero-shot forecasting of dynamical systems;
  2. context parroting outperforms leading TSFMs in predicting chaotic systems / reveals common failings;
  3. (✱) explain the in-context neural scaling law between forecast accuracy and context length, linking the scaling coefficient to the fractal dimension of the underlying attractor.
- **Sistemul Lorenz** („fluture”): model simplificat al convecției din atmosferă: aerul încălzit de jos urcă, se răcește și coboară.

## Poza 5 (17:58:15): Ce e un sistem haotic?

(Notă sus: „potriviri aproximative”; „orice sistem haotic e dinamic, nu și invers; sistem neliniar”.) Îndeplinește 3 condiții în același timp:
1. E determinist: nu există nimic aleator; aceeași stare inițială dă mereu același viitor.
2. E extrem de sensibil la starea inițială: o diferență minusculă crește exponențial, până când cele 2 traiectorii nu mai au nimic în comun (efectul fluture).
3. Rămâne mărginit, dar nu se repetă niciodată: sistemul stă pe „fluture”, dar nu trece de 2 ori exact pe același drum.
- **Sistem dinamic**: orice sistem a cărui stare se schimbă în timp după o regulă fixă. Starea = set de numere care descrie complet sistemul la un moment dat. Regula = cum se calculează starea următoare din cea de acum (ecuație diferențială sau formulă). Traiectoria = drumul pe care îl parcurge starea în timp.
- În timp, traiectoria unui sistem dinamic ajunge de obicei într-o zonă unde rămâne, numită **atractor**; forma atractorului îți spune tipul de comportament.
- O serie temporală = măsurarea unei singure variabile dintr-un sistem dinamic, de-a lungul timpului.
- O anomalie = perturbare care scoate traiectoria pentru scurt timp de pe atractor. Un sistem real revine pe atractor. Modelul „ține minte” perturbarea și o reproduce ca și cum ar face parte din atractor.

## Poza 6 (17:58:47): pag. 2 (✱)

- Autorii explică de ce prognozele se îmbunătățesc când dai modelului un context mai lung, și cât de repede.
1. **Scaling law** (lege de scalare): spune cum se îmbunătățește performanța când crești o resursă.
2. „**In-context**”: resursa nu mai e mărimea modelului sau a datelor de antrenare, ci lungimea contextului (câtă istorie îi dai modelului în momentul prognozei). Autorii arată că eroarea pe un pas și distanța până la cel mai apropiat fragment asemănător urmează ambele legi de putere în lungimea contextului: primele dublări aduc mult, cele de mai târziu tot mai puțin. (Pe margine: „la fiecare dublare a contextului, eroarea scade cu același procent”.)
3. **De ce se întâmplă asta la parroting**: cu un context mai lung ai mai multe fragmente candidate, deci cea mai bună potrivire e mai apropiată de momentul actual, iar copierea ei dă o prognoză mai bună.
4. **Unde intervine dimensiunea fractală** (cât spațiu ocupă o formă): o măsură matematică a complexității și a gradului de umplere a spațiului de către un obiect geometric (un fractal), cu o valoare adesea fracționară (nu întreagă). Arată cum se schimbă detaliile sau mărimea unei forme când o privești la scări diferite. Cât de repede se apropie cea mai bună potrivire depinde de cât de împrăștiate sunt stările posibile ale sistemului; atractorii haotici au dimensiune neîntreagă → fractali. Autorii obțin, pentru sistemele ergodice, că distanța până la cel mai apropiat vecin scade ca L^(−1/d_cor), unde d_cor = dimensiunea de corelație, panta dată de geometria sistemului.
- **Pe scurt**: un atractor mai simplu înseamnă că eroarea scade mai repede cu mai mult context; viteza de scădere e cu atât mai mică cu cât dimensiunea atractorului e mai mare.

## Poza 7 (17:58:59)

- **Timpul Lyapunov**: într-un sistem haotic, o eroare mică crește exponențial; viteza de creștere se numește exponentul Lyapunov λ; timpul Lyapunov = 1/λ, intervalul după care eroarea se înmulțește cu e ≈ 2,72. Exemplu: eroare inițială 0,001; după un timp Lyapunov ajunge la cca 0,0027; după 10 timpi s-a înmulțit cu e¹⁰ ≈ 22.000 și ajunge la 22, adică eroarea e cât sistemul. În paper, e unitate de măsură ca să poată compara sisteme cu viteze diferite.
- **Delay embedding (teorema lui Takens)**: ai o serie dintr-o singură variabilă, de exemplu 1, 3, 2, 5, 4, 6; cu D = 3 o tai în ferestre consecutive: [1,3,2], [3,2,5], [2,5,4], [5,4,6]. Fiecare fereastră e un punct într-un spațiu cu 3 dimensiuni.
- Teorema lui Takens spune ceva surprinzător: dacă seria vine dintr-un sistem determinist și D e suficient de mare, aceste puncte reconstruiesc forma atractorului complet, chiar dacă ai măsurat o singură variabilă. Consecință practică: două ferestre asemănătoare înseamnă 2 stări asemănătoare.
- **Induction heads**: capete de atenție din transformere (LLM) care fac următorul lucru: găsesc apariția anterioară a tokenului curent, se uită ce a urmat după ea și prezic același lucru.

## Poza 8 (17:59:14)

- **sMAPE**: eroare procentuală simetrică. Pentru fiecare pas se calculează |real − prognozat| / ((|real| + |prognozat|)/2), apoi se face media pe toți pașii. Scara merge de la 0 (prognoză perfectă) la 200 (cel mai rău). A prezice media unui zgomot alb dă un sMAPE de ~200: raportul e |y| / (|y|/2) = 2, adică 200%.
- **Dimensiunea de corelație**: dimensiunea unui atractor estimată pe date: numeri câte perechi de puncte sunt mai apropiate de r, apoi vezi cum crește numărul lor când mărești r (∝ r^D).
- **Atractor**: zona în care ajung toate traiectoriile, indiferent de unde pornesc; e o formă.
- Mai multă istorie înseamnă o potrivire mai bună pentru momentul de acum, o potrivire mai bună înseamnă o prognoză mai bună, iar fiecare dublare de istorie aduce același procent de îmbunătățire.
- **Ergodicitate**: o traiectorie lungă trece prin fiecare zonă a atractorului cu o frecvență stabilă. Zonele rare rămân rare și cele dese rămân dese, indiferent cât de mult ar continua traiectoria.

## Poza 9 (17:59:22)

- Când anomalia e chiar în fragmentul-interogare (ultimele D puncte), algoritmul nu are o potrivire bună și va alege ceva care seamănă doar vag, deci prognoza poate ieși ciudată (ecou), dacă anomalia e în urmă.
- Induction heads formed from training on natural language happen to be also effective for predicting time series → they can also implement context parroting.
- Context parroting uses the last D tokens of the context to query the remaining context; D = number of delayed states in a delay embedding (teorema lui Takens); embedding dimension ⇔ query length. Ia ultimele D valori, caută în context fragmentul cel mai apropiat de ele și copiază ce a urmat după el.
- **Staționaritatea**: o serie e staționară dacă regulile ei statistice nu se schimbă în timp: media, variația și tiparele rămân aceleași oricând te-ai uita. Exemplu: temperatura de la an la an nu e staționară (încălzire, în creștere).
- (Python) `**` în fața unui dicționar → despachetează-i perechile cheie–valoare aici. Tuplu vs listă: lista se poate modifica după creare, tuplul nu (valori care nu trebuie schimbate). `lista = [1,2,3]; lista[0] = 99; lista.append(4)` → [99,2,3,4]; `tuplu = (1,2,3); tuplu[0] = 99` → TypeError; tuplul nu are `append`; un tuplu poate fi cheie în dicționar.

## Poza 10 (17:59:47)

- σ = deviația standard, σ² = varianța; σ = √(Σ(xᵢ − μ)² / N).
- Media unui sinus pe o perioadă completă e 0, deci abaterile sunt chiar valorile lui. sin²(x) = (1 − cos 2x)/2 și media lui cos e 0 pe o perioadă ⇒ media lui sin²(x) = 1/2; media lui sin(x) = 0. Tabel: x = 0, π/2, π, 3π/2 → sin(x) = 0, 1, 0, −1.
- Varianța sumei pătratelor (media seriei e 0): media (a+b)² = media a² + media b² + 2·media(a·b) (termenul încrucișat).
- **Oscilație** = o mișcare care merge și se întoarce în jurul unei poziții de mijloc. **Perioada** = timpul/numărul de pași după care oscilația se repetă exact. **Faza** = poziția în interiorul ciclului: pas mod P (la câți pași se repetă tiparul).
- **Poziția anomaliei în context și a ferestrei de ecou**: start = context − k·perioadă + offset; k = distanța în perioade (câți pași în urmă a fost anomalia); offset = faza.

## Poza 11 (17:59:59)

- `hanning(N)` dă N valori în formă de clopot; doar prima și ultima sunt mereu 0.
- ecou = media(prognoza cu anomalie − prognoza curată) / numitor; numitorul trebuie să fie tot o medie pe pași.
- h = orizontul: câți pași în viitor trebuie prognozați; h = P (24).
- (Python) indici negativi: numără de la sfârșit, ultimele valori. `np.tile`: lipește lista de `reps` ori, una după alta, și păstrează doar primele `[:h]` dacă a ieșit prea lungă. `axis` spune pe ce direcție strângi tabelul: `axis=0` strânge rândurile → o valoare pe coloană; `axis=1` strânge coloanele → o valoare pe rând.
- ecou = 1/n_perioade la medie (oricât de mare ar fi anomalia sau forma seriei); la mediană e aproape ignorată. ecou = diferență / anomalie.
- Parroting la medie: ecou 1 la câteva serii, ecou 0 la restul.
- La TSFM, cuantilele exprimă incertitudinea prognozei: q = 0,1 = 45 → cred că sunt doar 10% șanse să fie sub 45; q = 0,5 = 50 → cea mai probabilă valoare de mijloc; q = 0,9 = 56 → cred că sunt doar 10% șanse să fie peste 56.

## Poza 12 (18:00:16)

- Facem media abs (valoarea absolută) pentru că media s-ar anula și ar ieși mai mică decât perturbarea. Aici ne interesează cât s-a schimbat prognoza, nu în ce direcție. (Sus: „modelul a fost afectat, doar că nu a repetat anomalia”.)
- Contează: ecou → aproape de 1, a fost copiat; control (în afara ferestrei) → că nu a fost afectat restul prognozei; ≈ 0 contează. Separăm ecoul de fază al anomaliei ⇐ mișcarea generală.
- Ce face modelul? (in_win / out_win / interpretare): repetă anomalia la faza ei: mare / ≈ 0 / ecou; ridică toată prognoza: 0,2 / 0,2 / contaminare generală; ignoră anomalia: ≈ 0 / ≈ 0 / filtrare.
- in_win = media lui d în fereastră, cu semn; in_abs = media lui |d| în fereastră; out_win = media lui |d| în afara ferestrei (controlul).
- d = diferența dintre prognoze împărțită la anomalie, calculată pe fiecare pas.
- TSFM întorc formatul (batch, horizon, 3) (q0,1, mediana, q0,9); baseline-urile doar mediana.
- Unități de anomalie: 1 = mediana s-a mutat cât toată anomalia (copie completă).
- echo = cât s-a mutat mediana, în unități de anomalie. abs_in = cât s-a lărgit intervalul, în aceleași unități; arată cât de mult din anomalie s-a transformat în incertitudine. ratio_in = de câte ori e mai lat intervalul față de cel curat.

## Poza 13 (18:00:28)

- Tabel: echo 0 = mediana nu s-a mișcat, modelul a ignorat anomalia; echo 1 = mediana s-a mutat cât toată anomalia, copie completă ca seasonal naive. abs_in 0 = intervalul nu s-a lărgit; abs_in 1 = intervalul s-a lărgit cât toată anomalia.
- echo ≈ 0, abs_in = 0,5: nu copiază anomalia, dar modelul devine mai nesigur („nu știu sigur dacă se repetă”, așa că lărgesc intervalul).
- Ce vrei să afli → te uiți la: cât de nesigur e modelul în mod normal (zgomot) → w_c; cât reacționează modelul la anomalie → abs_in; cât de vizibil e efectul pentru utilizator → ratio_in.
- **Bootstrap**: interval de încredere; anulează variația între serii. **⚠** (Pe margine: „reeșantionare 100 valori”; „cât de mult s-ar schimba media ecoului dacă am repeta experimentul cu alte 100 serii”.)
- **Exceedance**: iese anomalia din interval? Ipoteza la plauzibilitate: copiază mai ușor modelele?
- **Persistence**: e chiar copiere de fază? Efectul din fereastra de ecou vine din faptul că modelul repetă tiparul de acum o perioadă, sau doar continuă ultimele valori văzute (inerție)? Prin mutarea anomaliei mai departe de prognoză: copiere de fază → efectul se mută cu fereastra; inerție → rămâne la începutul prognozei. ⇒ E copiere de fază; ecoul scade totuși cu distanța.

## Poza 14 (18:01:05)

- **Masking**: remediul H3 și efectul lui. Întrebare: dacă reparăm anomalia înainte de prognoză, dispare ecoul? Și cât costă dacă reparăm un segment normal? Cum: cinci variante: niciuna, NaN, NaN doar pe centru, interpolare, perioada anterioară; plus test de alarmă falsă pe serii curate. Rezultat: **⚠** NaN elimină 95–100% din ecou; o alarmă falsă costă puțin la Chronos (și TiRex), dar mult la TimesFM, pentru că umple golul cu o linie dreaptă.
- **Plausibility**: ce face o anomalie să fie copiată? Întrebare: modelele copiază doar anomaliile care par plauzibile, adică rămân în intervalul normal al seriei? Cum: aceeași anomalie mutată în 8 puncte ale ciclului, cu amplitudini variate, plus o regulă de decizie fixată înainte de rulare. Rezultat: ipoteza e respinsă. Contează mărimea anomaliei, nu dacă iese din interval. (Notă: „se mută doar sinusoida”.)
- Bootstrap pe serii: unele copiază ușor anomalia, altele greu, din cauza fazei și a zgomotului. Remediul: masca. Comparația pe perechi: înainte și după aplicarea măștii, pe aceeași serie. Pentru fiecare serie calculăm cât a scăzut ecoul pe ea, apoi facem media acestor scăderi: 1 − media ecoului cu mască / media ecoului fără mască. (Notă: „e în fereastra de fază − out > 0 → pozitiv ecou”.)

## Poza 15 (18:01:15)

- **Momentul prognozei** (în figura explicativă): în stânga contextul, cu ultimele 2 perioade din 8; în dreapta e prognoza, o perioadă.
- **Anomalia**: plasată la k = 1, adică în ultima perioadă din context.
- **Gap**: distanța dintre sfârșitul anomaliei și momentul prognozei; la gap = 0, anomalia „atinge” prognoza.
- **Fereastra de fază**: e exact P pași mai târziu decât anomalia, deci la aceeași fază. Aici se măsoară ecoul (echo_phase).
- **Începutul prognozei**: locul unde ar apărea efectul dacă ar fi doar inerție (echo_start).
- Lățimea intervalului scade cu √n, n = numărul de serii: Var(medie) = n·σ²/n² = σ²/n (varianța unei sume, pentru suma a n ecouri); SD(medie) = σ/√n.
- **R²**: fracțiunea din variația unei mărimi pe care o explică un factor; aici, ecoul explicat doar de amplitudine.

## Poza 16 (18:01:35)

- Ecoul se măsoară față de mărimea unei singure apariții. Cu o remediere vrem lucrurile astea: să filtreze evenimentul unic (E1 cu remediere ≈ 0); să nu strice tiparul (E8 cu remediere rămâne aproape de E8 fără remediere).
- K = E8(remediere) / E8(fără), care să aibă limita de jos a CI ≥ 0,8; detectorul simulat marchează mereu doar ultima apariție, ca o alarmă falsă pe un eveniment care de fapt se repetă.
- 2 experimente: testul F verifică dacă o remediere șterge o anomalie unică, iar K verifică dacă păstrează un tipar real.
- **Ce vrem să arătăm? Teza are 3 pași:**
  1. Ecoul există: o anomalie din context lasă un ecou în prognoză. Unele modele o copiază în prognoză la aceeași oră a zilei, altele nu; diferă între familii de modele.
  2. Se poate repara: dacă un detector marchează anomalia și o ascundem cu NaN, ecoul dispare.
  3. Repararea nu strică ce e real: dacă detectorul greșește și marchează un eveniment care de fapt se repetă (un tipar real), repararea nu trebuie să-l șteargă.

## Poza 17 (18:01:45)

- E1 și E8: ecoul mediu la m = 1, respectiv la m = 8.
- F (filtrează evenimentul unic): intervalul de încredere pentru E1 e în întregime în [−0,15; 0,15], adică ecoul a dispărut practic.
- K (păstrează tiparul): raportul E8(remediere) / E8(fără remediere) are limita de jos a intervalului ≥ 0,8, adică remedierea păstrează cel puțin 80% din tipar. K se aplică doar dacă E8(fără remediere) ≥ 0,5, adică doar dacă modelul urma tiparul de la început.
- NaN îi spune modelului „nu știu ce a fost ieri”, așa că modelul se sprijină pe celelalte 7 zile. Linia dreaptă îi spune „ieri nu a fost nimic”: modelul vede atunci un tipar care tocmai s-a oprit, iar modelele pun de obicei mult accent pe ziua cea mai recentă.
- MAD (median absolute deviation) măsoară cât diferă o zi de ziua precedentă la aceeași oră.
