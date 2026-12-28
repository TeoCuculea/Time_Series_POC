# Teoria de care ai nevoie ca să explici fluent

Fiecare secțiune are: ideea, un **exemplu calculat de mână** (cu numere ilustrative, nu rezultate) și o **întrebare de verificare**. Răspunsurile sunt la final, ca să încerci întâi singur.

---

## T1. Cum „vede” un TSFM o serie

**Ideea.** Înainte să facă orice, modelul **scalează** seria: o împarte la o mărime de scară, de exemplu media valorilor absolute din context. Apoi o **tokenizează**:
- Chronos T5 pune fiecare valoare scalată într-un „sertar” (*binning*);
- celelalte modele taie seria în bucăți (*patching*), iar fiecare bucată devine un token.

**Atenția** (*attention*) lasă fiecare token să „se uite” la ceilalți. Așa poate găsi o perioadă asemănătoare din trecut și o poate copia.

**De ce contează pentru anomalii.** Anomalia nu e doar un punct ciudat. Ea schimbă **scara** întregii serii, deci și cum arată valorile normale pentru model.

**Exemplu.** Contextul are valorile normale 10, 12, 10, 8.
- Media valorilor absolute e 10, deci scalate devin 1,0; 1,2; 1,0; 0,8.
- Dacă una dintre ele devine 50 (o anomalie), contextul devine 10, 50, 10, 8, cu media 19,5.
- Valorile normale scalate devin 0,51; 0,51; 0,41. Tot contextul „arată” acum altfel pentru model.

**Verificare T1.** De ce poate o anomalie să afecteze prognoza chiar și la modelele care nu o „copiază” deloc?

---

## T2. Gemenii și d(h)

**Ideea.** Rulezi același model pe două serii identice, una cu anomalie și una fără. Orice diferență între prognoze vine din anomalie.

d(h) = (prognoza cu anomalie(h) − prognoza curată(h)) / mărimea medie a anomaliei.

**Exemplu.** Anomalia injectată are valorile 0, 2, 4, 2, 0 (media 1,6). În fereastra de fază, prognozele sunt:

| pas | curată | cu anomalie | diferență | d = dif / 1,6 |
|---|---|---|---|---|
| 1 | 10,0 | 10,0 | 0,0 | 0,00 |
| 2 | 12,0 | 13,0 | 1,0 | 0,63 |
| 3 | 14,0 | 16,0 | 2,0 | 1,25 |
| 4 | 12,0 | 13,0 | 1,0 | 0,63 |
| 5 | 10,0 | 10,0 | 0,0 | 0,00 |

Ecoul e media lui d: (0 + 0,63 + 1,25 + 0,63 + 0) / 5 = **0,50**. Modelul a repetat jumătate din anomalie.

**Verificare T2.** Dacă modelul copia exact anomalia (diferențele 0, 2, 4, 2, 0), cât ar fi ecoul? Cât ar fi d la vârf?

---

## T3. De ce împărțim la medie, nu la vârf

**Ideea.** Ecoul e o **medie** pe fereastră, deci și numitorul trebuie să fie o medie pe aceiași pași. Atunci o copie perfectă dă ecou exact 1, oricare ar fi forma anomaliei.

**Exemplu.** Clopotul 0, 2, 4, 2, 0 are vârful 4 și media 1,6. La o copie perfectă:
- împărțit la medie: ecoul = 1,6 / 1,6 = **1**;
- împărțit la vârf: ecoul = 1,6 / 4 = **0,4**. O copie perfectă ar părea un ecou slab.

Consecința: **d la vârf** poate trece de 1 (aici 4/1,6 = 2,5) chiar la o copie perfectă. Media nu trece. Nu confunda un vârf de d peste 1 cu o „supra-copiere”.

**Verificare T3.** Pentru o treaptă de nivel (toate valorile 3), cât sunt media și vârful? Contează aici ce alegi?

---

## T4. Baseline-urile cu valori cunoscute

**Ideea.** Fiecare baseline are un ecou pe care îl poți calcula pe hârtie. Dacă codul dă altceva, codul e greșit. Asta e poarta (*gate*).
- **Seasonal naive** copiază ultima perioadă. Dacă anomalia e în ultima perioadă (k = 1), o copiază toată: **ecou 1**.
- **Media pe fază, 8 perioade:** anomalia e într-una din cele 8, deci media crește cu anomalia / 8: **ecou 1/8 = 0,125**.
- **Mediana pe fază:** din 8 valori, una singură mare nu mută mediana: **ecou ≈ 0**.

