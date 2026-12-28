# Ghid practic: cum folosești proiectul (și cum pornești demo-ul)

Ghidul acoperă doar ce îți trebuie pentru prezentare și pentru lucrul de zi cu zi. Lista completă a comenzilor e în `docs/COMMANDS.md`.

---

## 1. Deschizi proiectul și terminalul

1. Deschide **VS Code** → **File → Open Folder…** → `E:\Time_Series_POC`.
2. Deschide terminalul: **Terminal → New Terminal** (sau Ctrl + `).
3. Terminalul trebuie să arate așa:
   ```
   PS E:\Time_Series_POC>
   ```
   `PS` înseamnă PowerShell. Dacă nu ești în folderul proiectului, scrie `cd E:\Time_Series_POC`.

## 2. Ce Python folosești

Proiectul are **două medii Python** separate:

| Mediu | Pentru ce | Cum îl apelezi |
|---|---|---|
| `.venv` | aproape tot: demo, rebuild, toate modelele în afară de Moirai | `.venv\Scripts\python.exe` |
| `.venv-moirai` | doar Moirai (are alte versiuni de biblioteci) | `.venv-moirai\Scripts\python.exe` |

Cel mai simplu e să scrii mereu calea întreagă. În exemplele de mai jos, `python` înseamnă `.venv\Scripts\python.exe`.

Ca să scrii doar `python`, activează mediul o dată pe terminal:
```
.venv\Scripts\Activate.ps1
```
După activare, linia începe cu `(.venv)`. Dacă PowerShell refuză („running scripts is disabled”), rulează o singură dată `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, sau folosește calea întreagă.

## 3. Demo-ul pentru prezentare

```
.venv\Scripts\python.exe echo_poc.py demo
```

- Se deschid pe rând **3 figuri**. Ca să treci la pasul următor, apeși **Enter în terminal**, nu în fereastra figurii.
  1. Anomalie unică, fără remediu: Chronos-Bolt o repetă (ecou 0,47).
  2. Aceeași anomalie, ascunsă cu NaN: ecoul dispare (0,01).
  3. Anomalia în fiecare zi, ultima ascunsă: Bolt păstrează tiparul (0,99), TimesFM îl pierde (0,55).
- În consolă apare ecoul fiecărui pas lângă valoarea din experimentul H4. Sunt identice, deci demo-ul arată chiar rezultatul din lucrare.
- **Durează ~14 secunde** (pe GPU sau CPU), plus timpul tău de vorbit. **Prima rulare din zi poate dura ~35 s**, pentru că modelele se încarcă de pe disc. **Rulează demo-ul o dată înainte de prezentare**, ca să fie „încălzit”.
- Altă serie: `... demo --seed 69` (seria de rezervă). Pentru prezentare rămâi la cea implicită (63).

### Cele trei variante, pe rând (exersează-le o dată)

**Varianta 1: normală, cu ferestre.** Asta folosești la prezentare și când înregistrezi video-ul.
```
.venv\Scripts\python.exe echo_poc.py demo
```
Apare figura 1 → explici → dai click în terminal → **Enter** → apare figura 2 → … Dacă apeși Enter și nu se întâmplă nimic, probabil e activă fereastra figurii: dă click în terminal și apasă din nou.

**Varianta 2: fără ferestre, doar salvează PNG-urile** (`MPLBACKEND=Agg`). Folosești asta ca să refaci figurile de rezervă din `figures/demo/` fără să se deschidă nimic. Atenție: forma `MPLBACKEND=Agg` din `docs/COMMANDS.md` e pentru Bash și **nu merge în PowerShell**. În PowerShell scrii:
```
$env:MPLBACKEND="Agg"
.venv\Scripts\python.exe echo_poc.py demo
Remove-Item Env:MPLBACKEND
```
Prima linie spune „nu deschide ferestre”, a doua rulează demo-ul, a treia anulează setarea. Fără a treia linie, și rulările următoare din același terminal rămân fără ferestre. La fel de bine poți închide terminalul și deschide altul. Pentru video **nu** folosi varianta asta: video-ul trebuie să arate figurile, deci folosește varianta 1.

**Varianta 3: altă serie** (`--seed N`). Seed-ul alege care dintre seriile sintetice e folosită (implicit 63).
```
.venv\Scripts\python.exe echo_poc.py demo --seed 69
```
Pe altă serie, ecourile din consolă diferă puțin de cele de pe slide. Folosești varianta asta doar dacă profesorul cere „arată-mi pe altă serie”. E un răspuns bun: arată că demo-ul nu e ales cu mâna.

**Plan B**, dacă ceva nu merge live: deschide figurile salvate din `figures/demo/` (`demo_1_one_off.png`, `demo_2_nan_mask.png`, `demo_3_m8_nan_mask.png`). Sunt aceleași ca pe slide-ul 6.

**Video de rezervă**, pentru că profesorul acceptă și demo înregistrat:
1. Pornește demo-ul și lasă fereastra VS Code în față.
2. **Win + Alt + R** pornește înregistrarea (Xbox Game Bar); **Win + Alt + R** din nou o oprește. Video-ul ajunge în `Videos\Captures`.
3. Game Bar înregistrează o singură fereastră a unei aplicații, nu tot desktop-ul. Dacă figurile se deschid în ferestre separate și nu apar în video, folosește **Snipping Tool** în modul de înregistrare video (pe Windows 11, Win + Shift + R), care poate înregistra o zonă oricât de mare din ecran.

## 4. Celelalte comenzi importante

| Comandă | Ce face | Când o folosești |
|---|---|---|
| `python echo_poc.py rebuild` | refă figurile, sumarele și docx-ul, verifică toate numerele din docx și rulează testele; se oprește la prima eroare | **înainte să trimiți docx-ul**; trebuie să se termine cu OK. Atenție: docx-ul refăcut primește data de azi, deci apare modificat în `git status`. Ca să rămână versiunea din git (repo-ul e înghețat până la prezentare): `git checkout -- docs/POC_ecoul_anomaliilor.docx` |
| `python echo_poc.py rebuild --fast` | la fel, dar sare testele lente (~5 min) | o verificare rapidă |
| `python echo_poc.py --help` | lista subcomenzilor | când nu-ți amintești o comandă |
| `python echo_poc.py <subcomandă> --help` | opțiunile unei subcomenzi | |
| `python echo_poc.py baselines` | ecoul baseline-urilor (seasonal naive = 1, media = 0,125, mediana ≈ 0) | ca să vezi „poarta” cu ochii tăi |
| `python echo_poc.py plot --tsfm small,tirex --kind burst --len 0.5 --period 48 --seed 3` | o serie, mai multe modele, cu figura în `figures/examples/` | ca să te uiți la o serie anume |
| `python echo_poc.py summaries` | refă sumarele și figurile din CSV-uri (fără GPU) | rar; `rebuild` o face oricum |
| `python -m pytest -q -m "not slow"` | testele rapide | ca să verifici că nimic nu s-a stricat |

**Ce să NU rulezi înainte de prezentare:** comenzile de experiment cu `--tsfm` (de exemplu `grid2 --tsfm`, `h4 --tsfm`, `real-a --tsfm`). Ele rescriu CSV-urile din `results/` și durează mult. Rezultatele sunt deja făcute și verificate.

## 5. Unde găsești lucrurile

| Ce | Unde |
|---|---|
| Documentul POC (docx) | `docs/POC_ecoul_anomaliilor.docx` |
| Figurile din docx | `figures/grid/`, `figures/persistence/`, `figures/h3/`, `figures/h4/`, `figures/real/` |
| Figurile din demo | `figures/demo/` |
| Rezultatele (CSV) | `results/<experiment>/`; datele pe serie sunt câte un fișier pe model, de exemplu `results/h4/h4/tirex.csv` |
| Designurile fixate dinainte | `docs/H4_design.md`, `docs/REAL_design.md`, `docs/PLAUS_design.md` |
| Toate comenzile | `docs/COMMANDS.md` |
| Modelele, versiunile, licențele | `docs/MODELS.md` |
| Jurnalul pașilor din repo | `docs/LOG.md` |

## 6. Git, minimul necesar

| Comandă | Ce face |
|---|---|
| `git status` | ce fișiere s-au schimbat; după `rebuild` apare doar docx-ul (data de azi), restul ar trebui să fie neschimbat |
| `git branch --show-current` | pe ce branch ești; pentru prezentare trebuie să fie **`main`** (dacă nu: `git switch main`). Experimentul B1 (costul alarmei false pe real) e pe branch-ul `explore-b1-false-alarm` |
| `git log --oneline -5` | ultimele 5 commit-uri |
| `git pull` | aduce ultimele schimbări de pe GitHub (dacă Claude Code a lucrat în altă parte) |

## 7. Claude Code din terminal

Aplicația Claude de pe Windows (chatul) și extensia Claude Code din VS Code **nu** îți dau comanda `claude` în terminal. Extensia are propria copie, folosită doar în panoul ei. Ca să ai `claude` în terminal, instalezi separat varianta pentru linia de comandă:

1. Deschide **PowerShell** (linia începe cu `PS`) și rulează:
   ```
   irm https://claude.ai/install.ps1 | iex
   ```
   Nu trebuie să fii administrator. Instalarea nu arată progres cât descarcă.
2. **Închide terminalul și deschide altul nou**, apoi verifică:
   ```
   claude --version
   ```
   Trebuie să apară un număr de versiune. Dacă apare „not recognized”, folderul de instalare nu e încă în PATH. Vezi pagina de depanare din documentația Claude Code.
3. Pornești în proiect:
   ```
   cd E:\Time_Series_POC
   claude
   ```
   La prima pornire te autentifici în browser. Îți trebuie un cont plătit (Pro, Max etc.).
4. Opțional, instalezi **Git for Windows**: Claude Code îl folosește pentru comenzile de tip Bash. Fără el, folosește PowerShell.
5. **Actualizări:** varianta instalată așa se actualizează singură. Manual, cu `claude update`. Dacă ceva nu merge, `claude doctor` arată diagnosticul.

Nu e obligatoriu: poți lucra în continuare doar cu extensia din VS Code, cum ai făcut până acum.

## 8. Exercițiu de familiarizare (15 minute)

1. Deschide proiectul și terminalul (secțiunea 1).
2. `.venv\Scripts\python.exe echo_poc.py --help`: citește lista de subcomenzi.
3. `.venv\Scripts\python.exe echo_poc.py baselines`: uită-te la tabel: seasonal naive ar trebui să copieze anomalia (ecou ≈ 1), iar mediana pe fază să o ignore (≈ 0).
4. `.venv\Scripts\python.exe echo_poc.py demo`: parcurge cei 3 pași cu Enter și spune cu voce tare ce arată fiecare figură, ca la prezentare.
5. `git status`: dacă apar modificate doar figurile din `figures/demo/`, readu-le la versiunea din git cu `git checkout -- figures/demo`.

Sursă pentru secțiunea 7: [Claude Code, Advanced setup](https://code.claude.com/docs/en/setup.md).
