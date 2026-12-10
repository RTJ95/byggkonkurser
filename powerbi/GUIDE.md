# Bygg dashboarden i Power BI – steg för steg

Den här guiden bygger en rapport med fyra sidor ovanpå `powerbi/byggkonkurser_powerbi.xlsx`.
Räkna med 2–3 timmar första gången. Spara ofta (Ctrl + S) som `powerbi/byggkonkurser.pbix`.

---

## Steg 0 – Exportera datan

I terminalen, i mappen `byggkonkurser`:

```
pip install -r requirements.txt
python src/export_powerbi.py
```

Det skapar **`powerbi/byggkonkurser_powerbi.xlsx`** med en flik per tabell (11 flikar). CSV-filerna i `powerbi/data/` skapas också, men dem behöver du inte.

---

## Steg 1 – Importera alla tabeller på en gång

1. Öppna Power BI Desktop med en tom rapport.
2. **Hämta data → Excel-arbetsbok** (Get data → Excel workbook).
3. Välj `C:\Users\Robin\Desktop\byggkonkurser\powerbi\byggkonkurser_powerbi.xlsx`.
4. I **Navigatören**: bocka i **alla 11 flikarna** → **Transformera data** (inte "Läs in").

Excel-filen har redan rätt datatyper: datum är datum, decimaltal är tal och koder som `0114` är text. Du behöver alltså inte ändra decimaltecken.

---

## Steg 2 – Kontrollera datatyperna i Power Query

Klicka igenom tabellerna och titta på ikonen till vänster om varje kolumnnamn:

| Tabell | Kolumner som ska vara **Text** (ikonen ABC) |
|---|---|
| dim_region | `region_code`, `county_code` |
| dim_size_class | `size_class_code` |
| fact_bankruptcies | `region_code`, `size_class_code` |
| fact_housing_starts | `region_code` |
| dim_date | `year_month` (Power BI tror ibland att "2009-01" är ett datum) |

Om någon av dem visar `123` (heltal): klicka på ikonen → **Text** → **Ersätt aktuell** (Replace current). Kolla att `0114` står med nollan först.

Kolumnen `dim_date[date]` och alla kolumner som slutar på `_date` ska vara **Datum** (ikonen med en kalender), **inte Datum/tid**. Annars går det inte att markera `dim_date` som datumtabell i steg 3. Ändra med ikonen → **Datum** → **Ersätt aktuell**.

**Stäng och verkställ** (Close & Apply).

---

## Steg 3 – Datamodellen

### Markera datumtabellen
1. Gå till **Tabellvy** (Table view) → välj `dim_date`.
2. **Tabellverktyg → Markera som datumtabell** (Mark as date table) → välj kolumnen `date`.

### Relationer
Gå till **Modellvy** (Model view). Dra från kolumnen i dimensionen till kolumnen i faktatabellen. Alla är **en-till-många (1:\*)** med filter i **en riktning**.

| Från (1) | Till (\*) |
|---|---|
| `dim_date[date]` | `fact_bankruptcies[month_date]` |
| `dim_date[date]` | `fact_housing_starts[quarter_date]` |
| `dim_date[date]` | `fact_construction_monthly[month_date]` |
| `dim_date[date]` | `fact_construction_quarterly[quarter_date]` |
| `dim_region[region_code]` | `fact_bankruptcies[region_code]` |
| `dim_region[region_code]` | `fact_housing_starts[region_code]` |
| `dim_legal_form[legal_form_code]` | `fact_bankruptcies[legal_form_code]` |
| `dim_size_class[size_class_code]` | `fact_bankruptcies[size_class_code]` |
| `dim_house_type[house_type_code]` | `fact_housing_starts[house_type_code]` |

`analysis_lead_lag` och `analysis_counties` ska **inte** ha några relationer. De är färdiga resultat från SQL.

Power BI kan skapa några relationer automatiskt. Kontrollera att de stämmer med tabellen och ta bort eventuella extra.

### Sortering
I **Tabellvy**: markera kolumnen → **Kolumnverktyg → Sortera efter kolumn** (Sort by column).

| Kolumn | Sortera efter |
|---|---|
| `dim_date[month_name]` | `month_number` |
| `dim_date[year_month]` | `year_month_sort` |
| `dim_size_class[size_group]` | `size_group_sort` |
| `dim_size_class[size_class_name]` | `sort_order` |

---

## Steg 4 – Mått (DAX)

1. **Start → Ange data** (Enter data) → döp tabellen till `_Mått` → **Läs in**.
2. Högerklicka på `_Mått` → **Nytt mått**. Klistra in ett mått i taget från `powerbi/measures.dax`.
3. Ge varje mått rätt format i **Måttverktyg** (står i kommentaren ovanför varje mått).
4. Ta bort kolumnen `Kolumn1` i `_Mått` när måtten finns på plats. Då hamnar tabellen överst med en kalkylatorikon.

### Kontrollera måtten
Lägg ett **Kort** (Card) per mått utan filter. Så här ska det se ut med data t.o.m. oktober 2026:

