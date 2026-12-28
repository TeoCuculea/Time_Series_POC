# Prezentarea POC-ului (15 minute, extensibil la 30)

> **Pentru 16 dec. folosește secțiunea 6: prezentarea de 7 minute (`POC_ecoul_anomaliilor_7min_v2.pptx`).** Secțiunile 1–5 sunt varianta lungă, de 15 minute; rămân utile pentru întrebări.

## 1. Format recomandat

**Trimite docx-ul cu 1–2 zile înainte și prezintă cu slide-uri. Nu prezenta din Word.**

De ce:
- **Docx-ul e raportul.** Are toate tabelele și numerele verificate (778 de verificări automate, la 13 dec.). E bun de citit, prea dens de proiectat: un tabel cu 14 rânduri pe ecran nu se citește.
- **Slide-urile duc povestea.** O idee pe slide, o figură, o propoziție mare. Profesorul urmărește firul, iar detaliile le are în docx.
- **Pentru întrebări**, ține docx-ul deschis în paralel. Dacă profesorul cere o cifră, deschizi secțiunea (5.2, 5.7, 5.8, 5.9).

Recomandare practică: 12 slide-uri, cu figurile din `figures/`. Pot fi făcute ca prezentare în Claude (se exportă în PowerPoint) sau direct în PowerPoint.

**Regula de ritm:** ~1–1,5 minute pe slide. Nu citi de pe slide. Slide-ul arată, tu explici.

---

## 2. Planul pentru 15 minute (12 slide-uri)

| # | Titlu | Mesajul principal (o propoziție) | Vizual | Timp |
|---|---|---|---|---|
| 1 | Ce lasă o anomalie în urmă: ecoul anomaliilor în TSFM | Întrebarea: un TSFM tratează o anomalie din context ca eveniment unic sau ca tipar? | doar titlul + întrebarea | 0:45 |
| 2 | Problema | O anomalie care s-a terminat poate fi repetată la aceeași fază a ciclului următor; asta e ecoul, iar în monitorizare produce alarme false. | `figures/explain/explain_echo.png` | 1:15 |
| 3 | Metoda: gemeni contrafactuali | Aceeași serie, cu și fără anomalie, același model; diferența dintre prognoze e efectul anomaliei; ecoul = media ei în fereastra de fază, în unități de anomalie. | schemă gemeni + formula d(h) (docx 4.2) | 1:30 |
| 4 | Patru ipoteze, fixate dinainte | H1 ecoul există; H2 diferă între familii (parroting?); H3 mascarea îl șterge; H4 un remediu bun șterge unicul fără să șteargă tiparul. | tabelul ipotezelor (docx 3) | 1:00 |
| 5 | H1: ecoul există, la Bolt și Moirai | La burst P/2, 5σ, ecoul trece de 0,3 la Chronos-Bolt și Moirai; durata contează mai mult decât amplitudinea. | Figura 1, `figures/grid/bylen_echo_k1.png` | 1:30 |
| 6 | H2: copiere de fază, nu inerție | Mutând anomalia, efectul se mută cu fereastra de fază; ecoul scade cu distanța; parroting-ul nu explică cine copiază. | Figura 2, `figures/persistence/persist_dh.png` | 1:15 |
| 7 | H3: NaN șterge ecoul, dar atenție la alarma falsă | NaN reduce ecoul cu 97–99%; o alarmă falsă e ieftină la Chronos și TiRex, dar scumpă la TimesFM (+127–131% pe sintetic; +51% pe real, B1). | Figura 3, `figures/h3/h3_echo_remedy.png` | 1:30 |
| 8 | H4: unic vs. recurent | Toate modelele urmează un tipar (E8 ≈ 1); NaN șterge unicul și păstrează tiparul la modelele cu NaN nativ (0,92–1,00); linia dreaptă îl strică. | Figura 4, `figures/h4/h4_echo_m.png` | 1:45 |
| 9 | Date reale A: ecoul se replică | Pe consumul de electricitate din Germania, 6 din 6 modele replică și niciunul nu contrazice; ordinea grupurilor e robustă, pragul fix e fragil (MAD). | Figura 5, `figures/real/real_vs_synth.png` | 1:15 |
| 10 | Date reale B: remediul păstrează tiparul | 5 din 5 modele cu NaN nativ: K 0,92–0,99 cu NaN, între −0,22 și 0,50 cu linie dreaptă; Moirai și TimesFM au nevoie de alt remediu. | Figura 6, `figures/real/real_B.png` | 1:15 |
| 11 | Ce am învățat și limitări | Remediul, și fereastra lui, decide linia dintre anomalie și tipar; trebuie potrivit cu felul în care modelul tratează NaN. Limita principală: detectorul e simulat. | 3 bullets + 3 bullets | 1:15 |
| 12 | Pași următori | Compararea remediilor pe 3 axe, detector real, mecanismul (scalare, atenție), TS-Arena. | listă scurtă | 0:45 |
| | **Total** | | | **15:00** |

