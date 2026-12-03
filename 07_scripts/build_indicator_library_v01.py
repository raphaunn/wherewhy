"""where&why | stage 07. Run from QGIS Python console, saved project.
Read-only original indicators. Write a new GeoPackage and a catalog with QA.
No external Python packages. No campaign scores or weights.
"""
from pathlib import Path
from contextlib import closing
import csv, math, re, sqlite3, statistics, tempfile, shutil

SPECS = [('residential',14),('functional_presence',167),('functional_occupation',36),('functional_proximity',75),('mobility_structure',12),('mobility_accessibility',9),('territorial_morphology',24)]
BASE = ['grid_id','grid_area_m2','coverage_ratio']
ANCHOR = ['anchor_x','anchor_y','anchor_method']
WALK = ['walk_snap_m','walk_status','walk_component_nodes']
META = BASE+ANCHOR+WALK
EXPECTED = {250:1728,125:6648}
AGES = ['0_14','15_24','25_64','65_mais']
RES_FIELDS = {'pop_est','pop_density_km2'} | {f'pop_{a}_{s}' for a in AGES for s in ('est','density_km2','share')}

def q(s): return '"'+s.replace('"','""')+'"'
def need(ok, msg):
    if not ok: raise RuntimeError(msg)
def read_layer(db, name):
    cols=[x[1] for x in db.execute('PRAGMA table_info('+q(name)+')')]
    need(bool(cols), 'Missing layer: '+name)
    g=db.execute('SELECT column_name,srs_id FROM gpkg_geometry_columns WHERE table_name=?',(name,)).fetchone()
    need(g is not None and g[1]==3763, 'Unexpected CRS or geometry: '+name)
    pk={x[1] for x in db.execute('PRAGMA table_info('+q(name)+')') if x[5]}
    cols=[x for x in cols if x not in pk and x!=g[0]]
    # Legacy tab in coverage_ratio is tolerated, never edits input.
    raw={x.strip():x for x in cols}
    need(len(raw)==len(cols), 'Ambiguous whitespace field names: '+name)
    need(all(k in raw for k in BASE),'Missing grid metadata: '+name)
    selected=[q(raw[k])+' AS '+q(k) for k in raw]+[q(g[0])+' AS _geom']
    rows=db.execute('SELECT '+','.join(selected)+' FROM '+q(name)).fetchall()
    data={r['grid_id']:dict(r) for r in rows}
    need(len(data)==len(rows),'Duplicate grid_id: '+name)
    return list(raw),data

