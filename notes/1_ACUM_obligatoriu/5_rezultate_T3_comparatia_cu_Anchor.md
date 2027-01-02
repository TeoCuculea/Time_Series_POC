# Rezultatele T3: comparația cu protocolul „Anchor”

Actualizat pe 28 dec. 2026. Cifrele au fost verificate independent din fișierele CSV per fereastră (`results/anchor/anchor/*.csv`) și se potrivesc cu raportul lui Claude Code (`docs/ANCHOR.md`).

## Ce s-a făcut

Am repetat experimentul din lucrarea „Anchor to Corrupted Context”, ca să ne putem compara cu ea:
- **date:** 4 seturi standard (ETTh1, electricity, traffic, exchange-rate), câte 100 de momente de prognoză pe fiecare;
- **ferestre:** context de 336 de ore, prognoză pe 96 de ore;
- **modele:** cele 7;
- **3 tipuri de defect** pus în context:
  - **salt de nivel:** ultimele 67 de ore (cam 3 zile) mutate cu +3σ, până la capătul contextului;
  - **vârfuri:** 17 puncte izolate, de ±8σ;
  - **burst:** clopotul nostru de 12 ore, la 1σ, 3σ și 5σ;
- **3 remedii:** `sanitize` (cel din „Anchor”), `nan_mask` și `seasonal_med3`, fiecare cu **două detectoare**:
  - **oracol:** știe exact unde e defectul;
  - **MAD:** detectorul simplu și realist.

Rularea a durat 46 de minute. Verificările automate au trecut toate (386 din 386).

## Cum citești cifrele

- **Degradare = eroarea cu defect ÷ eroarea fără defect.** 1 înseamnă că defectul nu strică nimic, 7,2 că eroarea e de 7,2 ori mai mare.
- **Recovery** = ce parte din eroarea adăugată de defect dispare după remediu.
  - **Exemplu:** fără defect, prognoza greșește în medie cu 10. Cu salt, greșește cu 72, deci degradarea e 7,2, iar defectul a adăugat 62. Un recovery de 0,70 elimină 70% din cei 62, adică 43. Rămâne o eroare de 29, de 2,9 ori cea normală.
  - Așadar un recovery bun poate lăsa totuși o eroare mare, dacă degradarea era uriașă.
- **„n/a”:** defectul aproape nu strică nimic (degradare sub 1,1), deci n-avem ce repara și raportul nu are sens.
- **Prețul detecției = recovery cu oracol − recovery cu MAD.** Arată cât pierzi pentru că detectorul nu e perfect.

## Ce am aflat

### 1. Saltul de nivel strică cel mai tare (degradare 5,0–7,5×)

Saltul ține până la ultima oră a contextului, așa că modelul crede că acesta e noul nivel și prezice toate cele 96 de ore cu aproximativ 3σ prea sus. Eroarea normală e mult sub σ, deci un decalaj de 3σ înseamnă o eroare de câteva ori mai mare. „Anchor” raportează pentru 3σ o degradare de 4,6–5,9×; noi obținem 5,0–7,5×. E același fenomen, dar pe alte seturi și cu alte modele.

- **Cu oracol:** `nan_mask` repară 0,84–0,97 la modelele care înțeleg NaN nativ (Bolt, Chronos-2, TiRex, T5). La Moirai strică: −0,14.
- **Cu MAD:** repară aproape nimic (0,00–0,20), pentru că detectorul găsește doar 5–18% din punctele mutate.
- **Comparația cu Anchor nu e directă:** ei au în plus o corecție de nivel, pe care noi n-o avem.

### 2. Vârfurile strică puțin, iar detectorul strică și el ceva

Degradarea e de 1,04–1,40×. Detectorul găsește aproape toate vârfurile (recall ≈ 100%), dar marchează și puncte normale:
- **precizia** (din punctele marcate, câte erau cu adevărat stricate) e 56% pe traffic și 93% pe ETTh1;
- remediul „repară” și punctele bune, deci prețul detecției e 0,18–0,65.

### 3. Burst: media ascunde efectul, iar acesta e argumentul principal față de „Anchor”

Pe tot orizontul de 96 de ore, burst-ul pare mic. La orele în care reapare (fereastra de fază), eroarea e mult mai mare, la toate modelele și amplitudinile:

| Model | Burst 5σ: tot orizontul → orele de fază |
|---|---|
| Moirai | 1,37 → 2,51 |
| Chronos-2 | 1,31 → 2,27 |
| Bolt small | 1,48 → 2,22 |
| Bolt base | 1,42 → 2,14 |
| TimesFM | 1,15 → 1,51 |
| TiRex | 1,08 → 1,25 |
| T5 | 1,07 → 1,21 |

Pe ETTh1, raportat pe tot orizontul, niciun burst nu trece de 1,1. Cine se uită doar la medie, ca „Anchor”, ar spune că burst-ul nu contează. La orele lui, eroarea crește însă de până la 2,5 ori.

- **Cu oracol:** `seasonal_med3` repară 0,91–1,00 la burst 3σ.
- **Cu MAD:** −0,31 până la 0,24, pentru că detectorul ratează clopotul (recall 11–27% la 3σ).

### 4. Detecția e veriga slabă, nu remediul

Cu oracol, remediile merg bine. Cu detectorul realist, aproape nu mai merg. Detectorul simplu are două probleme:
- **ratează defectele lungi și line:** burst și salt;
- **marchează puncte bune:** vârfurile pe traffic.

### 5. Ecoul pe seturile standard

Ecoul e mai mic decât pe SMARD (0,04–0,32 în medie), dar ordinea modelelor e asemănătoare: Moirai copiază cel mai mult, TiRex și T5 cel mai puțin la anomalii mari.

**Întrebare deschisă:** T5 are ecou 0,06 aici (5σ), față de 0,47 pe SMARD. Testul cu setările SMARD (context 192, orizont 24) dă tot 0,11, deci cauza nu e protocolul. Nu știm încă de ce. O pistă: T5 normalizează împărțind la media contextului, nu ca celelalte modele.

## Fraze pentru prezentare

- *„Pe protocolul din Anchor, burst-ul pare inofensiv în medie, dar la orele în care se repetă eroarea crește de până la 2,5 ori.”*
- *„Cu detecție perfectă, remediul repară aproape tot. Cu un detector simplu, aproape nimic: detectorul fie ratează defectul, fie marchează și puncte bune.”*
- *„Remediul potrivit depinde de defect și de model: mediana pe 3 zile la burst, NaN la salt, dar doar pentru modelele care înțeleg NaN.”*

## Limita saltului de nivel

Am considerat saltul o **eroare de măsurare**, deci viitorul corect rămâne la nivelul vechi. Dacă schimbarea ar fi **reală** (de exemplu, un consumator nou care rămâne), modelul ar face bine să urmeze noul nivel, iar „repararea” ar strica prognoza. Doar din context, cele două cazuri nu se pot deosebi sigur. „Anchor” numește asta „cele două lumi”.

Cum se poate măsura (opțional, după T4): repeți saltul cu viitorul mutat și el cu +3σ (lumea „schimbare reală”) și compari remediile în ambele lumi. Durează cam 10 minute de rulare. Dacă nu e timp, în prezentare spui limita într-o frază.
