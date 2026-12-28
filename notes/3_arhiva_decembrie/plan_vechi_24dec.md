# Plan până la prezentarea din 13 ianuarie 2027

Ținta: un document de sub o pagină (scris de tine) și o prezentare simplă, cu evaluare standard și comparație cu lucrările din domeniu. Prezentarea e pe Discord, miercuri 13 ian., la 19:15.

Cum lucrăm: **Claude Code rulează experimentele, tu citești și înveți teoria în paralel.** La fiecare punct de control îmi trimiți raportul lui Claude Code, iar eu verific cifrele din CSV-uri.

Reguli pentru toate sarcinile Claude Code:
- câte un branch nou pentru fiecare sarcină; nimic nu se unește în `main` până nu verificăm;
- rezultatele existente și docx-ul nu se modifică;
- datele descărcate stau în afara git (verifică `.gitignore`);
- înainte de orice rulare lungă, Claude Code estimează durata;
- fiecare sarcină se termină cu un CSV, o figură și un raport scurt, cu cifre.

## Calendarul

| Zi | Tu | Claude Code |
|---|---|---|
| Vin 25 dec. | Citești „Anchor to Corrupted Context”, secțiunile 1–2 (problema, definițiile) | T1: metrici standard pe SMARD |
| Sâm 26 dec. | Citești „Anchor”, secțiunea 4 și tabelele 1–2; verifici T1 cu mine | T2: pregătește seturile standard și protocolul „Anchor” (fără rulare lungă) |
| Dum 27 dec. | Citești Zhu et al. („One-Liners”) și Yu et al. (secțiunea despre valori extreme); `10_teorie_transformer_TSFM.md` | T2: rulare de probă pe un set; estimează durata totală |
| 28–30 dec. (lucrezi) | Seara: GIFT-Eval și secțiunea de metrici din fev-bench (MASE, CRPS, skill score) | T3: rularea completă pe seturile standard (merge singură) |
| Joi 31 dec. | Verifici T3 cu mine | T4: experimentul de monitorizare (detectorul de alarmă) |
| 1–2 ian. | Liber sau recitești; verifici T4 cu mine | T4 continuă |
| 3–5 ian. | Alegi cele 3 rezultate principale; scrii schița documentului (tu) | T5: figurile finale și un tabel de rezultate; teste |
| Mar 6 ian. | Îmi trimiți schița, o corectăm | **Codul se îngheață** (doar rebuild) |
| 7–8 ian. | Finalizezi documentul (sub o pagină) | — |
| 9–10 ian. | Prezentarea de 6 slide-uri | — |
| 11–12 ian. | Două repetiții cu cronometru, seara | — |
| Mie 13 ian. | 19:15, Discord | — |

Dacă ceva întârzie, renunță la T4 (monitorizarea), nu la T3 (comparația cu „Anchor”). T3 e ce au cerut profesorii.

## Sarcinile pentru Claude Code (copiază mesajul întreg)

### T1: metrici standard pe SMARD (25 dec.)

> Pornește din `main`, pe un branch nou `eval-standard`. Pe pilotul real A (100 de ferestre, varianta std, burst P/2 5σ, k = 1), pentru fiecare din cele 7 modele, calculează față de valorile reale din ziua prognozată: MAE, MASE (scalat cu MAE-ul seasonal naive în context, sezon 24) și CRPS aproximat din cuantilele q10–q90 (ca în GIFT-Eval). Calculează-le pentru prognoza curată, cea cu anomalie și cele cu nan_mask, interp și seasonal_med3, atât pe toată ziua, cât și pe fereastra de fază (orele anomaliei, o zi mai târziu).
>
> Raportează:
> - degradation = MAE_anom / MAE_curat;
> - recovery = (MAE_anom − MAE_remediu) / (MAE_anom − MAE_curat);
> - clean cost = MAE cu remediul aplicat pe o zi normală / MAE_curat − 1 (refolosește B1 de pe branch-ul `explore-b1-false-alarm`, fără să-l unești în main).
>
> Folosește interval cluster bootstrap pereche pe săptămânile ISO, ca în pilot. Pune separat degradarea pe toată ziua și pe fereastra de fază, ca să vedem dacă media pe zi ascunde efectul local. Adaugă corelația Spearman dintre ecou și degradation, pe ferestre și pe modele. Scrie totul într-un CSV nou și o figură nouă. Nu modifica rezultatele existente și nici docx-ul. Înainte de rulare, spune-mi cât estimezi că durează.

### T2: seturile standard și protocolul „Anchor” (26–27 dec.)

