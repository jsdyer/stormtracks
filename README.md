# Storm Tracks

[Explore Storm Tracks](https://coolcode.ca/stormtracks/) · [CoolCode catalogue](https://coolcode.ca/)

Replay North Atlantic cyclone tracks, compare their sustained winds and estimate how close storm centres came to a community. Start around Halifax or choose Sydney, Sable Island, Yarmouth, Charlottetown, Moncton, St. John’s, Bermuda or custom coordinates. Select **Whole basin** to search the entire archive by year, name or NOAA storm ID.

The first snapshot covers 2,275 storms and 126,132 positions from 1851–2025. Storm Tracks starts on Juan in 2003. Play the timeline or step through in UTC, compare a second storm on the map and the elapsed-days wind chart, and open Weather Archive for Canadian station observations. The URL remembers selected storm IDs. Searches and map coordinates stay in the browser. All maps and records load from this site.

<!-- coolcode:guide -->
Move through a 48-hour storm window to compare the same quarter hour at each gauge and see how many readings support each peak.
<!-- /coolcode:guide -->

## Published event pages

[Browse events with harbour measurements](https://coolcode.ca/stormtracks/events/). Each event page combines NOAA’s recorded storm dates, estimated closest approaches to the published gauge coordinates, CHS peak differences and matched sample counts. A link beside each peak opens that quarter hour in the explorer. A closest-approach link opens the nearest recorded track fix. The full event pages are readable without JavaScript.

The offline build uses Python and Node.js to regenerate the directory, eligible event pages and [child sitemap](https://coolcode.ca/stormtracks/sitemap.xml) from the bundled snapshots. A storm needs a corresponding track and at least one quality-checked observation paired with a tide prediction. A missing station series is reported explicitly. Track calculations reuse the interactive model; between two fixes, closest-approach time assumes constant travel along the shorter great-circle arc. Published station coordinates and source links are in `scripts/station_approaches.mjs`.

## Comparing harbour water levels

Choose Fiona or Dorian in **Water levels during the storm**. The slider advances all three stations together at 15-minute intervals. Each 48-hour UTC window includes both endpoints (193 possible comparisons). A station peak is the largest positive or least-negative observed-minus-predicted difference among matched points in that window. Each station peaks independently. Missing observations stay unavailable. An empty series cannot establish the height of the water or the storm's local effects.

The collector matches CHS IWLS observations (`wlo`, quality code 1) to astronomical tide predictions (`wlp`) at identical UTC timestamps, then stores the derived difference in metres. It does not interpolate. The difference can reflect several physical processes. It is a station measurement and does not give street-level flood depth. The [CHS web service](https://tides.gc.ca/en/web-services-offered-canadian-hydrographic-service) supplies these series under a [non-commercial licence](https://tides.gc.ca/en/licence-agreement). Commercial reuse requires separate permission. CHS attribution appears beside the comparison. Run `python3 scripts/harbours.py` to refresh these records alongside the monthly NOAA check.

## Sources and interpretation

- NOAA National Centers for Environmental Information, International Best Track Archive for Climate Stewardship v04r01, [DOI 10.25921/82ty-9e16](https://doi.org/10.25921/82ty-9e16). [Archive](https://www.ncei.noaa.gov/products/international-best-track-archive), [North Atlantic CSV](https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/ibtracs.NA.list.v04r01.csv), [column definitions](https://www.ncei.noaa.gov/sites/default/files/2025-09/IBTrACS_v04r01_column_documentation.pdf).
- The importer keeps primary tracks, North Atlantic positions and calendar seasons before the retrieval year. It excludes alternate/spur and provisional tracks. A storm can change physical type over its lifetime. Historical coverage is incomplete, particularly at sea during early decades.
- Coordinates and times are IBTrACS consensus centres in degrees and UTC. US one-minute wind and pressure come from USA_WIND (kt) and USA_PRES (mb/hPa). The UI preserves missing measurements and uses USA_STATUS or a labelled IBTrACS nature fallback. The source may interpolate positions or measurements between agency observations.
- Distances use endpoints and finite great-circle arcs between fixes up to 12 hours apart on a sphere (mean Earth radius 6,371.0088 km). A track centre's closest approach cannot establish local wind, rainfall, impact or landfall. Replay advances one recorded position per step. Durations and chart coordinates use actual UTC times.
- Public-domain [Natural Earth 1:50m land](https://github.com/nvkelso/natural-earth-vector/blob/master/geojson/ne_50m_land.geojson), retrieved November 18, 2026. The bundled polygon geometry rounds coordinates to 0.001°. Leaflet 1.9.4 is bundled with its licence in web/vendor.

## Development and refresh

Run `node --test tests/*.test.mjs`, `python3 -m unittest discover -s tests -v`, then `python3 scripts/build.py`. Serve `dist/` with a local HTTP server. To run the browser smoke test, install `tests/browser-requirements.txt` and Playwright Chromium, then run `python3 tests/browser_smoke.py`. Set `CHROMIUM_PATH` only for a system Chromium installation.

The normal build is offline. `python3 scripts/refresh.py` fetches the official CSV, validates the schema, units, coverage and timestamps, and atomically replaces the compressed snapshot. Metadata records NOAA’s source modification date, retrieval date and raw-file SHA-256. The build expands the two JSON files and emits the catalogue date badge from the retrieval date. GitHub Actions checks monthly for source changes. A validated change is committed to main and passes the normal browser tests before Pages deployment. Source publication, snapshot retrieval and application build dates are distinct.

<!-- schedule-reliability -->
## Schedule reliability

Public GitHub repositories can have scheduled workflows disabled after 60 days of inactivity. A separate weekly [schedule guard](.github/workflows/schedule-guard.yml) calls GitHub's enable-workflow API for an explicit list of refresh workflows and itself. It can restore workflows disabled for inactivity, preserves manually disabled workflows, and runs independently of collection failures.

This is an interim mitigation, not a scheduling guarantee: GitHub does not document active-workflow renewal as a permanent exemption, and scheduled runs can be delayed or dropped. A scheduler on our own Linux server is the planned independent trigger. The guard does not collect data, create dummy commits, or change source/check timestamps; successful collection and published data freshness still need monitoring.
<!-- /schedule-reliability -->
