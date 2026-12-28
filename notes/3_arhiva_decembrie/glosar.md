# Glosar englez – român

Fiecare intrare are trei părți: **ce înseamnă**, *unde apare în proiect* și un exemplu mic. Numerele din exemplele marcate „ilustrativ” sunt inventate, ca să se vadă calculul. Numerele de rezultat vin din docx, cu secțiunea între paranteze drepte.

---

## A. Modele și prognoză

**Time Series Foundation Model (TSFM)**: model mare, preantrenat o singură dată pe foarte multe serii din domenii diferite, care apoi prognozează serii noi fără reantrenare.
*În proiect:* cele 7 modele [4.3].
*Exemplu:* Chronos-Bolt primește 192 de valori orare (8 zile) și dă următoarele 24.

**zero-shot / few-shot forecasting**: prognoză fără nicio antrenare pe seria-țintă (zero-shot), sau cu foarte puține exemple (few-shot).
*În proiect:* toate rulările sunt zero-shot.

**pre-training / fine-tuning**: antrenarea inițială pe date multe și generale, respectiv ajustarea ulterioară pe o sarcină anume. Noi nu facem fine-tuning.

**context (context window), context length**: istoricul pe care îl primește modelul.
*În proiect:* 8 perioade [4.1]; la pilot, 8 zile [5.8].

**forecast horizon (h)**: câți pași în viitor se prognozează.
*În proiect:* o perioadă, h = P.

**forecast origin**: momentul din care pornește prognoza, adică ultimul punct din context.

**period (P), seasonality, phase**: perioada e numărul de pași după care tiparul se repetă. Sezonalitatea e existența unui astfel de tipar. Faza e poziția în ciclu, egală cu pasul mod P.
*În proiect:* P = 24 sau 48; anomalia stă la faza 0,2·P.
*Exemplu:* cu P = 24, pașii 5, 29 și 53 au aceeași fază (5).

**scaling / normalization (mean scaling)**: modelul împarte seria la o mărime de scară (de exemplu media valorilor absolute) înainte să o proceseze.
*De ce contează aici:* o anomalie mare schimbă scara întregii serii, deci și felul în care modelul vede valorile normale (notițele, poza 2).

**tokenization**: transformarea seriei în „tokeni” pe care modelul îi procesează.
- **binning / quantization** (Chronos T5): fiecare valoare scalată e pusă într-un „sertar” dintr-un vocabular fix (4096 la Chronos T5, după notițe).
- **patching** (Chronos-Bolt, Chronos-2, TimesFM, Moirai): seria e tăiată în bucăți (de exemplu 16 pași la Chronos [5.3]); fiecare bucată devine un token.

**autoregressive vs. direct (multi-step) forecasting**: un model autoregresiv prezice un pas, îl adaugă la context și continuă; un model direct prezice tot orizontul deodată.
*În proiect:* T5 e autoregresiv, cu eșantionare; Bolt dă direct cuantilele [4.3].

**attention, attention head**: mecanismul prin care fiecare token „se uită” la ceilalți și decide cât de relevanți sunt. Un *head* e o copie independentă a acestui mecanism.

**induction head**: un head care găsește apariția anterioară a tokenului curent și prezice ce a urmat atunci. E descris la LLM-uri. Ar putea implementa context parroting în TSFM-uri.
*În proiect:* doar ca direcție de explicat după POC [8].

**encoder / decoder / encoder-decoder**: tipuri de arhitectură transformer.
*În proiect:* Bolt e encoder-decoder (T5), Chronos-2 e encoder, TimesFM e decoder [4.3].

**xLSTM**: o variantă modernă de rețea recurentă (LSTM), nu un transformer.
*În proiect:* TiRex [4.3].

**probabilistic forecast, quantile forecast**: prognoza dă o distribuție, nu o singură valoare. q0,1 e valoarea sub care cade realitatea cu probabilitate 10%; q0,5 e mediana.
*În proiect:* TSFM-urile întorc q0,1, mediana și q0,9; ecoul se calculează pe mediană.
*Exemplu (ilustrativ):* q0,1 = 45, q0,5 = 50, q0,9 = 56.

**prediction interval**: intervalul dintre două cuantile, aici q0,1–q0,9, adică un interval de prognoză de 80%. **Nu e același lucru cu intervalul de încredere** (vezi secțiunea C).
*În proiect:* lărgirea lui [5.4].

**sample paths (sampling)**: traiectorii viitoare posibile, eșantionate de un model stocastic.
*În proiect:* T5 dă 20 de traiectorii; mediana lor e prognoza [5.3, 7].

**seasonal naive**: prognoza = valoarea de acum o perioadă, la aceeași fază. E baseline-ul clasic.
*În proiect:* ecou 1 prin construcție [5.1].