**Exemplu.** La faza dată, cele 8 zile au valorile 10, 10, 10, 10, 10, 10, 10 și 10 + 8 (anomalia, ziua −1).
- Media e 10 + 8/8 = 11, deci diferența e 1 și ecoul e 1/8.
- Mediana e 10, deci diferența e 0.
- Seasonal naive dă 18, deci diferența e 8 și ecoul e 1.

**Verificare T4.** La m = 8 (anomalia în toate cele 8 zile), cât e ecoul mediei? Dar al medianei? Dar la m = 4?

---

## T5. Fereastra de fază și controlul

**Ideea.** Fereastra de fază e locul unde anomalia s-ar repeta, la exact P pași după ea. Controlul e media lui |d| în afara ferestrei.
- ecou mare și control ≈ 0: modelul copiază faza;
- ecou ≈ control, ambele moderate: modelul ridică toată prognoza;
- ambele ≈ 0: modelul ignoră anomalia.

**Exemplu.** P = 24, iar anomalia ține 12 pași, între pașii 5 și 16 ai ultimei zile. Fereastra de fază e la pașii 5–16 ai zilei prognozate. Controlul se calculează pe pașii 0–4 și 17–23.
- Dacă d e 0,6 în fereastră și 0,02 în afară: copiere de fază.
- Dacă e 0,2 peste tot: contaminare generală.

**Verificare T5.** De ce nu poți calcula controlul la o anomalie de lungime P?

---

## T6. Persistență sau copiere de fază

**Ideea.** Muți anomalia mai departe de origine, prin gap-uri de 0, P/8, P/4 și P/2.
- La **persistență** (inerție), efectul rămâne la **începutul** orizontului, oriunde ar fi anomalia.
- La **copierea de fază**, efectul **se mută** odată cu fereastra de fază.

**Exemplu.** P = 48, iar anomalia se termină la 0, 6, 12 sau 24 de pași înainte de origine. Dacă vârful lui d(h) apare la h = 0, 6, 12 sau 24 (urmărește anomalia), e copiere de fază. Dacă apare mereu la h = 0–3, e persistență.

**Verificare T6.** La Bolt small, P = 48, ecoul scade 1,00 → 0,92 → 0,59 → 0,31 [5.3]. Asta înseamnă că e persistență? De ce?

---

## T7. Bootstrap, intervalul de încredere și √n

**Ideea.** Vrei să știi cât de sigură e media ecoului pe 100 de serii.
1. Tragi 100 de serii **cu înlocuire** din cele 100 și recalculezi media.
2. Repeți de 5000 de ori.
3. Intervalul de 95% e între percentila 2,5 și percentila 97,5 a acestor medii.

Lățimea intervalului scade cu √n: Var(medie) = σ²/n.

**Exemplu.** Ecourile individuale au σ = 0,3. Pentru media a n = 100 de serii, eroarea standard e 0,3/√100 = 0,03, iar intervalul de 95% e cam ±1,96 · 0,03 ≈ ±0,06. Cu n = 400 de serii, intervalul devine ±0,03: de 2 ori mai îngust, nu de 4 ori.

**Intervalul de încredere ≠ intervalul de prognoză.**
- Intervalul de încredere spune cât de sigur e **ecoul mediu**, adică rezultatul nostru.
- Intervalul de prognoză (q0,1–q0,9) spune cât de sigur e **modelul** pe valoarea viitoare.

**Verificare T7.** Câte serii ți-ar trebui ca intervalul să fie de 3 ori mai îngust decât cu 100?

---

## T8. Cluster bootstrap (de ce pe săptămâni)

**Ideea.** Bootstrap-ul simplu presupune observații independente. La pilot nu sunt:
- Germania e suma celor 4 zone;
- ferestrele din aceeași săptămână seamănă (aceeași vreme, aceleași evenimente).

Dacă le-ai trata ca independente, ai crede că ai mai multă informație decât ai, iar intervalul ar ieși prea îngust. Soluția: tragi **săptămâni întregi** (35 de clustere), cu toate ferestrele lor.

**Exemplu.** Ai 4 ferestre din săptămâna 10 cu ecourile 0,50; 0,52; 0,49; 0,51. Ele spun aproape același lucru, deci contează aproape ca o singură observație, nu ca patru.

**Verificare T8.** Ce s-ar întâmpla cu intervalul dacă ai reeșantiona ferestre individuale în loc de săptămâni?

---

## T9. Corelația Spearman

**Ideea.** Înlocuiești valorile cu rangurile lor (1 = cel mai mic) și calculezi corelația dintre ranguri. ρ = 1 înseamnă aceeași ordine, ρ = 0 înseamnă nicio legătură de ordine.

