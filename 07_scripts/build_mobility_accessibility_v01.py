"""where&why | Experimental mobility indicators, QGIS >= 3.20.
Run in QGIS Python Console editor. No extra packages required.
Graph reconstructed from coincident vertices, not original OSM topology.
"""
from pathlib import Path
from collections import defaultdict, Counter
from heapq import heappush, heappop
from math import hypot, floor, isfinite
import csv, sqlite3, re
from datetime import datetime
import traceback

# Explicit, provisional profile. No claims about legal pedestrian access.
PED = {'footway','pedestrian','steps','living_street'}
WALK = PED | {'residential','service','tertiary','tertiary_link','secondary',
               'secondary_link','primary','primary_link','unclassified','path','track',
               'track_grade1','track_grade2','track_grade3','track_grade4','track_grade5'}
MAJOR = {'motorway','motorway_link','trunk','trunk_link','primary','primary_link'}
GROUPS = ('food_service','education','public_transport')
SNAP_MAX = 50.0
LIMIT = 1000.0
RADII = (300,600)
BIN = 100.0
SURFACE = (0,'F','F')
STRUCT = ('road','ped_priority','walk_candidate','steps','major_road','rail')
REF = {'food_service':'poi_f_food_service_pt','education':'poi_f_education_pt',
       'public_transport':'tr_f_public_transport_pt'}

def grade(layer,bridge,tunnel):
    g=(int(layer),str(bridge),str(tunnel))
    if g[1] not in ('T','F') or g[2] not in ('T','F'):
        raise ValueError(f'Unexpected bridge/tunnel: {g}')
    return g

class Graph:
    def __init__(self):
        self.nodes={}; self.xy=[]; self.adj=[]; self.edges=[]
        self.ends=defaultdict(set); self.bins=defaultdict(list)
        self.targets=defaultdict(list); self.edge_targets=defaultdict(list)
    def node(self,xy,g):
        key=(xy,g)
        if key not in self.nodes:
            self.nodes[key]=len(self.xy); self.xy.append(xy); self.adj.append([])
        return self.nodes[key]
    def link(self,u,v,w):
        self.adj[u].append((v,w)); self.adj[v].append((u,w))
    def add_line(self,coords,g):
        if len(coords)<2:return
        ids=[self.node(p,g) for p in coords]
        for p,u in ((coords[0],ids[0]),(coords[-1],ids[-1])):
            self.ends[p].add((g,u))
        for u,v in zip(ids,ids[1:]):
            a,b=self.xy[u],self.xy[v]; length=hypot(a[0]-b[0],a[1]-b[1])
            if length<=0:continue
            self.link(u,v,length)
            eid=len(self.edges); self.edges.append((u,v,length))
            # Snap only to surface segments; bridges/tunnels remain traversable.
            if g==SURFACE:
                for x in range(floor(min(a[0],b[0])/BIN),floor(max(a[0],b[0])/BIN)+1):
                    for y in range(floor(min(a[1],b[1])/BIN),floor(max(a[1],b[1])/BIN)+1):
                        self.bins[x,y].append(eid)
    def finish(self):
        transitions=0
        for pairs in self.ends.values():
            ground=[u for g,u in pairs if g==SURFACE]
            for u in ground:
                for g,v in pairs:
                    if g!=SURFACE:self.link(u,v,0.0);transitions+=1
        self.component=[-1]*len(self.xy); self.component_sizes=[]
        for start in range(len(self.xy)):
            if self.component[start]>=0:continue
            cid=len(self.component_sizes); self.component[start]=cid; stack=[start]; size=0
            while stack:
                u=stack.pop();size+=1
                for v,_ in self.adj[u]:
                    if self.component[v]<0:self.component[v]=cid;stack.append(v)
            self.component_sizes.append(size)
        self.transitions=transitions
    def snap(self,x,y):
        candidates=set()
        for i in range(floor((x-SNAP_MAX)/BIN),floor((x+SNAP_MAX)/BIN)+1):
            for j in range(floor((y-SNAP_MAX)/BIN),floor((y+SNAP_MAX)/BIN)+1):
                candidates.update(self.bins.get((i,j),()))
        best=None
        for eid in candidates:
            u,v,L=self.edges[eid]; a,b=self.xy[u],self.xy[v]
            dx,dy=b[0]-a[0],b[1]-a[1]
            t=max(0.,min(1.,((x-a[0])*dx+(y-a[1])*dy)/(L*L)))
            d=hypot(x-a[0]-t*dx,y-a[1]-t*dy)
            if d<=SNAP_MAX and (best is None or (d,eid)<(best[2],best[0])):
                best=(eid,t,d)
        return best
    def add_target(self,group,oid,s):
        eid,t,offset=s;u,v,L=self.edges[eid]
        self.targets[u].append((group,oid,t*L+offset))
        self.targets[v].append((group,oid,(1-t)*L+offset))
        self.edge_targets[eid].append((group,oid,t,offset))
    def evaluate(self,s):
        if s is None:return {k:(None,None,None) for k in GROUPS}
        eid,t,offset=s;u,v,L=self.edges[eid]; hits={k:{} for k in GROUPS}
        def record(group,oid,d):
            if d<=LIMIT and d<hits[group].get(oid,float('inf')):hits[group][oid]=d
        # Direct movement along the same edge must not detour through its endpoints.
        for group,oid,tt,off in self.edge_targets.get(eid,()):
            record(group,oid,offset+abs(t-tt)*L+off)
        dist={}; heap=[]
        for n,d in ((u,t*L+offset),(v,(1-t)*L+offset)):
            if d<=LIMIT and d<dist.get(n,float('inf')):dist[n]=d;heappush(heap,(d,n))
        while heap:
            d,n=heappop(heap)
            if d!=dist[n]:continue
            for group,oid,cost in self.targets.get(n,()):record(group,oid,d+cost)
            for m,w in self.adj[n]:
                nd=d+w
                if nd<=LIMIT and nd<dist.get(m,float('inf')):dist[m]=nd;heappush(heap,(nd,m))
        return {k:(min(h.values()) if h else None, *(sum(d<=r for d in h.values()) for r in RADII)) for k,h in hits.items()}

