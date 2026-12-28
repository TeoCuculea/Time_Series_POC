# Citește întâi: pregătirea pentru 13 ianuarie 2027

Prezentarea e **miercuri, 13 ianuarie, la 19:15, pe Discord**. Trebuie să ai pregătite:
1. **un document de sub o pagină, scris de tine**: ce face proiectul, rezultatele și contribuțiile;
2. **o prezentare** asemănătoare cu cea din decembrie, dar **mult mai simplă și la obiect**.

## Cum e organizat folderul `notes/`

```
notes/
├── 1_ACUM_obligatoriu/        ← citește în ordinea numerelor
│   ├── 1_CITESTE_INTAI.md                     (acest fișier)
│   ├── 2_povestea_proiectului_si_termenii.md  ← cel mai important
│   ├── 3_lucrari_aplicabilitate_prezentare.md
│   ├── 4_mesaje_pentru_Claude_Code.md         ← când dai sarcini
│   └── 5_rezultate_T3_comparatia_cu_Anchor.md ← rezultatele T3
├── 2_pentru_intelegere/       ← când ai timp liber (1–3 ian.)
│   ├── teorie_transformer_TSFM.md
│   └── analiza_completa_a_lucrarilor.md
└── 3_arhiva_decembrie/        ← doar la nevoie (material vechi)
    ├── prezentarea_v4.pptx și textul ei
    ├── glosar, întrebări, conspect etc.
    └── planul vechi din 24 decembrie
```

**Dacă ai timp pentru un singur fișier, citește `2_povestea_proiectului_si_termenii.md`.**

Unde materialul din arhivă (decembrie) contrazice folderul `1_ACUM_obligatoriu`, are dreptate `1_ACUM_obligatoriu`.

## Ce conține fiecare fișier obligatoriu

| Fișier | Ce găsești |
|---|---|
| `2_povestea_proiectului_si_termenii.md` | povestea proiectului (de la POC la T1–T5), toți termenii explicați simplu (MAE, CRPS, GIFT-Eval, oracol, recall), concluziile și schița prezentării |
| `3_lucrari_aplicabilitate_prezentare.md` | lucrările de citit, cu linkuri; răspunsul la „anomaliile sunt rare” (sărbătorile); legătura cu Zhu et al.; ce intră în prezentare |
| `4_mesaje_pentru_Claude_Code.md` | mesajele T3, T4, T3b și T5, gata de copiat; T3 e gata (28 dec.), **următorul e T4** |
| `5_rezultate_T3_comparatia_cu_Anchor.md` | rezultatele comparației cu Anchor, pe înțeles |

## Calendarul

| Zi | Tu | Claude Code |
|---|---|---|
| 28–30 dec. (lucrezi) | seara: fișierele 2 și 3 de mai sus | **T3** (oracol + rularea completă): **gata (28 dec.)**; urmează **T4** |
| 31 dec. | citești fișierul 5 (rezultatele T3, deja verificate) | **T4** (monitorizarea) |
| 1–2 ian. | liber, sau `2_pentru_intelegere/` | T4 continuă; verificăm T4 |
| 3 ian. | alegi cele 3 concluzii principale | **T3b** (sărbătorile), dacă e timp |
| 4–5 ian. | **scrii documentul de o pagină** (tu) | **T5** (figurile) |
| 6 ian. | îmi trimiți documentul și îl corectăm | **se îngheață codul** |
| 7–9 ian. | faci prezentarea: 6 slide-uri | — |
| 10–12 ian. | 2–3 repetiții, cu cronometru | — |
| 13 ian. | 19:15, pe Discord | — |

Dacă ceva întârzie: renunți întâi la T3b, apoi la scorul AUC-PR din T4. T3 (comparația cu „Anchor”) rămâne obligatoriu.

## Documentul de o pagină: schelet

1. **Problema** (3 rânduri): un model de prognoză preantrenat repetă a doua zi o anomalie de ieri.
2. **Ce măsor** (4–5 rânduri): eroarea standard (MAE, CRPS) și ecoul, care arată unde și de ce crește eroarea. Date reale SMARD 2026 plus seturile standard din lucrarea „Anchor”.
3. **Trei rezultate, fiecare cu o cifră:**
   - ecoul explică degradarea (ρ = 1,00 pe 7 modele);
   - la orele anomaliei, eroarea e mult mai mare decât arată media (cifrele din T3);
   - costul remediului depinde de model, iar mediana pe 3 zile e ieftină peste tot.
4. **Contribuțiile, față de lucrările existente:** o măsură locală, aliniată la fază; anomalia unică față de tipar; prețul remediului și al detecției; legătura cu eșecul detecției prin prognoză (T4).
5. **Limitele și pașii următori** (2 rânduri): mecanismul (atenția) și TS-Arena.

## Prezentarea: schelet de 6 slide-uri

1. Problema (o figură).
2. Ce măsor: MAE, CRPS și ecoul, într-o frază.
3. Concluzia 1: ecoul explică eroarea.
4. Concluzia 2: media ascunde efectul local (comparația cu Anchor).
5. Concluzia 3: remediul și prețul lui; prețul detecției.
6. Aplicabilitatea (sărbători, monitorizare, Zhu et al.) și pașii următori.