---

## 3. Extinderea la 30 de minute

Adaugi după slide-urile indicate, fără să schimbi ordinea de bază:

| După slide | Slide nou | Mesaj | Vizual | Timp |
|---|---|---|---|---|
| 3 | 3b. Baseline-urile și poarta | Seasonal naive = 1, media = 0,125, mediana ≈ 0: metrica e corectă; poarta rulează înainte de modele. | tabelul baseline (docx 5.1) | 1:30 |
| 3 | 3c. Un exemplu pe o serie | Cum arată o prognoză cu ecou pe o singură serie. | `figures/examples/one_chronos_bolt_small_P48_burstL24_k1_amp5_s0.png` | 1:30 |
| 5 | 5b. Bimodalitate | Chronos-2 și Moirai copiază pe o parte din serii (31%, 70%), restul aproape 0. | tabelul din 5.2 | 1:30 |
| 6 | 6b. Incertitudinea | TiRex nu mută mediana, dar lărgește intervalul: anomalia trece în incertitudine. | docx 5.4 | 1:15 |
| 7 | 7b. Plauzibilitatea | Ipoteza „copiază doar anomaliile plauzibile” e respinsă; contează mărimea, nu ieșirea din interval. | `figures/plausibility/plaus_dose_abs.png` | 2:00 |
| 8 | 8b. Exploratoriu: linia dreaptă | Cu aceeași linie dreaptă ca TimesFM, și modelele cu NaN nativ pierd tiparul (0,05–0,85): pierderea vine din umplere. | tabelul exploratoriu din 5.7 | 1:30 |
| 10 | 10b. Brațul explorator | La m = 2, med3 șterge ecoul la toate 7 (0,02–0,08); efect de weekend mic la originile de joi. | tabelul explorator din 5.9 | 1:30 |
| 11 | 11b. Lucrări înrudite | Ce face fiecare și ce nu face (faza, gemenii). | tabelul din docx 2 | 2:00 |
| | Întrebări | | | ~2:30 |
| | **Total cu extensii** | | | **~30:00** |

---

## 4. Script cronometrat (15 min)

Spune-l cu cuvintele tale. Bucățile în ghilimele sunt sugestii, nu text de memorat.

**Slide 1 (0:45).** „Lucrez la ce se întâmplă cu o anomalie după ce s-a terminat, dar e încă în contextul unui *Time Series Foundation Model*. Întrebarea nu e dacă o influențează: e firesc să o influențeze. Întrebarea e *cum*: ca pe un eveniment unic sau ca pe o parte din tipar?”

**Slide 2 (1:15).** Arată figura explicativă. „Aici e o serie cu o anomalie în ultima perioadă a contextului. Dacă modelul o repetă la aceeași oră a zilei următoare, asta numesc *echo*. Cele două extreme sunt *seasonal naive*, care o copiază integral (ecou 1), și mediana pe fază, care o ignoră (ecou 0). Niciuna nu e corectă mereu: o pană nu trebuie repetată, un tipar nou da. În monitorizare, ecoul înseamnă alarme false după un incident.”

**Slide 3 (1:30).** „Ca să măsor asta, folosesc **gemeni contrafactuali**: aceeași serie, o dată curată și o dată cu anomalie, prognozate de același model. Singura diferență e anomalia, deci diferența dintre prognoze îi aparține. Normalizez la mărimea medie a anomaliei. Ecoul e media acestei diferențe în **fereastra de fază**, la exact o perioadă după anomalie. 1 = copie completă, 0 = nicio urmă. Am și un control în afara ferestrei, ca să deosebesc copierea fazei de o mutare generală a prognozei.”

