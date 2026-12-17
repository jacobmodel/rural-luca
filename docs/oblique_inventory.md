# Publicly accessible government oblique aerial imagery in the US: inventory (Dec 2026)

Companion file: `oblique_inventory.csv` in the same folder (80 rows, after three verification passes; see "Downloadable obliques" and the verification sections below). The CSV now has a `download_mechanism` column, and `download` is set explicitly (y / n / unknown) for every row.

## Method and limits

**What was checked directly** (rows marked `verified=y`):
- **ArcGIS Online public REST search and item metadata.** About 11,000 items matching "oblique", "Pictometry", "EagleView", "Nearmap", "oriented imagery" or "ConnectExplorer" were harvested and filtered to government owners. Public feature services were also queried, for example the Ohio oblique index.
- **Public S3 bucket listings:** `kyfromabove`, `fema-cap-imagery`, `noaa-eri-pds`.
- **catalog.data.gov** (new search API `catalog.data.gov/search?q=`), searched for "oblique", "oblique imagery", "oriented imagery", "pictometry", "eagleview" and "bird's eye". About 600 records were screened.
- **registry.opendata.aws**: the index, the aerial-imagery tag, and the detail page of every one of its 22 datasets, searched for "oblique", "oriented" and "exterior orientation".

**What could not be checked directly:**
- **Agency pages:** in the second pass about 55 agency hosts were allowed and fetched with curl; public viewer configurations were read without logging in (KCS ISV `js/config/viewer.js`, VertiGIS app JSON on ArcGIS Online, Geocortex site config, map-page scripts). Hosts that are still blocked or unreachable are listed at the end; rows that rest on them remain `verified=likely`.
- **County "oblique" buttons were not clicked**, so some viewers may have been retired or may now require a login.
- **No imagery was downloaded.**
- **Source Cooperative was not searched.**

## Headline findings

1. **Kentucky is still the only US government with statewide obliques that the public can download (level 1).**
   - The AWS registry page confirms the licence: "Public Domain with Attribution". It also says "oblique imagery is available for Phase 3 only".
   - The bucket listing of `s3://kyfromabove/imagery/obliques/Phase3/` shows four seasons of 3-inch frames (2022 S2 to 2024 S1), plus `ExteriorOrientationFiles/`, `FlightInformationData_GPKG/` and `FlightInformationData_FGDB/`, and `Metadata/`.
   - The public viewer is explore.kyfromabove.ky.gov.
   - Of the 22 aerial-imagery datasets on the AWS registry, only KyFromAbove and LADI contain obliques. The state imagery sets for Colorado, Indiana (both seasons), Missouri, New Jersey and Vermont are nadir only.

