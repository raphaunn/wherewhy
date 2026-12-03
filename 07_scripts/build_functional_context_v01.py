# where&why | QGIS Python Console editor (QGIS >= 3.20)
# Read-only inputs, new outputs only. Family-level polygon coverage and Euclidean context.
from pathlib import Path
from collections import defaultdict
import csv, math, re, sqlite3
from qgis.core import (QgsProject, QgsVectorLayer, QgsSpatialIndex, QgsFeature,
                       QgsField, QgsGeometry, QgsWkbTypes, QgsVectorFileWriter,
                       QgsPointXY, QgsRectangle)
from qgis.PyQt.QtCore import QVariant

RADII = (300, 600)  # exploratory radii, not empirical catchments
MAX_DISTANCE = 1000  # nearest distance censored beyond this value


def main():
    project = QgsProject.instance()
    if not project.fileName():
        raise RuntimeError('Save your project in 09_qgis first.')
    root = Path(project.fileName()).resolve().parent.parent
    base = root / '02_data_processed/ww_lisboa_base.gpkg'
    func = root / '02_data_processed/ww_lisboa_functional.gpkg'
    dest = root / '03_indicators/ww_lisboa_indicators.gpkg'
    taxonomy = root / '08_documentation/ww_functional_taxonomy_v01.csv'
    qa = root / '08_documentation/qa_functional_context_v01.csv'
    dictionary = root / '08_documentation/functional_context_dictionary_v01.csv'
    for path in (base, func, dest, taxonomy):
        if not path.is_file(): raise RuntimeError(f'Missing file: {path}')
    names = {f'functional_{kind}_grid_{res}m_v01' for kind in ('occupation','proximity') for res in (250,125)}
    with sqlite3.connect(str(dest)) as db:
        existing = {r[0] for r in db.execute('SELECT table_name FROM gpkg_contents')}
    if existing & names or qa.exists() or dictionary.exists():
        raise RuntimeError('Output already exists. Inspect/preserve generated outputs before rerunning; no overwrite.')
    def load(path, name, fields=()):
        l = QgsVectorLayer(f'{path}|layername={name}', name, 'ogr')
        if not l.isValid() or l.crs().authid() != 'EPSG:3763':
            raise RuntimeError(f'Invalid spatial layer or CRS: {name}')
        missing = set(fields)-set(l.fields().names())
        if missing: raise RuntimeError(f'Missing fields: {name}: {missing}')
        return l
    with taxonomy.open(encoding='utf-8-sig', newline='') as f:
        mapping = {}
        for r in csv.DictReader(f):
            cls, fam = r['fclass'], r['ww_family']
            if cls in mapping or not re.fullmatch(r'[a-z0-9_]+',fam):
                raise RuntimeError(f'Invalid or repeated taxonomy class: {cls}')
            mapping[cls] = fam
    study = load(base, 'study_area')
    city = QgsGeometry.unaryUnion([f.geometry() for f in study.getFeatures()])
    if city.isEmpty() or not city.isGeosValid(): raise RuntimeError('Invalid study_area')
    layers = [('poi','pt','functional_pois_points_v01',22508),
              ('tr','pt','functional_transport_points_v01',3997),
              ('poi','poly','functional_pois_polygons_v01',6522),
              ('tr','poly','functional_transport_polygons_v01',96)]
    records = defaultdict(dict)
    for src,kind,name,expected in layers:
        l = load(func,name,['osm_id','fclass','ww_family'])
        if l.featureCount()!=expected: raise RuntimeError(f'Unexpected feature count: {name}')
        for f in l.getFeatures():
            oid,cls,fam = [str(f[k]) for k in ('osm_id','fclass','ww_family')]
            geom=f.geometry()
            if oid in ('','NULL','None') or mapping.get(cls)!=fam:
                raise RuntimeError(f'Invalid ID or classification: {name}, {oid}, {cls}, {fam}')
            expected_type = QgsWkbTypes.PointGeometry if kind=='pt' else QgsWkbTypes.PolygonGeometry
            if geom.isEmpty() or QgsWkbTypes.geometryType(geom.wkbType())!=expected_type or not geom.isGeosValid() or (kind=='pt' and geom.isMultipart()):
                raise RuntimeError(f'Invalid geometry: {name}, {oid}')
            key=(src,kind,fam)
            records[key][f.id()] = (oid,QgsGeometry(geom))
        print(f'INPUT {name}: {expected} rows')
    specs=sorted(records)
    poly_specs=[s for s in specs if s[1]=='poly']
    pt_specs=[s for s in specs if s[1]=='pt']
    if len(poly_specs)!=18 or len(pt_specs)!=19: raise RuntimeError('Unexpected family counts; inspect taxonomy.')
    indexes={}
    for s,rows in records.items():
        ix=QgsSpatialIndex(flags=QgsSpatialIndex.FlagStoreFeatureGeometries)
        for fid,(_,geom) in rows.items():
            f=QgsFeature(fid); f.setGeometry(geom)
            if not ix.addFeature(f): raise RuntimeError(f'Cannot index: {s}, {fid}')
        indexes[s]=ix
    def prefix(s): return f'{s[0]}_f_{s[2]}_{s[1]}'
    def intersect_area(s,geom):
        parts=[]
        for fid in indexes[s].intersects(geom.boundingBox()):
            g=records[s][fid][1]
            if not g.intersects(geom): continue
            part=g.intersection(geom)
            if part.isNull(): raise RuntimeError(f'Intersection failed: {s}, {fid}: {part.lastError()}')
            if not part.isEmpty() and part.area()>0: parts.append(part)
        if not parts: return 0.0
        union=parts[0] if len(parts)==1 else QgsGeometry.unaryUnion(parts)
        if union.isNull() or union.isEmpty() or not union.isGeosValid():
            raise RuntimeError(f'Union failed: {s}: {union.lastError()}')
        return union.area()
    reference={s:intersect_area(s,city) for s in poly_specs}
    print('Municipal polygon-coverage references calculated.')
    qa_rows=[]; field_rows=[]; outputs=[]; sums={}
    occ_fields=[]; prox_fields=[]
    for s in poly_specs:
        for suffix,unit,meaning in [('area_m2','m2','Union of mapped polygon footprints intersecting cell'),('share','ratio','Union area / actual clipped cell area')]:
            n=prefix(s)+'_'+suffix; occ_fields.append(n)
            field_rows.append(['occupation',n,*s,unit,meaning,'No mapped area = 0; not an exhaustive inventory'])
    for s in specs:
        n=prefix(s)+'_nearest_m'; prox_fields.append((n,QVariant.Double))
        field_rows.append(['proximity',n,*s,'m','Euclidean distance from anchor to nearest mapped geometry',f'NULL = none within {MAX_DISTANCE} m; not evidence of no activity'])
        if s[1]=='pt':
            for r in RADII:
                n=prefix(s)+f'_r{r}_n'; prox_fields.append((n,QVariant.Int))
                field_rows.append(['proximity',n,*s,'count',f'Distinct source osm_id within {r} m Euclidean radius','Zero = no mapped records in radius; not people or flows'])
    def memory(name,fields,anchor=False):
        out=QgsVectorLayer('MultiPolygon?crs=EPSG:3763',name,'memory')
        provider=out.dataProvider()
        basefields=[QgsField('grid_id',QVariant.String,len=50),QgsField('grid_area_m2',QVariant.Double),QgsField('coverage_ratio',QVariant.Double)]
        if anchor: basefields += [QgsField('anchor_x',QVariant.Double),QgsField('anchor_y',QVariant.Double),QgsField('anchor_method',QVariant.String,len=24)]
        if not provider.addAttributes(basefields+fields): raise RuntimeError('Cannot create fields: '+name)
        out.updateFields(); return out
    for res,expected in [(250,1728),(125,6648)]:
        grid=load(base,f'analysis_grid_{res}m_v01',['grid_id','grid_area_m2','coverage_ratio'])
        presence=load(dest,f'functional_presence_grid_{res}m_v01',['grid_id'])
        pids=[str(f['grid_id']) for f in presence.getFeatures()]
        cells=list(grid.getFeatures()); ids=[str(f['grid_id']) for f in cells]
        if len(cells)!=expected or len(set(ids))!=expected or len(pids)!=expected or set(pids)!=set(ids) or any(not re.fullmatch(fr'g{res}_-?\d+_-?\d+',v) for v in ids):
            raise RuntimeError(f'Grid identifiers/presence mismatch: {res}m')
        occ=memory(f'functional_occupation_grid_{res}m_v01',[QgsField(n,QVariant.Double) for n in occ_fields])
        prox=memory(f'functional_proximity_grid_{res}m_v01',[QgsField(n,t) for n,t in prox_fields],True)
        occ_rows=[]; prox_rows=[]; totals=defaultdict(float); vals=defaultdict(list); fallback=0; area_sum=0.0
        for i,(f,gid) in enumerate(zip(cells,ids),1):
            geom=f.geometry(); area=float(f['grid_area_m2']); coverage=float(f['coverage_ratio'])
            if geom.isEmpty() or not geom.isGeosValid() or not math.isfinite(area) or area<=0 or abs(area-geom.area())>max(.001,area*1e-7) or not math.isfinite(coverage) or abs(coverage-area/(res*res))>0.00051:
                raise RuntimeError(f'Invalid grid geometry/area/coverage: {gid}')
            coverage=area/(res*res)  # canonical ratio; permits 3-decimal input rounding
            area_sum+=area
            _,x,y=gid.split('_'); anchor=QgsPointXY(int(x)+res/2,int(y)+res/2)
            ag=QgsGeometry.fromPointXY(anchor); method='nominal_center'
            if not geom.contains(ag):
                ag=geom.pointOnSurface(); method='point_on_surface'; fallback+=1
                if ag.isEmpty() or not geom.contains(ag): raise RuntimeError(f'No interior anchor: {gid}')
                anchor=QgsPointXY(ag.asPoint())
            ov=[]; pv=[]
            for s in poly_specs:
                a=intersect_area(s,geom)
                if not math.isfinite(a) or a < 0 or a>area+max(.001,area*1e-7): raise RuntimeError(f'Coverage out of range: {gid}, {s}, {a}')
                a=min(a,area)  # only numerical overshoot, after bound check
                totals[s]+=a; ov.extend([a,a/area])
            for s in specs:
                ix=indexes[s]; rows=records[s]
                # Stored geometries ensure exact nearest-neighbour search for polygons.
                near=ix.nearestNeighbor(anchor,1,MAX_DISTANCE)
                ds=[rows[fid][1].distance(ag) for fid in near]
                if any(not math.isfinite(d) or d<0 for d in ds): raise RuntimeError(f'Distance error: {gid}, {s}')
                d=min(ds) if ds else None
                if d is not None and d>MAX_DISTANCE: d=None
                pv.append(d); vals[prefix(s)+'_nearest_m'].append(d)
                if s[1]=='pt':
                    rmax=max(RADII); box=QgsRectangle(anchor.x()-rmax,anchor.y()-rmax,anchor.x()+rmax,anchor.y()+rmax)
                    hitsets={r:set() for r in RADII}
                    for fid in ix.intersects(box):
                        oid,g=rows[fid]; p=g.asPoint(); dd=(p.x()-anchor.x())**2+(p.y()-anchor.y())**2
                        for r in RADII:
                            if dd<=r*r: hitsets[r].add(oid)
                    for r in RADII:
                        count=len(hitsets[r]); pv.append(count); vals[prefix(s)+f'_r{r}_n'].append(count)
                    if len(hitsets[RADII[0]])>len(hitsets[RADII[1]]) or any((bool(hitsets[r]) and (d is None or d>r+1e-7)) or (d is not None and d<r-1e-7 and not hitsets[r]) for r in RADII):
                        raise RuntimeError(f'Inconsistent radius/distance: {gid}, {s}')
            g=QgsGeometry(geom); g.convertToMultiType()
            for out,rows,attrs in [(occ,occ_rows,[gid,area,coverage]+ov),(prox,prox_rows,[gid,area,coverage,anchor.x(),anchor.y(),method]+pv)]:
                row=QgsFeature(out.fields()); row.setGeometry(g); row.setAttributes(attrs); rows.append(row)
            if i%500==0: print(f'{res}m: {i}/{expected} cells calculated',flush=True)
        if abs(area_sum-city.area())>max(.1,city.area()*1e-7): raise RuntimeError(f'Grid area does not conserve municipal area: {res}m')
        for s in poly_specs:
            diff=totals[s]-reference[s]
            if abs(diff)>max(.1,reference[s]*1e-7): raise RuntimeError(f'Polygon coverage not conserved: {res}, {s}, {diff} m2')
            qa_rows.append([res,'occupation',prefix(s)+'_area_m2',expected,totals[s],reference[s],diff,'','Municipal union area check'])
        for name,series in vals.items():
            nonnull=[v for v in series if v is not None]
            qa_rows.append([res,'proximity',name,expected,'','','',len(series)-len(nonnull),f'min={min(nonnull) if nonnull else "NA"}; max={max(nonnull) if nonnull else "NA"}'])
        qa_rows.append([res,'proximity','anchor_point_on_surface',expected,fallback,'','','','Nominal center outside clipped cell; interior fallback'])
        for out,rows in [(occ,occ_rows),(prox,prox_rows)]:
            ok,_=out.dataProvider().addFeatures(rows)
            if not ok or out.featureCount()!=expected: raise RuntimeError('Cannot populate '+out.name())
            out.updateExtents(); outputs.append(out)
        sums[res]=totals
        print(f'{res}m: {expected} cells; occupation checks passed; fallback anchors = {fallback}')
    for s in poly_specs:
        if abs(sums[250][s]-sums[125][s])>max(.1,reference[s]*1e-7): raise RuntimeError(f'Cross-resolution coverage differs: {s}')
    for out in outputs:
        options=QgsVectorFileWriter.SaveVectorOptions(); options.driverName='GPKG'; options.fileEncoding='UTF-8'; options.layerName=out.name()
        options.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer
        result=QgsVectorFileWriter.writeAsVectorFormatV3(out,str(dest),project.transformContext(),options)
        if result[0]!=QgsVectorFileWriter.NoError: raise RuntimeError(str(result))
        saved=load(dest,out.name(),[f.name() for f in out.fields()]);
        if saved.featureCount()!=out.featureCount(): raise RuntimeError('Saved feature count mismatch')
        print('SAVED:',out.name())
    for path,header,rows in [(qa,['resolution_m','component','field','grid_count','sum_or_count','municipal_reference','difference_m2','null_count','notes'],qa_rows),(dictionary,['component','field','source','geometry','family','unit','definition','limitation'],field_rows)]:
        with path.open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f); w.writerow(header); w.writerows(rows)
        print('SAVED:',path)
    print('SUCCESS: both grids passed coverage and context checks.')

main()