def describe(block,f,tax):
    """Returns units, measurement, definition, null semantics, limits, group, candidate role."""
    if block=='residential':
        need(f in RES_FIELDS,'Unexpected residential field: '+f)
        age=next((a for a in AGES if f.startswith('pop_'+a+'_')), 'all')
        label={'all':'all residents','0_14':'residents aged 0–14','15_24':'residents aged 15–24','25_64':'residents aged 25–64','65_mais':'residents aged 65+'}[age]
        if f.endswith('_share'): return ('fraction','share',label+' / estimated total residents','Undefined if total estimated population is zero','2021 census areal interpolation; not daytime audience','residential_'+age,'Audience Fit')
        if f.endswith('_density_km2'): return ('residents/km2','density','Estimated '+label+' per effective cell km2','Not expected','2021 census areal interpolation; not daytime audience','residential_'+age,'Audience Fit')
        return ('residents','estimate','Estimated '+label+' within cell','Not expected','2021 census areal interpolation; not observed cell-level counts','residential_'+age,'Audience Fit')
    if block.startswith('functional_'):
        m=re.fullmatch(r'(poi|tr)_(f|c)_(.+?)_(poly_area_m2|poly_share|poly_nearest_m|pt_nearest_m|pt_r300_n|pt_r600_n|density_km2|n)',f)
        need(m is not None,'Unexpected functional field: '+f)
        source,level,category,kind=m.groups(); family=tax.get(category,category) if level=='c' else category
        name=('POI' if source=='poi' else 'transport')+' '+('class ' if level=='c' else 'family ')+category
        unit,measure,definition,null={
            'n':('records','count','Distinct mapped point records inside cell','Not expected'),
            'density_km2':('records/km2','density','Mapped point count per effective cell km2','Not expected'),
            'poly_area_m2':('m2','area','Union of mapped polygons within cell','Not expected'),
            'poly_share':('fraction','share','Union polygon area / effective cell area','Not expected'),
            'poly_nearest_m':('m','distance','Euclidean distance from anchor to nearest mapped polygon','No mapped geometry found within 1000 m'),
            'pt_nearest_m':('m','distance','Euclidean distance from anchor to nearest mapped point','No mapped point found within 1000 m'),
            'pt_r300_n':('records','context_count','Distinct mapped points within 300 m of anchor','Not expected'),
            'pt_r600_n':('records','context_count','Distinct mapped points within 600 m of anchor','Not expected')
        }[kind]
        return (unit,measure,name+': '+definition,null,'OSM coverage incomplete; not people, demand, access or footfall. Point and polygon sources may overlap.',source+'_'+family,'Briefing-dependent')
    if block=='mobility_structure':
        m=re.fullmatch(r'(road|ped_priority|walk_candidate|steps|major_road|rail)_(length_m|density_km_km2)',f);need(m is not None,'Unexpected mobility field: '+f)
        k,kind=m.groups(); return ('m' if kind=='length_m' else 'km/km2','length' if kind=='length_m' else 'density',k+': mapped line length in cell' if kind=='length_m' else k+': mapped line length per effective cell area','Not expected','OSM simplified network; not flow, capacity, legal pedestrian access or walkability','mobility_'+k,'Contact Opportunity / context')
    if block=='mobility_accessibility':
        m=re.fullmatch(r'walk_(food_service|education|public_transport)_(nearest_m|r300_n|r600_n)',f);need(m is not None,'Unexpected network field: '+f)
        k,kind=m.groups(); near=kind=='nearest_m'; return ('m' if near else 'records','network_distance' if near else 'network_count',k+(': shortest experimental network distance up to 1000 m' if near else ': mapped points reachable within '+kind[1:4]+' m'),'No snap, or no reachable mapped destination within 1000 m' if near else 'No anchor snap','Experimental reconstructed graph; includes unverified straight-line connectors. Not observed travel or footfall','network_'+k,'Contact Opportunity / context')
    if block=='territorial_morphology':
        m=re.fullmatch(r'(building_footprint|land_residential|land_commercial_retail|land_industrial|land_green_recreation|land_agriculture|land_military|land_cemetery|land_landfill|land_mapped|water_open|wetland)_(area_m2|share)',f);need(m is not None,'Unexpected morphology field: '+f)
        k,kind=m.groups(); return ('m2' if kind=='area_m2' else 'fraction','area' if kind=='area_m2' else 'share',k+': union of mapped polygon area'+(' / effective cell area' if kind=='share' else ''),'Not expected','Incomplete OSM coverage; categories may overlap; not permission, availability or physical capacity','morphology_'+k,'Site context (not verified feasibility)')
    raise RuntimeError('Unexpected block '+block)

def quantile(sorted_values,p):
    if not sorted_values:return None
    x=(len(sorted_values)-1)*p; i=int(x);j=min(i+1,len(sorted_values)-1)
    return sorted_values[i]+(x-i)*(sorted_values[j]-sorted_values[i])