**Slide 4 (1:00).** „Am patru ipoteze, cu praguri fixate înainte de rulare, adică *pre-registered*. Rezultatele adăugate după le marchez exploratorii. Pragul de 0,3 pentru H1 e o convenție fixată dinainte.”

**Slide 5 (1:30).** „H1: ecoul există. La o anomalie de jumătate de perioadă și 5σ, Chronos-Bolt și Moirai trec de 0,3, la Bolt base până la 0,52. TimesFM și TiRex rămân în jur de 0,1 sau mai jos. Anomaliile scurte, de un sfert de perioadă, au ecou mic peste tot: durata contează mai mult decât amplitudinea.”

**Slide 6 (1:15).** „E chiar copiere de fază sau doar inerție? Am mutat anomalia mai departe de origine. Dacă ar fi inerție, efectul ar rămâne la începutul prognozei. El se mută însă cu fereastra de fază, deci e copiere de fază, doar că scade cu distanța. Am verificat și dacă e *context parroting*, cum arată Zhang și Gilpin pe sisteme haotice: seriile copiate de model nu sunt cele copiate de parroting.”

**Slide 7 (1:30).** „H3: dacă știu unde e anomalia și o maschez cu NaN, ecoul scade cu 97–99%. Un remediu se aplică însă după un detector, iar detectorul greșește. Pe sintetic, o alarmă falsă e ieftină la Chronos și TiRex, dar la TimesFM eroarea crește cu peste 120%, pentru că TimesFM umple golul intern cu o linie dreaptă. Am dedus asta experimental. Pe date reale costul e mai mic la TimesFM (51%), dar mai mare la TiRex (31%).”

**Slide 8 (1:45).** „H4 răspunde direct la cerința dumneavoastră: să nu repete anomalia, dar să păstreze tiparele. Pun aceeași anomalie în 1, 2, 4 sau 8 perioade. Fără remediu, toate cele 7 modele urmează tiparul la 8 repetări. Deci deja disting unicul de recurent și diferă doar cât din evenimentul unic lasă să treacă. Cu NaN, evenimentul unic dispare peste tot, iar tiparul se păstrează la modelele care primesc NaN nativ, între 92 și 100%. Cu o linie dreaptă, tiparul se pierde, pentru că modelul vede «ieri n-a fost nimic».”

**Slide 9 (1:15).** „Merge și pe date reale? Am luat consumul orar de electricitate din Germania, din 2026, nevăzut de modele, cu 100 de ferestre și intervale bootstrap pe săptămâni, pentru că regiunile se suprapun. Regula era fixată dinainte. Rezultat: toate cele 6 modele replică și niciunul nu contrazice, iar diferența dintre grupuri e 0,29. Chronos-2 coboară la limită și devine nedecis, dar nu trece de partea cealaltă. Cu o altă estimare a lui σ, două modele de lângă prag își schimbă clasa: ordinea e robustă, pragul fix nu.”

**Slide 10 (1:15).** „Și H4 pe date reale replică: la cele 5 modele cu NaN nativ, NaN păstrează tiparul între 92 și 99%, iar linia dreaptă între −22% și 50%. Am notat dinainte că pe date reale linia taie și cocoașa zilnică, deci comparația favorizează NaN și din acest motiv. La Moirai și TimesFM, NaN nu ajunge ca NaN în model. Acolo, umplerea cu mediana ultimelor trei zile a mers în brațul explorator.”

**Slide 11 (1:15).** „Concluzia: remediul, și fereastra lui, decide unde e linia dintre anomalie și tipar, iar remediul trebuie potrivit cu felul în care modelul tratează valorile lipsă. Limitări: detectorul e simulat, cu poziția cunoscută; un singur set real; o singură formă sezonieră pe sintetic.”

**Slide 12 (0:45).** „Urmează: compararea remediilor pe trei axe (ecou eliminat, tipar păstrat, cost la alarmă falsă), un detector real, mecanismul din spatele copierii și un test pe TS-Arena, pe date live.”

