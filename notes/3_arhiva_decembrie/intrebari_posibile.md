# Întrebări pe care le-ar putea pune profesorul

Încearcă să răspunzi tu, cu voce tare și în cel mult un minut fiecare, înainte să te uiți la răspunsurile model de la final. Trimiterile [x.y] sunt la secțiunile din docx.

## Întrebările

### Întrebarea și noutatea
1. Care e, într-o propoziție, întrebarea de cercetare? Prin ce diferă de „anomalia influențează prognoza”?
2. Ce e nou față de lucrările înrudite, inclusiv cele două submisii ICLR 2027 pe care vi le-am trimis?
3. De ce ar conta ecoul în practică?
4. Ce legătură are lucrarea cu dilema artefact–regim?

### Metoda
5. De ce gemeni contrafactuali și nu eroarea față de valoarea reală?
6. De ce date sintetice? Nu sunt prea simple?
7. De ce împărțiți la media anomaliei și nu la vârf? Cum poate d(h) să treacă de 1?
8. De ce amplitudinea e exprimată în σ? Ce se schimbă dacă σ e calculat altfel?
9. Ce e controlul în afara ferestrei și ce vă spune?
10. De ce pragul de 0,3? Nu e arbitrar?
11. Cum știți că metrica e corectă implementată?
12. Ce înseamnă un interval de încredere de 95% aici? Prin ce diferă de intervalul q0,1–q0,9?

### Rezultate
13. Care modele au ecou și care nu? Există o explicație?
14. Cum știți că e copiere de fază și nu simplă inerție?
15. Ecoul e bimodal la unele modele. De unde ar putea veni? Nu e parroting?
16. De ce Chronos-2 și T5 copiază la P = 24, dar aproape deloc la P = 48? (La Moirai ecoul doar scade, la Bolt small crește.)
17. Mascarea cu NaN șterge ecoul. De ce nu e asta sfârșitul poveștii?
18. Ce ați arătat la H4, concret, și cum răspunde la cerința mea?
19. De ce NaN păstrează tiparul și linia dreaptă nu?
20. De ce la Moirai și TimesFM NaN nu funcționează la fel de bine?
21. Plauzibilitatea a fost respinsă. Ce înseamnă asta?

### Date reale și statistică
22. De ce consumul de electricitate din Germania? Nu l-au văzut modelele la antrenare?
23. De ce bootstrap pe săptămâni și nu pe ferestre?
24. Experimentul A replică, dar cu MAD două modele își schimbă clasa. Mai e un rezultat solid?
25. Comparația NaN vs. linie dreaptă pe date reale nu e nedreaptă, dacă linia taie și profilul zilnic?
26. Cum vă asigurați că nu ați ales analiza după ce ați văzut rezultatele?

### Limitări și mai departe
27. Remediile voastre știu unde e anomalia. Ce se întâmplă cu un detector real?
28. Cum ați folosi TS-Arena?
29. Care e următorul pas cel mai important pentru disertație?
30. Dacă ar trebui să recomandați azi un remediu unui inginer, care ar fi?

### Adăugate pe 13 dec. (T5, alarma falsă pe date reale, incertitudinea)
31. Chronos T5 dă cu zarul (eșantionează). Cât de mult depind rezultatele lui de noroc?
32. Cât costă un remediu când detectorul dă o alarmă falsă, pe date reale?
33. Ce înseamnă că intervalul de prognoză se lărgește după o alarmă falsă și de ce contează?
34. Un model fără ecou, ca TiRex, e complet neafectat de anomalie?

---

## Răspunsuri model

**1.** Cum tratează un TSFM o anomalie care s-a terminat, dar e încă în context: ca eveniment unic de ignorat, sau ca parte din tipar de repetat la aceeași fază? Nu întreb *dacă* o influențează (e evident), ci *cum* și *cât* reapare la aceeași fază [1].

**2.** Lucrările înrudite măsoară eroarea totală, defectele de la capătul contextului sau copierea în general [2]. Niciuna nu măsoară dacă anomalia reapare **la aceeași fază, k perioade mai târziu**, și niciuna nu folosește **gemeni contrafactuali** [2].
- CARE-TSFM optimizează eroarea totală prin intervenții pe context, dar nu măsoară ecoul.
- „Anchor to Corrupted Context” se uită la capătul contextului (salturi de nivel, dilema artefact–regim); eu mă uit la ce se repetă o perioadă mai târziu.

**3.** În monitorizare, după un incident, o prognoză care „așteaptă” incidentul din nou mută pragurile de alarmă exact când nu trebuie, și produce alarme false [1].

