# ArcGIS Study Area Map Generator

This project makes a three-panel study area map for a US state, county and research site. I designed it so that the input section is the only part most users need to change.

## Getting started

Use ArcGIS Pro 3.2 or newer with its ArcPy environment. Open a project, import or open the notebook, edit the settings cell and run all cells. Alternatively paste the Python script into a Pro notebook. Internet access is needed for the first Census boundary download and Esri World Imagery. No Google API key is needed.

## Inputs

Enter STATE, COUNTY and OUTPUT_FOLDER. Leave ORTHOMOSAIC, FIELD_BOUNDARY and FIELD_GRIDS empty if you do not have them. Supply both LATITUDE and LONGITUDE in decimal degrees to zoom to a specific location without a raster. BUFFER_METERS controls the initial extent around that point. A field boundary takes precedence over the raster for the zoom extent; either takes precedence over coordinates. With only state and county, the third panel shows county imagery, not an inferred field location.

## Results

Each run creates a separate folder with an APRX copy, file geodatabase, settings JSON and PNG, TIFF and PDF exports (600 DPI by default). The imagery remains an online basemap; local rasters are referenced, not copied. Keep source data available. Retain imagery credits and check publication permissions.

## Editing the layout

Open the generated layout in ArcGIS Pro. Activate Study Field Frame to zoom or pan. Add an orthomosaic using Add Data in the Field map. Close activation. Scale bars are native when installed styles support creation. Coordinate labels, ticks, borders and leader lines are editable graphics, not dynamic graticules or extent indicators. After moving or zooming a frame, remove outdated graphics and insert a native graticule (15 arcseconds, no gridlines) and extent indicators from the Insert tab. County-only mode omits the field leader because no actual field is known. Broad extents use a coarser coordinate interval to avoid crowding.

## Notes

Administrative boundaries come from the 2024 US Census cartographic boundary files. The default layout is A4 landscape. This code was syntax-checked but not executed in ArcGIS Pro; style availability, symbol formatting, basemap access and exports need local testing. Check map alignment, labels, scale units and source attribution before publication.