**seasonal mean / median (pe fază)**: media sau mediana valorilor de la aceeași fază din cele 8 perioade.
*În proiect:* ecou 0,125 și ≈ 0 [5.1].

**context parroting**: algoritm care ia ultimele D puncte (interogarea), caută în context fragmentul cel mai asemănător și copiază ce a urmat după el. E un „cel mai apropiat vecin” în context.
*În proiect:* baseline (Zhang & Gilpin), D = 10; ipoteza că explică bimodalitatea nu e susținută [5.2].

**baseline**: metodă simplă, cu comportament cunoscut, față de care compari.

---

## B. Anomalii și remedii

**anomaly / outlier**: valoare sau secvență care nu se potrivește cu restul seriei. Tipuri: *point* (un punct), *collective* (o secvență), *contextual* (normală în general, dar nu în acel moment).

**burst, spike, level shift**: un burst e o anomalie scurtă în formă de clopot (fereastră Hann); un spike e foarte scurt (unul sau câțiva pași); un level shift e o treaptă de nivel.
*În proiect:* burst de P/4, P/2 sau P și treaptă de lungime P [4.1].

**Hann (Hanning) window**: formă de clopot care pornește și se termină în 0.

**amplitude in σ**: mărimea anomaliei exprimată în abateri standard ale contextului curat.
*Exemplu (ilustrativ):* dacă σ = 2 MW, o anomalie de 5σ are vârful la 10 MW.

**MAD (median absolute deviation)**: mediana abaterilor absolute față de mediană. E o măsură de împrăștiere robustă: nu o mută o singură valoare extremă.
*În proiect:* σ din MAD pe diferențe sezoniere, ca variantă de robustețe [5.8].

**counterfactual twins**: doi gemeni identici, unul cu anomalie și unul fără. Diferența dintre prognozele lor e efectul anomaliei [4.1].

**echo, d(h), phase window**: d(h) e diferența dintre prognoze la pasul h, împărțită la mărimea medie a anomaliei. Ecoul e media lui d în fereastra de fază, adică fereastra aflată la exact P pași după anomalie [4.2].

**control (out-of-window)**: media lui |d| în afara ferestrei de fază [4.2].

**persistence / inertia vs. phase copying**: persistența continuă ultimele valori (efectul apare la începutul orizontului); copierea de fază repetă ce a fost acum o perioadă (efectul apare în fereastra de fază) [5.3].

**gap**: distanța dintre sfârșitul anomaliei și originea prognozei [5.3].

**bimodal**: distribuție cu două vârfuri: o parte din serii copiază (ecou mare), restul nu (ecou ≈ 0) [5.2].

**frac_high**: proporția seriilor cu ecou > 0,5 [4.2].

**masking, imputation, interpolation**: mascarea ascunde valorile, de obicei cu NaN, „valoare lipsă”. Imputarea completează valorile lipsă. Interpolarea liniară e o imputare cu linie dreaptă.
*În proiect:* nan_mask, nan_mask_center50, interp, seasonal (y[t−P]), seasonal_med3 [5.5, 5.7].

**native NaN handling**: modelul acceptă direct NaN și știe că valoarea lipsește.
*În proiect:* Bolt, Chronos-2, TiRex și T5 acceptă NaN nativ. TimesFM interpolează intern. La Moirai, uni2ts umple NaN cu media cauzală și transmite masca [5.9].

**causal mean imputation**: fiecare valoare lipsă e înlocuită cu media valorilor de dinaintea ei, fără să se uite în viitor.

**false alarm cost**: cât crește eroarea dacă remediul e aplicat pe un segment normal [5.5].

**detector**: algoritmul care decide unde e anomalia.
*În proiect:* e simulat, cu poziția cunoscută (limitare [7]).

**artifact vs. regime (dilemma)**: un defect scurt și începutul unei schimbări reale arată la fel; dintr-o singură apariție nu le poți deosebi [1, 2].

**E_m, F, K**: E_m e ecoul mediu când anomalia apare în ultimele m perioade. F e condiția „filtrează evenimentul unic”. K e condiția „păstrează tiparul” [5.7].

---

## C. Statistică

**mean, median, standard deviation (σ), variance (σ²)**: media, mediana, abaterea standard, varianța.
- σ = √(Σ(xᵢ − μ)²/N).
- *Exemplu:* pentru 1, 2, 3, 4, 5: media 3, varianța 2, σ ≈ 1,41.

**bootstrap**: estimezi cât de nesigură e o statistică reeșantionând datele cu înlocuire de multe ori și recalculând statistica.
*În proiect:* 5000 de reeșantionări ale celor 100 de serii [4.2].

**confidence interval (CI), 95%**: intervalul care, prin metoda folosită, conține valoarea adevărată în 95% din experimentele repetate.
*Exemplu:* 0,30 [0,26; 0,33] [5.2].