def build_rows(db,res,tax,geom_equal=None,specs=SPECS):
    byblock={}; defs={}; stats=[];qa=[]; n=EXPECTED[res]
    for block,expected in specs:
        name=f'{block}_grid_{res}m_v01'; fields,rows=read_layer(db,name)
        need(len(rows)==n,f'{name}: expected {n}, found {len(rows)}')
        reserved=set(META)|{'id','left','right','top','bottom','row_index','col_index'}
        indicators=[f for f in fields if f not in reserved]
        need(len(indicators)==expected,f'{name}: expected {expected} indicators, found {len(indicators)}: {indicators}')
        for f in indicators:
            need(f not in defs,'Duplicate indicator: '+f)
            d=describe(block,f,tax);defs[f]=(block,)+d
            vals=[];nulls=0
            for gid,row in rows.items():
                v=row[f]
                if v is None:
                    nulls+=1
                    need(d[3]!='Not expected',f'Unexpected NULL: {name} {gid} {f}')
                    if block=='residential':need(row['pop_est']==0,f'Undefined share with positive population: {gid}')
                    if block=='mobility_accessibility' and d[1]=='network_count':need(row['walk_status']=='no_snap',f'NULL count with snapped origin: {gid}')
                    continue
                need(isinstance(v,(int,float)) and math.isfinite(v) and v>=-1e-8,f'Invalid value: {name} {gid} {f}: {v}')
                if d[0]=='fraction':need(v<=1+1e-7,f'Share > 1: {gid} {f}')
                if d[1] in ('distance','network_distance'):need(v<=1000.00001,f'Distance exceeds limit: {gid} {f}')
                if d[0]=='records':need(abs(v-round(v))<=1e-8,f'Noninteger count: {gid} {f}')
                if block=='mobility_accessibility':need(row['walk_status']=='snapped',f'Network value without snap: {gid} {f}')
                vals.append(v)
            vals.sort();stats.append([res,f,len(vals),nulls,sum(v==0 for v in vals),min(vals) if vals else None,quantile(vals,.5),quantile(vals,.9),quantile(vals,.95),max(vals) if vals else None])
        byblock[block]=rows;qa.append([res,name,'rows',len(rows),'PASS']);print(f'{res}m {block}: {len(rows)} rows; {len(indicators)} indicators',flush=True)
    ref=byblock['functional_presence']; integrated=[]
    for block,rows in byblock.items():need(set(rows)==set(ref),'Grid ID mismatch: '+block)
    for gid,r in sorted(ref.items()):
        need(re.fullmatch(fr'g{res}_-?\d+_-?\d+',gid) is not None,'Bad grid ID: '+gid)
        area=r['grid_area_m2'];ratio=r['coverage_ratio'];need(isinstance(area,(int,float)) and area>0 and 0<ratio<=1.0000001 and abs(ratio-area/res**2)<1e-6,'Invalid cell area or ratio: '+gid)
        rec={k:r[k] for k in BASE}; rec['_geom']=r['_geom'];need(rec['_geom'] is not None,'Missing geometry: '+gid)
        for block,rows in byblock.items():
            x=rows[gid]
            need(abs(x['grid_area_m2']-area)<=max(.001,area*1e-7) and abs(x['coverage_ratio']-ratio)<=1e-7,'Grid metadata mismatch '+block+' '+gid)
            need(x['_geom']==r['_geom'] or (geom_equal is not None and geom_equal(x['_geom'],r['_geom'])),'Geometry mismatch '+block+' '+gid)
            for k in ANCHOR+WALK:
                if k in x:
                    need(k not in rec or rec[k]==x[k],'Conflicting anchor/network metadata '+gid+' '+k);rec[k]=x[k]
            for k,d in defs.items():
                if d[0]==block:rec[k]=x[k]
        if 'mobility_accessibility' in byblock:
            need(rec['walk_status'] in ('snapped','no_snap'),'Unexpected walk status '+gid)
            if rec['walk_status']=='snapped':need(rec['walk_snap_m'] is not None and 0<=rec['walk_snap_m']<=50.00001 and rec['walk_component_nodes']>0,'Invalid snap metadata '+gid)
            else:need(rec['walk_snap_m'] is None and rec['walk_component_nodes'] is None,'Invalid no-snap metadata '+gid)
        p=rec['pop_est'];need(abs(p-sum(rec[f'pop_{a}_est'] for a in AGES))<=.001,'Population balance '+gid)
        integrated.append(rec)
    qa.append([res,'integrated','unique_keys',len(integrated),'PASS']);qa.append([res,'integrated','indicators',len(defs),'PASS'])
    return integrated,defs,stats,qa

def publish_gpkg(source, destination):
    """Destination must be reserved exclusively and closed before this call.
    SQLite backup captures committed WAL contents as well as the main file.
    """
    with closing(sqlite3.connect(source.as_uri()+'?mode=ro', uri=True)) as inp:
        with closing(sqlite3.connect(str(destination))) as out:
            inp.backup(out)
            need(out.execute('PRAGMA quick_check').fetchall()==[('ok',)],
                 'Published GeoPackage failed SQLite quick_check: '+str(destination))