**4.** Dintr-o singură apariție, o pană și un tipar nou arată la fel; e varianta sezonieră a dilemei artefact–regim din lucrarea ICLR 2027 [1, 2]. H4 arată că, atunci când evenimentul se repetă, modelele îl deosebesc [5.7].

**5.** Ca să izolez reacția modelului la anomalie. Gemenii diferă doar prin anomalie, deci diferența dintre prognoze îi aparține [4.1]. Eroarea față de valoarea reală amestecă reacția cu eroarea obișnuită și nu spune *unde* în orizont e efectul.

**6.** Pe sintetic știu sigur că modelul n-a văzut datele (fără *leakage*) și cunosc exact tiparul și anomalia. Simplitatea e o limitare (o singură formă sezonieră [7]). De aceea am făcut pilotul pe date reale: anomalia e injectată într-o fereastră reală curată, iar rezultatele se replică [5.8, 5.9].

**7.** Ecoul e o medie pe fereastră, deci normalizez tot la o medie. Atunci o copie perfectă dă exact 1, indiferent de forma clopotului. Împărțit la vârf, o copie perfectă ar da mai puțin de 1. La vârf, d(h) poate trece de 1 chiar la o copie perfectă, pentru că vârful clopotului e mai mare decât media lui.

**8.** Ca o anomalie de „5σ” să însemne același lucru relativ pe orice serie, indiferent de scară. Dacă σ e calculat altfel (MAD în loc de abaterea standard), anomaliile sunt mai mici în valoare absolută. La două modele de lângă prag, asta schimbă clasa, pentru că ecoul depinde de mărimea absolută [5.8].

**9.** Media lui |d| în afara ferestrei de fază [4.2]. Dacă ecoul e mare și controlul ≈ 0, modelul copiază faza. Dacă ambele sunt moderate și egale, modelul a ridicat toată prognoza. Nu se poate calcula la anomalii de lungime P.

**10.** E o convenție, fixată înainte de prima rulare, nu derivată teoretic [3]. Ce contează e că a fost fixată dinainte, așa că nu l-am ales după rezultate. Pe date reale am arătat că ordinea modelelor e robustă, iar clasa față de un prag fix e fragilă [5.8]; de aceea raportez și diferența dintre grupuri (D), nu doar clasele. Am verificat și pragurile 0,2 și 0,4 (explorator, `results/real/threshold_sensitivity.csv`): cu σ std, verdictul A ține la 0,2 și 0,3, dar nu la 0,4 (Bolt base contrazice); cu MAD nu ține la niciun prag. D nu folosește niciun prag și rămâne pozitiv în ambele variante (0,29 și 0,20).

**11.** Prin baseline-uri cu valori cunoscute: seasonal naive 1, media pe fază 0,125, mediana ≈ 0 [5.1]. Poarta rulează înainte de orice TSFM: la date reale 32/32 la A și 28/28 la B [5.8, 5.9]. În plus, la B, m = 1 fără remediu coincide fereastră cu fereastră cu A.

**12.** Cât de sigur e **ecoul mediu** pe cele 100 de serii: prin bootstrap, 95% dintre mediile reeșantionate cad în interval [4.2]. Intervalul q0,1–q0,9 e intervalul de **prognoză** al modelului, deci incertitudinea modelului despre viitor [5.4]. Unul e despre rezultatul meu, celălalt despre model.

**13.** Ecou peste 0,3 au Chronos-Bolt și Moirai (la burst P/2); TimesFM și TiRex sunt robuste; Chronos-2 și T5 depind de perioadă [5.2, 6]. Explicația o am doar ca ipoteză netestată: TiRex e antrenat cu vârfuri adăugate artificial, iar Chronos-2 atenuează valorile mari cu arcsinh [5.6].

**14.** Am mutat anomalia mai departe de origine. La inerție, efectul ar rămâne la începutul orizontului. La Bolt, efectul se mută cu fereastra de fază, deci e copiere de fază; ecoul doar scade cu distanța (Bolt small, P = 48: 1,00 → 0,31) [5.3]. Am verificat și că nu e un artefact al patch-urilor (±3 pași) [5.3].

**15.** Am testat parroting-ul direct: dacă ar explica bimodalitatea, modelul ar copia pe aceleași serii ca algoritmul de parroting. Corelația Spearman serie cu serie e însă în mare parte ≈ 0 [5.2]. Ipoteza parroting nu e susținută. Cauza bimodalității rămâne deschisă.