2. **Other level-1 sources are narrow: disaster or shoreline coverage, or one small city.**
   - **FEMA Civil Air Patrol photos:** public `fema-cap-imagery` bucket, plus the CC BY 4.0 [LADI](https://registry.opendata.aws/ladi/) dataset. The bucket includes rural priority-state events: KY flooding July 2022, MS tornadoes March 2023, AR storms April 2023, PA storms August 2023 and Helene 2024.
   - **USGS coastal and storm obliques:** about 104 data.gov records, public domain or CC0.
   - **USGS Hurricane Helene 2024 landslide obliques** (western NC).
   - **NOAA NGS and NOAA Office for Coastal Management coastal obliques:** CC0, via Digital Coast.
   - **USGS Pacific Coastal and Marine Science Center SfM surveys** (WA, OR, CA coast, 2015–2025, 110 data releases of oblique photogrammetric frames).
   - **Washington Ecology shoreline photos.**
   - **Arrowhead RDC / MN DNR Lake Superior shoreline photos** (2002, 2007, 2012; per-photo links).
   - **Texas GLO 2008 coastal frames.**
   - **City of Aspen, CO:** 2020 and 2024 oblique TIF frames under CC BY 4.0, with no orientation files ([2024 gallery](https://cityofaspen.maps.arcgis.com/apps/instant/filtergallery/index.html?appid=7f206bfca3f54a17ab68e017bfbf37ff)).

   None of these has the systematic rural coverage plus exterior orientation that Kentucky offers.

3. **Public viewers without download (level 2) almost all come from individual counties.** These are mainly assessor or auditor parcel sites that embed EagleView (Pictometry), and less often Nearmap or Sanborn Oblique Analyst.
   - The county licence typically allows public display but not redistribution. Stark County OH says the imagery is "licensed to Stark County ... not available for download or distribution".
   - Dakota County MN's Nearmap licence allows public display of 6-inch imagery 6 months after capture ([item](https://www.arcgis.com/home/item.html?id=9a5ac4cc3daa48e19355f1cd89839d1b)).

4. **Statewide and regional oblique holdings exist but are government-only (level 3).** These are the realistic targets for research data-sharing agreements:
   - **States:**
     - Ohio: the OSIP EagleView buy-up covers 70 of 88 counties.
     - Rhode Island: joint statewide EagleView program.
     - Michigan: MiSAIL.
     - Colorado: statewide Vexcel imagery, obliques in urban areas only.
     - West Virginia: 2010–11 statewide Pictometry (the public WVGISTC service carries only the ortho mosaics).
     - Tennessee: EagleView integrated into the Comptroller's IMPACT system.
     - Oregon: a DAS EagleView account for state agencies.
     - Montana: 2022 flood obliques.
   - **Regional bodies:** LARIAC, SCAG, NCTCOG, ATCOG, MVPC, MACOG, SEMCOG.
   - **Federal:** an NV5/USGS Allentown PA urban oblique set, listed on data.gov as "non-public".

## Counts (CSV)

| Level | Access 1 | Access 2 | Access 3 | Total |
|---|---|---|---|---|
| Federal | 7 | 1 | 1 | 9 |
| State | 4 | 4 | 13 | 21 (+1 contradicted row, access n/a) |
| Regional | 1 | 3 | 7 | 11 |
| County | 0 | 32 | 4 | 36 |
| Municipal | 1 | 1 | 0 | 2 |
| **Total** | **13** | **41** | **25** | **79 (+1 n/a = 80 rows)** |

After the third pass: **58 rows `verified=y`, 20 `likely`, 2 `n`** (first pass: 21 y / 57 likely; second pass: 53 y / 25 likely / 1 n).
Download field: **13 y, 62 n, 5 unknown.**

## Level-1 and level-2 sources beyond Kentucky (most relevant to rural housing)

**Level 1:** Aspen (urban), and the federal disaster collections: FEMA CAP/LADI, USGS Helene (rural western NC), and the Alaska Typhoon Merbok obliques of western Alaska villages, which is a level-2 viewer. They are useful only for disaster footprints.

**Level 2 in Appalachian and rural priority states:**
- **Kentucky:**
  - Webster County PVA viewer, which embeds the state obliques.
  - LINK-GIS (Kenton, Campbell, Pendleton; EagleView 2018; a 2026 Kenton PVA flight). Confirmed: its public Map Viewer has an EagleView widget.
- **Ohio:**
  - Ohio has the densest county coverage. Of its 88 counties, 70 hold EagleView obliques ([OSIP index](https://services2.arcgis.com/MlJ0G8iWUyC7jAmu/arcgis/rest/services/Ohio_Oblique_Imagery_Index_WFL1/FeatureServer)).
  - Auditor or county sites with public obliques (confirmed): Lucas (AREIS), Stark (EagleView IPA tab), Lake (Nearmap Oblique Viewer in Lake Navigator, last 5 years, plus the Auditor's Pictometry plug-in). Butler is likely (2023 flyover per news; county host blocked).
  - The 18 counties without EagleView obliques include much of Appalachian Ohio: Adams, Scioto, Pike, Vinton, Meigs, Hocking, Perry, Noble, Washington and Guernsey.
- **North Carolina:** Catawba (public 45° Image Viewer, EagleView 2021; confirmed). Guilford (Pictometry IPA, server now returns 502) is still likely. Henderson was **contradicted**: its oblique help page is gone and the new GISWeb has no EagleView tool.
- **Virginia:** Fairfax (Jade public viewer, Bird's Eye View tool, 2025 and earlier years), Loudoun (WebLOGIS "Pictometry Oblique" button), Stafford (Pictometry in the Interactive Mapping Application, latest flight Dec 2025 to Mar 2026) and Roanoke County (TriView, per a 2019 VACo award paper) are confirmed. Orange is likely (EagleView in its public parcel viewer; obliques not explicit).
- **Pennsylvania:** none confirmed. Greene County was **corrected to level 3**: its own page says the Pictometry licence gives free web access only to the county and its subdivisions and forbids access by private individuals.
- **Alabama:**
  - Seven Revenue Commission parcel viewers hosted by KCS are confirmed to open EagleView obliques with no login: **Jackson, Colbert, DeKalb, Cherokee, Cullman, Baldwin and Franklin (new)**. Each viewer's `js/config/viewer.js` enables an EagleView widget that opens `isv.kcsgis.com/pictometry/al.<county>/pictometry.aspx`, a page titled "EagleView Imagery Public Viewer" that loads the EagleView IPA with a server-signed API key.
  - Lawrence and Winston have the widget configured but switched off (`include: false`). Other KCS counties checked (Blount, Bullock, Elmore, Etowah, Houston, Lauderdale, Limestone, Madison, Marshall, Montgomery, Morgan, St. Clair, Talladega) have no EagleView widget.
- **Tennessee:** Knox County (KGIS, 2022) (likely; kgis.org resets the connection).
- **Missouri:** Cape Girardeau County assessor (likely; county hosts blocked, newspaper source only).
- **South Carolina:** Florence County (2014 public EFS link, may be retired).

**Level 2 elsewhere:**
- Dakota County MN (9 years to 2017).
- Johnson County KS (confirmed: public Pictometry Obliques app, even years 2006–2018, 2019, and every year 2021 onward).
- Pima County AZ (confirmed: PimaMaps oblique tool). Maricopa is likely (TLS failure through the proxy).
- Island County WA (confirmed: Sanborn Oblique Analyst, flown 4 Sep 2020). Skagit (confirmed: all Pictometry images viewable in iMap; flights every 2 years since 2007, next 2027).
- Solano County CA (Sanborn; likely, the Sanborn host resets).
- Brevard County FL (confirmed: EagleView oblique viewer, imagery from 2007).
- Lakeland FL.
- Kandiyohi County MN (confirmed: Pictometry tool on the public GIS site, spring 2024; the earlier KGIS conflation caveat is removed).
- Shoreline viewers in NY, OR, CT and MN. (The Alabama GSA coastal service was **contradicted**: it is vertical beach-monitoring imagery, not obliques.)

**Not found anywhere public:** Mississippi, Arkansas, Georgia and West Virginia. In Georgia, about 40 counties used Pictometry in 2017, but no public viewer turned up. West Virginia's state GIS center says county obliques "typically do not reside in the public domain".

## Statewide licences and programs

| State | What | Access | Source |
|---|---|---|---|
| KY | KyFromAbove Phase 3, statewide 3-inch obliques with exterior orientation | 1 | [AWS registry](https://registry.opendata.aws/kyfromabove/); S3 listing |
| OH | OSIP cooperative buy-up; EagleView obliques in 70 of 88 counties, 2013–2022 | 3 (county viewers 2) | [index FeatureServer](https://services2.arcgis.com/MlJ0G8iWUyC7jAmu/arcgis/rest/services/Ohio_Oblique_Imagery_Index_WFL1/FeatureServer) |
| RI | RIDOT, E911 and RIGIS joint statewide EagleView program; also a 2008 Pictometry set licensed to E911 | 3 | [NSGIC](https://nsgic.org/knowledge-base/better-together-rhode-islands-collaborative-approach-to-statewide-imagery-august-26-2026-eagleview/); [ri.gov 2008](https://www.ri.gov/maps/aerial2008/) |
| MI | MiSAIL oblique contracts (Kucera, Nearmap, Sanborn, Woolpert/EagleView) | 3 | [MiSAIL](https://michigan.gov/dtmb/services/maps/misail) |
| CO | Statewide Vexcel imagery, with urban 7.5 cm obliques | 3 | [CDOT](https://www.codot.gov/programs/gis/projects) |
| WV | 2010–11 statewide Pictometry, 12 in (4 in in populated areas), 2012 4-in reflights; public service has the orthos only | 3 | [WVGISTC service](https://services.wvgis.wvu.edu/arcgis/rest/services/Imagery_BaseMaps_EarthCover/wv_imagery_Sheriff_Assoc_2010_1ft/MapServer) |
| TN | IMPACT CAMA system (86 of 95 counties) integrates EagleView where the county licenses it; Nearmap integration in development | 3 | [Comptroller](https://comptroller.tn.gov/office-functions/pa/impact/what-is-impact.html) |
| OR | DAS EagleView account for all state agencies | 3 | [gpl_list](https://omls.oregon.gov/pipermail/gpl_list/2021-December/001489.html) |
| MT | EagleView obliques of the 2022 floods, government-only | 3 | [AGOL item](https://www.arcgis.com/home/item.html?id=5e0dfd86a8f544f590a6f518a56044c0) |
| IN | Sanborn statewide contract: oblique buy-up (4 × 45° + vertical, 6-in price $85–$5,747 per sq mi depending on area). The contract says the state publishes all purchased products free, but no oblique product appears in the public catalog | 3 | [2021 deck](https://www.in.gov/gis/files/Sanborn-Ortho-Presentation-1_8_2021_.pdf) |
| VA | VBMP (VGIN/Sanborn) 2009 price schedule: oblique buy-up $57/sq mi at 1 ft, $445/sq mi at 6 in, government only | 3 | [pricing PDF](https://ftp.granit.unh.edu/submissions/Rubin/VA_pricing_overall.pdf) |
| WA, MD | Statewide programs with oblique options (still likely; WaTech blocks bots, MD imagery page 404 and its public download index holds orthos only) | 3 | see CSV |

## Regional programs

- **LARIAC (Los Angeles County):** EagleView obliques since 2006; members only, under NDA ([hub](https://lariac-lacounty.hub.arcgis.com)). The hub confirms 4-inch obliques, the LARIAC7 capture (early 2023, delivered Feb 2024) and obliques in the Frequent Imagery program from fall 2021.
- **SCAG:** EagleView Connect regional licence ([order](https://www.fullerton.edu/cdr/ocdap/ocdap_cycle_01/OCDAP1_PA_ATT_A_SCAG-Pictometry_contract_2020.06.25.pdf); still likely, scag.ca.gov blocked).
- **NCTCOG:** Nearmap ortho and oblique for 16 counties ([NCTCOG](https://nctcog.org/regional-data/spatial-data-cooperative-program-sdcp/aerial-photography-1)).
- **ATCOG** (rural northeast Texas and southwest Arkansas): oblique imagery bought for 911 dispatch centres ([2019 bid](https://www.bidnetdirect.com/texas/solicitations/open-bids/statewide/ATCOG-Aerial-Imagery-Project-2019/647102833)).
- **MVPC (Massachusetts):** about 20 years of regional Pictometry flights; confirmed 2020 flight (15–19 Apr), delivered through Connect Explorer and MIMAP ([MVPC](https://mvpc.org/2020/04/29/mvpc-announces-completion-of-2020-aerial-imagery-mission)).
- **MetroCOG (Connecticut), confirmed level 2:** the Easton, Stratford, Trumbull and Monroe public parcel viewers (VertiGIS Studio, configs updated Nov 2026) include an "EagleView Embedded Explorer" panel with an embedded API key; the help text says users can "view oblique EagleView imagery" ([Easton viewer](https://apps.vertigisstudio.com/web/?app=bdfa974d0a5447c19ea926ef12f1e820)). **SCRCOG** is still likely (Cloudflare block).
- **MACOG (Indiana)** and **SEMCOG (Michigan, Nearmap):** pooled purchases.
- **LINK-GIS (Kentucky).**
- **Programs that excluded obliques:** Oregon Metro's regional consortium (no business need; [plan](https://www.oregonmetro.gov/sites/default/files/2024/10/29/Regional-Aerial-Photo-Consortium-Strategic-Plan-2024-2030.pdf)) and Wisconsin's WROC, which is ortho only.

## Gaps

These state programs are ortho-only or hold Google/Hexagon licences, with no public obliques at state level:
- GA: GIO, Google licence, government-only.
- NC: a 2026 survey asks whether obliques are needed.
- PA (PEMA), NY, NJ, DE, MA, VT, TX, MS, AR and WI.
- UT: Google/Hexagon licence.
- CT: coastal obliques only. AL: no state oblique program; the only public coastal obliques are USGS surveys.

Not specifically searched, with nothing found in general searches: NH, ME, SC, FL, LA, OK, KS, NE, IA, MN, ND, SD, WY, ID, NV, NM, AZ, CA and HI (all at state level).

data.gov contributed no state or county downloadable obliques, only federal coastal and storm sets and historical Fish & Wildlife Service refuge oblique photos.

## How widespread county public viewers are, and how to find more

**How common:**
- Counties commonly own obliques:
  - Ohio: 70 of 88 counties.
  - Oregon: 47% of counties.
  - Georgia: about 40 counties (2017).
  - Kentucky: 57 of 120 PVAs (2015).
- My rough judgement is that a third to half of licensing counties expose obliques publicly through parcel sites. The rest keep them behind CONNECTExplorer or EagleView Cloud logins. Access can also end when a contract lapses: Milwaukee County's ended in February 2026.

**Search patterns that worked:**
1. **ArcGIS Online REST search** (`https://www.arcgis.com/sharing/rest/search?q=oblique&f=json`, also "pictometry", "eagleview", "connectexplorer"), filtered to Web Mapping Application or Experience items owned by government accounts.
2. **County name plus a keyword:** "<county> Pictometry" or "<county> oblique", or phrases such as "Pictometry Obliques", "Oblique Aerial View", "45° image viewer" or "Oblique Photos" combined with "parcel".
3. **Vendor URL patterns:**
   - `obliqueanalyst.sanborn.com/<County>/` and `oblique.sanborn.com/<County_Year>/`
   - `isv.kcsgis.com/al.<county>_revenue/` (check `js/config/viewer.js` for an EagleView widget with `include: true`)
   - `pictometryIPA` or `efs/php` paths on county servers
   - Beacon or qPublic sites with EagleView integration
4. **ArcGIS REST folders named "Pictometry" or "Eagleview"** on county servers. These prove a licence exists but not public access.
5. **EagleView, Sanborn and Nearmap case studies** naming customer counties.
6. **Public app configurations on ArcGIS Online** (`/sharing/rest/content/items/<id>/data?f=json`): an "EagleView Embedded Explorer" component with an `apiKey`, or an IPA page with a signed key, means the obliques open without a login.

## Downloadable obliques (the user's priority question)

Only 13 rows let the public download oblique frames (CSV `download=y`). All other public sources are view-only. Ranked by usefulness for rural hidden-housing detection (coverage of rural housing, recency, resolution, orientation data, licence):

| Rank | Source | Coverage | Years | Resolution | Orientation data | Licence | Mechanism | Checked |
|---|---|---|---|---|---|---|---|---|
| 1 | **KyFromAbove Phase 3 (KY)** | Statewide in progress (four seasons so far, incl. rural Appalachian KY) | 2022 S2 – 2024 S1 | 3 in | **Full EO per frame** (`ExteriorOrientationFiles/*_ImageFrameEO.gpkg`), flight info GPKG/FGDB, per-frame DEM JSON | Public Domain with Attribution | Public S3 `s3://kyfromabove/imagery/obliques/Phase3/` (anonymous list and GET; frames are ~44 MB GeoTIFFs named `Fwd/Bwd/...`) | y (listed) |
| 2 | **FEMA Civil Air Patrol** | Disaster footprints; rural events in KY (Jul 2022 floods), NC/TN/VA (Helene 2024), MS, AR, PA, MT, VT, AK and others | c. 2015 – 2026 | Handheld DSLR, roughly 5–20 cm at typical altitudes | Camera EXIF GPS and time only; SfM orthomosaics and DSMs in `Finished Products/` | "Imagery is available for public distribution" (FEMA item) | Public S3 `fema-cap-imagery` (`Images/<event>/Source/.../*Aerial_Oblique*/*.JPG`) | y (HEAD 200) |
| 3 | **USGS Hurricane Helene landslide obliques** | Western NC / SW VA / E TN mountains (rural) | Oct 2024 | Handheld (Canon 6D, iPhones) | Geotags only | Public domain | USGS data release DOI 10.5066/P1C5W3PQ | y |
| 4 | **LADI (MIT LL, CAP subset)** | Same as CAP, curated and labelled | 2015 – 2023 | as CAP | EXIF GPS; labels useful for ML | CC BY 4.0 | AWS Open Data `s3://ladi` | y (registry) |
| 5 | **NC Emergency Management Helene map** | Western NC | 2024 | as CAP | as CAP | as CAP | Links to the same FEMA CAP S3 objects | y |
| 6 | **City of Aspen, CO** | One small town | 2020, 2024 | Survey-grade aerial frames | None found | CC BY 4.0 | Per-frame TIF links in public AGOL galleries | y |
| 7 | **USGS PCMSC SfM coastal surveys** | WA/OR/CA coast | 2015 – 2025 (110 releases) | Fixed-lens frames for SfM | EXIF timestamps; meant for SfM processing | Public domain | USGS DOI landing pages (ScienceBase) | y (data.gov) |
| 8 | **USGS coastal storm obliques** | East/Gulf coast | c. 1995 – present | Handheld/aircraft | Geotags | Public domain | Per-storm USGS data releases | y (data.gov) |
| 9 | **NOAA NGS coastal obliques** | US coast incl. AK, PR | 2015 – 2026 | 15–35 cm | Not stated | CC0 | NGS storm-archive viewer per-image download; ortho-rectified oblique mosaics via Digital Coast | y (data.gov; viewer host blocked) |
| 10 | **NOAA OCM NE coast obliques** | ME to NJ coast | c. 2014 | — | — | public | Digital Coast Data Access Viewer | y (data.gov) |
| 11 | **WA Ecology shoreline photos** | Puget Sound, outer coast, Columbia R. | 1976 – 2017 | Hand-held oblique | None | Ecology copyright line; free | "View high resolution photo" per image; CoastalAtlas layer URL fields | y (host blocked for HEAD) |
| 12 | **Arrowhead RDC / MN DNR LandView** | Lake Superior North Shore | 2002, 2007, 2012 (~8,000 photos) | Hand-held oblique | UTM position only | not stated | Per-photo JPG hyperlinks in public AGOL feature services | y (links listed; host blocked for HEAD) |
| 13 | **Texas GLO** | Upper Texas coast after Ike | Oct 2008 | — | None | none stated | Static per-frame pages | likely (host resets) |

**Unknown (image links not reachable from here):** Alaska AGIO Typhoon Merbok photo points (services3.arcgis.com blocked), NYSDEC CAP/USACE Great Lakes points (services6 blocked; the CAP originals are probably in the FEMA bucket), Oregon Parks sensor-location service (gis.prd.state.or.us blocked), CT DEEP 2003 coastal photos, and the USACE/CUPPAD Great Lakes points.

**(a) Open-data hubs and oriented-imagery layers.**
- No county or state open-data hub was found offering EagleView, Nearmap or Sanborn oblique frames for download.
- Public oblique indexes exist, but without images: Ohio OSIP, King County WA (2007–2021), Montana 2022, and the KY Phase 3 centroids (UK).
- The Esri oriented-imagery layers found are all either CAP/USGS/state shoreline photos (listed above) or vendor tiles.
- Maryland publishes omega/phi/kappa for its 2025 nadir frames (`MD_AsFlownPhotoCenters`), but its public download index holds only ortho tiles and mosaics.

**(b) Vendor licences permitting public download.** None found.
- Dakota County MN's Nearmap licence allows public *display* only.
- Skagit WA says raw EagleView data is restricted by the vendor; partners get ortho MrSID plus software access.
- Greene PA's licence forbids access by private individuals.
- Stark OH states its imagery is "not available for download or distribution".

**(c) Obliques on request.**
- Johnson County KS offers CONNECTExplorer accounts (with export and measurement tools) to paying myAIMS subscribers, and releases its 2008 obliques to myAIMS users on request.
- King County WA lists its Pictometry obliques as obtainable by custom data request, with distribution restrictions (search excerpt; host blocked).
- Greene PA sells imagery, but only to county subdivisions.
- No county was found that releases EagleView frames under an open-records request. Ohio's and others' licences restrict redistribution. An open-records request would probably be met with the licence restriction, so a research data-sharing agreement (for example through Ohio OSIP) remains the realistic route.

**(d) Other buckets and FTP.**
- AWS Open Data: only `kyfromabove` and `ladi` (plus the non-registry `fema-cap-imagery`) contain obliques.
- `noaa-eri-pds` is nadir emergency imagery.
- Source Cooperative (source.coop) could not be searched: the host is blocked. Web search found no oblique dataset there.

## Implication for the hidden-housing test

- Kentucky is the only place offering systematic rural frames with exterior orientation (see "Downloadable obliques" for the ranked list).
- For disaster-affected rural areas, the FEMA CAP bucket adds free oblique frames (with GPS) for eastern Kentucky (July 2022 floods), western NC and east Tennessee (Helene 2024), Mississippi, Arkansas and Pennsylvania storm areas.
- Ohio is the best second state for a viewer-based comparison, but its Appalachian counties are the gap.
- Getting frames anywhere else means a data-sharing agreement with a level-3 holder. Candidates:
  - an Ohio county (through OSIP or EagleView);
  - Rhode Island's program;
  - Michigan's MiSAIL;
  - ATCOG;
  - a county with a public EagleView viewer, such as the Alabama KCS counties (Jackson, DeKalb and Cherokee are Appalachian), whose licences already allow public display.

## Verification pass (second pass, Dec 2026)

All 57 `likely` rows were re-checked against the agency's own page or service. **Result: 31 of the 57 upgraded to `y` (30 listed below plus Greene PA, confirmed but corrected), 1 set to `n`, 25 still `likely`; plus 1 new confirmed row (Franklin AL). Totals: 53 y, 25 likely, 1 n.** Every changed row carries a `[v2]` note in the CSV.

**Upgraded to y:**
- **Federal:** the USGS Helene obliques (data release page, DOI 10.5066/P1C5W3PQ). The USACE Great Lakes shoreline obliques, confirmed through the public AGOL app of the Central Upper Peninsula Planning & Development Region; the URL in the CSV was truncated and is now fixed.
- **State:**
  - MI MiSAIL: obliques are available through the secure MIS viewer.
  - CO CDOT: Vexcel, 15 cm statewide, with 7.5 cm imagery and obliques in urban areas.
  - WV Sheriffs Association: service description gives the grant, the 12-in and 4-in resolutions, and the 2012 reflights.
  - TN IMPACT: EagleView obliques where the county licenses them; Nearmap integration in development.
  - RI: NSGIC webinar page.
  - IN: buy-up decks and price sheet.
  - WA Ecology: shoreline publication.
- **Regional:** LARIAC, MVPC, and MetroCOG (public viewers with the EagleView Embedded Explorer).
- **County:**
  - KS: Johnson.
  - AZ: Pima.
  - WA: Island.
  - OH: Lake, Lucas, Stark.
  - NC: Catawba.
  - VA: Fairfax, Loudoun, Stafford, Roanoke.
  - AL: Jackson, Colbert, DeKalb, Cherokee, Cullman, Baldwin.
  - MN: Kandiyohi.

**Corrected:**
- **Alabama GSA coastal imagery → `n`.** The service holds vertical beach-monitoring imagery (1991–2025), not obliques. Its access level is now n/a and it is excluded from the access counts.
- **Greene County PA: access level 2 → 3.** Its licence bars private individuals.
- **USACE row:** the appid in the URL was truncated; now fixed.
- **TN source URL:** the Dec 2022 PDF is now 404; the row points to the Comptroller's "What is IMPACT" page.
- **Field updates from agency pages:**
  - Johnson KS: years are even years 2006–2018, 2019, and every year 2021 onward.
  - Stark OH: 2024 added.
  - Stafford VA: latest flight Dec 2025 to Mar 2026.
  - Fairfax VA: URL now points to Jade.
  - Jackson AL: URL now points to the viewer itself.
  - Alabama KCS viewer URLs: switched to https.
  - WV: resolution and years.
  - Kandiyohi MN: the conflation caveat is removed.

**Added:**
- **Franklin County AL** (KCS viewer, EagleView public viewer).

**Still likely, with reasons:**
- **Proxy-blocked agency hosts:** SCAG, ATCOG, MACOG, LINK-GIS, Johnson KS's viewer host (the agency page itself was confirmed), Butler OH, Brevard FL, Nassau FL, Cape Girardeau MO, Skagit WA, Henderson NC.
- **TLS reset or failure:** Oregon gpl_list, Texas GLO, Sanborn Solano, KGIS, Maricopa.
- **Server errors or bot walls:** WaTech (403 from its CDN), Milwaukee (Cloudflare), MassDOT (500), NCTCOG (Incapsula), SCRCOG (Cloudflare), Guilford (502).
- **Reachable but not conclusive:** SEMCOG's 2026 Nearmap flyer does not mention obliques. Orange VA's page does not say obliques explicitly. Maryland DoIT's imagery page is now 404, and the oblique mention rests on a search excerpt.

## Verification pass 3 (Dec 2026)

Using the 19 newly allowed hosts, the 25 remaining `likely` rows were re-checked (notes tagged `[v3]`): **4 upgraded to y, 1 set to n, 20 still likely.** One new row was added.

- **Upgraded to y:**
  - **Virginia VBMP:** 2009 Sanborn pricing for obliques, government only.
  - **LINK-GIS:** the Map Viewer has an EagleView widget.
  - **Skagit WA:** EagleView Partnership page, iMap public viewing.
  - **Brevard FL:** BCPAO EagleView oblique viewer, imagery from 2007.
- **Set to n:** **Henderson County NC.** The oblique help page is gone, GoMaps has been retired, and the configuration of the new GISWeb has no EagleView or oblique tool. Access is now level 3.
- **Added:** **USGS Pacific Coastal and Marine Science Center SfM coastal surveys:** WA/OR/CA, 2015–2025, 110 data releases, downloadable.
- **Download pass:** every row now has an explicit `download` value and a `download_mechanism`.
  - **Arrowhead RDC** moved to access level 1: its public feature services list about 8,000 per-photo JPG links.
  - **NC Emergency Management Helene** moved to access level 1: it links to the FEMA CAP S3 objects.
  - The **FEMA CAP** row now names the rural-state events in the bucket, confirmed with a HEAD request on a Helene oblique frame.
- **Still likely (20):**
  - State: OR DAS, WaTech, MD DoIT, TX GLO, MassDOT.
  - Regional: SCAG, NCTCOG, ATCOG, SCRCOG, MACOG, SEMCOG.
  - County: Maricopa, Solano, Butler OH, Guilford, Orange VA, Nassau FL, KGIS, Cape Girardeau, Milwaukee.

## Hosts still blocking verification (after pass 3)

- **Refused by the proxy:**
  - **Redirect targets of newly allowed hosts:** atcog.org (from www.atcog.org), www.macog.com (from macog.com), capecounty.us (from www.capecounty.us), auditor.bcohio.gov (the Butler auditor).
  - **Hosted ArcGIS feature services:**
    - services.arcgis.com, services3.arcgis.com (AK Merbok), services6.arcgis.com (NYSDEC), services9.arcgis.com, services5.arcgis.com (still refused, as the user was told).
    - services1.arcgis.com and services2.arcgis.com work.
    - The same items' metadata and `/data` JSON on www.arcgis.com work, and were used where possible.
  - **Image or data hosts behind the downloadable rows:**
    - geodesy.noaa.gov (NGS oblique viewer)
    - gis.ecology.wa.gov (WA shoreline photo URLs)
    - maps.dnr.state.mn.us (ARDC photo JPGs)
    - data.usgs.gov (USGS metadata)
    - gis.prd.state.or.us (OR Parks)
    - geoportal.alaska.gov
    - www5.kingcounty.gov (King County oblique metadata)
  - **Other:** gisdata.hendersoncountync.gov, source.coop.
- **Connection reset during TLS (unchanged):** omls.oregon.gov, aerials.glo.texas.gov, oblique.sanborn.com, www.kgis.org.
- **TLS certificate failure:** maps.mcassessor.maricopa.gov, www.nassauflpa.com.
- **Site-side problems:**
  - Bot or security walls: watech.wa.gov (CDN 403), county.milwaukee.gov, scrcog.org, nctcog.org.
  - Server errors: gis.massdot.state.ma.us (500), gis.guilfordcountync.gov (502), www.capecountymo.gov (502), imagery.geodata.md.gov (503), gisproxy.hendersoncountync.gov (530).

News sites (businesswire, journal-news, newsnowwarsaw, semissourian, bidnetdirect, fullerton.edu) were not used in passes 2 and 3.
