"""Expert-only, single-territory library registration and verification.
Run from QGIS console with runpy.run_path(..., run_name='__main__').
No changes to source layers. The profile is immutable; existing profiles are verified.
"""
from pathlib import Path
from contextlib import closing
import csv, json, hashlib, sqlite3, re, math

PROFILE_REL='03_indicators/territory_profile_v01.json'

def need(ok,msg):
    if not ok:raise RuntimeError(msg)

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def resolve(root,rel):
    p=(root/rel).resolve();need(p.is_relative_to(root.resolve()),'Path outside project: '+str(rel));return p

def q(s):return '"'+s.replace('"','""')+'"'
def ids(cat):
    with cat.open(encoding='utf-8-sig',newline='') as f:keys=[r['indicator_id'] for r in csv.DictReader(f)]
    need(bool(keys) and len(keys)==len(set(keys)) and all(keys),'Invalid catalogue');return sorted(keys)

def inspect_grid(db,layer,fields):
    g=db.execute('SELECT column_name,srs_id FROM gpkg_geometry_columns WHERE table_name=?',(layer,)).fetchall();need(len(g)==1,'Expected one geometry column: '+layer)
    geom,srs=g[0];crs=db.execute('SELECT organization,organization_coordsys_id FROM gpkg_spatial_ref_sys WHERE srs_id=?',(srs,)).fetchone();need(crs and crs[0].upper()=='EPSG' and crs[1]>0,'Expected registered EPSG CRS')
    names={r[1] for r in db.execute('PRAGMA table_info('+q(layer)+')')};cols=['grid_id','grid_area_m2']+fields;need(len(cols)==len(set(cols)) and set(cols+[geom])<=names,'Missing or duplicate required fields: '+layer)
    # Record content, not SQLite page order, timestamps or styles. Include nulls and geometry bytes.
    h=hashlib.sha256();h.update(json.dumps(cols,separators=(',',':')).encode());n=0;last=None
    for gid,area,*tail in db.execute('SELECT '+','.join(q(k) for k in cols+[geom])+' FROM '+q(layer)+' ORDER BY grid_id'):
        need(isinstance(gid,str) and bool(gid) and gid!=last,'Invalid/duplicate grid ID: '+layer);last=gid
        need(isinstance(area,(int,float)) and math.isfinite(area) and area>0 and tail[-1] is not None,'Invalid area/geometry: '+gid)
        h.update(json.dumps([gid,area,*tail[:-1]],allow_nan=False,ensure_ascii=False,separators=(',',':')).encode('utf-8'));h.update(b'\0');h.update(hashlib.sha256(bytes(tail[-1])).digest());n+=1
    need(n>0,'Empty grid: '+layer);return {'layer':layer,'crs':'EPSG:'+str(crs[1]),'cell_count':n,'content_sha256':h.hexdigest()}

def build(root,study_area,library_rel,catalogue_rel):
    root=Path(root).resolve();lib=resolve(root,library_rel);cat=resolve(root,catalogue_rel);fields=ids(cat);profile=resolve(root,PROFILE_REL)
    grids={}
    with closing(sqlite3.connect(lib.as_uri()+'?mode=ro',uri=True)) as db:
        need(db.execute('PRAGMA quick_check').fetchall()==[('ok',)],'Library SQLite integrity failed')
        for (layer,) in db.execute('SELECT table_name FROM gpkg_geometry_columns ORDER BY table_name').fetchall():
            m=re.fullmatch(r'indicator_library_grid_([1-9][0-9]*)m_v01',layer)
            if not m:continue
            res=m.group(1);need(res not in grids,'Duplicate resolution');grids[res]=inspect_grid(db,layer,fields)
    need(bool(grids),'No compatible integrated grids');data={'schema_version':1,'study_area':study_area,'library':library_rel,'catalogue':catalogue_rel,'catalogue_sha256':sha(cat),'indicator_count':len(fields),'grids':grids,'content_hash_method':'ordered grid_id, area, sorted catalogue fields and GeoPackage geometry bytes; SHA256'}
    if profile.exists():need(json.loads(profile.read_text(encoding='utf-8-sig'))==data,'Existing profile differs; preserve it and register a new version deliberately')
    else:
        with profile.open('x',encoding='utf-8') as f:json.dump(data,f,ensure_ascii=False,indent=2)
    print('PROFILE VERIFIED: '+str(profile),flush=True)
    for r,g in grids.items():print(f"  {r} m | {g['cell_count']} cells | {g['crs']} | {len(fields)} indicators",flush=True)
    return data

def select_grid(root,cfg,verify=True):
    root=Path(root).resolve();p=resolve(root,PROFILE_REL);need(p.is_file(),'Register the territorial profile first: '+str(p));data=json.loads(p.read_text(encoding='utf-8-sig'))
    need(data['schema_version']==1 and data['study_area']==cfg['study_area'],'Campaign and expert territorial profile disagree');r=cfg['resolution_m'];need(type(r) is int and r>0 and str(r) in data['grids'],'Unregistered resolution')
    lib=resolve(root,data['library']);cat=resolve(root,data['catalogue']);need(sha(cat)==data['catalogue_sha256'],'Catalogue changed; review territorial profile');g=data['grids'][str(r)]
    if verify:
        fields=ids(cat);need(len(fields)==data['indicator_count'],'Catalogue count changed')
        with closing(sqlite3.connect(lib.as_uri()+'?mode=ro',uri=True)) as db:need(inspect_grid(db,g['layer'],fields)==g,'Integrated grid differs from registered content; do not silently reuse the profile')
    return {'library':lib,'catalogue':cat,'grid':g,'profile_sha256':sha(p),'profile_path':PROFILE_REL}

if __name__=='__main__':
    from qgis.core import QgsProject
    path=QgsProject.instance().fileName();need(bool(path),'Open saved project first')
    # Lisbon bootstrap only. For another territory use expert build() with its own integrated library.
    build(Path(path).resolve().parent.parent,'Lisboa','03_indicators/ww_lisboa_indicator_library.gpkg','08_documentation/indicator_catalogue_v01.csv')