**16.** Nu știu încă; e în pașii următori [8]. Ce știu: Chronos-2 0,44 → 0,01 și T5 0,24 → 0,05, dar Moirai doar scade (0,44 → 0,26), iar Bolt small crește (0,30 → 0,54). Deci efectul depinde de model, nu doar de perioadă. Ipotezele mele: alinierea perioadei cu patch-urile (la P = 48 o zi are exact 3 patch-uri de 16), scalarea intrării sau modul în care modelul recunoaște perioada.

**17.** Pentru că în practică remediul se aplică după un detector, iar detectorul greșește. Pe sintetic, o alarmă falsă cu NaN costă puțin la Chronos și TiRex, dar mult la TimesFM (+127–131%) și Moirai (+59% / +176%) [5.5]. Pe date reale (B1, explorator): TimesFM +51%, Moirai +121%, iar TiRex +31%; la Bolt, Chronos-2 și T5 rămâne mic (+1–7%). Iar dacă detectorul marchează un eveniment care se repetă, remediul nu trebuie să șteargă tiparul. Asta testează H4.

**18.** Fără remediu, toate cele 7 modele urmează un tipar prezent în fiecare perioadă (E8 = 0,99–1,01), deci disting deja unicul de recurent [5.7]. Cu NaN, evenimentul unic dispare în toate celulele (F 14/14), iar tiparul se păstrează la modelele cu NaN nativ (raport 0,92–1,00). K pică doar la TimesFM și Moirai. Asta răspunde direct cerinței: „să nu repete anomalia, dar să păstreze tiparele”, cu condiția ca remediul să fie potrivit modelului.

**19.** NaN îi spune modelului „nu știu ce a fost ieri”, deci se sprijină pe celelalte 7 apariții. Linia dreaptă îi spune „ieri n-a fost nimic”, deci modelul vede un tipar care tocmai s-a oprit și pune accent pe ziua recentă. Am verificat explorator: cu aceeași linie, și modelele cu NaN nativ pierd tiparul (0,05–0,85) [5.7].

**20.** Pentru că la ei NaN nu ajunge ca NaN în model.
- TimesFM interpolează intern cu o linie dreaptă, deci nan_mask = interp [5.5, 5.9].
- La Moirai, biblioteca uni2ts umple NaN cu media cauzală și transmite și masca. Nu pot separa efectul umplerii de efectul modelului [5.9].

Pentru ele, umplerea cu mediana ultimelor 3 perioade a mers explorator pe date reale [5.9].

**21.** Ipoteza era că modelele copiază doar anomaliile care rămân în intervalul normal al seriei. Regula fixată dinainte nu e îndeplinită de niciun model (doar în 2 din 20 de celule izolate; erata din 6 dec. corectează numărătoarea inițială), iar poziția adaugă foarte puțin peste amplitudine (ΔR² = 0,004–0,07) [5.6]. Concluzia: contează mărimea anomaliei, nu dacă iese din interval. Explorator, o formă treptată nu poate fi exclusă în câteva celule.

**22.** E public, are sezonalitate zilnică puternică, iar datele din 2026 au fost publicate după antrenarea modelelor, deci nu le-au văzut [8]. E și sursa pe care o folosește TS-Arena. Limita: e un singur set de date [7].

**23.** Ferestrele nu sunt independente: Germania e suma zonelor, iar ferestrele din aceeași săptămână seamănă. Un bootstrap pe ferestre ar da intervale prea înguste. Reeșantionez săptămâni întregi, 35 de clustere [5.8].

**24.** Da, cu nuanță. Verdictul pre-înregistrat (σ std) e „replică”. Varianta MAD e o analiză de robustețe, nu verdictul. Ea arată că **ordinea** grupurilor rezistă, iar **clasa** față de un prag fix e fragilă la modelele de lângă prag, pentru că ecoul lor depinde de mărimea absolută a anomaliei, în sensuri opuse [5.8]. Asta e consecvent cu sinteticul.

**25.** Parțial, da, și am scris asta **înainte** de rularea modelelor (amendamentul 2): pe date reale, linia taie și cocoașa zilnică, deci comparația favorizează NaN și din acest motiv [5.9]. Verdictul rămâne cel pre-înregistrat. Comparația „corectă”, cu umplerea sezonieră, e raportată separat, ca explorator.

**26.** Prin pre-înregistrare. Ipotezele, metrica, pragurile și regulile sunt scrise înainte de rulare, în documentele de design. Schimbările sunt amendamente datate, scrise tot înainte de rularea afectată. Ce am adăugat după rezultate e marcat explicit „exploratoriu” și nu intră în verdict. Poarta pe baseline-uri rulează înaintea modelelor.

