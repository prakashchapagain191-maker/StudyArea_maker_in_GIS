# Run in an ArcGIS Pro notebook (ArcGIS Pro 3.2 or newer recommended).
import arcpy, os, math, json, zipfile, urllib.request, uuid
from pathlib import Path

# ===================== USER SETTINGS =====================
STATE = 'Minnesota'
COUNTY = 'Clay'
ORTHOMOSAIC = ''  # Optional GeoTIFF
LATITUDE = None  # Decimal degrees, e.g. 47.0; use both or neither
LONGITUDE = None
BUFFER_METERS = 500  # Half-width around supplied coordinates
BASEMAP = 'World Imagery'
FIELD_BOUNDARY = ''  # Optional shapefile or geodatabase feature class
FIELD_GRIDS = ''
OUTPUT_FOLDER = r'D:\Study_Area_Map'
DPI = 600
FONT = 'Arial'
FONT_SIZE = 9
INTERVAL_SECONDS = 15
LABEL_OFFSET_PT = 5
SHOW_CONNECTORS = True
SHOW_COORDINATES = True
SHOW_SCALE_BARS = True
SHOW_NORTH_ARROW = True
# Optional native layout template containing a configured graticule.
# See README for how to use a template manually after generation.
# =========================================================

def main():
    arcpy.env.overwriteOutput = True
    if ORTHOMOSAIC and not arcpy.Exists(ORTHOMOSAIC):
        raise ValueError('Orthomosaic not found: ' + ORTHOMOSAIC)
    for p in (FIELD_BOUNDARY, FIELD_GRIDS):
        if p and not arcpy.Exists(p): raise ValueError('Input not found: '+p)
    root = Path(OUTPUT_FOLDER); root.mkdir(parents=True, exist_ok=True)
    run = root / ('StudyArea_'+uuid.uuid4().hex[:8]); run.mkdir()
    cache = root / 'census_2024'; cache.mkdir(exist_ok=True)
    stem = 'cb_2024_us_county_500k'
    shp = cache / (stem+'.shp')
    if not shp.exists():
        z = cache / (stem+'.zip')
        urllib.request.urlretrieve('https://www2.census.gov/geo/tiger/GENZ2024/shp/'+stem+'.zip', str(z))
        with zipfile.ZipFile(z) as f: f.extractall(cache)
    # State FIPS codes, including DC and Puerto Rico.
    names = 'Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|District of Columbia|Florida|Georgia|Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming|Puerto Rico'.split('|')
    codes = '01 02 04 05 06 08 09 10 11 12 13 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30 31 32 33 34 35 36 37 38 39 40 41 42 44 45 46 47 48 49 50 51 53 54 55 56 72'.split()
    fips = dict(zip([n.casefold() for n in names],codes)).get(STATE.strip().casefold())
    if not fips: raise ValueError('Unknown state: '+STATE)
    gdb = str(run/'StudyArea.gdb'); arcpy.management.CreateFileGDB(str(run),'StudyArea.gdb')
    state_fc = os.path.join(gdb,'StateCounties'); county_fc = os.path.join(gdb,'SelectedCounty')
    arcpy.analysis.Select(str(shp),state_fc, "STATEFP = '"+fips+"'")
    matches = [(oid,n) for oid,n,full in arcpy.da.SearchCursor(state_fc,['OID@','NAME','NAMELSAD']) if COUNTY.strip().casefold() in (n.casefold(),full.casefold())]
    if len(matches)!=1: raise ValueError('County not uniquely matched. Available names: '+', '.join(sorted(r[0] for r in arcpy.da.SearchCursor(state_fc,['NAMELSAD']))))
    arcpy.analysis.Select(state_fc,county_fc,arcpy.Describe(state_fc).OIDFieldName+' = '+str(matches[0][0]))
    wgs = arcpy.SpatialReference(4326)
    county_geom = next(arcpy.da.SearchCursor(county_fc,['SHAPE@']))[0]
    if (LATITUDE is None) != (LONGITUDE is None):
        raise ValueError('Supply both latitude and longitude, or neither.')
    if LATITUDE is not None and not (-90 <= LATITUDE <= 90 and -180 <= LONGITUDE <= 180):
        raise ValueError('Invalid decimal-degree coordinates.')
    if BUFFER_METERS <= 0: raise ValueError('BUFFER_METERS must be positive.')
    source = FIELD_BOUNDARY or ORTHOMOSAIC
    county_only = not source and LATITUDE is None
    if source:
        desc = arcpy.Describe(source); sr = desc.spatialReference
        if sr.name == 'Unknown': raise ValueError('Study data must have a defined coordinate system.')
        center = arcpy.PointGeometry(arcpy.Point((desc.extent.XMin+desc.extent.XMax)/2,(desc.extent.YMin+desc.extent.YMax)/2),sr).projectAs(wgs)
    elif LATITUDE is not None:
        center = arcpy.PointGeometry(arcpy.Point(LONGITUDE,LATITUDE),wgs)
    else:
        center = arcpy.PointGeometry(county_geom.labelPoint,county_geom.spatialReference).projectAs(wgs)
        print('County-only mode: no study site specified. Zoom to your site later.')
    lon,lat = center.firstPoint.X,center.firstPoint.Y
    if not county_only and not county_geom.contains(center.projectAs(county_geom.spatialReference)):
        print('WARNING: study center is outside selected generalized county boundary.')
    # Local UTM gives metric map coordinates for most US locations.
    zone = min(60,max(1,int((lon+180)//6)+1)); local = arcpy.SpatialReference((32600 if lat>=0 else 32700)+zone)
    aprx = arcpy.mp.ArcGISProject('CURRENT'); tag = run.name[-8:]
    def newmap(name, crs):
        m=aprx.createMap(name+' '+tag,'MAP'); m.spatialReference=crs
        for l in m.listLayers(): m.removeLayer(l)
        return m
    a=newmap('State',arcpy.SpatialReference(5070)); b=newmap('County',local); c=newmap('Field',local)
    def polygon(m,p,fill,outline,width):
        l=m.addDataFromPath(p); s=l.symbology
        s.updateRenderer('SimpleRenderer'); s.renderer.symbol.color={'RGB':fill}; s.renderer.symbol.outlineColor={'RGB':outline}; s.renderer.symbol.outlineWidth=width; l.symbology=s; return l
    al=polygon(a,state_fc,[230,230,224,100],[120,120,120,100],0.4)
    polygon(a,county_fc,[196,70,55,100],[80,40,40,100],0.8)
    bl=polygon(b,county_fc,[230,230,224,100],[100,100,100,100],0.7)
    try:
        c.addBasemap(BASEMAP)
    except Exception as ex:
        print('Basemap unavailable:',ex)
    cl=polygon(c,county_fc,[0,0,0,0],[255,255,255,100],0.8)
    if ORTHOMOSAIC: cl=c.addDataFromPath(ORTHOMOSAIC)
    if FIELD_BOUNDARY: cl=polygon(c,FIELD_BOUNDARY,[0,0,0,0],[255,220,0,100],1.2)
    if FIELD_GRIDS: polygon(c,FIELD_GRIDS,[0,0,0,0],[255,255,255,100],0.8)
    layout=aprx.createLayout(29.7,21,'CENTIMETER','Study Area '+tag)
    def rect(x,y,w,h):
        return arcpy.Polygon(arcpy.Array([arcpy.Point(x,y),arcpy.Point(x+w,y),arcpy.Point(x+w,y+h),arcpy.Point(x,y+h),arcpy.Point(x,y)]))
    def frame(m,l,x,y,w,h,name):
        f=layout.createMapFrame(rect(x,y,w,h),m,name); f.camera.heading=0
        f.camera.setExtent(f.getLayerExtent(l,False,True)); f.camera.scale*=1.10; return f
    A=frame(a,al,1.2,11.3,9.0,8.0,'State Frame')
    B=frame(b,bl,1.2,1.7,9.0,8.0,'County Frame')
    C=frame(c,cl,13.0,1.7,15.0,17.6,'Study Field Frame')
    if not source and not county_only:
        q=center.projectAs(local).firstPoint; d=BUFFER_METERS
        C.camera.setExtent(arcpy.Extent(q.X-d,q.Y-d,q.X+d,q.Y+d))
    def label(x,y,t,size=FONT_SIZE,angle=0):
        e=aprx.createTextElement(layout,arcpy.Point(x,y),'POINT',t,size,FONT,'Regular'); e.elementRotation=angle; return e
    def line(points,name):
        e=aprx.createGraphicElement(layout,arcpy.Polyline(arcpy.Array([arcpy.Point(*p) for p in points])),name=name)
        return e
    def border(f):
        x,y,w,h=f.elementPositionX,f.elementPositionY,f.elementWidth,f.elementHeight
        line([(x,y),(x+w,y),(x+w,y+h),(x,y+h),(x,y)],f.name+' border')
    for f in (A,B,C): border(f)
    label(1.2,19.55,'(a) '+STATE,11); label(1.2,9.95,'(b) '+COUNTY+' County',11); label(13,19.75,'(c) County imagery (select site)' if county_only else '(c) Study area',11)
    # Convert projected map coordinates to layout page coordinates (north-up frames).
    def page(f,p):
        e=f.camera.getExtent(); q=p.projectAs(f.map.spatialReference).firstPoint
        return (f.elementPositionX+(q.X-e.XMin)/(e.XMax-e.XMin)*f.elementWidth,f.elementPositionY+(q.Y-e.YMin)/(e.YMax-e.YMin)*f.elementHeight)
    def extent_box(parent,child):
        e=child.camera.getExtent(); s=child.map.spatialReference
        pts=[page(parent,arcpy.PointGeometry(arcpy.Point(x,y),s)) for x,y in [(e.XMin,e.YMin),(e.XMax,e.YMin),(e.XMax,e.YMax),(e.XMin,e.YMax)]]
        line(pts+[pts[0]],child.name+' extent (static)'); return pts
    if SHOW_CONNECTORS:
        p=extent_box(A,B); line([p[0],(1.2,9.7)],'State leader 1'); line([p[1],(10.2,9.7)],'State leader 2')
        if not county_only:
            p=extent_box(B,C); line([p[2],(13,19.3)],'Field leader 1'); line([p[1],(13,1.7)],'Field leader 2')
    # Geographic edge labels: intersect sampled meridians/parallels with the frame.
    # These are editable graphics, not a native dynamic graticule.
    def coordinates(f):
        e=f.camera.getExtent(); s=f.map.spatialReference; step=INTERVAL_SECONDS/3600
        if step<=0: raise ValueError('Interval must be positive')
        corners=[arcpy.PointGeometry(arcpy.Point(x,y),s).projectAs(wgs).firstPoint for x in (e.XMin,e.XMax) for y in (e.YMin,e.YMax)]
        lo,hi=min(p.X for p in corners),max(p.X for p in corners); bot,top=min(p.Y for p in corners),max(p.Y for p in corners)
        if (hi-lo+top-bot)/step>16:
            step=next((v/3600 for v in (30,60,120,300,600,900,1800,3600,7200,18000,36000) if (hi-lo+top-bot)/(v/3600)<=16), 20)
            print('Coordinate interval increased to',step*3600,'arcseconds to avoid crowding.')
        off=LABEL_OFFSET_PT*2.54/72; tick=0.10
        def dms(v,lat_axis):
            n=round(abs(v)*3600); d,r=divmod(n,3600); m,sec=divmod(r,60); return f'{d}°{m:02d}′{sec:02d}″'+(('N' if v>=0 else 'S') if lat_axis else ('E' if v>=0 else 'W'))
        for axis,low,high in [('lon',lo,hi),('lat',bot,top)]:
            for k in range(math.ceil(low/step),math.floor(high/step)+1):
                v=k*step
                pts=[]
                for i in range(101):
                    t=i/100; x,y=(v,bot+(top-bot)*t) if axis=='lon' else (lo+(hi-lo)*t,v)
                    pts.append(page(f,arcpy.PointGeometry(arcpy.Point(x,y),wgs)))
                x0,y0=f.elementPositionX,f.elementPositionY; x1,y1=x0+f.elementWidth,y0+f.elementHeight
                for edge in ([y0,y1] if axis=='lon' else [x0,x1]):
                    idx=1 if axis=='lon' else 0
                    for u,z in zip(pts,pts[1:]):
                        if (u[idx]-edge)*(z[idx]-edge)<=0 and z[idx]!=u[idx]:
                            t=(edge-u[idx])/(z[idx]-u[idx]); q=u[1-idx]+t*(z[1-idx]-u[1-idx])
                            if axis=='lon' and x0<=q<=x1:
                                sign=-1 if edge==y0 else 1; line([(q,edge),(q,edge+sign*tick)],'Coordinate tick'); label(q-0.55,edge+sign*(off+tick)+(0 if sign>0 else -0.25),dms(v,False))
                            elif axis=='lat' and y0<=q<=y1:
                                sign=-1 if edge==x0 else 1; line([(edge,q),(edge+sign*tick,q)],'Coordinate tick'); label(edge+sign*(off+tick),q-0.5,dms(v,True),angle=90)
                            break
    if SHOW_COORDINATES: coordinates(C)
    # Native map surrounds using installed style items; defaults vary by Pro installation.
    if SHOW_SCALE_BARS:
        styles=aprx.listStyleItems('ArcGIS 2D','SCALE_BAR','*')
        if styles:
            for f,unit in [(A,'Kilometers'),(B,'Kilometers'),(C,'Kilometers' if county_only else 'Meters')]:
                try:
                    e=layout.createMapSurroundElement(arcpy.Point(f.elementPositionX+0.4,f.elementPositionY+0.4),'SCALE_BAR',f,styles[0],f.name+' scale'); e.elementWidth=3.5
                    cim=e.getDefinition('V3'); cim.units=unit; cim.unitLabel='km' if unit=='Kilometers' else 'm'; e.setDefinition(cim)
                except Exception as ex: print('Scale bar needs manual adjustment:',ex)
        else: print('No scale bar style found; insert manually.')
    if SHOW_NORTH_ARROW:
        try:
            styles=aprx.listStyleItems('ArcGIS 2D','NORTH_ARROW','*')
            if styles: layout.createMapSurroundElement(arcpy.Point(26.8,17.8),'NORTH_ARROW',C,styles[0],'North arrow')
        except Exception as ex: print('North arrow needs manual insertion:',ex)
    aprx.saveACopy(str(run/'Study_Area_Map.aprx'))
    for ext,method in [('png','exportToPNG'),('tif','exportToTIFF'),('pdf','exportToPDF')]:
        try: getattr(layout,method)(str(run/('Study_Area_Map.'+ext)),resolution=DPI)
        except Exception as ex: print('Export failed:',ext,ex)
    (run/'Settings.json').write_text(json.dumps(dict(state=STATE,county=COUNTY,orthomosaic=ORTHOMOSAIC,longitude=None if county_only else lon,latitude=None if county_only else lat,county_only=county_only,basemap=BASEMAP,interval_seconds=INTERVAL_SECONDS),indent=2))
    print('Finished:',run)
    print('Map initialization center (not a study site in county-only mode):',lat,lon)
    print('Review layout before publication. Graphic coordinates and leaders must be rebuilt after changing map extent.')

if __name__ == '__main__': main()
