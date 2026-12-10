# Design "Byggplats" – så lägger du in den i Power BI

Mörkblå rubrikrad, orange som enda accentfärg (byggarbetsplatsens varningsorange), vita paneler på varmgrå botten. Allt viktigt är orange, resten är grått eller blått – precis som i *Storytelling with Data*.

Förhandsvisning med din riktiga data: `forhandsvisning_sida1.png` och `forhandsvisning_sida2.png`.

| Färg | Hex | Används till |
|---|---|---|
| Mörkblå | `#14213D` | rubrikrad |
| Orange | `#F26B1D` | byggkonkurser, det viktigaste i varje diagram |
| Blå | `#3A6EA5` | jämförelser (ränta, bostäder) |
| Grå | `#A7B1BC` | allt annat |
| Text | `#1F2933` / `#616E7C` | rubriker / förklaringar |

---

## 1. Läs in temat (1 minut)

**Design → Teman → Importera tema** (i vissa versioner **Visa → Teman → Bläddra efter teman**) → välj `byggkonkurser_theme.json`.

Temat ger alla visualiseringar genomskinlig bakgrund, inga ramar, prickade stödlinjer och rätt färgordning. Då syns de vita panelerna i bakgrundsbilden igenom.

## 2. Lägg in bakgrundsbilden (per sida)

1. Klicka på en tom yta på sidan → **Formatera sida** (penseln).
2. **Arbetsytans bakgrund** (Canvas background) → **Bild** → välj `bakgrund_sida1.png` (sida 2 → `bakgrund_sida2.png` osv.).
3. **Bildanpassning** (Image fit): **Anpassa** (Fit). **Genomskinlighet: 0 %** (standard är ofta 100 % – då syns inte bilden).
4. Kontrollera att **Sidstorlek** (Canvas settings) är **16:9** (1280 × 720).

## 3. Placera visualiseringarna exakt

Markera en visualisering → **Formatera → Allmänt → Egenskaper → Storlek** och **Position**. Skriv in värdena nedan (i pixlar).

Stäng av **Bakgrund** på visualiseringen om den syns (temat gör det oftast åt dig).

### Gemensamt på alla sidor

| Element | Hur | X | Y | Bredd | Höjd |
|---|---|---|---|---|---|
| Sidans rubrik | **Infoga → Textruta**. Segoe UI Semibold 20, vit | 68 | 6 | 720 | 34 |
| Underrubrik | **Kort** med måttet `Datum text`. Värde 10 pt, färg `#C3CCDA`, etikett av | 68 | 36 | 420 | 24 |
| Sidnavigator | **Infoga → Knappar → Navigator → Sidnavigator** | 816 | 16 | 440 | 32 |
| Källrad | Textruta, 8 pt, färg `#616E7C`: *Källa: Tillväxtanalys, SCB, Riksbanken, Konjunkturinstitutet · Byggkonkurser = SNI 41–43* | 24 | 692 | 900 | 22 |

**Sidnavigatorn:** Format → **Form**: Rundad rektangel, rundning 16. **Stil → Tillstånd: Standard**: fyllning av, kantlinje `#3B4A6B`, text vit. **Tillstånd: Markerad**: fyllning `#F26B1D`, text vit, fet.

---

### Sida 1 – Översikt
*Rubrik: "Byggkonkurserna ligger kvar på rekordnivå"*

**De fem korten (vilka och var):**

| # | Kort – fält | Referensetikett (valfritt) | X | Y | B | H |
|---|---|---|---|---|---|---|
| 1 | `Byggkonkurser 12 mån` + **Trend chart** på | `Förändring 12 mån %` | 40 | 82 | 216 | 92 |
| 2 | `Andel av alla konkurser %` | – | 288 | 82 | 216 | 92 |
| 3 | `Påbörjade bostäder 12 mån` | `Påbörjade bostäder förändring %` | 536 | 82 | 216 | 92 |
| 4 | `Styrränta` | – | 784 | 82 | 216 | 92 |
| 5 | `Barometer bygg` | – | 1032 | 82 | 220 | 92 |

Kortinställningar: **Bildtext → Värde** 24 pt Semibold. **Etikett** 9 pt grå `#616E7C`, placerad **ovanför** värdet. Visningsenheter **Ingen** (välj måttet under *Tillämpa inställningar på* först). X börjar 16 px in i panelen så att den orange linjen syns till vänster.

**Diagrammen:**

| Visualisering | Fält | X | Y | B | H |
|---|---|---|---|---|---|
| Linjediagram | X: `dim_date[year_month]` · Y: `Byggkonkurser 12 mån` · Titel: *Byggkonkurser, rullande 12 månader* · linje orange 3 px | 32 | 196 | 832 | 480 |
| Utsnitt | `dim_region[county_name]` · Stil: **Listruta** (Dropdown) · rubrik "Län" | 900 | 200 | 340 | 64 |
| Liggande stapeldiagram | Y: `dim_region[county_name]` · X: `Byggkonkurser 12 mån` · sortera fallande · dataetiketter på · alla staplar grå `#A7B1BC`, Stockholms län orange | 900 | 272 | 340 | 404 |

