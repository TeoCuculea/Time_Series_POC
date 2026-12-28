# Fițuica pentru prezentare: „arată-mi…” → ce rulezi

**Locul central:** fișierul ăsta pentru întrebările profesorului. Lista completă a comenzilor e în repo, în `docs/COMMANDS.md`. Dacă uiți o comandă, `.venv\Scripts\python.exe echo_poc.py --help`.

Mai jos, `py` înseamnă `.venv\Scripts\python.exe`. Toate comenzile se rulează din `E:\Time_Series_POC`.

**Înainte de prezentare**, parcurge tabelul o dată și bifează ce a mers. Am scris comenzile după README și COMMANDS.md, dar unele căi le verifici tu o dată pe calculator.

---

## 1. Demo și variații

| Dacă profesorul zice… | Ce faci | Ce spui | ✓ |
|---|---|---|---|
| „Arată-mi demo-ul” | `py echo_poc.py demo`, apoi Enter în terminal între pași | cei 3 pași: ecou 0,47 → 0,01 cu NaN → m = 8: Bolt 0,99, TimesFM 0,55 | ☐ |
| „Pe altă serie” | `py echo_poc.py demo --seed 69` | „Seed-ul alege seria; valorile diferă puțin, concluzia rămâne.” | ☐ |
| „Altă anomalie, alt model” | `py echo_poc.py plot --tsfm small,tirex --kind burst --len 0.5 --period 48 --seed 3`; valorile permise le vezi cu `py echo_poc.py plot --help` | „Bolt (small) copiază, TiRex filtrează.” Figura ajunge în `figures/examples/`. | ☐ |
| „Ce face un baseline?” | `py echo_poc.py baselines` | „Poarta: seasonal naive copiază (1), media pe fază ia 1/8, mediana ignoră (≈ 0). Dacă metrica nu dădea asta, era greșită.” | ☐ |

## 2. „De unde vine numărul ăsta?” (trasabilitate)

| Întrebare | Ce arăți | ✓ |
|---|---|---|
| „De unde e 0,47 / 0,99 din slide?” | CSV-ul cu sumarul H4 din `results/h4/` (`h4_summary.csv`), deschis în VS Code | ☐ |
| „Cum știi că numerele din docx sunt corecte?” | `py echo_poc.py rebuild --fast`: refă tot și verifică fiecare număr din docx față de CSV-uri (778 de verificări); se termină cu OK. După, `git checkout -- docs/POC_ecoul_anomaliilor.docx` (docx-ul refăcut primește data de azi) | ☐ |
| „Unde sunt datele pe fiecare serie?” | câte un fișier pe model, de exemplu `results/h4/h4/tirex.csv` sau, pe date reale, `results/real/real_A/tirex.csv` | ☐ |
| „Cât costă o alarmă falsă pe date reale?” | slide-ul de rezervă (B1). Rezultatele sunt pe branch-ul `explore-b1-false-alarm` (`results/real/b1_false_alarm_cost.csv`); **nu schimba branch-ul în timpul prezentării** | ☐ |
| „Arată-mi codul care calculează ecoul” | **Ctrl + Shift + F** în VS Code, cauți `inj_mean`, ca să ajungi la formula d(h) = (fc_anom − fc_clean) / inj_mean | ☐ |
| „Cum tratează modelul X valorile NaN?” | **Ctrl + Shift + F** după `NAN_HANDLING` | ☐ |

## 3. „E reproductibil / ai fixat regulile dinainte?”

| Întrebare | Ce arăți | ✓ |
|---|---|---|
| „Rulează testele” | `py -m pytest -q -m "not slow"` (rapid); toate: `py -m pytest -q` | ☐ |
| „Ai fixat ipotezele înainte de rezultate?” | `docs/H4_design.md`, `docs/REAL_design.md`, `docs/PLAUS_design.md`, apoi `git log --oneline -- docs/H4_design.md`: data commit-ului de design e înaintea celui cu rezultate | ☐ |
| „Ce ai schimbat pe parcurs?” | amendamentele datate din `docs/REAL_design.md`, plus jurnalul `docs/LOG.md` | ☐ |
| „Istoria proiectului” | `git log --oneline -15` | ☐ |

## 4. Modele și date

| Întrebare | Ce arăți | ✓ |
|---|---|---|
| „Ce modele, ce versiuni, ce licențe?” | `docs/MODELS.md` | ☐ |
| „De ce nu e Moirai în același mediu?” | „Are alte versiuni de biblioteci, deci rulează în `.venv-moirai`; sumarele se fac doar din `.venv`.” | ☐ |
| „Arată-mi datele reale” | figurile din `figures/real/`; datele se descarcă din nou cu `py scripts/fetch_smard.py`; în git e doar `data/real/README.md`, cu sursa și licența (CC BY 4.0, atribuire „Bundesnetzagentur | SMARD.de”). Licența nu interzice versionarea; am ales să nu versionez datele brute, pentru că scriptul le reface | ☐ |
| „Cât durează / pe ce rulează?” | demo ~14 s; `rebuild --fast` câteva minute; experimentele complete pe GPU durează mult, de aceea nu le rulez live | ☐ |

## 5. Trucuri VS Code ca să găsești repede

- **Ctrl + P**: deschizi un fișier după nume (scrii `h4_summary` sau `MODELS`).
- **Ctrl + Shift + F**: cauți un cuvânt în tot proiectul.
- **↑ în terminal**: aduce comanda anterioară, ca să nu o mai scrii.
- **Înainte de prezentare**, lasă deschise ca tab-uri: `docs/COMMANDS.md`, `h4_summary.csv`, `docs/H4_design.md` și fișierul cu formula ecoului. Rulează demo-ul o dată, să fie „încălzit”.

## 6. Dacă nu știi răspunsul

„Nu am verificat asta. E pe lista de pași următori, la grupa …” e un răspuns bun. Nu inventa un număr pe loc.