**Exemplu.** Ecoul modelului pe 4 serii e 0,1; 0,8; 0,3; 0,6, cu rangurile 1, 4, 2, 3. Ecoul parroting-ului pe aceleași serii e 0,2; 0,7; 0,4; 0,5, cu rangurile 1, 4, 2, 3. Rangurile sunt identice, deci ρ = 1: parroting-ul ar explica perfect modelul. La noi, ρ e în mare parte ≈ 0 [5.2], deci nu îl explică.

**Verificare T9.** De ce Spearman și nu corelația Pearson, pentru ecouri bimodale?

---

## T10. R² și ΔR²

**Ideea.** R² e fracțiunea din variația ecoului explicată de un model statistic. ΔR² e cât **adaugă** o variabilă nouă peste ce explicau celelalte.

**Exemplu.** Amplitudinea singură explică R² = 0,60 din variația ecoului. Amplitudinea împreună cu poziția explică 0,63. Atunci ΔR² = 0,03: poziția adaugă foarte puțin. La plauzibilitate, ΔR² e 0,004–0,07 [5.6].

**Verificare T10.** Dacă ar fi ieșit R²(amplitudine) = 0,30 și ΔR²(poziție) = 0,25, ce ai fi concluzionat?

---

## T11. Remediile: NaN, linie dreaptă, umplere sezonieră

**Ideea.** Remediul se aplică pe ultima apariție a anomaliei.
- **NaN** îi spune modelului „nu știu ce a fost aici”, iar modelul se sprijină pe restul contextului.
- **Linia dreaptă** (interp) îi spune „aici n-a fost nimic”.
- **Umplerea sezonieră** (y[t−P] sau mediana ultimelor 3 perioade) îi spune „aici a fost ca de obicei”.

**Exemplu (m = 8).** Anomalia apare în toate cele 8 zile, deci e tipar. Valorile la acea fază sunt 18 în toate zilele (10 normal + 8 anomalie). Remediul atinge doar ziua −1:
- **NaN:** media celorlalte 7 zile e 18. Tiparul rămâne și ecoul ≈ 1.
- **interp:** ziua −1 devine ≈ 10 (linia dintre capete). Modelul vede șapte zile cu 18 și una cu 10 chiar ieri. Modelele pun accent pe ziua recentă, deci prognoza coboară și tiparul se pierde parțial.
- **med3:** mediana zilelor −2…−4 e 18. Pune anomalia la loc, deci păstrează tiparul **prin construcție**.

**De ce contează cum tratează modelul NaN.** Dacă biblioteca transformă NaN intern într-o linie dreaptă (TimesFM), „NaN” devine de fapt interp [5.5, 5.9].

**Verificare T11.** De ce testul K pentru med3 nu spune nimic la m = 8? La ce m devine med3 informativ?

---

## T12. Regula F/K

**Ideea.**
- **F:** intervalul lui E1 cu remediu e în întregime în [−0,15; 0,15]. Remediul a șters evenimentul unic.
- **K:** limita de jos a lui E8(cu remediu) / E8(fără remediu) e cel puțin 0,8. Remediul păstrează cel puțin 80% din tipar. K se aplică doar dacă E8(fără remediu) ≥ 0,5.

**Exemplu.** E8 fără remediu e 1,00, iar E8 cu remediu e 0,92 [0,90; 0,94].
- Raportul e 0,92, cu limita de jos 0,90 ≥ 0,8, deci K e îndeplinit.
- Dacă E1 cu remediu e 0,01 [−0,02; 0,04], intervalul e în [−0,15; 0,15], deci F e îndeplinit.

**Verificare T12.** De ce cerem limita de jos a intervalului ≥ 0,8, nu media ≥ 0,8?

---

## T13. Abaterea standard (std) vs. MAD

**Ideea.** σ (std) e sensibil la valori extreme: o singură zi ciudată îl umflă. MAD (mediana abaterilor absolute) nu e. La pilot, σ din MAD a ieșit mai mic, deci anomaliile au fost mai mici în valoare absolută [5.8].

**Exemplu.** Diferențele zilnice sunt 1, −1, 2, −2, 1, 20.
- Media e 3,5, iar std (populație) e √(337,5/6) = 7,5, umflat de valoarea 20.
- Mediana e 1. Abaterile absolute față de ea sunt 0, 2, 1, 3, 0, 19, iar mediana lor e MAD = 1,5. Scalat ca să fie comparabil cu std la o distribuție normală (× 1,4826), dă ≈ 2,2.

Un „5σ” calculat cu std înseamnă deci o anomalie mult mai mare decât un „5σ” calculat cu MAD.

**Verificare T13.** De ce ar putea Bolt base să treacă sub prag cu σ din MAD, iar TimesFM peste?