Tips: lägg till en **skuggad yta** för 2022–2023 i linjediagrammet via **Analys → X-axelns konstanta linje** ×2 med *Skugga område*, eller en textruta "Räntehöjningar 2022–2023".

---

### Sida 2 – Drivkrafter
*Rubrik: "Räntan och bostadsbyggandet slår igenom efter ett halvår"*

| Visualisering | Fält | X | Y | B | H |
|---|---|---|---|---|---|
| Linjediagram | X: `dim_date[year_month]` · Y: `fact_construction_monthly[rolling_12m_bankruptcies]` (orange) · Sekundär Y: `fact_construction_monthly[avg_policy_rate]` (blå) | 32 | 88 | 594 | 280 |
| Linjediagram | X: `dim_date[year_quarter]` · Y: `fact_construction_quarterly[rolling_4q_bankruptcies]` (orange) · Sekundär Y: `rolling_4q_housing_starts` (blå) | 654 | 88 | 594 | 280 |
| Grupperat stapeldiagram | Från `analysis_lead_lag`: X: `lag_months` · Y: `corr_policy_rate_change` (orange) och `corr_housing_starts_change` (blå) · välj **Summera inte** | 32 | 396 | 784 | 280 |
| Textruta "Slutsatser" | se texten nedan | 852 | 400 | 392 | 272 |

**Slutsatser (textruta):**
> **Räntan** – Höjd styrränta följs av fler byggkonkurser efter ca 6–12 månader (r = 0,64).
> **Bostäderna** – När bostadsbyggandet faller ökar konkurserna ca ett halvår senare (r = −0,56).
> **Barometern** – Företagens framtidstro fungerade inte som tidig varningssignal.
> *Korrelation är inte orsak – men mönstret är tydligt.*

Rubrikord i orange `#F26B1D`, brödtext `#1F2933`.

---

### Sida 3 – Geografi
*Rubrik: "Stockholm störst – Södermanland ökade mest"*

| Visualisering | Fält | X | Y | B | H |
|---|---|---|---|---|---|
| Fylld karta | Plats: `dim_region[county_name]` (datakategori *Delstat eller provins*) · Färgmättnad: `Byggkonkurser 12 mån` (vit → orange) | 32 | 88 | 464 | 588 |
| Liggande stapeldiagram | Från `analysis_counties`: Y: `county` · X: `change_pct` · sortera fallande · Södermanlands län orange, övriga grå | 524 | 88 | 324 | 588 |
| Utsnitt | `dim_region[county_name]` · Listruta · förval Stockholms län | 884 | 92 | 356 | 64 |
| Matris | Rader: `dim_region[region_name]` · Värden: `Byggkonkurser 12 mån`, `Förändring 12 mån %`, `Konkurser per 1 000 påbörjade bostäder` | 884 | 164 | 356 | 512 |

Matrisen: Stil **Minimal**, rutnät av, rubrikrad fet. Villkorsstyrd formatering på *Förändring 12 mån %*: teckenfärg orange när > 0.

---

### Sida 4 – Vem går i konkurs?
*Rubrik: "Nio av tio byggföretag som går i konkurs är aktiebolag"*

| Visualisering | Fält | X | Y | B | H |
|---|---|---|---|---|---|
| 100 % staplat stapeldiagram | X: `dim_date[year]` · Förklaring: `dim_size_class[size_group]` · Y: `Byggkonkurser` · färger: grå skala, "20+ anställda" orange | 32 | 88 | 744 | 372 |
| Linjediagram | X: `dim_date[year]` · Y: `Andel aktiebolag %` (orange) | 804 | 88 | 444 | 372 |
| Stapeldiagram | X: `dim_date[year]` · Y: `Byggkonkurser` · visualiseringsfilter: `size_group` = "20+ anställda" · titel *Byggföretag med 20+ anställda som gått i konkurs* | 32 | 488 | 744 | 188 |
| Textruta "Om 2021" | se texten nedan | 828 | 496 | 412 | 172 |

**Om 2021 (textruta):**
> **Varför hoppar staplarna 2021?**
> Andelen konkurser i företag utan anställda ökar från ca 40 % till 65 % – samma år i alla branscher. Det tyder på att Tillväxtanalys ändrade hur anställda räknas, inte på en verklig förändring.

---

## 4. Finputs som gör stor skillnad

- **Stäng av** visualiseringsrubriker där textrutan redan säger samma sak.
- **Ta bort** Y-axelns titel ("Summa av …") – den står redan i diagramrubriken.
- **Datapunkter**: markera senaste värdet (Format → Markörer → bara för sista punkten) om du vill.
- **Visa → Rutnät + Fäst mot rutnät** av när du skriver in exakta positioner, annars hoppar objekten.
- **Visa → Synlighetsnivå** (Selection pane) för att hålla ordning på lager och namnge visualiseringar.