| Mått | Förväntat värde |
|---|---|
| Byggkonkurser 12 mån | 1 902 |
| Byggkonkurser 12 mån fg år | 1 994 |
| Förändring 12 mån % | −4,6 % |
| Andel av alla konkurser % | 18,2 % |
| Styrränta | 1,75 |
| Påbörjade bostäder 12 mån | 26 935 |
| Påbörjade bostäder förändring % | −3,9 % |
| Andel aktiebolag % | 91,1 % (senaste 12 mån) |

Står det fel värden: kontrollera datatyperna i steg 2 och relationerna i steg 3.

**Visar kortet "2t" i stället för 1 902?** I kortvisualiseringen: **Formatera visuellt objekt → Bildtext → Tillämpa inställningar på** → byt **Alla** mot det enskilda måttet → **Värde → Visningsenheter: Ingen**. Inställningen syns bara när ett enskilt mått är valt.

---

## Steg 5 – Rapportsidorna

Tips från *Storytelling with Data*: låt **rubriken säga slutsatsen**, använd **en accentfärg** för det viktiga och grått för resten, och ta bort stödlinjer och ramar som inte behövs.

### Sida 1 – Översikt
**Rubrik:** "Byggkonkurserna ligger kvar på rekordnivå" · underrubrik: måttet `Datum text` i ett kort.

- **Kort** i en rad: `Byggkonkurser 12 mån`, `Förändring 12 mån %`, `Andel av alla konkurser %`, `Styrränta`, `Byggkostnader förändring %`, `Barometer bygg`, `Påbörjade bostäder 12 mån`.
- **Linjediagram**: X = `dim_date[year_month]`, Y = `Byggkonkurser 12 mån`. Lägg till en konstant linje (Analys-panelen) eller en textruta vid 2022 om räntehöjningarna.
- **Utsnitt** (Slicer): `dim_region[county_name]`. Korten och linjen för byggkonkurser följer länet. Ränta, barometer och andel av alla konkurser är nationella.

### Sida 2 – Drivkrafter
**Rubrik:** "Räntehöjningar och fallande bostadsbyggande syns i konkurserna efter ungefär ett halvår"

- **Linjediagram** med sekundär Y-axel: X = `dim_date[year_month]`, Y = `fact_construction_monthly[rolling_12m_bankruptcies]` (summa), sekundär Y = `fact_construction_monthly[avg_policy_rate]` (medelvärde).
- **Linjediagram** per kvartal: X = `dim_date[year_quarter]`, Y = `fact_construction_quarterly[rolling_4q_bankruptcies]`, sekundär Y = `fact_construction_quarterly[rolling_4q_housing_starts]`.
- **Grupperat stapeldiagram** från `analysis_lead_lag`: X = `lag_months`, Y = `corr_housing_starts_change` och `corr_policy_rate_change` (välj **Summa** eller **Don't summarize**). Textruta: "Korrelation mellan förändringar. Inte bevis för orsak, men ett tydligt mönster."

### Sida 3 – Geografi
**Rubrik:** "Stockholms län står för 40 % av byggkonkurserna – men ökningen var störst i Södermanland"

- **Fylld karta** (Filled map): Plats = `dim_region[county_name]`, Färgmättnad = `Byggkonkurser 12 mån`. Sätt `county_name` till datakategori **Delstat eller provins** (State or Province) i Kolumnverktyg.
  - Om kartan är grå/avstängd: **Arkiv → Alternativ → Säkerhet → Kart- och fyllda kartvisualiseringar** ska vara påslaget. Går det inte, använd ett liggande stapeldiagram i stället.
- **Liggande stapeldiagram** från `analysis_counties`: Y = `county`, X = `change_pct`. Sortera fallande.
- **Matris**: Rader = `dim_region[region_name]`, Värden = `Byggkonkurser 12 mån`, `Byggkonkurser 12 mån fg år`, `Förändring 12 mån %`, `Påbörjade bostäder 12 mån`, `Konkurser per 1 000 påbörjade bostäder`. Utsnitt på `dim_region[county_name]` med Stockholms län förvalt. Markera Nacka med villkorsstyrd formatering om du vill.

### Sida 4 – Vem går i konkurs?
**Rubrik:** "Nio av tio byggföretag som går i konkurs är aktiebolag"

- **100 % staplat stapeldiagram**: X = `dim_date[year]`, Förklaring = `dim_size_class[size_group]`, Y = `Byggkonkurser`.
- **Textruta** vid 2021: "Andelen utan anställda hoppar 2021 i alla branscher – troligen ändrad räknemetod hos Tillväxtanalys, inte en verklig förändring."
- **Linjediagram**: X = `dim_date[year]`, Y = `Andel aktiebolag %`.
- **Stapeldiagram**: X = `dim_date[year]`, Y = `Byggkonkurser`, filter på visualiseringen: `dim_size_class[size_group]` = "20+ anställda". Rubrik: "Fler större byggföretag gick omkull 2023–2024".

---

## Steg 6 – Uppdatera med ny data

När Tillväxtanalys och SCB publicerat nya månader:

```
python src/fetch_data.py
python src/load_db.py
python src/export_powerbi.py
```

Öppna sedan `byggkonkurser.pbix` → **Start → Uppdatera** (Refresh).

---

## Steg 7 – Till GitHub och CV

- Ta en skärmbild av varje sida (Windows + Shift + S) och spara i `powerbi/screenshots/`.
- Lägg in bilderna i README.md så att den som besöker GitHub ser dashboarden direkt.