---

## 5. Sfaturi pentru prezentare

- **Ce să memorezi:** cele 4 ipoteze și verdictul fiecăreia, cele 2 verdicte reale și 5–6 cifre: 0,3; 97–99%; +127–131% la TimesFM (sintetic; 51% pe real); 0,92–1,00; D = 0,29; 0,92–0,99. Restul e în docx.
- **Când nu știi un răspuns:** „Nu am testat asta; e în limitări / pașii următori.” E mult mai bine decât o speculație.
- **Distincții pe care profesorul le poate testa:**
  - intervalul de încredere vs. intervalul de prognoză;
  - ecou vs. eroare;
  - exploratoriu vs. pre-înregistrat;
  - remediu vs. detector.
- **Exersează cu cronometru** de 2 ori. Dacă depășești 15 minute, scurtează slide-urile 6 și 7, nu 8–10: acolo e răspunsul la cerința profesorului.

## 6. Prezentarea de 7 minute (v2): scriptul cronometrat

Fișierul: `POC_ecoul_anomaliilor_7min_v2.pptx`. Textul de mai jos e același cu notițele din PowerPoint (View → Notes). Nu-l învăța pe de rost: reține ideea fiecărui slide și cifra lui.

| # | Slide | Timp | Cumulat | Cifra de reținut |
|---|---|---|---|---|
| 1 | Titlul și întrebarea | 0:20 | 0:20 | — |
| 2 | După un incident, prognoza de mâine îl poate repeta | 0:45 | 1:05 | Bolt 34% vs TiRex 2% (date reale) |
| 3 | Ecoul și cum îl măsor | 0:40 | 1:45 | 1 = copie, 0 = nicio urmă |
| 4 | Datele reale și cele 7 modele | 0:40 | 2:25 | 7 modele, 5 cu NaN nativ |
| 5 | Modelele diferă: unele repetă, altele filtrează (H1, H2) | 0:45 | 3:10 | 0,52 / 0,44 / 0,11 / 0,02; tipar 0,99–1,01 |
| 6 | Demonstrație: o serie, trei rulări | 1:00 | 4:10 | 0,47 → 0,01 → 0,99 vs 0,55 |
| 7 | Remediul: NaN merge doar dacă modelul îl înțelege (H3, H4) | 0:40 | 4:50 | 97–99%; K 0,92–1,00; 0,54 / 0,14 |
| 8 | Se replică pe date reale, iar remediul are un preț | 1:00 | 5:50 | 6 din 6; K 0,92–0,99; +5–11% (explorator) |
| 9 | Pași următori (contribuția și limita) | 1:00 | 6:50 | ecou 0,02–0,52; cost 1–121%; detector simulat |

**Total: 6:50.** Cu pauze și arătat figuri, realist 7:00–7:15. Dacă depășești la repetiție, scurtează slide-urile 3 și 4, nu demo-ul și nici slide-urile 8–9.

**Slide 1 — Titlul și întrebarea (0:20).** Lucrez la ce se întâmplă cu o anomalie după ce s-a terminat, dar e încă în contextul unui foundation model pentru serii de timp. Întrebarea are trei părți, fiecare cu o măsură: ecoul, remediul și prețul remediului.

**Slide 2 — După un incident, prognoza de mâine îl poate repeta (0:45).** Exemplu pe date reale: consumul din zona 50Hertz, cu tiparul lui zilnic real, în care am adăugat eu o anomalie la prânz; am și varianta fără anomalie, deci văd exact ce schimbă ea în prognoză; Chronos-Bolt prezice azi un vârf la aceeași oră și își lărgește intervalul, TiRex aproape nu reacționează. În monitorizare, de exemplu în Grafana, alarma se bazează pe intervalul prognozei: dacă prognoza «așteaptă» incidentul, un incident real care se repetă trece neobservat, iar o zi normală poate arăta anormal. Energia am testat-o; monitorizarea serviciilor e aplicația propusă.

