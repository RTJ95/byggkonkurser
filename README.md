# Byggkonkurser – varför går byggföretag i konkurs?

BI-projekt som analyserar konkurser i den svenska byggbranschen (SNI 41–43) från 2009 och framåt, och hur de hänger ihop med **styrräntan**, **byggkostnaderna**, **bostadsbyggandet** och **företagens framtidstro**.

Projektet kombinerar ekonomi (kreditrisk, räntor, kostnadsindex) med branschkunskap från byggsektorn. Kedjan går hela vägen från öppna API:er via Python och SQL till en Power BI-rapport i fyra sidor.

**🔗 Interaktiv dashboard: [rtj95.github.io/byggkonkurser](https://rtj95.github.io/byggkonkurser/)** – filtrera per län och tidsperiod direkt i webbläsaren.

## Viktigaste resultaten

- **Byggkonkurserna nådde rekordnivå** – 2 100 de senaste 12 månaderna i juli 2024, dubbelt så många som 2009. Nivån ligger fortfarande kvar högt (1 902 t.o.m. oktober 2026).
- **Räntan och bostadsbyggandet slår igenom efter ungefär ett halvår.** En höjd styrränta följs av fler byggkonkurser efter 6–12 månader (r = 0,64), och när påbörjade bostäder minskar ökar konkurserna ca sex månader senare (r = −0,56).
- **Konjunkturinstitutets barometer fungerade inte som tidig varningssignal** i den här perioden.
- **Stockholms län står för ca 40 % av byggkonkurserna**, men ökningen under krisen var störst i Södermanland (+95 %).
- **Nio av tio byggföretag som går i konkurs är aktiebolag**, och fler större företag (20+ anställda) gick omkull 2023–2024.

*Korrelation är inte orsakssamband – sambanden bygger i stort sett på en räntecykel (2022–2024).*

## Dashboard (Power BI)

| Översikt | Drivkrafter |
|---|---|
| ![Översikt](powerbi/screenshots/sida1_oversikt.png) | ![Drivkrafter](powerbi/screenshots/sida2_drivkrafter.png) |
| **Geografi** | **Vem går i konkurs?** |
| ![Geografi](powerbi/screenshots/sida3_geografi.png) | ![Vem går i konkurs](powerbi/screenshots/sida4_vem.png) |

Rapporten är sparad som **Power BI-projekt (`.pbip`)**: rapporten som PBIR-JSON och datamodellen som TMDL. Det gör den versionshanterbar i Git, och visualiseringarna kan skapas och ändras med kod (se `powerbi/tools/`).

Design: eget tema *Byggplats* (`powerbi/design/`) med bakgrundsbilder, en accentfärg och rubriker som säger slutsatsen – inspirerat av *Storytelling with Data*.

## Frågor projektet besvarar

1. Hur har antalet byggkonkurser utvecklats över tid, och hur stor andel av alla konkurser står bygg för?
2. Vilken del av byggbranschen drabbas mest – husbyggare (SNI 41), anläggning (42) eller specialiserade hantverkare (43)?
3. Finns det säsongsmönster?
4. När var topparna, och hur såg räntan och kostnadsutvecklingen ut då?
5. Följer konkurserna räntan och byggkostnaderna med fördröjning (0–24 månader)?
6. Är det större eller mindre företag som går omkull i bygg jämfört med andra branscher?
7. Följer konkurserna förändringar i bostadsbyggandet, räntan och företagens framtidstro (per kvartal)?
8. Vilka län ökade mest under krisen 2023–2025 jämfört med 2019–2021?
9. Hur ser det ut i Stockholms läns kommuner de senaste 12 månaderna?
10. Vilka företag går omkull – storleksklass och bolagsform över tid?
11. Fungerar Konjunkturinstitutets barometer som tidig varning?
12. Nyckeltal för dashboarden (senaste läget).

## Datakällor (öppna data, ingen API-nyckel)

| Data | Källa | Tabell / serie |
|---|---|---|
| Konkurser per månad och bransch | Tillväxtanalys (PxWeb API) | `12_konkurser_manad_tot_bransch` |
| Konkurser per år och SNI-avdelning | Tillväxtanalys (PxWeb API) | `09_konkurser_ar_tot_sni2` |
| Byggkonkurser per månad, kommun, bolagsform och storleksklass | Tillväxtanalys (PxWeb API) | `14_konkurser_manad_kom_bransch_juridisk_form_storleksklass_popAH` |
| Byggkostnadsindex, flerbostadshus (1968 = 100) | SCB (PxWebApi v2) | `TAB1368` |
| Påbörjade och färdigställda lägenheter per kvartal och region | SCB (PxWebApi v2) | `TAB4572` |
| Styrränta per bankdag | Riksbanken (SWEA API) | `SECBREPOEFF` |
| Konfidensindikator byggverksamhet (SNI 41–43, 41, 42, 43) | Konjunkturinstitutet (PxWeb API) | `Indikatorm` |

Konkursstatistiken flyttade från SCB:s webbplats till Tillväxtanalys 2024, därför hämtas den därifrån.

## Projektstruktur

```
byggkonkurser/
├── data/raw/            CSV-filer hämtade från API:erna
├── sql/
│   ├── 01_schema.sql    tabeller (stjärnschema: dim_ + fact_)
│   ├── 02_views.sql     vyer, t.ex. vw_construction_monthly
│   └── 03_analysis.sql  analysfrågorna Q1–Q12
├── src/
│   ├── fetch_data.py    hämtar data från API:erna (7 dataset)
│   ├── load_db.py       bygger SQLite-databasen
│   ├── run_analysis.py  kör analysfrågorna och sparar resultat i output/
│   ├── export_powerbi.py stjärnschema för Power BI (Excel + CSV)
│   └── export_web.py    data till webbdashboarden -> docs/data.js
├── docs/                webbdashboarden (GitHub Pages): index.html, data.js, länsgränser
├── powerbi/
│   ├── byggkonkurser.pbip         Power BI-projektet (öppna denna)
│   ├── byggkonkurser.Report/      rapporten som PBIR-JSON (en fil per visualisering)
│   ├── byggkonkurser.SemanticModel/ datamodellen som TMDL
│   ├── design/          tema, bakgrundsbilder och DESIGN.md
│   ├── tools/           Python för att skriva PBIR-visualiseringar med kod
│   ├── screenshots/     skärmbilder till README
│   ├── GUIDE.md         steg för steg för att bygga rapporten för hand
│   └── measures.dax     alla DAX-mått
├── CLAUDE.md            projektinstruktioner för AI-agenten Claude Code
└── requirements.txt
```

## Kom igång

```bash
pip install -r requirements.txt
python src/fetch_data.py      # hämtar data -> data/raw/
python src/load_db.py         # bygger byggkonkurser.db
python src/run_analysis.py    # kör Q1–Q12, sparar CSV i output/
python src/export_powerbi.py  # Excel-fil för Power BI -> powerbi/byggkonkurser_powerbi.xlsx
python src/export_web.py      # data till webbdashboarden -> docs/data.js
```

Öppna sedan `powerbi/byggkonkurser.pbip` i Power BI Desktop och välj **Uppdatera**.

Databasen kan också öppnas i **DB Browser for SQLite** för att köra frågorna i `sql/03_analysis.sql` direkt.

## Datamodell

- Dimensioner: `dim_industry`, `dim_sni_division`, `dim_cost_type`, `dim_region` (riket, län, kommun), `dim_legal_form`, `dim_size_class`, `dim_house_type`, `dim_confidence_indicator`
- `fact_bankruptcies_monthly` – konkurser och berörda anställda per månad och bransch
- `fact_bankruptcies_yearly_sni` – konkurser per år och SNI-avdelning
- `fact_bankruptcies_construction_detail` – byggkonkurser per månad, kommun, bolagsform och storleksklass (endast kombinationer med minst en konkurs)
- `fact_construction_cost_index` – byggkostnadsindex per månad och kostnadsslag
- `fact_housing_starts_quarterly` – påbörjade och färdigställda lägenheter per kvartal, region och hustyp
- `fact_policy_rate_daily` – styrränta per bankdag
- `fact_business_confidence_monthly` – Konjunkturinstitutets konfidensindikator för bygg (medelvärde = 100, säsongsrensad)
- `vw_construction_monthly` – en rad per månad med byggkonkurser, rullande 12 månader, andel av alla konkurser, byggkostnadsindex, styrränta och konfidensindikator
- `vw_construction_quarterly` – en rad per kvartal med konkurser och alla drivkrafter, inklusive påbörjade bostäder
- `vw_bankruptcies_region_yearly` – byggkonkurser och påbörjade bostäder per år på läns- och kommunnivå
- `vw_housing_starts_quarterly`, `vw_confidence_monthly`, `vw_policy_rate_monthly`, `vw_cost_index_monthly` – hjälpvyer

## Tekniker som används

- **SQL:** CTE:er, fönsterfunktioner (`LAG`, `LEAD`, `ROW_NUMBER`, `RANK`, rullande `SUM ... ROWS BETWEEN`), namngivna fönster, villkorlig aggregering, självjoin för tidsförskjutning och Pearson-korrelation skriven direkt i SQL.
- **Python:** API-hämtning (PxWeb v1/v2, JSON-stat2), automatisk uppdelning av stora anrop, avstämning av data mellan tabeller.
- **Power BI:** stjärnschema, datumtabell, DAX med tidsintelligens (`DATESINPERIOD`, `EOMONTH`), rullande 12 månader, jämförelse mot föregående år, Azure Maps, eget tema.
- **Webb:** egen dashboard i HTML/JavaScript med Chart.js – länsfilter, tidsperiod, karta byggd från GeoJSON, tabellvy för varje diagram.
- **PBIP/PBIR + AI-agent:** rapporten är byggd delvis med kod och AI-agent – visualiseringar skrivs som JSON och valideras mot Microsofts schema.

## Att tänka på

- Tillväxtanalys redovisar inte vissa celler (statistiksekretess); de lagras som `NULL`.
- `load_db.py` stämmer av att kommuntabellen summerar till samma månadstotal som branschtabellen och skriver ut resultatet.
- Kommuntabellen hämtas i omgångar om några månader i taget, eftersom hela tabellen är för stor för ett enda API-anrop.
- Korrelation är inte orsakssamband – Q5 och Q7 är en första titt, inte en prognosmodell. Q7 jämför förändringar i stället för nivåer, eftersom serier som båda växer över tid annars kan se sammanhängande ut.
- Andelen konkurser i företag utan anställda hoppar 2021 i alla branscher samtidigt, vilket tyder på en ändring i hur anställda räknas. Jämför storleksklasser före och efter 2021 med försiktighet.
- Innevarande år är ofullständigt (se kolumnen `months_in_data` i Q1).

## Nästa steg

- [x] Dashboard i Power BI (4 sidor)
- [x] Data per län/kommun, bolagsform och storleksklass
- [x] Påbörjade bostäder och Konjunkturinstitutets barometer
- [x] Vyer och analysfrågor för de nya källorna (Q7–Q12)
- [x] Interaktiv webbdashboard med delbar länk (GitHub Pages)
- [ ] Enkel riskindikator för byggkonkurser
