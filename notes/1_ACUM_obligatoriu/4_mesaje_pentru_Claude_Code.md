# Mesaje pentru Claude Code (de copiat pe rând)

Ordinea: **T3** (detector oracol + rularea completă; gata, 28 dec.) → **T4** (monitorizare; gata, 28 dec.) → **T3b** (sărbători, dacă rămâne timp) → **T5** (figuri). Codul se îngheață pe **6 ianuarie**. După fiecare sarcină, trimite raportul în chat ca să-l verific din CSV-uri înainte de următorul pas.

---

## T3: oracol + rularea completă — gata (28 dec.)

> Am verificat T1b și proba T2 din CSV-urile per fereastră; cifrele se potrivesc. Proiectul a fost mutat înapoi pe E:. Înainte de orice:
> - verifică `git status`;
> - verifică dacă mediile virtuale mai funcționează după mutare: `.venv\Scripts\python -c "import torch, chronos, tirex"` și la fel pentru `.venv-moirai`;
> - folosește `python -m pip`, nu `pip.exe`, pentru că scripturile din venv pot avea căile vechi;
> - dacă un venv e stricat, spune-mi înainte să-l reinstalezi.
>
> **Schimbare de design înainte de rularea completă T2.** Notează-o ca amendament în `ANCHOR_design.md`, înainte de rulare. Proba arată că detectorul MAD prinde 0% din burst 1σ, 10% din burst 3σ, 40% din burst 5σ și 11% din saltul de nivel. Remediile ar fi evaluate deci pe măști aproape goale. Adaugă un al doilea mod de detecție:
> - **oracle:** masca e exact zona injectată (pentru vârfuri, punctele cu vârf; pentru salt, ultimele 20%; pentru burst, durata burst-ului);
> - **mad:** detectorul actual, neschimbat.
>
> Rulează remediile `sanitize`, `nan_mask` și `seasonal_med3` în ambele moduri. Clean cost pe contextul curat are sens doar pentru `mad`. La oracol masca e goală, deci costul e 0 prin construcție; scrie asta. În raport fă un tabel model × defect × remediu × mod, cu degradation, recovery (cu regula „n/a” când intervalul degradării nu e peste 1,1) și clean cost, plus diferența oracle − mad la recovery (prețul detecției). Pentru saltul de nivel notează că nu avem corecția de nivel din „Anchor”, deci recovery-ul nostru nu e direct comparabil cu al lor.
>
> Apoi pornește rularea completă T2 cu toate cele 7 modele, pe 4 seturi × 100 de ferestre. Spune-mi întâi noua durată estimată. Datele rămân în afara git; la traffic și exchange-rate păstrează mențiunea „licență de verificat”.
>
> La final trimite-mi:
> 1. tabelul agregat cu ponderi egale pe seturi;
> 2. degradarea pe fereastra de fază față de cea pe tot orizontul, pentru burst;
> 3. recall-ul detectorului, pe defect și set;
> 4. ecoul, pe set.

---

## T4: monitorizarea și legătura cu Zhu et al. — gata (28 dec.)

Context pentru tine, nu pentru Claude Code: Zhu et al. (ICLR 2026) arată că detecția prin eroarea de prognoză eșuează. Cu orizont de 1 pas, modelul continuă anomalia pe care o vede deja. Ca soluție propun orizonturi lungi. T4 a arătat că, la o anomalie care a fost și ieri, alarma pe interval o ratează în mare parte și cu orizont lung. Cu scorul lor (eroarea la pătrat) pierderea e mică.