**27.** E limitarea principală [7]. Un detector real ratează anomalii (ecoul rămâne) și dă alarme false. De aceea am măsurat costul alarmei false [5.5] și am testat ce se întâmplă când „detectorul” marchează un eveniment care se repetă (H4). Am testat și un detector imperfect, care prinde doar jumătatea din mijloc a anomaliei (masca parțială, H3): la Chronos-Bolt, Chronos-2 și T5, ecoul scade tot cu 71–88% în celula principală (5σ, P = 24; 63–92% pe toate amplitudinile și perioadele), față de 97–99% cu masca completă, deci remediul e destul de robust, dar nu complet; marginile rămase sunt copiate. La TiRex, în singura celulă în care avea ecou (P = 48, 3σ), scade doar cu o treime, iar la TimesFM deloc, pentru că interpolează intern între marginile deja ridicate. Pasul următor e un detector real, cu ambele tipuri de erori măsurate [8].

**28.** TS-Arena evaluează prognoze pe date live, înregistrate înainte ca valorile reale să existe. Ar fi testul final pentru un remediu cu detector: model de bază vs. model + remediu, comparate pe săptămâni [8]. Arena măsoară însă eroarea generală, deci testează mai ales că remediul nu strică tiparele, nu ecoul în sine.

**29.** Compararea sistematică a remediilor pe cele trei axe (ecou eliminat, tipar păstrat, cost la alarmă falsă), cu un detector real și pe mai multe seturi de date [8].

**30.** Întâi măsori ecoul modelului: dacă e mic, nu repari nimic. La TiRex ecoul e 0,02, iar NaN costă +31% pe date reale, deci cel mai bun remediu e niciunul.
- Pentru Chronos-Bolt, Chronos-2 și T5 (NaN nativ, ecou vizibil): maschează anomalia detectată cu NaN. Șterge evenimentul unic, păstrează tiparul și e ieftin la alarme false (+1–7% pe real, B1).
- Pentru TimesFM și Moirai, nu NaN (+51% / +121% pe real). Mediana ultimelor 3 perioade e cea mai ieftină la o alarmă falsă (+5–11% pe real, B1), dar nu știm încă dacă păstrează un tipar abia început; asta rămâne de testat.

Pe scurt: **remediul trebuie potrivit cu felul în care modelul tratează valorile lipsă și cu cât ecou are modelul.**

**31.** T5 generează 20 de traiectorii aleatoare și ia mediana lor. Am rulat cu mai multe seed-uri: media ecoului se schimbă cu cel mult ±0,01 la P = 24 (±0,001 la P = 48), iar o serie individuală cu ~0,03. E mult sub diferențele care contează (T5: 0,24 la P = 24 față de 0,05 la P = 48), deci norocul nu schimbă nicio concluzie. În plus, gemenii primesc aceleași extrageri aleatoare (seed resetat la fiecare apel, apeluri de aceeași mărime), așa că diferența dintre prognoze conține efectul anomaliei, nu norocul [7; `docs/PLAUS_design.md`, secțiunea 5].

**32.** Explorator, după POC (B1, branch separat, nu e în docx; slide-ul de rezervă din prezentarea v2). Remediul aplicat degeaba pe o zi normală (orele 05–16), aceleași 100 de ferestre SMARD, eroarea în plus pe ziua prognozei: mediana pe 3 zile costă 5–11% la toate modelele; NaN 1–7% la Bolt, Chronos-2 și T5, dar 31% la TiRex, 51% la TimesFM și 121% la Moirai; linia dreaptă 20–126%, scumpă peste tot. Deci remediul bun depinde de model. Limită: la mediana pe 3 zile nu știm încă ce face cu un tipar abia început (B2).

**33.** Intervalul 10–90% e zona în care modelul spune că va cădea valoarea reală, cu 80% probabilitate; mai lat înseamnă un model mai nesigur. În monitorizare (de exemplu Grafana), alarma pornește când valoarea reală iese din interval, deci un interval mai lat face alarma mai greu de declanșat: incidentele reale trec mai ușor neobservate. Pe date reale (B1, explorator), după o alarmă falsă tratată cu NaN, intervalul lui Moirai se lărgește cu 166%; cu linia dreaptă, la toate modelele cu 50–75%; cu mediana pe 3 zile practic deloc.

**34.** Nu. TiRex nu mută prognoza punctuală (mediana), dar își lărgește intervalul de prognoză: cu 0,43 / 0,47 unități de anomalie [5.4]. Anomalia lasă urme în incertitudine chiar și unde nu apare în prognoză. Practic, în monitorizare, un interval mai lat face alarma mai greu de declanșat, deci și un model fără ecou poate rata un incident în zilele de după o anomalie.
