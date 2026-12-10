# Byggkonkurser – instruktioner för Claude Code

BI-portföljprojekt av Robin Johansson: konkurser i svenska byggbranschen (SNI 41–43) 2009–idag och hur de hänger ihop med styrränta, byggkostnader, bostadsbyggande och Konjunkturinstitutets barometer.

## Struktur
- `src/fetch_data.py` – hämtar 7 dataset från Tillväxtanalys, SCB (PxWebApi v2), Riksbanken och Konjunkturinstitutet → `data/raw/*.csv`
- `src/load_db.py` – bygger `byggkonkurser.db` (SQLite) från `sql/01_schema.sql` + `sql/02_views.sql` och stämmer av kommundata mot branschtotaler
- `src/run_analysis.py` – kör frågorna Q1–Q12 i `sql/03_analysis.sql` → `output/*.csv`
- `src/export_powerbi.py` – stjärnschema → `powerbi/byggkonkurser_powerbi.xlsx` (en flik per tabell)
- `src/export_web.py` – databasen → `docs/data.js` (`window.BK_DATA`) för webbdashboarden
- `docs/index.html` – webbdashboarden (GitHub Pages, ren HTML/JS + Chart.js från jsDelivr, inget byggsteg). Länsgränser i `docs/sweden_regions.js`
- `powerbi/byggkonkurser.pbip` – Power BI-projektet (PBIR-rapport + TMDL-modell, textfiler)
- `powerbi/design/` – tema, bakgrundsbilder, `DESIGN.md` (layout och färger)
- `powerbi/tools/` – Python-hjälpare för att skriva PBIR-visualiseringar (`pbir_lib.py`)

Kör hela kedjan: `python src/fetch_data.py && python src/load_db.py && python src/run_analysis.py && python src/export_powerbi.py && python src/export_web.py`

## Konventioner
- **SQL och kod skrivs på engelska** (tabeller, kolumner, alias), som i Nackademin-kursen och Northwind.
- **Text som visas i rapporten skrivs på svenska.**
- Datamodell: `dim_*` och `fact_*`, relationer alltid dim → fact, 1:*, enkel filtrering. Aldrig fact ↔ fact.
- Mått ligger i tabellen `_Mått` (TMDL: `powerbi/byggkonkurser.SemanticModel/definition/tables/_Mått.tmdl`, CRLF + tabbar). DAX-variabler får inte heta som DAX-funktioner (t.ex. inte `LastDate`).
- Korrelation är inte orsakssamband – skriv det när resultat presenteras. Storleksklasser före/efter 2021 jämförs med försiktighet (ändrad räknemetod).

## Power BI-rapporten (PBIR)
- **Power BI Desktop måste vara stängt** när filerna ändras – annars skriver Power BI över ändringarna vid nästa sparning.
- Arbetsytan är **1920 × 1080**. `DESIGN.md` anger positioner i ett 1280 × 720-rutnät → multiplicera med 1,5 (görs av `pos()` i `pbir_lib.py`).
- Varje visualisering: `byggkonkurser.Report/definition/pages/<sida>/visuals/<20 hex-tecken>/visual.json`. Nya sidor måste också läggas i `pages/pages.json` (`pageOrder`).
- Bakgrundsbilder registreras i `definition/report.json` → `resourcePackages` → `RegisteredResources` och kopieras till `StaticResources/RegisteredResources/`.
- Kort (`cardVisual`): rollen heter `Data`. Formatobjekt behöver `"selector": {"id": "default"}`. Hela tal: `value.labelDisplayUnits = 1D`. Genomskinligt kort: `fillCustom` med två poster (med och utan selector).
- Referensrad i kort: se `referenceLabel`, `referenceLabelTitle`, `referenceLabelValue` i `pbir_lib.reference_label()`.
- Använd `azureMap` för kartor, inte `map`/`filledMap`.
- Validera mot Microsofts JSON-schema (github.com/microsoft/json-schemas, `fabric/item/report/definition`) innan Robin öppnar filen.
- Läs alltid en befintlig `visual.json` som Power BI själv har sparat när du är osäker på formatet – det är den bästa mallen.

## Färger (tema "Byggplats")
Mörkblå `#14213D` (rubrikrad) · orange `#F26B1D` (det viktigaste) · blå `#3A6EA5` (jämförelser) · grå `#A7B1BC` · text `#1F2933` / `#616E7C`.

## Webbdashboarden
- Inga dubbla y-axlar – visa två mått som separata diagram med samma tidsaxel (se fliken Drivkrafter).
- Färger följer temat; storleksklasser använder den validerade orange skalan `#F0A06C, #E67A36, #C85A17, #8A3210`.
- Varje diagram har en tabellvy (knappen "Visa tabell").
- Testa i webbläsare efter ändringar: alla fyra flikar, länsfiltret och periodknapparna, utan konsolfel.

## Arbetssätt
- Börja med en plan och fråga innan stora ändringar i datamodellen.
- Kontrollera siffror mot källan: med data t.o.m. okt 2026 ska *Byggkonkurser 12 mån* = 1 902 och *Förändring 12 mån %* = −4,6 %.
- Robin lär sig – förklara kort *varför*, inte bara *vad*.
