# Transformer și TSFM: teoria de bază

Fișier de studiu pentru tema „Ecoul anomaliilor în contextul TSFM”. Termenii englezești sunt păstrați, pentru că așa apar în articole.

## 1. Ideea în două fraze

Un **LLM** e un transformer antrenat pe foarte mult text ca să prezică ce urmează. Un **TSFM** (Time Series Foundation Model) face același lucru pe serii de timp: e antrenat pe foarte multe serii ca să prezică continuarea. Îi dai contextul (de exemplu 8 zile de consum orar) și el prognozează următoarele 24 de ore, fără să fie antrenat pe datele tale. Asta înseamnă **zero-shot**, echivalentul unui prompt la LLM.

## 2. Drumul unei serii prin model

```
Context (192 valori: 8 zile × 24 h)
   ↓
1. Scalare           scade media, împarte la σ
   ↓
2. Patch-uri         grupuri de 16 valori → 12 tokeni
   ↓
3. Embedding         fiecare patch devine un vector (câteva sute de numere)
   ↓
4. Straturi transformer × N    atenție + rețea FFN
   ↓
5. Cap de ieșire     cuantile q10 … q90
   ↓
Prognoză (24 h: mediană + interval), adusă înapoi la scara inițială
```

### 2.1 Scalarea (normalizarea)

Seriile au unități foarte diferite (GWh, °C, număr de utilizatori). Modelul le aduce întâi la aceeași scară. Chronos-Bolt face o standardizare:

  x' = (x − medie) / σ

unde media și σ se calculează pe context. La final, prognoza se înmulțește înapoi cu σ și se adună media.

**Legătura cu ecoul:** o anomalie mare umflă σ și schimbă media, deci schimbă felul în care modelul „vede” toată seria. Chronos-2 mai aplică o funcție arcsinh, care comprimă valorile extreme. Asta ar putea explica de ce filtrează anomaliile mari, dar e o **ipoteză**, nu ceva demonstrat în POC.

### 2.2 Patch-urile (tokenii)

La un LLM, un token e un cuvânt sau o bucată de cuvânt. La majoritatea TSFM-urilor, un token e un **patch**, adică un grup de valori consecutive. La Chronos-Bolt și Chronos-2, un patch are 16 valori, deci 192 de valori devin 12 tokeni.

Excepția e **Chronos T5**: transformă fiecare valoare într-un „cuvânt” dintr-un vocabular de 4096 de categorii (cuantizare) și lucrează exact ca un model de limbaj.

**Legătura cu ecoul:** o anomalie scurtă se pierde în interiorul unui patch, iar una lungă îl umple. Ar putea explica de ce anomaliile P/4 sunt filtrate de toate modelele, iar cele P/2 nu. Și asta e o ipoteză.

### 2.3 Embedding-ul

O rețea mică, de obicei un MLP, transformă fiecare patch într-un vector cu câteva sute de numere. Tot aici se adaugă informația de **poziție**: fără ea, modelul n-ar ști care patch e primul și care e ultimul.

## 3. Stratul transformer

Un strat are două părți și se repetă de N ori (de obicei 6–24 de straturi).

### 3.1 Atenția (self-attention)

Fiecare token produce trei vectori:
- **query (Q):** „ce caut eu?”;
- **key (K):** „ce conțin eu, ca etichetă?”;
- **value (V):** „ce informație dau mai departe?”.

Pentru un token, atenția procedează astfel:
1. compară query-ul lui cu key-ul fiecărui token (produs scalar), ceea ce dă un scor de potrivire;
2. împarte scorurile la √d (d = mărimea vectorului), ca să nu devină prea mari;
3. aplică **softmax**, care transformă scorurile în ponderi pozitive cu suma 1;
4. face media ponderată a value-urilor. Rezultatul e noul vector al tokenului.

Formula compactă:

  Attention(Q, K, V) = softmax(Q·Kᵀ / √d) · V

**Exemplu cu cifre.** Un token are scorurile [2, 1, 0] față de trei patch-uri:
- softmax: e² = 7,39; e¹ = 2,72; e⁰ = 1; suma = 11,11;
- ponderile: 0,665; 0,245; 0,090;
- dacă value-urile (simplificat, câte un singur număr) sunt 10, 20 și 30, rezultatul e 0,665·10 + 0,245·20 + 0,090·30 ≈ 14,2.

Tokenul a „ascultat” cel mai mult de primul patch.

**Multi-head attention:** sunt mai multe capete de atenție în paralel, fiecare cu propriile Q, K și V. Fiecare poate învăța alt criteriu: unul se uită la patch-ul vecin, altul la aceeași oră de ieri, altul la nivelul general.

**Legătura cu ecoul:** un cap care a învățat „uită-te la aceeași oră de ieri” copiază tot ce era acolo, inclusiv anomalia. Seamănă cu *induction heads* de la LLM-uri, care copiază tipare repetate din prompt. E ipoteza de mecanism pentru pașii următori. Lucrări înrudite: context parroting (Zhang & Gilpin) și capetele „ascuțite” care copiază (Bao et al.).

### 3.2 Rețeaua FFN (feed-forward)

După atenție, fiecare token trece separat printr-o rețea cu două straturi liniare și o funcție de activare între ele. Atenția amestecă informația între tokeni, iar FFN-ul o prelucrează în interiorul fiecărui token.

### 3.3 Conexiunile reziduale și normalizarea

