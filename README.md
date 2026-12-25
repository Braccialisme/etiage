<img src="assets/icon.svg" width="64" height="64" alt="">

# Étiage

Amateur, non-commercial prototype: which drowned archaeological sites of the Mosul Dam lake (Iraq) come out of the water, and at what lake level.

Open `site/index.html`. Data, font and lake-bed model are embedded. The map library and fine imagery load from the web. The page is built from `site/template.html`; edit that, then run `05_build`.

## Rebuild

```sh
python3 -m venv .venv && .venv/bin/pip install rasterio numpy pyshp pillow scipy
for s in 01_scenes 02_water 03_emergence 02b_water10 03b_emergence10 07_today 06_imagery 09_check_shores 10_sites 11_mercator 13_check_dates 05_build 12_geotiff; do
  set -- $s; .venv/bin/python pipeline/$1.py $2
done
```

`06_imagery` takes about 15 minutes. To update lake levels, save the DAHITI page for target 118 as `data/raw/dahiti_118.html` (not included here), then run `01_scenes`. `07_today` and `10_sites` have the current dates written in.

## Method

1. Pick up to two clear Sentinel-2 scenes per metre of lake level and per tile.
2. Classify water at 10 m: green (10 m) against SWIR1 (20 m, resampled), clouds masked with SCL.
3. For each pixel, find the lake level that best separates wet dates from dry dates. This gives a relief model of the exposed lake bed.
4. Where a site has an outline (`data/outlines.json` or Titolo), report the level at which 10 % and 90 % of it is out. Otherwise sample the point.
5. Read the current level by matching recent water masks to the relief model.
6. Winter outlook: apply past winters' drops (23 December to mid-March) to that level.
7. Fine imagery: Esri Wayback, with the true capture date from its metadata, so each photo has a lake level.

## Lake bed as a GeoTIFF, and REM

`data/export/mosul_lakebed_10m.tif` (from `12_geotiff`): UTM 38N, 10 m pixels, heights in metres in the DAHITI altimetry datum, no data where the bed was never seen dry or never seen wet (about 290 to 326 m is covered).

The "Hauteur par rapport à l'eau" view is this model minus the lake level. A relative elevation model (REM) does the same along a river, where the water surface slopes and must be interpolated first. The lake is flat, so no such step is needed here.

## Relief tools

The Relief tab layers shading, local relief, slope, height and contours over the photo, each with its own opacity. Everything is computed in the browser from raw heights (`terrainLayer` and `makeTerrain` in `site/template.html`).

- Mosul: our 10 m lakebed below 326 m, blended into Copernicus DEM GLO-30 around it. `23_terrain` writes `site/assets/terrain.bin`, loaded only when a tool is used. It lowers nothing by hand: the 1.2 m offset between the two is measured on ground seen by both.
- France: IGN LiDAR HD heights at 50 cm, requested live for the current view, with RGE ALTI where LiDAR is missing.
- Local relief is the height minus the surrounding average, divided by how rough the surroundings are. It shows shapes, not measured heights.

## France

The France tab covers six places drowned by reservoirs. IGN layers load live: aerial photos of 1950-1965, yearly photos, LiDAR HD ground model.

1. The outline of the houses is traced by eye on the 1950-1965 photo (`data/france.json`).
2. `20_france` reads every Sentinel-2 date since 2017 without cloud over the outline, and measures the dry share (about 10 minutes).
3. `21_france_views` removes isolated dry readings, which are mostly undetected cloud, then counts by year and month and cuts out the lowest-water image.
4. `22_lidar_relief` reprocesses the raw LiDAR HD heights over Nuisement, flown at low water between January and March 2025. Each point is shown against the average within about 8 m, so features a few centimetres to a few decimetres high stand out. Lanes and platforms appear. The lanes match the 1950-1965 photo. This is a reading of the image, not proof of remains. The shoreline is traced by hand, because the model fills water with flat triangles. Only the northern half of the lake was flown at low water.

The page opens on the most telling fine image of each place (LiDAR relief, or an IGN photo at 20 to 50 cm). Sentinel-2, at 10 m per pixel, dates the emergences and stays available as a wide view.

The lowest-water images were checked by eye. Nuisement, Ubaye and Savines come out most years. Champaubert only partly. Les Salles and the Chartreuse de Vaucluse never did between 2017 and 2026. Dry ground does not mean ruins remain. LiDAR does not see through the lakes: of the six, only Nuisement shows drowned ground.

```sh
.venv/bin/python pipeline/20_france.py && .venv/bin/python pipeline/21_france_views.py && .venv/bin/python pipeline/22_lidar_relief.py && .venv/bin/python pipeline/05_build.py
```

## Projections

The map displays in Web Mercator (EPSG:3857), as do the Esri and IGN tiles. Measurements are not made in it: Mosul uses UTM 38N (EPSG:32638), French villages use the Sentinel-2 UTM 31N grid (EPSG:32631). IGN source data is Lambert-93 (EPSG:2154).

Capture dates shown on the map are read live at the centre of the view, from Esri metadata and IGN flight records. Another date can apply elsewhere on screen.

## Checks

- Old and recent IGN photos: image matching over 49 windows per village gives a median offset of 3 to 7 m, and under 15 m for nine windows in ten. Few windows matched at Nuisement (7) and Champaubert (10), where the land changed most.

- Shoreline: against 50 cm images of 9 October 2010, which predate all the scenes used. Median offset 10 m over 7 windows; level read from the photos 309.8 m, altimetry 309.9 m. The other dates in `shore_check.json` are not usable as is: the simple colour rule confuses turbid water and vegetation.
- Level read from images agreed with altimetry within about 0.3 m in mid-November 2026. December values are less certain (wet ground).
- Kemune was reported above water in 2010, 2013, autumn 2018 and January to February 2022. The model has it dry in all four. This tests one site, and only that it was dry when seen, not when it was flooded.

- Photo dates: `13_check_dates` compares the shore in each photo with the lake level on its published date. Photos dated 7 September 2014 and 21 October 2019 show a much higher lake, so `05_build` drops them. Landsat 8 shows Kemune under water on 27 July 2014 and dry from 12 August to 15 October 2014, which supports the altimetry and not the photo date. The test cannot judge windows that are all water, and turbid water misleads it.

## Limits

- Most sites are still a single point: a mound can surface earlier or later than its value.
- Kemune levels come from an outline of what we read as the excavation areas, not the extent of the city. The outline is not published; the map shows the point from Titolo.
- Khirbet Hatara, Tell Sha'bu and Tell Kutan could not be outlined: nothing recognisable at the published point.
- Years are inferred from lake level, not observed. The winter outlook is a frequency, not a validated forecast.
- Site positions are those already published by Titolo. Features we spotted ourselves are kept out of this repository and shown to archaeologists first.

## Sources

Sites: Titolo 2021, doi:10.3390/rs13040786, CC BY 4.0. Font: VG5000 by Justin Bihan, Velvetyne, SIL OFL 1.1 (`site/assets/VG5000-LICENSE.txt`). Figures: Outfit, SIL OFL 1.1 (`site/assets/Outfit-LICENSE.txt`). Terrain: Copernicus DEM GLO-30, © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA; all rights reserved. Lake levels: DAHITI, DGFI-TUM, for non-commercial use; cite Schwatke et al. 2015, doi:10.5194/hess-19-4345-2015. France: IGN-F/Géoportail, Licence Ouverte Etalab 2.0. Imagery: Copernicus Sentinel-2 via Earth Search; Esri World Imagery Wayback, displayed live and not stored (check terms before publishing).