> **T4.** Pe un branch nou `monitoring`, pornit din `eval-standard`. Lucrezi pe cele 100 de ferestre SMARD, cu cele 7 modele și orizont de 24 h.
>
> Ziua reală de comparat o construiești injectând aceeași anomalie burst P/2 (1σ, 3σ, 5σ) în ziua prognozată, la aceleași ore. Patru scenarii:
> - **(A) prima apariție:** anomalia e doar în ziua prognozată, nu și în context;
> - **(B) repetare, fără remediu:** anomalia e și în ultima zi a contextului, și în ziua prognozată;
> - **(C) repetare, cu remediu:** pe apariția din context aplici `nan_mask`, `interp` și `seasonal_med3`, cu masca oracol;
> - **(D) zi normală:** fără anomalie în ziua prognozată; aplici remediile pe o zi normală din context, ca în B1.
>
> Calculezi două tipuri de detecție:
> 1. **Alarmă pe interval:** o oră e alarmă dacă valoarea reală iese din q10–q90. Raportezi recall-ul pe orele anomaliei (A, B, C) și alarmele false pe zi (D).
> 2. **Scor fără prag, ca la Zhu et al.:** scorul fiecărei ore e eroarea la pătrat (real − mediana prognozei)². Raportezi AUC-PR pe ora anomaliei față de celelalte ore ale zilei, în A, B și C. Comparabil, adaugă baseline-ul lor de un rând, Last-3 (media ultimelor 3 puncte reale ca prognoză), aplicat pe ziua prognozată.
>
> Raportezi, pe model și pe amplitudine: recall-ul și AUC-PR în A, B și C; „pierderea din cauza ecoului” = A − B; cât recuperează remediul = C − B; alarmele false în D. Folosește cluster bootstrap pereche pe săptămânile ISO. Adaugă Spearman pe modele între ecou și pierderea din cauza ecoului.
>
> Înainte de rulare, scrie în `docs/MONITORING_design.md` predicția: modelele cu ecou mare (Moirai, T5, Bolt) pierd mai mult în B decât TiRex, iar remediul readuce detecția spre A. Citează ca motivație Zhu, Carpentier & Verbeke, „When Foundation Models Are One-Liners”, ICLR 2026, https://openreview.net/forum?id=H27kvyG4qf, secțiunea 5.2: orizont scurt față de orizont lung. Nu copia text din lucrare.
>
> Spune-mi estimarea de timp înainte de rulare. Scrie CSV-uri, o figură și un raport scurt. Nu modifica `main`.

---

## T3b: sărbătorile, un experiment natural (doar dacă e timp înainte de 6 ian.)

> **T3b.** Pe branch-ul `monitoring`. Folosește sărbătorile legale naționale din Germania din perioada datelor SMARD 2026 (de exemplu 1 ianuarie, Vinerea Mare 3 aprilie, Lunea Paștelui 6 aprilie, 1 mai, Înălțarea 14 mai, Rusaliile 25 mai). Verifică întâi dacă datele din mai există și scrie lista exactă în design.
>
> Pentru fiecare sărbătoare și pentru fiecare din cele 5 regiuni, prognozezi prima zi lucrătoare de după, cu context de 8 zile care conține sărbătoarea. Trei variante:
> - fără remediu;
> - `seasonal_med3` aplicat pe zilele de sărbătoare din context;
> - `nan_mask` pe aceleași zile.
>
> Raportezi MAE și CRPS față de valorile reale, pe toată ziua, și diferența pereche (remediu − fără remediu), cu bootstrap pe cazuri. Ca „ecou natural”, raportezi diferența medie dintre prognoza fără remediu și cea cu `seasonal_med3`. Notează că experimentul e mic și ilustrativ: nu există geamăn curat, iar sărbătoarea e un eveniment real, nu o eroare.
>
> Spune-mi estimarea de timp înainte de rulare. Scrie CSV, o figură și un raport scurt. Nu modifica `main`.

---

## T5: figurile finale (3–5 ianuarie)

> Din rezultatele T1, T1b, T3, T4 (și T3b, dacă există) fă **patru figuri** curate pentru prezentare, cu font mare, puțin text și titluri în română:
> 1. ecoul față de degradare, pe modele (SMARD);
> 2. degradarea pe fereastra de fază față de cea pe tot orizontul (SMARD și protocolul Anchor);
> 3. costul remediilor pe o zi normală, pe model;
> 4. pierderea de detecție din cauza ecoului (T4).
>
> Adaugă un tabel de rezultate de maximum 8 rânduri. Rulează toate testele. Nu unești nimic în `main` fără confirmarea mea. După 6 ianuarie nu mai schimbăm codul.