- **Rezidual:** ieșirea = intrarea + ce a calculat stratul. Așa informația inițială nu se pierde, iar rețelele adânci se antrenează mai ușor.
- **Layer normalization:** aduce numerele din fiecare vector la o scară stabilă între straturi.

## 4. Encoder, decoder și cele trei arhitecturi

- **Doar encoder:** citește tot contextul deodată; fiecare token vede toți ceilalți tokeni. Exemple: Chronos-2, Moirai (originalul).
- **Doar decoder:** fiecare token vede doar tokenii de dinainte (atenție cauzală). Prognoza se face bucată cu bucată, fiecare bucată pe baza celor anterioare, ca la GPT. Exemplu: TimesFM.
- **Encoder–decoder:** encoderul citește contextul, decoderul produce prognoza. Exemple: Chronos-Bolt și Chronos T5, ambele bazate pe arhitectura T5.

## 5. Capul de ieșire și cuantilele

Modelele moderne nu dau o singură valoare, ci **cuantile**:
- **q10:** 10% șanse ca realitatea să fie sub ea;
- **q50 (mediana):** prognoza principală;
- **q90:** 90% șanse ca realitatea să fie sub ea.

Banda q10–q90 e intervalul umbrit din figuri, cu 80% acoperire teoretică.

Se antrenează cu **quantile loss (pinball loss)**. Pentru cuantila q, realitatea y și prognoza ŷ:

  L_q(y, ŷ) = q · (y − ŷ)       dacă y ≥ ŷ
  L_q(y, ŷ) = (1 − q) · (ŷ − y)  dacă y < ŷ

Exemplu pentru q = 0,9 și prognoza 100:
- realitatea 110 (prognoza prea mică): pierderea e 0,9 · 10 = 9, adică mare;
- realitatea 90 (prognoza prea mare): pierderea e 0,1 · 10 = 1, adică mică.

Așa q90 învață să stea sus, în partea de sus a distribuției.

Excepție: **Chronos T5** se antrenează cu cross-entropy pe „cuvinte”, ca un LLM, iar cuantilele vin din 20 de eșantioane. De aceea dă rezultate ușor diferite la fiecare rulare.

## 6. Preantrenarea și zero-shot

Toate greutățile se învață o singură dată, pe milioane de serii: reale (energie, trafic, vreme, vânzări) și sintetice (generate artificial). După aceea modelul se folosește **zero-shot**, fără antrenare pe datele tale.

Riscul e **scurgerea datelor de test**: dacă seturile de test au fost în datele de preantrenare, scorurile sunt prea optimiste. Asta e motivația pentru datele SMARD din 2026 și pentru TS-Arena.

## 7. Cele 7 modele din POC

| Model | Arhitectură | Token | Ieșire | Particularitate |
|---|---|---|---|---|
| Chronos-Bolt small / base | encoder–decoder (T5) | patch de 16 | cuantile, toate 24 h deodată | scalare medie/σ |
| Chronos T5 small | encoder–decoder (T5) | valoare → „cuvânt” (4096) | eșantioane → cuantile | stocastic, cel mai aproape de un LLM |
| Chronos-2 | doar encoder | patch de 16 | cuantile | group attention, arcsinh pe valori |
| TimesFM 2.5 | doar decoder | patch | cuantile | NaN completat intern prin linie dreaptă |
| Moirai 2.0 small | transformer pe patch-uri | patch | cuantile | NaN completat cu media în bibliotecă |
| TiRex | xLSTM (recurent, fără atenție) | pas cu pas | cuantile | memorie comprimată; cel mai mic ecou |

## 8. Ipoteze despre ecou, de verificat

1. **Atenția la aceeași fază** copiază anomalia. Test: să vezi ce capete se uită la patch-ul de acum 24 h.
2. **Mărimea patch-ului:** anomaliile mai scurte decât un patch sunt netezite. Test: anomalia mutată peste granițele patch-urilor (deja făcut: nu e artefact de patch) și variații de durată.
3. **Scalarea:** anomaliile mari umflă σ, iar arcsinh-ul de la Chronos-2 le comprimă.
4. **TiRex, fără atenție, are cel mai mic ecou.** Se potrivește cu ipoteza 1, dar un singur model nu e dovadă.

## 9. Glosar scurt

- **Token:** unitatea pe care o citește modelul (cuvânt la LLM, patch la TSFM).
- **Embedding:** vectorul care reprezintă un token.
- **Atenție:** mecanismul prin care fiecare token ia informație de la ceilalți, ponderat după potrivire.
- **Cap de atenție (head):** o atenție independentă; sunt mai multe în paralel.
- **FFN:** rețeaua mică aplicată fiecărui token după atenție.
- **Rezidual:** ieșirea = intrarea + modificarea.
- **Cuantilă:** valoarea sub care cade realitatea cu o anumită probabilitate.
- **Zero-shot:** folosire fără antrenare pe datele tale.
- **Context parroting:** copierea din context a continuării celui mai asemănător segment.

## 10. De citit, în ordine

1. „The Illustrated Transformer”, Jay Alammar (blog cu desene, cel mai ușor început).
2. Articolul Chronos (Ansari et al., 2024): cum devine un LLM model de serii de timp.
3. „Attention Is All You Need” (Vaswani et al., 2017): articolul original, după primele două.
4. Zhang & Gilpin, „Context parroting” (ICLR 2026): mecanismul de copiere la TSFM.