**Slide 3 — Ecoul și cum îl măsor (0:40).** Anomalia e în ultima perioadă a contextului. Dacă modelul o repetă la aceeași oră a zilei următoare, asta e ecoul. Seasonal naive o copiază integral (1), mediana pe fază o ignoră (0). Măsor cu gemeni: aceeași serie, cu și fără anomalie. Lucrările recente arată că un context corupt strică prognoza; eu măsor unde reapare anomalia, dacă remediul o șterge fără să șteargă un tipar real și cât costă remediul.

**Slide 4 — Datele reale și cele 7 modele (0:40).** Datele reale: consumul orar de electricitate din Germania, de pe SMARD, din 2026, deci după lansarea modelelor: nu l-au văzut. 100 de ferestre de 9 zile, fără sărbători, în care adaug eu anomalia. Modelele: 7 TSFM-uri zero-shot, de la Amazon, Salesforce, Google și NX-AI. Ce contează pentru remediu e cum tratează valorile lipsă: 5 le înțeleg nativ, TimesFM le umple intern cu o linie dreaptă, la Moirai biblioteca le umple cu media.

**Slide 5 — Modelele diferă: unele repetă, altele filtrează (H1, H2) (0:45).** Chronos-Bolt, Moirai și Chronos-2 (la P = 24) repetă o parte vizibilă din anomalie; TimesFM și TiRex aproape deloc. E copiere de fază: mutând anomalia, efectul se mută cu fereastra. Am testat și dacă modelele copiază doar anomaliile plauzibile, adică cele care rămân în intervalul normal al seriei (puse în vale sau pe pantă), și nu pe cele care depășesc maximul: nu, regula nu e îndeplinită de niciun model (5 în verdictul fixat dinainte, 2 raportate separat); contează mărimea, nu plauzibilitatea. Când anomalia apare în fiecare perioadă, toate modelele o urmează: diferă doar cât lasă să treacă dintr-un eveniment unic.

**Slide 6 — Demonstrație: o serie, trei rulări (1:00).** DEMO: video-ul înregistrat (python echo_poc.py demo) sau, dacă nu merge, cele trei figuri de pe slide. 1) Anomalie unică: Chronos-Bolt o repetă (0,47). 2) Aceeași, ascunsă cu NaN, ca după un detector: ecoul dispare (0,01). 3) Acum anomalia apare în fiecare zi, deci e un tipar real; ascund doar ultima apariție, ca un detector care greșește. Asta răspunde cerinței dumneavoastră: modelul să nu repete anomalia, dar să nu piardă tiparele. Bolt păstrează tiparul (0,99), TimesFM îl pierde (0,55).

**Slide 7 — Remediul: NaN merge doar dacă modelul îl înțelege (H3, H4) (0:40).** Ce ați văzut pe o serie ține pe 100 de serii și la toate modelele. NaN șterge evenimentul unic (97–99%) și păstrează tiparul la cele 5 modele care înțeleg NaN nativ. La TimesFM, NaN devine intern o linie dreaptă, iar la Moirai biblioteca uni2ts umple golul cu media: de aceea tiparul se pierde (54% și 14% păstrat).

**Slide 8 — Se replică pe date reale, iar remediul are un preț (1:00).** Și ține pe date reale. Exemplul de la început era o fereastră din cele 100; acum, pe toate. Pe consumul real din Germania, din 2026, nevăzut de modele, ambele rezultate se replică cu regulile fixate dinainte: ecoul (6 din 6 modele) și remediul (5 din 5 modele cu NaN nativ păstrează tiparul, linia dreaptă îl strică). Apoi prețul, explorator: cât strică un remediu aplicat degeaba pe o zi normală. Mediana pe 3 zile costă 5–11% la toate modelele; NaN e ieftin la Bolt, Chronos-2 și T5, scump la TiRex, TimesFM și Moirai. Deci remediul se alege după model.

**Slide 9 — Pași următori (contribuția și limita) (1:00).** Pe scurt, contribuția mea: am construit o măsură a ecoului cu gemeni contrafactuali, care arată unde reapare anomalia, nu doar cât crește eroarea. Cu ea am arătat trei lucruri. Modelele diferă mult (ecou de la 0,02 la 0,52), dar toate deosebesc evenimentul unic de tipar. NaN șterge ecoul și păstrează tiparul doar la modelele care înțeleg NaN nativ. Și remedierea are un preț care depinde de model: o alarmă falsă costă între 1% și 121% eroare în plus pe date reale. Rezultatele principale se replică pe date reale cu reguli fixate dinainte. Limita principală: am simulat detectorul, remediul știe unde e anomalia. De aceea primul pas următor e pragul de precizie al detectorului de la care remediul merită, apoi un detector real și al doilea domeniu, monitorizarea serviciilor. Mecanismul la final.