def main():
    print('START: where&why mobility/accessibility v01', flush=True)
    from qgis.core import (QgsProject,QgsVectorLayer,QgsSpatialIndex,QgsFeature,QgsField,
                           QgsGeometry,QgsWkbTypes,QgsVectorFileWriter,QgsPointXY)
    from qgis.PyQt.QtCore import QVariant
    project=QgsProject.instance()
    if not project.fileName():raise RuntimeError('Save the QGIS project in 09_qgis first.')
    root=Path(project.fileName()).resolve().parent.parent
    log_path=root/'08_documentation/mobility_execution_v01.log'
    def log(message):
        line=f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {message}"
        print(line, flush=True)
        with log_path.open('a', encoding='utf-8') as fp:
            fp.write(line+'\n')
    log('START RUN: project='+project.fileName())
    log('Checking input files and existing outputs...')
    base=root/'02_data_processed/ww_lisboa_base.gpkg' 
    osm=root/'02_data_processed/ww_lisboa_osm_tm06.gpkg'
    func=root/'02_data_processed/ww_lisboa_functional.gpkg'
    dest=root/'03_indicators/ww_lisboa_indicators.gpkg'
    qa=root/'08_documentation/qa_mobility_accessibility_v01.csv'
    dictionary=root/'08_documentation/mobility_dictionary_v01.csv'
    profile=root/'08_documentation/walk_profile_v01.csv'
    for p in (base,osm,func,dest):
        if not p.is_file():raise RuntimeError(f'Missing file: {p}')
    names={f'mobility_{kind}_grid_{r}m_v01' for r in (250,125) for kind in ('structure','accessibility')}
    with sqlite3.connect(str(dest)) as db:existing={r[0] for r in db.execute('select table_name from gpkg_contents')}
    if names&existing or any(p.exists() for p in (qa,dictionary,profile)):
        raise RuntimeError('Outputs already exist; inspect before rerunning. No overwrite.')
    def load(path,name,fields=()):
        log(f'Loading layer: {name}')
        l=QgsVectorLayer(f'{path}|layername={name}',name,'ogr')
        if not l.isValid() or l.crs().authid()!='EPSG:3763':raise RuntimeError(f'Invalid layer/CRS: {name}')
        if set(fields)-set(l.fields().names()):raise RuntimeError(f'Missing fields {name}: {set(fields)-set(l.fields().names())}')
        return l
    city=QgsGeometry.unaryUnion([f.geometry() for f in load(base,'study_area').getFeatures()])
    if city.isEmpty() or not city.isGeosValid():raise RuntimeError('Invalid study area')
    road=load(osm,'osm_roads',['osm_id','fclass','layer','bridge','tunnel'])
    rail=load(osm,'osm_railways'); graph=Graph(); records={}; index=QgsSpatialIndex(); classes=Counter()
    qa_rows=[]; dict_rows=[]; outputs=[]
    def qa_add(res,metric,value,notes=''):qa_rows.append([res,metric,value,notes])
    for source,l in [('road',road),('rail',rail)]:
        log(f'Reading {source} geometries: {l.featureCount()} records')
        for i,f in enumerate(sorted(l.getFeatures(),key=lambda f:f.id()),1):
            if i%5000==0:log(f'{source}: {i}/{l.featureCount()} records')
            geom=f.geometry()
            if geom.isEmpty() or not geom.isGeosValid() or QgsWkbTypes.geometryType(geom.wkbType())!=QgsWkbTypes.LineGeometry:
                raise RuntimeError(f'Invalid line {source}: {f.id()}')
            tags=['rail'] if source=='rail' else ['road']
            if source=='road':
                cls=str(f['fclass']); classes[cls]+=1
                if cls in PED:tags.append('ped_priority')
                if cls in WALK:tags.append('walk_candidate')
                if cls=='steps':tags.append('steps')
                if cls in MAJOR:tags.append('major_road')
                if cls in WALK:
                    g=grade(f['layer'],f['bridge'],f['tunnel'])
                    parts=geom.asMultiPolyline() if geom.isMultipart() else [geom.asPolyline()]
                    for part in parts:graph.add_line([(p.x(),p.y()) for p in part],g)
            fid=len(records);records[fid]=(QgsGeometry(geom),tags)
            feat=QgsFeature(fid);feat.setGeometry(geom)
            if not index.addFeature(feat):raise RuntimeError('Cannot index road/rail')
    if road.featureCount()!=68758 or rail.featureCount()!=1308:raise RuntimeError('Unexpected road/rail count for audited snapshot')
    log('Finalizing graph topology and connected components...')
    graph.finish()
    if not graph.edges or not graph.bins:raise RuntimeError('Empty network')
    for k,v in [('graph_nodes',len(graph.xy)),('graph_segments',len(graph.edges)),('graph_components',len(graph.component_sizes)),('largest_component_nodes',max(graph.component_sizes)),('grade_endpoint_transitions',graph.transitions)]:qa_add('all',k,v)
    log(f'GRAPH: {len(graph.xy)} nodes; {len(graph.edges)} segments; {len(graph.component_sizes)} components')
    def lengths(geom):
        sums=dict.fromkeys(STRUCT,0.)
        for fid in index.intersects(geom.boundingBox()):
            g,tags=records[fid]
            if not g.intersects(geom):continue
            part=g.intersection(geom)
            if part.isNull():raise RuntimeError(f'Line intersection failed: {fid}: {part.lastError()}')
            length=part.length()
            if not isfinite(length) or length<0:raise RuntimeError('Invalid length')
            for tag in tags:sums[tag]+=length
        return sums
    log('Calculating municipal line-length references...')
    reference=lengths(city)
    log('Municipal line-length references calculated.')
    for k,v in reference.items():qa_add('all',k+'_municipal_length_m',v,'Sum of mapped line lengths; no union')
    allids=defaultdict(set); snappedids=defaultdict(set)
    for name,groups in [('functional_pois_points_v01',{'education','food_service'}),('functional_transport_points_v01',{'public_transport'})]:
        l=load(func,name,['osm_id','ww_family'])
        log(f'Associating target points: {name}')
        for f in l.getFeatures():
            family=str(f['ww_family'])
            if family not in groups:continue
            oid=str(f['osm_id']);g=f.geometry()
            if oid in ('','NULL','None') or g.isEmpty() or g.isMultipart() or QgsWkbTypes.geometryType(g.wkbType())!=QgsWkbTypes.PointGeometry:raise RuntimeError(f'Invalid target: {name}, {oid}')
            p=g.asPoint();allids[family].add(oid);s=graph.snap(p.x(),p.y())
            if s is not None:graph.add_target(family,oid,s);snappedids[family].add(oid)
    for k in GROUPS:
        qa_add('all',k+'_target_ids',len(allids[k]));qa_add('all',k+'_snapped_ids',len(snappedids[k]))
        qa_add('all',k+'_snap_share',len(snappedids[k])/len(allids[k]) if allids[k] else 0)
        if not snappedids[k]:raise RuntimeError(f'No attached targets: {k}')
        log(f'TARGET {k}: {len(snappedids[k])}/{len(allids[k])} snapped')
    structural=[];access=[]
    for k in STRUCT:
        structural.extend([(k+'_length_m',QVariant.Double),(k+'_density_km_km2',QVariant.Double)])
        dict_rows.extend([(k+'_length_m','m','Sum of mapped line lengths clipped to cell','Parallel mapped lines may coexist; not flow or street count'),(k+'_density_km_km2','km/km2','Mapped line length / effective cell area','Not flow, capacity or walkability')])
    access=[('anchor_x',QVariant.Double),('anchor_y',QVariant.Double),('anchor_method',QVariant.String),('walk_snap_m',QVariant.Double),('walk_status',QVariant.String),('walk_component_nodes',QVariant.Int)]
    dict_rows.extend([('anchor_x','m','Existing evaluation point easting','EPSG:3763'),('anchor_y','m','Existing evaluation point northing','EPSG:3763'),('anchor_method','text','Existing evaluation point method','Inherited from proximity layer'),('walk_snap_m','m','Straight-line connector to nearest eligible surface segment <=50 m','Connector not verified traversable'),('walk_status','text','snapped or no_snap','No snap = unavailable network estimates'),('walk_component_nodes','count','Vertices in connected component of attached edge','Dependent on mapping and topology; not street connectivity index')])
    for k in GROUPS:
        for suffix,typ,unit,desc in [('nearest_m',QVariant.Double,'m','Shortest modelled distance to attached mapped target, <=1000 m'),('r300_n',QVariant.Int,'count','Distinct attached target IDs reachable within 300 m'),('r600_n',QVariant.Int,'count','Distinct attached target IDs reachable within 600 m')]:
            field=f'walk_{k}_{suffix}';access.append((field,typ));dict_rows.append((field,unit,desc,'Includes straight-line origin and destination connectors; experimental; NULL nearest = censored/unreachable or no snap; counts NULL if no snap'))
    def memory(name,fields):
        out=QgsVectorLayer('MultiPolygon?crs=EPSG:3763',name,'memory');provider=out.dataProvider()
        ff=[QgsField('grid_id',QVariant.String,len=50),QgsField('grid_area_m2',QVariant.Double),QgsField('coverage_ratio',QVariant.Double)]
        ff += [QgsField(n,t) for n,t in fields]
        if not provider.addAttributes(ff):raise RuntimeError('Cannot create fields')
        out.updateFields();return out
    for res,expected in [(250,1728),(125,6648)]:
        log(f'Preparing {res}m grid: {expected} cells')
        required=['grid_id','grid_area_m2','coverage_ratio','anchor_x','anchor_y','anchor_method']+[REF[k]+s for k in GROUPS for s in ('_nearest_m','_r300_n','_r600_n')]
        # Use the validated presence layer for geometry and the proximity table for
        # attributes. This is also robust to stale OGR extent/count metadata in a copy.
        grid=load(dest,f'functional_presence_grid_{res}m_v01',['grid_id','grid_area_m2','coverage_ratio'])
        table=f'functional_proximity_grid_{res}m_v01'
        with sqlite3.connect(str(dest)) as db:
            db.row_factory=sqlite3.Row
            cols={r[1] for r in db.execute(f'PRAGMA table_info("{table}")')}
            if set(required)-cols:raise RuntimeError(f'Missing proximity fields: {set(required)-cols}')
            selected=','.join('"'+n+'"' for n in required)
            rows=db.execute(f'SELECT {selected} FROM "{table}"').fetchall()
        byid={str(row['grid_id']):row for row in rows}
        if len(rows)!=expected or len(byid)!=expected or grid.featureCount()!=expected:
            raise RuntimeError(f'Wrong grid count or duplicate proximity keys: {res}')
        a=memory(f'mobility_structure_grid_{res}m_v01',structural);b=memory(f'mobility_accessibility_grid_{res}m_v01',access)
        ar=[];br=[];seen=set(); totals=Counter();status=Counter(); nearest_null=Counter();count_sum=Counter();max_snap=0.
        for i,cell in enumerate(grid.getFeatures(),1):
            gid=str(cell['grid_id']);geom=cell.geometry()
            if gid not in byid:raise RuntimeError(f'Missing proximity record: {gid}')
            f=byid[gid];area=float(f['grid_area_m2']);ratio=float(f['coverage_ratio'])
            if abs(float(cell['grid_area_m2'])-area)>max(.001,area*1e-7):raise RuntimeError(f'Grid area mismatch: {gid}')
            if gid in seen or not re.fullmatch(fr'g{res}_-?\d+_-?\d+',gid) or area<=0 or abs(area-geom.area())>max(.001,area*1e-7):raise RuntimeError(f'Invalid cell: {gid}')
            seen.add(gid);g=QgsGeometry(geom);g.convertToMultiType()
            x,y=float(f['anchor_x']),float(f['anchor_y'])
            if not geom.intersects(QgsGeometry.fromPointXY(QgsPointXY(x,y))):raise RuntimeError(f'Anchor outside cell {gid}')
            ls=lengths(geom);totals.update(ls);sv=[v for k in STRUCT for v in (ls[k],ls[k]*1000/area)]
            s=graph.snap(x,y);values=graph.evaluate(s);st='snapped' if s else 'no_snap';status[st]+=1
            comp=graph.component_sizes[graph.component[graph.edges[s[0]][0]]] if s else None
            if s:max_snap=max(max_snap,s[2])
            av=[x,y,str(f['anchor_method']),s[2] if s else None,st,comp]
            for k in GROUPS:
                d,n300,n600=values[k];av.extend([d,n300,n600]);nearest_null[k]+=d is None
                if s:
                    # Route is a geometric path plus connectors: cannot beat the straight-line baseline.
                    ed=f[REF[k]+'_nearest_m']
                    if d is not None:
                        try:ed=float(ed)
                        except (TypeError,ValueError):raise RuntimeError(f'Network nearest but no Euclidean nearest {gid} {k}')
                        if d+0.01<ed:raise RuntimeError(f'Network shorter than Euclidean {gid} {k}: {d}, {ed}')
                    if not (0<=n300<=n600 and n300<=int(f[REF[k]+'_r300_n']) and n600<=int(f[REF[k]+'_r600_n'])):
                        raise RuntimeError(f'Network count exceeds Euclidean baseline {gid} {k}')
                    count_sum[k+'_r300']+=n300;count_sum[k+'_r600']+=n600
            for out,rows,attrs in [(a,ar,sv),(b,br,av)]:
                feature=QgsFeature(out.fields());feature.setGeometry(g);feature.setAttributes([gid,area,ratio]+attrs);rows.append(feature)
            if i==1 or i%100==0 or i==expected:log(f'{res}m: {i}/{expected} cells')
        if len(seen)!=expected or seen!=set(byid):raise RuntimeError(f'Incomplete grid iteration: {res}')
        for k in STRUCT:
            diff=totals[k]-reference[k];qa_add(res,k+'_length_m',totals[k],f'municipal reference={reference[k]}; difference={diff}')
            if abs(diff)>max(1.,reference[k]*1e-6):raise RuntimeError(f'Line length conservation failed {res}m {k}: {diff} m; check cell boundary overlaps')
        for k,v in status.items():qa_add(res,'anchor_'+k,v)
        qa_add(res,'max_anchor_snap_m',max_snap)
        for k in GROUPS:
            qa_add(res,k+'_nearest_null',nearest_null[k]);qa_add(res,k+'_r300_sum',count_sum[k+'_r300'],'Not a conservation quantity');qa_add(res,k+'_r600_sum',count_sum[k+'_r600'],'Not a conservation quantity')
        for out,rows in [(a,ar),(b,br)]:
            ok,_=out.dataProvider().addFeatures(rows)
            if not ok or out.featureCount()!=expected:raise RuntimeError('Cannot populate '+out.name())
            out.updateExtents();outputs.append(out)
        log(f'{res}m: {expected} cells; {status}; length and Euclidean checks passed')
    log('Both grids passed QA; writing outputs to GeoPackage...')
    for out in outputs:
        log(f'Writing layer: {out.name()}')
        opt=QgsVectorFileWriter.SaveVectorOptions();opt.driverName='GPKG';opt.fileEncoding='UTF-8';opt.layerName=out.name();opt.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer
        result=QgsVectorFileWriter.writeAsVectorFormatV3(out,str(dest),project.transformContext(),opt)
        if result[0]!=QgsVectorFileWriter.NoError:raise RuntimeError(str(result))
        saved=load(dest,out.name(),[f.name() for f in out.fields()]);
        if saved.featureCount()!=out.featureCount():raise RuntimeError('Saved count mismatch')
        log('SAVED: '+out.name())
    def write(path,header,rows):
        with path.open('w',encoding='utf-8-sig',newline='') as f:w=csv.writer(f);w.writerow(header);w.writerows(rows)
        log('SAVED: '+path.name)
    write(qa,['resolution_m','metric','value','notes'],qa_rows)
    write(dictionary,['field','unit','definition','limitation'],dict_rows)
    write(profile,['fclass','source_records','walk_candidate','ped_priority','major_road','notes'],[(k,n,int(k in WALK),int(k in PED),int(k in MAJOR),'Provisional classification; access and sidewalk tags unavailable') for k,n in sorted(classes.items())])
    log('SUCCESS: structure and experimental network QA passed for both resolutions.')

# QGIS console editor executes scripts in its own namespace, which is not
# guaranteed to have __name__ == '__main__'. Run explicitly, as in previous steps.
try:
    main()
except Exception:
    # The console traceback is preserved. Also record failures in the diagnostic log.
    try:
        from qgis.core import QgsProject
        project_path=QgsProject.instance().fileName()
        if project_path:
            failure_log=Path(project_path).resolve().parent.parent/'08_documentation/mobility_execution_v01.log'
            with failure_log.open('a', encoding='utf-8') as fp:
                fp.write(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] ERROR\n")
                fp.write(traceback.format_exc()+'\n')
    except Exception:
        pass
    raise