def main():
    from qgis.core import QgsProject,QgsVectorLayer,QgsGeometry,QgsFeature,QgsField,QgsVectorFileWriter,QgsPointXY
    from qgis.PyQt.QtCore import QVariant
    print('START: where&why indicator library v01',flush=True)
    project=QgsProject.instance();need(bool(project.fileName()),'Save project first in 09_qgis')
    root=Path(project.fileName()).resolve().parent.parent;src=root/'03_indicators/ww_lisboa_indicators.gpkg';dest=root/'03_indicators/ww_lisboa_indicator_library.gpkg';doc=root/'08_documentation'
    outputs=[dest,doc/'indicator_catalogue_v01.csv',doc/'indicator_statistics_v01.csv',doc/'qa_indicator_library_v01.csv']
    need(src.is_file() and doc.is_dir(),'Missing indicators or documentation directory');need(not any(p.exists() for p in outputs),'Output already exists; preserve/remove explicitly before rerun')
    with (doc/'ww_functional_taxonomy_v01.csv').open(encoding='utf-8-sig',newline='') as f: tax={r['fclass']:r['ww_family'] for r in csv.DictReader(f)}
    def decode(blob):
        need(blob is not None and blob[:2]==b'GP','Missing/invalid GeoPackage geometry')
        env=(blob[3]>>1)&7;need(env in (0,1,2,3,4),'Invalid GeoPackage envelope');offset=8+{0:0,1:32,2:48,3:48,4:64}[env]
        g=QgsGeometry();g.fromWkb(bytes(blob[offset:]));need(not g.isNull() and not g.isEmpty(),'Invalid WKB');return g
    def equal(a,b):return decode(a).isGeosEqual(decode(b))
    allstats=[];allqa=[];defs_ref=None
    # Stage all outputs in temporary sibling directory. Publish only after both resolutions pass.
    with tempfile.TemporaryDirectory(prefix='ww_library_',dir=str(dest.parent),ignore_cleanup_errors=True) as tmp:
        tmp=Path(tmp);gp=tmp/dest.name
        with closing(sqlite3.connect(src.as_uri()+'?mode=ro',uri=True)) as db:
            db.row_factory=sqlite3.Row
            for res in (250,125):
                rows,defs,stats,qa=build_rows(db,res,tax,equal)
                need(len(defs)==337,'Unexpected total indicator count')
                if defs_ref is None:defs_ref=defs
                else:need(defs==defs_ref,'Indicator schema differs between resolutions')
                allstats+=stats;allqa+=qa
                name=f'indicator_library_grid_{res}m_v01';layer=QgsVectorLayer('MultiPolygon?crs=EPSG:3763',name,'memory');provider=layer.dataProvider()
                fields=META+list(defs)
                def field(k):
                    if k in ('grid_id','anchor_method','walk_status'):return QgsField(k,QVariant.String,len=50)
                    if k=='walk_component_nodes' or (k in defs and defs[k][1]=='records'):return QgsField(k,QVariant.Int)
                    return QgsField(k,QVariant.Double)
                need(provider.addAttributes([field(k) for k in fields]),'Cannot add fields');layer.updateFields()
                for start in range(0,len(rows),500):
                    batch=[]
                    for row in rows[start:start+500]:
                        g=decode(row['_geom']);need(abs(g.area()-row['grid_area_m2'])<=max(.001,row['grid_area_m2']*1e-7),'Geometry area mismatch '+row['grid_id'])
                        need(g.intersects(QgsGeometry.fromPointXY(QgsPointXY(row['anchor_x'],row['anchor_y']))),'Anchor outside geometry '+row['grid_id'])
                        g.convertToMultiType();ft=QgsFeature(layer.fields());ft.setGeometry(g);ft.setAttributes([row[k] for k in fields]);batch.append(ft)
                    ok,_=provider.addFeatures(batch);need(ok,'Cannot add features')
                layer.updateExtents();need(layer.featureCount()==len(rows),'Output count mismatch')
                opt=QgsVectorFileWriter.SaveVectorOptions();opt.driverName='GPKG';opt.fileEncoding='UTF-8';opt.layerName=name
                opt.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer if gp.exists() else QgsVectorFileWriter.CreateOrOverwriteFile
                result=QgsVectorFileWriter.writeAsVectorFormatV3(layer,str(gp),project.transformContext(),opt);need(result[0]==QgsVectorFileWriter.NoError,'Write failed: '+str(result))
                print(f'STAGED: {name}; {len(rows)} rows; 337 indicators',flush=True)
        # Read back persisted fields and counts before publication.
        with closing(sqlite3.connect(gp.as_uri()+'?mode=ro',uri=True)) as check:
            for res,n in EXPECTED.items():
                name=f'indicator_library_grid_{res}m_v01';cols={x[1] for x in check.execute('PRAGMA table_info('+q(name)+')')};need(set(META+list(defs_ref))<=cols,'Missing persisted columns '+name)
                total,unique=check.execute('SELECT count(*),count(DISTINCT grid_id) FROM '+q(name)).fetchone();need(total==unique==n,'Persisted key mismatch '+name)
        def write(path,header,rows):
            with path.open('w',encoding='utf-8-sig',newline='') as f:w=csv.writer(f);w.writerow(header);w.writerows(rows)
        write(tmp/outputs[1].name,['indicator_id','source_block','unit','measurement','definition','null_meaning','limitation','related_group','candidate_role'],[(k,)+d for k,d in defs_ref.items()])
        write(tmp/outputs[2].name,['resolution_m','indicator_id','valid_n','null_n','zero_n','min','p50','p90','p95','max'],allstats)
        write(tmp/outputs[3].name,['resolution_m','source','metric','value','status'],allqa)
        need(not any(p.exists() for p in outputs),'Output appeared during calculation; no overwrite')
        # Copy to exclusive-create destinations (no overwrite). Staged files already validated.
        published=[]
        try:
            for p in outputs:
                # Exclusive reservation prevents overwriting an existing output.
                with p.open('xb') as out:
                    published.append(p)
                    if p != dest:
                        with (tmp/p.name).open('rb') as inp:shutil.copyfileobj(inp,out)
                if p == dest:
                    publish_gpkg(gp,p)
        except Exception:
            for p in published:p.unlink(missing_ok=True)
            raise
    if tmp.exists():print('WARNING: temporary directory retained by Windows; remove after closing QGIS: '+str(tmp),flush=True)
    print('SUCCESS: two integrated grids, 337 indicators each; catalog and QA saved.',flush=True)

# QGIS editor executes through exec(); always call main, not a __name__ guard.
main()