### Rezerve (doar dacă te întreabă), în ordinea probabilității

- **Slide 10 — Rezervă: ce e nou față de lucrările recente.** Notă pentru tine: formularea e după rezumatele lucrărilor; verific-o după citirea integrală. În 20 de secunde: lucrările recente arată că un context corupt strică prognoza și propun cum să-l curețe. Eu măsor dacă anomalia reapare la aceeași oră a ciclului următor, dacă remediul o șterge fără să șteargă un tipar real și cât costă remediul când detectorul greșește. Răspunsul depinde de model.
- **Slide 11 — Rezervă: pragul de 0,3 și alegerea lui σ.** Am verificat și pragurile 0,2 și 0,4 (explorator): cu σ std, verdictul pe clase ține la 0,2 și 0,3, dar nu la 0,4 (Bolt base contrazice); cu MAD nu ține la niciun prag. D rămâne pozitiv peste tot: 0,29 cu std, 0,20 cu MAD. σ std e varianta fixată dinainte; MAD e verificarea de robustețe, raportată alături.
- **Slide 12 — Rezervă: copiere de fază, nu inerție.** Dacă ar fi inerție (persistență), efectul ar sta lipit de începutul orizontului și s-ar micșora cu distanța. În schimb, curba se mută cu fereastra de fază. Figura completă, cu toate modelele, e în docx (persist_dh).
- **Slide 13 — Rezervă: cât costă o alarmă falsă pe date reale.** Mediana pe 3 zile e cea mai ieftină la alarmă falsă, dar nu știm încă dacă păstrează un tipar abia început (B2). TiRex acceptă NaN, dar costă 31%; pentru TiRex, care aproape nu are ecou, cel mai bun remediu e niciunul. Panoul din dreapta: intervalul 10–90% e zona în care modelul crede că va cădea valoarea; în monitorizare alarma pornește când valoarea iese din interval, deci un interval mai lat înseamnă incidente reale ratate. La Moirai cu NaN, după o alarmă falsă, intervalul se lărgește cu 166%.
- **Slide 14 — Rezervă: cele 7 modele.** Toate sunt zero-shot. Ecoul nu crește cu mărimea: Bolt base copiază mai mult decât Bolt small la P = 24, dar invers la P = 48. Diferența practică dintre modele e cum tratează valorile lipsă.

### Fraze de pregătit pentru întrebări

- **De ce 0,3?** „Pragul 0,3 e o convenție fixată înainte de rulare. Am verificat și 0,2 și 0,4: verdictul pe clase e sensibil la prag, dar diferența dintre grupuri, D = 0,29 [0,26; 0,32] (0,20 cu MAD), nu depinde de niciun prag.”
- **Lățimea intervalului:** „Intervalul 10–90% e zona în care modelul crede că va cădea valoarea. În monitorizare, alarma pornește când valoarea iese din interval, deci un interval mai lat înseamnă incidente reale ratate. La Moirai cu NaN, după o alarmă falsă, intervalul se lărgește cu 166%.”
- **Detector imperfect:** „Dacă detectorul prinde doar mijlocul anomaliei, la Bolt, Chronos-2 și T5 ecoul scade tot cu 71–88%; la TiRex mai puțin, la TimesFM deloc.”
- **Urme în incertitudine:** „Chiar și un model fără ecou nu rămâne neatins: TiRex nu mută prognoza, dar își lărgește intervalul cu aproape jumătate din mărimea anomaliei (0,43 / 0,47). În monitorizare, asta înseamnă din nou alarme mai greu de declanșat.”
- **Nu e parroting:** „Modelele copiază pe alte serii decât context parroting: corelația e practic zero.”
- **Ce recomand practic:** „Întâi măsori ecoul modelului; dacă e mic, nu repari nimic. Dacă e mare, alegi remediul după felul în care modelul tratează valorile lipsă.”