> Pe un branch nou `anchor-protocol`, pornit din `eval-standard`, pregătește o comparație cu protocolul din lucrarea „Time-Series Foundation Models Anchor to Corrupted Context” (ICLR 2027, în evaluare; PDF-ul nu intră în repo). Ce trebuie să conțină:
>
> 1. **Date:** descarcă ETTh1, electricity, traffic și exchange-rate (variantele standard din repo-urile Autoformer/LSTNet) într-un folder din afara git. Verifică licența fiecăruia și scrie-o într-un README din folderul de date. Pentru electricity și traffic, alege 20 de serii la întâmplare, cu seed fix. Exchange-rate e control fără sezonalitate.
> 2. **Ferestre:** 100 de momente de prognoză pe set, alese cu seed fix, cu context L = 336 și orizont H = 96, ca în lucrare.
> 3. **Defecte** (σ = abaterea standard a contextului):
>    - (a) salt de nivel +3σ pe ultimele 20% din context;
>    - (b) vârfuri ±8σ pe 5% din puncte, alese aleator;
>    - (c) burst-ul nostru Hann de 5σ, cu durata P/2, în ultima perioadă a contextului (P = 24 la datele orare). Nu se aplică la exchange-rate.
> 4. **Remedii:**
>    - niciunul;
>    - sanitizer simplificat ca în lucrare: punctele aflate la mai mult de 5·MAD de mediana contextului sunt înlocuite prin interpolare liniară; fără corecția de nivel;
>    - nan_mask pe zona marcată de același detector;
>    - seasonal_med3.
> 5. **Metrici** (formula (2) din lucrare): degradation = MAE_c / MAE_o, recovery = (MAE_c − MAE_s) / (MAE_c − MAE_o), clean cost = (MAE_s pe context curat − MAE_o) / MAE_o. Agregare: împarte erorile fiecărei ferestre la MAE-ul curat mediu al setului ei și dă seturilor ponderi egale. Raportează și pe set. Pentru burst, calculează și ecoul și degradarea pe fereastra de fază.
> 6. **Modele:** cele 7, dacă timpul permite. Altfel Bolt small, Chronos-2, TimesFM, TiRex și Moirai.
>
> Astăzi doar implementezi și rulezi o probă pe ETTh1 cu 10 ferestre. Arată-mi rezultatul probei și estimează timpul total pentru rularea completă. Adaugă teste pentru injectarea defectelor și pentru formulele metricilor.

### T3: rularea completă (28–30 dec.)

> Pe branch-ul `anchor-protocol`, rulează protocolul complet: 4 seturi × 100 de ferestre × defectele × remediile × modelele alese la T2. Salvează rezultatele brute per fereastră într-un CSV, plus un CSV agregat cu interval bootstrap de 95% (pereche, pe ferestre) pentru degradation, recovery și clean cost. Fă un tabel model × remediu × defect, cu cifrele noastre lângă cele din tabelele lucrării, acolo unde setul și defectul coincid. Fă și o figură: degradarea pe tot orizontul față de cea pe fereastra de fază, pentru burst. La final scrie un raport scurt cu cifrele principale. Nu modifica nimic din `main`.

### T4: monitorizarea, adică aplicabilitatea (31 dec. – 2 ian.)

> Pe un branch nou `monitoring`, pornit din `eval-standard`, construiește un detector simplu pe ferestrele SMARD: o oră e alarmă dacă valoarea reală iese din intervalul q10–q90 al prognozei. Două scenarii, pe aceleași 100 de ferestre:
> - (A) **incident repetat:** anomalia burst P/2 5σ apare în ultima zi din context și se repetă în ziua prognozată. Măsori câte ore din repetare sunt prinse (recall), fără remediu și cu fiecare remediu (nan_mask, interp, seasonal_med3) aplicat pe apariția din context.
> - (B) **zi normală:** fără anomalie în ziua prognozată. Măsori câte alarme false apar pe zi, cu aceleași variante.
>
> Raportează recall și alarmele false pe model, cu interval cluster bootstrap pe săptămâni ISO. Scrie un CSV, o figură și un raport scurt. Nu modifica nimic din `main`.

### T5: figurile finale (3–5 ian.)

> Din rezultatele T1, T3 și T4 fă trei figuri curate pentru prezentare (font mare, puțin text, titluri în română) și un tabel de rezultate de maximum 8 rânduri. Rulează toate testele. Nu unești nimic în `main` fără confirmarea mea. După 6 ianuarie nu mai schimbăm codul.

## Ce citești (pe scurt)

1. „Anchor to Corrupted Context”, integral: e protocolul cu care te compari.
2. Zhu et al. 2026, „When Foundation Models Are One-Liners” (OpenReview): aplicabilitatea, adică de ce detecția prin prognoză eșuează.
3. Yu et al. 2025, secțiunea despre valori extreme: cea mai apropiată de rezultatul pe Bolt.
4. `10_teorie_transformer_TSFM.md`: arhitectura.
5. Metricile din GIFT-Eval și fev-bench: MASE, CRPS, skill score.

Analiza completă a lucrărilor e în `Ecoul anomaliilor literatura si evaluare.md`.