**cluster bootstrap**: reeșantionezi grupuri întregi (aici săptămâni ISO), nu observații, pentru că observațiile din același grup sunt corelate [5.8].

**paired bootstrap**: aceleași reeșantionări pentru două mărimi comparate (de exemplu nan_mask și interp), ca diferența să fie corectă [5.9].

**standard error, √n**: lățimea intervalului scade cu √n, nu cu n.
- Var(medie) = σ²/n.
- *Exemplu:* de 4 ori mai multe serii înseamnă un interval de 2 ori mai îngust.

**Spearman ρ (rank correlation)**: corelația dintre rangurile a două variabile; măsoară dacă cresc împreună, nu neapărat liniar.
*În proiect:* ecoul modelului vs. ecoul parroting-ului, serie cu serie [5.2].

**R², ΔR²**: R² e fracțiunea din variație explicată de un model; ΔR² e cât adaugă o variabilă nouă.
*În proiect:* poziția adaugă ΔR² = 0,004–0,07 peste amplitudine [5.6].

**MAE (mean absolute error)**: media |real − prognozat|.
*În proiect:* costul alarmei false [5.5]; comparația cu seasonal naive [5.8].

**MASE (mean absolute scaled error)**: MAE împărțit la MAE-ul seasonal naive. Sub 1 înseamnă mai bun decât seasonal naive.
*În proiect:* raportul 0,73–0,86 [5.8] e un **relative MAE** (MAE-ul modelului împărțit la MAE-ul seasonal naive pe aceleași ferestre). E înrudit cu MASE, dar nu e identic: MASE împarte, în definiția clasică, la eroarea naive măsurată pe istoric.

**sMAPE**: eroare procentuală simetrică, pe o scară 0–200 (notițele, poza 8).

**CRPS (continuous ranked probability score)**: scor pentru prognoze probabilistice. Compară toată distribuția prognozată cu valoarea reală; mai mic e mai bun. Nu e folosit în proiect.

**stationarity**: proprietățile statistice (media, variația, tiparul) nu se schimbă în timp.

---

## D. Metodologie

**pre-registration**: ipotezele, metrica, pragurile și regula de decizie se scriu **înainte** de rulare. Așa nu poți alege, după ce vezi rezultatele, analiza care „iese”.
*În proiect:* H1–H4, `H4_design.md`, `REAL_design.md`.

**amendment**: modificare datată a designului, scrisă tot înainte de rularea care ar fi afectată.
*În proiect:* amendamentele 1 și 2 la pilot.

**exploratory (analysis)**: analiză adăugată după ce s-au văzut rezultatele. Se raportează separat și nu intră în verdict.

**gate / sanity check**: verificare pe baseline-uri cu valori cunoscute, înainte de rularea modelelor.
*În proiect:* 32/32 la A, 28/28 la B [5.8, 5.9].

**exploratory arm**: set de condiții rulate odată cu experimentul principal, dar fără rol în verdict.
*În proiect:* E2 și med3 la B [5.9].

**replication**: același rezultat obținut pe alte date, cu regula fixată dinainte.
*În proiect:* A și B replică [5.8, 5.9].

**data leakage / contamination**: modelul a văzut datele de test la antrenare, deci rezultatul e umflat.
*În proiect:* sinteticele nu pot fi văzute; datele SMARD din 2026 sunt publicate după antrenarea modelelor [8].

**ablation**: scoți sau schimbi o componentă ca să vezi ce efect are.
*În proiect:* testul cu interp pe modelele cu NaN nativ e un fel de ablation [5.7].

---

## E. Din lucrarea Zhang & Gilpin (notițe, pozele 3–9; context teoretic, nu rezultate ale proiectului)

- **dynamical system**: un sistem a cărui stare se schimbă după o regulă fixă.
- **chaotic system**: un sistem determinist, extrem de sensibil la starea inițială, care rămâne mărginit, dar nu se repetă niciodată.
- **attractor**: zona în care ajung traiectoriile.
- **Lorenz system**: exemplul clasic de sistem haotic.
- **Lyapunov exponent / time**: viteza cu care cresc erorile mici; timpul Lyapunov e 1/λ, timpul după care eroarea se înmulțește cu e.
- **delay embedding (Takens' theorem)**: ferestre consecutive dintr-o serie reconstruiesc atractorul. D, numărul de valori dintr-o fereastră, e chiar lungimea interogării la parroting.
- **(in-context) scaling law**: eroarea scade ca o lege de putere cu lungimea contextului.
- **fractal / correlation dimension**: o măsură a complexității atractorului. Cu cât e mai mare, cu atât eroarea scade mai încet cu contextul.
- **ergodicity**: o traiectorie lungă vizitează fiecare zonă a atractorului cu o frecvență stabilă.