---

## T14. Pre-înregistrarea

**Ideea.** Dacă alegi pragul, celula sau testul **după** ce vezi rezultatele, poți găsi aproape mereu ceva „semnificativ”. Se numește *garden of forking paths* sau *HARKing*. Pre-înregistrarea fixează dinainte ipoteza, metrica, pragul și regula de decizie. Schimbările se scriu ca **amendamente datate**, tot înainte de rularea care ar fi afectată. Ce se adaugă după rezultate se marchează **exploratoriu**.

**Exemplu.** La plauzibilitate, regula fixată dinainte a respins ipoteza. Analiza exploratorie a găsit apoi corelații negative în câteva celule. Fără pre-înregistrare, ai fi putut fi tentat să raportezi doar acele celule.

**Verificare T14.** Amendamentul 2 a fost scris după ce rulaseră baseline-urile pentru B, dar înainte de TSFM-uri. De ce e totuși valid?

---

## T15. Context parroting

**Ideea.**
1. Iei ultimele D = 10 puncte (interogarea).
2. Cauți în restul contextului fragmentul cel mai asemănător.
3. Copiezi ce a urmat după el, ca prognoză.

E un „cel mai apropiat vecin” în context (Zhang & Gilpin).

**De ce dă ecou.** Dacă cea mai bună potrivire e chiar înainte de anomalie, copia o include, deci ecou 1 pe acea serie. Altfel, ecou ≈ 0. De aici **media** ecoului la parroting: 1 pe câteva serii, 0 pe restul (notițele, poza 11).

**Exemplu.** Seria e 1, 2, 3, 1, 2, 3, 1, 2, iar interogarea are D = 2: (1, 2). Potriviri există la pozițiile 1–2 și 4–5; ambele sunt urmate de 3, deci prognoza e 3.

**Verificare T15.** La pilot, de ce parroting-ul nu e o referință bună la k = 1 [5.8]?

---

## Răspunsuri

- **T1.** Anomalia schimbă scara (media sau scaler-ul) întregului context, deci și reprezentarea valorilor normale. Mai poate lărgi intervalul (ca la TiRex [5.4]) fără să mute mediana.
- **T2.** Ecoul = 1,6/1,6 = 1. La vârf, d = 4/1,6 = 2,5.
- **T3.** Media și vârful sunt ambele 3, deci la o formă plată alegerea nu contează. Contează doar la forme neuniforme, cum e clopotul.
- **T4.** La m = 8, media ecoului e 8/8 = 1, iar mediana e tot 1 (toate cele 8 valori conțin anomalia). La m = 4, media e 4/8 = 0,5. Mediana a 8 valori, din care 4 cu anomalie, e la mijloc, deci ≈ 0,5.
- **T5.** Fereastra de fază acoperă atunci tot orizontul, deci nu rămân pași în afara ei.
- **T6.** Nu. Efectul **se mută** cu fereastra, deci e copiere de fază. Scăderea arată doar că anomaliile recente cântăresc mai mult.
- **T7.** De 9 ori mai multe, adică 900 (√9 = 3).
- **T8.** Intervalul ar ieși prea îngust: ai trata ferestre corelate ca independente și ai supraestima certitudinea.
- **T9.** Spearman folosește ordinea, deci e robust la valori extreme și la relații neliniare. Cu ecouri bimodale (multe ≈ 0 și câteva ≈ 1), Pearson e dominat de câteva puncte.
- **T10.** Că poziția contează și ea, chiar după ce ții cont de amplitudine, deci ipoteza plauzibilității ar fi fost susținută parțial.
- **T11.** La m = 8, mediana perioadelor anterioare e chiar anomalia, deci med3 nu schimbă nimic. E informativ la m = 2, unde două din cele 3 perioade anterioare sunt curate.
- **T12.** Ca să fim siguri, cu 95% încredere, că se păstrează cel puțin 80%. O medie de 0,8 cu limita de jos 0,6 ar putea însemna o pierdere mare.
- **T13.** Fiindcă ecoul lor depinde de mărimea absolută a anomaliei, în sensuri opuse: la Bolt base crește cu amplitudinea, la TimesFM scade [5.8]. Anomalii mai mici (MAD) coboară Bolt base și urcă TimesFM.
- **T14.** Baseline-urile n-au ipoteză (au valori teoretice), deci ce s-a văzut la poartă nu putea influența testul ipotezei. Amendamentul fixează interpretarea **înainte** de rezultatele TSFM.
- **T15.** Interogarea lui (ultimele 10 ore) conține coada anomaliei, deci potrivirea se mută și ecoul devine diferența dintre două zile reale.
