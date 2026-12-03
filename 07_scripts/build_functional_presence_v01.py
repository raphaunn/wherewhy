# where&why | Run in QGIS Python Console editor (QGIS >= 3.20)
# Read-only inputs; adds new layers, never replaces an existing layer.
from pathlib import Path
from collections import defaultdict, Counter
import csv, math, re, sqlite3
from qgis.core import (QgsProject, QgsVectorLayer, QgsSpatialIndex, QgsFeature,
                       QgsField, QgsGeometry, QgsWkbTypes, QgsVectorFileWriter)
from qgis.PyQt.QtCore import QVariant


def main():
    project = QgsProject.instance()
    if not project.fileName():
        raise RuntimeError('Save the QGIS project in 09_qgis first.')
    root = Path(project.fileName()).resolve().parent.parent
    base = root / '02_data_processed/ww_lisboa_base.gpkg'
    func = root / '02_data_processed/ww_lisboa_functional.gpkg'
    dest = root / '03_indicators/ww_lisboa_indicators.gpkg'
    qa = root / '08_documentation/qa_functional_presence_v01.csv'
    taxonomy = root / '08_documentation/ww_functional_taxonomy_v01.csv'
    for path in (base, func, dest, taxonomy):
        if not path.is_file():
            raise RuntimeError(f'Missing file: {path}')
    with taxonomy.open(encoding='utf-8-sig', newline='') as f:
        mapping = {}
        for r in csv.DictReader(f):
            if r['fclass'] in mapping:
                raise RuntimeError('Duplicate taxonomy class: ' + r['fclass'])
            mapping[r['fclass']] = r['ww_family']
    def load(path, name, fields):
        l = QgsVectorLayer(f'{path}|layername={name}', name, 'ogr')
        if not l.isValid() or l.crs().authid() != 'EPSG:3763':
            raise RuntimeError(f'Invalid spatial layer or CRS: {name}')
        if not set(fields).issubset(l.fields().names()):
            raise RuntimeError(f'Missing fields: {name}: {set(fields)-set(l.fields().names())}')
        return l
    names = [f'functional_presence_grid_{res}m_v01' for res in (250,125)]
    with sqlite3.connect(str(dest)) as db:
        existing = {r[0] for r in db.execute('SELECT table_name FROM gpkg_contents')}
    if existing.intersection(names) or qa.exists():
        raise RuntimeError('Output already exists. Preserve or remove the generated outputs explicitly before rerunning.')
    sources = {}
    for prefix,name in [('poi','functional_pois_points_v01'),('tr','functional_transport_points_v01')]:
        l=load(func,name,['osm_id','fclass','ww_family'])
        rows=[]
        for f in l.getFeatures():
            oid,cls,fam = [str(f[k]) for k in ('osm_id','fclass','ww_family')]
            geom=f.geometry()
            if oid in ('','NULL','None') or mapping.get(cls)!=fam or not re.fullmatch(r'[a-z0-9_]+',cls) or not re.fullmatch(r'[a-z0-9_]+',fam):
                raise RuntimeError(f'Invalid classification or ID in {name}: {oid}, {cls}, {fam}')
            if geom.isEmpty() or geom.isMultipart() or QgsWkbTypes.geometryType(geom.wkbType()) != QgsWkbTypes.PointGeometry:
                raise RuntimeError(f'Expected a single point in {name}: {oid}')
            rows.append((oid,cls,fam,QgsGeometry(geom)))
        sources[prefix] = rows
        print(f'INPUT {name}: {len(rows)} rows')
    specs=[]
    for p,rows in sources.items():
        specs += [(p,'f',x) for x in sorted({r[2] for r in rows})]
        specs += [(p,'c',x) for x in sorted({r[1] for r in rows})]
    def field(spec):
        return '_'.join(spec)+'_n'
    qa_rows=[]; results={}; memlayers=[]
    for res,expected in [(250,1728),(125,6648)]:
        grid=load(base,f'analysis_grid_{res}m_v01',['grid_id','grid_area_m2','coverage_ratio'])
        cells={f.id():f for f in grid.getFeatures()}
        ids={fid:str(f['grid_id']) for fid,f in cells.items()}
        if len(cells)!=expected or len(set(ids.values()))!=expected or any(not re.fullmatch(fr'g{res}_-?\d+_-?\d+',v) for v in ids.values()):
            raise RuntimeError(f'Grid count/IDs invalid for {res}m; correct prefixes first.')
        index=QgsSpatialIndex(grid.getFeatures())
        geoms={fid:f.geometry() for fid,f in cells.items()}
        areas={fid:float(f['grid_area_m2']) for fid,f in cells.items()}
        for fid,area in areas.items():
            if not math.isfinite(area) or area<=0 or abs(area-geoms[fid].area())>max(0.001,area*1e-7):
                raise RuntimeError(f'Invalid grid area: {ids[fid]}')
        sets=defaultdict(set); totals={}; assigned_by_id={}; bounds=Counter(); outside=Counter()
        for p,rows in sources.items():
            for oid,cls,fam,geom in rows:
                hits=[fid for fid in index.intersects(geom.boundingBox()) if geoms[fid].intersects(geom)]
                if not hits:
                    outside[p]+=1; continue
                if len(hits)>1: bounds[p]+=1
                fid=min(hits,key=lambda k:ids[k])  # deterministic boundary tie
                key=(p,oid)
                if key in assigned_by_id and assigned_by_id[key]!=fid:
                    raise RuntimeError(f'Same source ID in different cells: {key}')
                assigned_by_id[key]=fid
                sets[(fid,p,'f',fam)].add(oid)
                sets[(fid,p,'c',cls)].add(oid)
        for spec in specs:
            total=sum(len(sets.get((fid,*spec),())) for fid in cells)
            totals[spec]=total
            qa_rows.append([res,*spec,field(spec),total,expected,''])
        for p in sources:
            qa_rows.append([res,p,'qa','boundary_records','',bounds[p],expected,'Assigned once; lexicographically smallest grid_id'])
            qa_rows.append([res,p,'qa','outside_records','',outside[p],expected,'Rows not intersecting any grid cell'])
        pilot=load(dest,f'functional_grid_{res}m_v01',['grid_id','food_service_pt_n'])
        pv={str(f['grid_id']):float(f['food_service_pt_n']) for f in pilot.getFeatures()}
        if len(pv)!=expected or set(pv)!=set(ids.values()):
            raise RuntimeError(f'Pilot grid IDs mismatch: {res}m')
        differences=sum(abs(pv[ids[fid]]-len(sets.get((fid,'poi','f','food_service'),())))>1e-9 for fid in cells)
        print(f'{res}m: {expected} cells; food_service = {totals[("poi","f","food_service")]}; pilot mismatches = {differences}')
        if differences or totals[('poi','f','food_service')]!=4330:
            raise RuntimeError(f'Food-service pilot differs at {res}m; investigate before proceeding.')
        results[res]=totals
        name=f'functional_presence_grid_{res}m_v01'
        out=QgsVectorLayer('MultiPolygon?crs=EPSG:3763',name,'memory')
        provider=out.dataProvider()
        fields=[QgsField('grid_id',QVariant.String,len=50),QgsField('grid_area_m2',QVariant.Double),QgsField('coverage_ratio',QVariant.Double)]
        fields += [QgsField(field(s),QVariant.Int) for s in specs]
        family_specs=[s for s in specs if s[1]=='f']
        fields += [QgsField('_'.join(s)+'_density_km2',QVariant.Double) for s in family_specs]
        if not provider.addAttributes(fields): raise RuntimeError('Cannot create fields')
        out.updateFields(); batch=[]
        for fid,f in cells.items():
            geom=QgsGeometry(geoms[fid]); geom.convertToMultiType()
            row=QgsFeature(out.fields()); row.setGeometry(geom)
            row.setAttributes([ids[fid],areas[fid],float(f['coverage_ratio'])]+[len(sets.get((fid,*s),())) for s in specs]+[len(sets.get((fid,*s),()))*1e6/areas[fid] for s in family_specs])
            batch.append(row)
        ok,_=provider.addFeatures(batch)
        if not ok or out.featureCount()!=expected: raise RuntimeError('Cannot populate output grid')
        out.updateExtents(); memlayers.append(out)
    if results[250]!=results[125]:
        differing=[s for s in specs if results[250][s]!=results[125][s]]
        raise RuntimeError(f'Counts differ between resolutions: {differing}')
    for out in memlayers:
        options=QgsVectorFileWriter.SaveVectorOptions()
        options.driverName='GPKG'; options.fileEncoding='UTF-8'; options.layerName=out.name()
        options.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer
        result=QgsVectorFileWriter.writeAsVectorFormatV3(out,str(dest),project.transformContext(),options)
        if result[0]!=QgsVectorFileWriter.NoError: raise RuntimeError(str(result))
        saved=load(dest,out.name(),['grid_id','poi_f_food_service_n'])
        if saved.featureCount()!=out.featureCount(): raise RuntimeError('Saved feature count mismatch')
        print('SAVED:',out.name())
    with qa.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f); w.writerow(['resolution_m','source','level','category','field','sum_or_count','grid_count','notes']); w.writerows(qa_rows)
    print('QA SAVED:',qa)
    print('SUCCESS: both grids passed count and pilot checks. Add the new layers from Browser.')

main()
