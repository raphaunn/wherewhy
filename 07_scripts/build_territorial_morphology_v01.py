# where&why | Run in QGIS Python Console editor. No extra packages.
from pathlib import Path
from collections import defaultdict, Counter
import csv, math, re, sqlite3
from qgis.core import (QgsProject, QgsVectorLayer, QgsSpatialIndex, QgsFeature,
                       QgsField, QgsGeometry, QgsWkbTypes, QgsVectorFileWriter)
from qgis.PyQt.QtCore import QVariant
LAND={'residential':('residential',),'commercial_retail':('commercial','retail'),
      'industrial':('industrial',),'green_recreation':('grass','scrub','forest','park','meadow','heath','recreation_ground'),
      'agriculture':('allotments','farmland','farmyard','orchard','vineyard'),
      'military':('military',),'cemetery':('cemetery',),'landfill':('landfill',)}
WATER={'water_open':('water','reservoir','riverbank','dock'),'wetland':('wetland','wetland_tidalflat','wetland_saltmarsh','wetland_reedbed')}
SPECS=('building_footprint',)+tuple('land_'+k for k in LAND)+('land_mapped',)+tuple(WATER)


def main():
    print('START: where&why territorial morphology v01',flush=True)
    project=QgsProject.instance()
    if not project.fileName(): raise RuntimeError('Save project in 09_qgis first.')
    root=Path(project.fileName()).resolve().parent.parent
    base=root/'02_data_processed/ww_lisboa_base.gpkg'; osm=root/'02_data_processed/ww_lisboa_osm_tm06.gpkg'
    dest=root/'03_indicators/ww_lisboa_indicators.gpkg'; doc=root/'08_documentation'
    qa=doc/'qa_territorial_morphology_v01.csv'; dictionary=doc/'territorial_morphology_dictionary_v01.csv'; profile=doc/'land_water_profile_v01.csv'
    names={f'territorial_morphology_grid_{r}m_v01' for r in (250,125)}
    for p in (base,osm,dest):
        if not p.is_file(): raise RuntimeError('Missing file: '+str(p))
    if not doc.is_dir(): raise RuntimeError('Missing documentation directory')
    with sqlite3.connect(str(dest)) as db: existing={r[0] for r in db.execute('SELECT table_name FROM gpkg_contents')}
    if existing & names or any(p.exists() for p in (qa,dictionary,profile)): raise RuntimeError('Output exists; inspect/preserve before rerunning. No overwrite.')
    def load(path,name,fields=()):
        l=QgsVectorLayer(f'{path}|layername={name}',name,'ogr')
        if not l.isValid() or l.crs().authid()!='EPSG:3763': raise RuntimeError('Invalid layer or CRS: '+name)
        missing=set(fields)-set(l.fields().names())
        if missing: raise RuntimeError(f'Missing fields: {name}: {missing}')
        return l
    def union(parts,label):
        if not parts: raise RuntimeError('Empty union input: '+label)
        u=parts[0] if len(parts)==1 else QgsGeometry.unaryUnion(parts)
        if u.isNull() or u.isEmpty() or not u.isGeosValid(): raise RuntimeError(f'Union failed: {label}: {u.lastError()}')
        return u
    def union_area(parts,label,chunked=False):
        if not parts: return 0.
        if chunked and len(parts)>2000: parts=[union(parts[i:i+2000],label) for i in range(0,len(parts),2000)]
        a=union(parts,label).area()
        if not math.isfinite(a) or a<0: raise RuntimeError('Invalid area: '+label)
        return a
    study=load(base,'study_area'); city=union([f.geometry() for f in study.getFeatures()],'study_area'); city_area=city.area()
    qa_rows=[]; dict_rows=[]; profile_rows=[]; datasets={}
    def metric(res,name,value,notes=''): qa_rows.append([res,name,value,notes])
    metric('municipality','study_area_m2',city_area)
    land_map={c:'land_'+k for k,cs in LAND.items() for c in cs}; water_map={c:k for k,cs in WATER.items() for c in cs}
    for name,expected,mapping in [('osm_buildings',80637,{'building':'building_footprint'}),('osm_landuse',7293,land_map),('osm_water',462,water_map)]:
        layer=load(osm,name,['fclass']+(['type'] if name=='osm_buildings' else [])); ix=QgsSpatialIndex(); records={}; counts=Counter(); empty_type=0
        for f in layer.getFeatures():
            cls=str(f['fclass']); g=f.geometry()
            if cls not in mapping: raise RuntimeError(f'Unexpected class: {name}: {cls}')
            if g.isEmpty() or QgsWkbTypes.geometryType(g.wkbType())!=QgsWkbTypes.PolygonGeometry or not g.isGeosValid(): raise RuntimeError(f'Invalid geometry: {name}, fid={f.id()}')
            if not ix.addFeature(f): raise RuntimeError(f'Cannot index: {name}, fid={f.id()}')
            records[f.id()]=(mapping[cls],QgsGeometry(g)); counts[cls]+=1
            if name=='osm_buildings' and str(f['type']).strip() in ('','NULL','None'): empty_type+=1
        if len(records)!=expected: raise RuntimeError(f'Unexpected feature count: {name}: {len(records)} != {expected}')
        datasets[name]=(ix,records)
        for cls,n in sorted(counts.items()): profile_rows.append([name,cls,mapping[cls],n])
        metric('context',name+'_records',len(records))
        if name=='osm_buildings': metric('context','building_type_unspecified_records',empty_type)
        print(f'INPUT {name}: {len(records)} rows, {len(counts)} classes',flush=True)
    def areas(geom,label,chunked=False):
        parts=defaultdict(list); engine=QgsGeometry.createGeometryEngine(geom.constGet()); engine.prepareGeometry()
        for name,(ix,records) in datasets.items():
            for fid in ix.intersects(geom.boundingBox()):
                key,g=records[fid]
                if not engine.intersects(g.constGet()): continue
                part=g if engine.contains(g.constGet()) else g.intersection(geom)
                if part.isNull(): raise RuntimeError(f'Intersection failed: {label}, {name}, {fid}: {part.lastError()}')
                if part.isEmpty() or part.area()<=0: continue
                parts[key].append(part)
                if name=='osm_landuse': parts['land_mapped'].append(part)
        return {k:union_area(parts[k],label+' '+k,chunked) for k in SPECS}
    reference=areas(city,'municipality',True)
    for k,a in reference.items(): metric('municipality',k+'_area_m2',a,'Union of source polygons clipped to study_area')
    print('Municipal union-area references calculated.',flush=True)
    fields=[]
    for k in SPECS:
        for suffix,unit,definition in [('area_m2','m2','Union area of mapped polygons in clipped cell'),('share','ratio','Union area divided by actual clipped cell area')]:
            n=k+'_'+suffix; fields.append(QgsField(n,QVariant.Double)); dict_rows.append([n,unit,definition,k,'Zero = no mapped area. OSM is not exhaustive; overlapping groups are not exclusive. Not availability, access or legal permission.'])
    outputs=[]; totals_by_res={}
    for res,expected in [(250,1728),(125,6648)]:
        grid=load(base,f'analysis_grid_{res}m_v01',['grid_id','grid_area_m2','coverage_ratio']); presence=load(dest,f'functional_presence_grid_{res}m_v01',['grid_id'])
        ids=[str(f['grid_id']) for f in presence.getFeatures()]
        if len(ids)!=expected or len(set(ids))!=expected: raise RuntimeError(f'Presence grid count/ID mismatch: {res}')
        out=QgsVectorLayer('MultiPolygon?crs=EPSG:3763',f'territorial_morphology_grid_{res}m_v01','memory'); provider=out.dataProvider()
        if not provider.addAttributes([QgsField('grid_id',QVariant.String,len=50),QgsField('grid_area_m2',QVariant.Double),QgsField('coverage_ratio',QVariant.Double)]+fields): raise RuntimeError('Cannot create fields')
        out.updateFields(); rows=[]; seen=set(); totals=defaultdict(float); grid_area=0.
        for i,f in enumerate(grid.getFeatures(),1):
            gid=str(f['grid_id']); geom=f.geometry(); area=float(f['grid_area_m2']); coverage=float(f['coverage_ratio'])
            if gid in seen or not re.fullmatch(fr'g{res}_-?\d+_-?\d+',gid): raise RuntimeError('Invalid or duplicate ID: '+gid)
            if geom.isEmpty() or not geom.isGeosValid() or not math.isfinite(area) or area<=0 or abs(area-geom.area())>max(.001,area*1e-7) or not math.isfinite(coverage) or abs(coverage-area/(res*res))>.00051: raise RuntimeError('Invalid grid geometry/area/coverage: '+gid)
            seen.add(gid); grid_area+=area; data=areas(geom,gid); tol=max(.001,area*1e-7)
            if any(not math.isfinite(a) or a<0 or a>area+tol for a in data.values()): raise RuntimeError('Area outside cell bounds: '+gid)
            if any(data['land_'+k]>data['land_mapped']+tol for k in LAND) or data['land_mapped']>sum(data['land_'+k] for k in LAND)+tol: raise RuntimeError('Land union inconsistency: '+gid)
            vals=[]
            for k in SPECS:
                a=min(data[k],area); totals[k]+=a; vals.extend([a,a/area])
            fo=QgsFeature(out.fields()); og=QgsGeometry(geom)
            if not og.isMultipart(): og.convertToMultiType()
            fo.setGeometry(og); fo.setAttributes([gid,area,area/(res*res)]+vals); rows.append(fo)
            if i%500==0: print(f'{res}m: {i}/{expected} cells calculated',flush=True)
        if len(seen)!=expected or seen!=set(ids): raise RuntimeError(f'Grid ID mismatch: {res}m')
        if abs(grid_area-city_area)>max(1.,city_area*1e-7): raise RuntimeError(f'Grid area does not conserve municipal area: {res}m')
        metric(res,'grid_count',len(seen)); metric(res,'grid_area_m2',grid_area)
        for k in SPECS:
            diff=totals[k]-reference[k]; metric(res,k+'_area_m2',totals[k],f'Municipal reference={reference[k]}; difference={diff}')
            if abs(diff)>max(1.,reference[k]*1e-6): raise RuntimeError(f'Area conservation failed: {res}m, {k}, difference={diff}')
        ok,_=provider.addFeatures(rows)
        if not ok or out.featureCount()!=expected: raise RuntimeError('Cannot populate: '+out.name())
        out.updateExtents(); outputs.append((out,expected)); totals_by_res[res]=totals
        print(f'{res}m: {expected} cells; all area and share checks passed',flush=True)
    for k in SPECS:
        diff=totals_by_res[250][k]-totals_by_res[125][k]; metric('cross_resolution',k+'_difference_m2',diff)
        if abs(diff)>max(1.,reference[k]*1e-6): raise RuntimeError('Cross-resolution area mismatch: '+k)
    for out,expected in outputs:
        with sqlite3.connect(str(dest)) as db:
            if db.execute('SELECT 1 FROM gpkg_contents WHERE table_name=?',(out.name(),)).fetchone(): raise RuntimeError('Output appeared during calculation: '+out.name())
        opt=QgsVectorFileWriter.SaveVectorOptions(); opt.driverName='GPKG'; opt.fileEncoding='UTF-8'; opt.layerName=out.name(); opt.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer
        result=QgsVectorFileWriter.writeAsVectorFormatV3(out,str(dest),project.transformContext(),opt)
        if result[0]!=QgsVectorFileWriter.NoError: raise RuntimeError(str(result))
        with sqlite3.connect(str(dest)) as db: count=db.execute('SELECT COUNT(*), COUNT(DISTINCT grid_id) FROM "'+out.name()+'"').fetchone()
        if count!=(expected,expected): raise RuntimeError('Saved count/ID mismatch: '+out.name())
        print('SAVED:',out.name(),flush=True)
    def write(path,header,rows):
        with path.open('x',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f); w.writerow(header); w.writerows(rows)
        print('SAVED:',path.name,flush=True)
    write(qa,['resolution_m','metric','value','notes'],qa_rows)
    write(dictionary,['field','unit','definition','group','limitation'],dict_rows)
    write(profile,['source_layer','fclass','morphology_group','records_context'],profile_rows)
    print('SUCCESS: both morphology grids passed area conservation and share checks.',flush=True)

# Explicit entry point regardless of __name__ in QGIS editor exec(compile(...)).
main()
