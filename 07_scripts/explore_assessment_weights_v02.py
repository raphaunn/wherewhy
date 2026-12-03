"""where&why v02: bounded independent importance controls, live maps, saved spatial snapshots.
Run in QGIS Python console. Published assessments, policies and defaults are read-only.
Legacy interaction_policy v1 remains unchanged. Optional explorer_policy supports N members.
"""
from pathlib import Path
from contextlib import closing
import copy, hashlib, json, math, re, sqlite3, tempfile, shutil, csv, runpy
from datetime import datetime, timezone


def need(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load_json(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))


def identifier(s):
    return isinstance(s,str) and re.fullmatch(r'[a-z][a-z0-9_]{0,49}',s) is not None


def weighted(terms):
    return None if any(v is None for v,w in terms) else sum(v*w for v,w in terms)


def calculate(u, cfg, sc):
    af=weighted([(weighted([(u[c['indicator']],c['weight']) for c in p['criteria']]),p['weight']) for p in cfg['audiences']])
    co=weighted([(u[c['indicator']],c['weight']) for c in cfg['contact_criteria']])
    return af,co,weighted([(af,sc['audience_weight']),(co,sc['contact_weight'])])


def group_items(cfg,sc,g,aid=None):
    if g=='dimensions':
        return {'audience_weight':sc['audience_weight'],'contact_weight':sc['contact_weight']}
    if g=='audiences': items,key=cfg['audiences'],'id'
    elif g=='contact_criteria': items,key=cfg['contact_criteria'],'indicator'
    elif g=='audience_criteria':
        items,key=next(p['criteria'] for p in cfg['audiences'] if p['id']==aid),'indicator'
    else: raise RuntimeError('Unknown policy group: '+str(g))
    return {i[key]:i['weight'] for i in items}


def assign_group(cfg,sc,g,aid,weights):
    if g=='dimensions': sc.update(weights);return
    if g=='audiences': items,key=cfg['audiences'],'id'
    elif g=='contact_criteria': items,key=cfg['contact_criteria'],'indicator'
    else: items,key=next(p['criteria'] for p in cfg['audiences'] if p['id']==aid),'indicator'
    for i in items:i['weight']=weights[i[key]]


LABELS={'audience_weight':'Audience Fit','contact_weight':'Contact Opportunity',
        'poi_f_food_service_pt_r600_n':'Food service — mapped points within 600 m',
        'tr_f_public_transport_pt_r600_n':'Public transport — mapped points within 600 m',
        'pop_15_24_density_km2':'Resident density, age 15–24 (people/km²)',
        'pop_25_64_density_km2':'Resident density, age 25–64 (people/km²)'}


def label(cfg,key):
    for c in [c for p in cfg['audiences'] for c in p['criteria']]+cfg['contact_criteria']:
        if c['indicator']==key and c.get('label'):return c['label']
    return next((p.get('label',key) for p in cfg['audiences'] if p['id']==key), LABELS.get(key,key))


def bounded_weights(default, factors, bounds):
    """Fixed unlisted members keep their baseline weight. Authorized weights are
    proportional to baseline * importance, clamped to authorized final shares.
    Solve sum(clamp(k * raw, lo, hi)) = remaining mass by bisection.
    """
    need(set(factors)==set(bounds) and set(bounds)<=set(default),'Invalid control keys')
    need(all(math.isfinite(x) and x>0 for x in default.values()) and abs(sum(default.values())-1)<1e-9,'Invalid reference weights')
    fixed={k:v for k,v in default.items() if k not in bounds};mass=1-sum(fixed.values())
    for k,(lo,hi) in bounds.items():
        need(0<lo<=default[k]+1e-10 and default[k]<=hi+1e-10 and hi<=1,'Reference outside bounds: '+k)
        need(math.isfinite(factors[k]) and factors[k]>0,'Invalid importance factor')
    need(sum(v[0] for v in bounds.values())<=mass+1e-10 and sum(v[1] for v in bounds.values())>=mass-1e-10,'Infeasible bounds')
    if not bounds or all(abs(v-1)<1e-12 for v in factors.values()):return dict(default)
    raw={k:default[k]*factors[k] for k in bounds}
    def at(s):return {k:min(bounds[k][1],max(bounds[k][0],s*v)) for k,v in raw.items()}
    lo=0.;hi=max(bounds[k][1]/raw[k] for k in raw)
    for _ in range(80):
        mid=(lo+hi)/2
        if sum(at(mid).values())<mass:lo=mid
        else:hi=mid
    out={**fixed,**at((lo+hi)/2)}
    need(abs(sum(out.values())-1)<1e-9,'Normalization failed')
    return out


def policy_groups(cfg, policy, custom=False):
    """Adapt legacy two-member limits to independent controls. Optional custom
    policy is separate, never overwrites the policy used in demo validation."""
    need(policy['schema_version']==1 and policy['briefing_id']==cfg['briefing_id'],'Policy mismatch')
    result=[];seen=set()
    for r in policy['groups' if custom else 'allowed']:
        g=r['group'];aid=r.get('audience_id');key=(g,aid)
        need(key not in seen,'Duplicate policy group');seen.add(key)
        items=group_items(cfg,cfg['scenarios'][0],g,aid)
        if custom:
            members=r['members'];need(len({m['id'] for m in members})==len(members),'Repeated member')
            b={m['id']:(m['min_pct']/100,m['max_pct']/100) for m in members}
            labels={m['id']:m.get('label',label(cfg,m['id'])) for m in members}
        else:
            first=r['first'];need(len(items)==2 and first in items,'Legacy policy requires exactly two members; use expert explorer_policy for larger groups')
            other=next(k for k in items if k!=first);lo=r['min_pct']/100;hi=r['max_pct']/100
            b={first:(lo,hi),other:(1-hi,1-lo)}
            labels={k:label(cfg,k) for k in b}
        need(len(b)>=2,'Authorize at least two members per adjustable group')
        for sc in cfg['scenarios']:
            bounded_weights(group_items(cfg,sc,g,aid),{k:1. for k in b},b)
        result.append((g,aid,b,labels))
    need(bool(result) or custom,'No authorized controls')
    return result


def variant(default,index,groups,factors):
    cfg=copy.deepcopy(default);sc=cfg['scenarios'][index]
    for g,aid,b,_ in groups:
        w=bounded_weights(group_items(default,default['scenarios'][index],g,aid),factors[(g,aid)],b)
        assign_group(cfg,sc,g,aid,w)
    cfg['scenarios']=[sc]
    return cfg,sc


def load_catalog(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as f:
        records=list(csv.DictReader(f))
    need(len(records)==len({r['indicator_id'] for r in records}),'Duplicate catalogue IDs')
    return {r['indicator_id']:r for r in records}


def criterion_description(c, catalog):
    k=c['indicator'];m=catalog[k];fn=c['function']
    if fn['type']=='increasing_saturation': direction='Utility rises from 0 to 1'
    elif fn['type']=='decreasing_saturation': direction='Utility falls from 1 to 0'
    else: raise RuntimeError('Unsupported preference: '+str(fn['type']))
    return ('Measure: '+m['definition']+' ['+m['unit']+'].\n'+direction+
        f" between {fn['low']:g} and {fn['high']:g}; capped outside that interval.\n"+
        'Briefing rationale: '+(c.get('rationale') or 'Not documented in this configuration; expert review required.')+
        '\nLimit: '+m['limitation']+'\nMissing value: '+m['null_meaning']+'; missing criterion leaves the score unassessed.')


def preference_check(raw,fn):
    if raw is None:return None
    a,b=fn['low'],fn['high'];need(math.isfinite(raw) and math.isfinite(a) and math.isfinite(b) and a<b,'Invalid raw value or breakpoints')
    v=max(0.,min(1.,(raw-a)/(b-a)))
    need(fn['type'] in ('increasing_saturation','decreasing_saturation'),'Unsupported preference')
    return v if fn['type']=='increasing_saturation' else 1-v


def row_fingerprint(records):
    h=hashlib.sha256()
    for gid,record in sorted(records.items()):
        h.update(json.dumps([gid,record],sort_keys=True,allow_nan=False,ensure_ascii=False,separators=(',',':')).encode('utf-8')+b'\n')
    return h.hexdigest()


def top_ids(pairs):
    n=math.ceil(len(pairs)*.1)
    return {gid for gid,v in sorted(pairs,key=lambda p:(-p[1],p[0]))[:n]}


def save_backup(src,dest):
    with closing(sqlite3.connect(Path(src).resolve().as_uri()+'?mode=ro',uri=True)) as inp:
        with closing(sqlite3.connect(str(dest))) as out:
            inp.backup(out)
            need(out.execute('PRAGMA quick_check').fetchall()==[('ok',)],'Saved GeoPackage integrity failed')

SNAPSHOT_FIELDS=['default_score','preview_score','delta_score','audience_fit','contact_opportunity','default_top10','preview_top10','priority_change']

def same_number(x,y):
    return (x is None and y is None) or (x is not None and y is not None and math.isclose(x,y,rel_tol=1e-10,abs_tol=1e-9))

def snapshot_expected(evaluate,raw_rows,default,cfg,index):
    ref=default['scenarios'][index]['id'];sid=cfg['scenarios'][0]['id'];out={};pairs=[]
    for gid,raw in raw_rows.items():
        d=evaluate(raw,default)['score_'+ref];v=evaluate(raw,cfg);s=v['score_'+sid];delta=None if d is None or s is None else s-d
        if delta is not None:pairs.append((gid,d,s))
        out[gid]=[d,s,delta,v['audience_fit'],v['contact_opportunity']]
    before=top_ids([(g,d) for g,d,s in pairs]);after=top_ids([(g,s) for g,d,s in pairs])
    for gid,row in out.items():
        a,b=int(gid in before),int(gid in after)
        row.extend([None]*3 if row[2] is None else [a,b,1 if a and b else 2 if b else 3 if a else 0])
    return out

def verify_snapshot_rows(db,name,expected):
    need(re.fullmatch(r'exploration_[a-z0-9_]+',name),'Invalid snapshot table')
    seen=set()
    for gid,*values in db.execute('SELECT grid_id,'+','.join(SNAPSHOT_FIELDS)+' FROM "'+name+'"'):
        need(gid in expected and gid not in seen,'Snapshot key mismatch: '+str(gid));seen.add(gid)
        need(all(same_number(x,y) for x,y in zip(values,expected[gid])),'Snapshot score/priority mismatch: '+gid)
    need(seen==set(expected),'Snapshot cell coverage mismatch')

# --- QGIS interface ---
from qgis.core import (QgsProject,QgsVectorLayer,QgsFeature,QgsField,QgsGeometry,
    QgsFillSymbol,QgsRuleBasedRenderer,QgsVectorFileWriter,NULL)
from qgis.PyQt.QtCore import Qt,QVariant,QTimer
from qgis.PyQt.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QSlider,
    QComboBox,QPushButton,QFileDialog,QMessageBox,QInputDialog,QScrollArea,QWidget,QGroupBox,QPlainTextEdit)


def val(v):
    return None if v is None or v==NULL else float(v)


def rule_renderer(field,mode):
    rules=[]
    if mode=='delta':
        rules=[(f'"{field}" < -0.10','#B35806','Loss > 0.10'),(f'"{field}" >= -0.10 AND "{field}" < -0.02','#F1A340','Loss 0.02–0.10'),(f'"{field}" >= -0.02 AND "{field}" <= 0.02','#F0F0F0','Change within ±0.02'),(f'"{field}" > 0.02 AND "{field}" <= 0.10','#67A9CF','Gain 0.02–0.10'),(f'"{field}" > 0.10','#2166AC','Gain > 0.10')]
    elif mode=='priority':
        rules=[(f'"{field}" = {i}',c,l) for i,c,l in [(0,'#E5E5E5','Neither top 10%'),(1,'#398B83','Priority in both'),(2,'#547FB5','New priority'),(3,'#D39C51','Original priority lost')]]
    else:
        for i,c in enumerate(['#F0F0F0','#D4E7E2','#A3CEC4','#539B8F','#17534F']):
            op='>=' if i==0 else '>'
            rules.append((f'"{field}" {op} {i/5} AND "{field}" <= {(i+1)/5}',c,f'{i/5:.1f} – {(i+1)/5:.1f}'))
    rules.append((f'"{field}" IS NULL','#929292','Not assessed'))
    root=QgsRuleBasedRenderer.Rule(None)
    for expr,color,desc in rules:
        rule=QgsRuleBasedRenderer.Rule(QgsFillSymbol.createSimple({'color':color,'outline_style':'no'}));rule.setFilterExpression(expr);rule.setLabel(desc);root.appendChild(rule)
    return QgsRuleBasedRenderer(root)


VIEWS=[('Current suitability','preview_score','score'),('Original suitability','default_score','score'),('Change vs original','delta_score','delta'),('Priority changes (top 10%)','priority_change','priority'),('Current Audience Fit','audience_fit','score'),('Current Contact Opportunity','contact_opportunity','score')]

VIEW_HELP={
 'preview_score':'Current weighted suitability, 0–1. Darker green = higher suitability under the current briefing preferences. Compare with Original suitability to see whether priorities change. Not a success probability or measured reach.',
 'default_score':'Published reference suitability, 0–1, for the selected original scenario. Sliders do not change this map. Use it as the comparison reference, not as observed ground truth.',
 'delta_score':'Current minus original score. Blue = gain, orange = loss, pale grey = change within ±0.02. The 0.02 and 0.10 boundaries are visual conventions, not significance tests.',
 'priority_change':'Compares the top 10% of scored cells (rounded up; ties by grid_id). Green = both, blue = newly selected, orange = no longer selected, pale grey = neither. Different selection does not prove a better commercial decision.',
 'audience_fit':'Current weighted fit to the selected audiences, according to their configured criteria. In the demo these are estimated residential age densities, not people present during the campaign.',
 'contact_opportunity':'Current weighted fit to the configured contact criteria. In the demo these are mapped food-service and transport points within 600 m of cell anchors, not observed footfall, ridership or actual access.'}


class Explorer(QDialog):
    def __init__(self,root,mp):
        super().__init__();self.root=root;self.mp=mp;self.project=QgsProject.instance();self.preview_id=None;self.closed=False
        self.setWindowTitle('where&why | Scenario Explorer v02.3');self.resize(690,800)
        self.manifest=load_json(mp);self.default=self.manifest['configuration'];cfg=self.default
        bid=cfg['briefing_id'];res=cfg['resolution_m'];self.bid=bid;self.res=res
        need(cfg['schema_version']==1 and cfg['modality']=='A' and identifier(bid),'Unsupported assessment')
        self.contract=runpy.run_path(str(root/'07_scripts'/'territory_profile_v01.py'))['select_grid'](root,cfg);grid=self.contract['grid']
        if 'territory_profile_sha256' in self.manifest:need(self.manifest['territory_profile_sha256']==self.contract['profile_sha256'] and self.manifest['input_grid_content_sha256']==grid['content_sha256'],'Published assessment profile mismatch')
        else:print('NOTICE: legacy original manifest; source scores and raw utilities checked, current registered grid checked separately.',flush=True)
        need(cfg['site_feasibility']['status']=='not_assessed' and not cfg['site_feasibility']['hard_constraints'],'Unsupported constraints')
        need(cfg.get('status')!='exploratory_variant_not_recommendation','Select original campaign manifest, not an exploratory variant')
        store=runpy.run_path(str(root/'07_scripts/campaign_store_v01.py'));self.managed=store['managed_manifest'](root,mp,cfg);self.paths=store['paths'](root,cfg,self.managed)
        self.policy_path,self.policy,custom=store['policy_for'](root,cfg,self.managed);self.groups=policy_groups(cfg,self.policy,custom);self.policy_hash=digest(self.policy_path);self.manifest_hash=digest(mp)
        if self.managed:need(self.policy_hash==self.manifest['config_sha256'],'Published configuration hash mismatch')
        self.scenarios=cfg['scenarios'];name=f'assessment_{bid}_{res}m';need(self.manifest['output_layer']==name,'Manifest output mismatch')
        source=self.paths['assessment'];src=QgsVectorLayer(f'{source}|layername={name}','assessment source','ogr');need(src.isValid() and src.crs().authid()==grid['crs'],'Invalid assessment source')
        self.catalog_path=self.contract['catalogue'];self.catalog=load_catalog(self.catalog_path);self.catalog_hash=digest(self.catalog_path)
        self.criteria=[c for p in cfg['audiences'] for c in p['criteria']]+cfg['contact_criteria'];inds=[c['indicator'] for c in self.criteria];need(len(set(inds))==len(inds),'Duplicate indicator')
        need(set(inds)<=set(self.catalog),'Criterion missing from indicator catalogue')
        required=['grid_id','grid_area_m2']+['raw_'+i for i in inds]+['u_'+i for i in inds]+['score_'+s['id'] for s in self.scenarios];need(set(required)<=set(src.fields().names()),'Assessment fields missing')
        preview=QgsVectorLayer('MultiPolygon?crs='+grid['crs'],f'EXPLORATION — {bid} — {res}m','memory');pr=preview.dataProvider()
        names=['default_score','preview_score','delta_score','audience_fit','contact_opportunity'];flags=['default_top10','preview_top10','priority_change']
        need(pr.addAttributes([QgsField('grid_id',QVariant.String),QgsField('grid_area_m2',QVariant.Double)]+[QgsField(k,QVariant.Double) for k in names]+[QgsField(k,QVariant.Int) for k in flags]),'Cannot create preview fields');preview.updateFields()
        lookup={};features=[];fingerprint={}
        # Cross-check published raw values against the registered source, including legacy manifests.
        q=lambda k:'"'+k.replace('"','""')+'"'
        with closing(sqlite3.connect(self.contract['library'].as_uri()+'?mode=ro',uri=True)) as db:
            registered={row[0]:row[1:] for row in db.execute('SELECT '+','.join(q(k) for k in ['grid_id','grid_area_m2']+inds)+' FROM '+q(grid['layer']))}
        need(len(registered)==grid['cell_count'],'Registered grid key mismatch')
        self.registered_raw={gid:dict(zip(inds,row[1:])) for gid,row in registered.items()}
        self.engine=runpy.run_path(str(root/'07_scripts'/'run_territorial_assessment_v01.py'),init_globals={'WW_LIBRARY_MODE':True})
        for f in src.getFeatures():
            gid=str(f['grid_id']);need(gid not in lookup,'Duplicate grid_id');u={i:val(f['u_'+i]) for i in inds};scores={s['id']:val(f['score_'+s['id']]) for s in self.scenarios}
            need(all(v is None or 0<=v<=1.000000001 for v in u.values()),'Invalid utilities')
            for s in self.scenarios:
                x=calculate(u,cfg,s)[2];y=scores[s['id']];need((x is None and y is None) or (x is not None and y is not None and abs(x-y)<1e-8),'Stored default score mismatch: '+gid)
            raw={i:val(f['raw_'+i]) for i in inds}
            need(gid in registered,'Published key not in registered grid: '+gid)
            actual=[val(f['grid_area_m2'])]+[raw[i] for i in inds]
            need(all((x is None and y is None) or (x is not None and y is not None and math.isclose(x,y,rel_tol=1e-10,abs_tol=1e-9)) for x,y in zip(actual,registered[gid])),'Published raw value or area differs from registered grid: '+gid)
            for c in self.criteria:
                k=c['indicator'];x=preference_check(raw[k],c['function']);y=u[k]
                need((x is None and y is None) or (x is not None and y is not None and abs(x-y)<1e-8),'Stored criterion utility mismatch: '+gid+' / '+k)
            fingerprint[gid]={'raw':raw,'utilities':u,'scores':scores,'area':val(f['grid_area_m2']),'geometry_sha256':hashlib.sha256(bytes(f.geometry().asWkb())).hexdigest()}
            lookup[gid]=(u,scores);nf=QgsFeature(preview.fields());geo=QgsGeometry(f.geometry());geo.convertToMultiType();nf.setGeometry(geo);nf.setAttributes([gid,val(f['grid_area_m2'])]+[None]*8);features.append(nf)
        self.source_fingerprint=row_fingerprint(fingerprint);self.source_path=source
        need(len(features)==grid['cell_count'],'Unexpected cell count');ok,_=pr.addFeatures(features);need(ok,'Cannot populate preview');preview.updateExtents()
        self.rows={f.id():(str(f['grid_id']),*lookup[str(f['grid_id'])]) for f in preview.getFeatures()};preview.setRenderer(rule_renderer('preview_score','score'))
        layout=QVBoxLayout(self);header=QLabel(f'{bid} | {cfg["study_area"]} | {res} m\nExperimental configuration — not a validated commercial recommendation.');header.setWordWrap(True);layout.addWidget(header)
        self.combo=QComboBox();self.combo.addItems([s['id'] for s in self.scenarios]);layout.addWidget(QLabel('Original reference scenario'));layout.addWidget(self.combo)
        self.saved_combo=QComboBox();self.saved_combo.addItem('Select a saved scenario');self.refresh_saved();savedrow=QHBoxLayout();savedrow.addWidget(self.saved_combo,1);loadbtn=QPushButton('Verify & load saved');loadbtn.clicked.connect(self.load_saved);savedrow.addWidget(loadbtn);layout.addLayout(savedrow)
        self.view=QComboBox();self.view.addItems([v[0] for v in VIEWS]);layout.addWidget(QLabel('Map view'));layout.addWidget(self.view)
        self.view_help=QLabel();self.view_help.setWordWrap(True);layout.addWidget(self.view_help)
        self.info=QLabel('1.00× = original importance. Controls are individual; final weights are normalized within each group and bounded by expert policy.');self.info.setWordWrap(True);layout.addWidget(self.info)
        helpbtn=QPushButton('Campaign & criterion definitions');helpbtn.clicked.connect(self.show_definitions);layout.addWidget(helpbtn)
        scroll=QScrollArea();scroll.setWidgetResizable(True);content=QWidget();body=QVBoxLayout(content);self.controls={};self.weight_labels={}
        for g,aid,b,labels in self.groups:
            title={'dimensions':'Strategic dimensions','audiences':'Selected target audiences (strategic priority, not population share)','contact_criteria':'Contact opportunity criteria','audience_criteria':'Audience criteria'}[g]+(f' — {label(cfg,aid)}' if aid else '')
            box=QGroupBox(title);bl=QVBoxLayout(box)
            for k,(lo,hi) in b.items():
                lbl=QLabel();lbl.setWordWrap(True);bl.addWidget(lbl);s=QSlider(Qt.Horizontal);s.setRange(25,400);s.setSingleStep(5);s.setValue(100);bl.addWidget(s);self.controls[(g,aid,k)]=s;self.weight_labels[(g,aid,k)]=lbl
                criterion=next((c for c in self.criteria if c['indicator']==k),None)
                rationale=(self.catalog[k]['definition']+' ['+self.catalog[k]['unit']+'].') if criterion else ('Strategic priority of this selected audience, not its population share.' if g=='audiences' else 'Relative importance of this dimension in the final suitability score.')
                if rationale:
                    note=QLabel(rationale);note.setWordWrap(True);bl.addWidget(note)
                    if criterion:note.setToolTip(criterion_description(criterion,self.catalog));lbl.setToolTip(criterion_description(criterion,self.catalog))
                s.valueChanged.connect(self.schedule)
            body.addWidget(box)
        self.effective=QLabel();self.effective.setWordWrap(True);body.addWidget(self.effective);body.addStretch(1);scroll.setWidget(content);layout.addWidget(scroll,1)
        self.summary=QLabel();self.summary.setWordWrap(True);layout.addWidget(self.summary)
        self.timer=QTimer(self);self.timer.setSingleShot(True);self.timer.setInterval(180);self.timer.timeout.connect(self.safe_update)
        buttons=QHBoxLayout()
        for title,fn in [('Reset to original',self.reset),('Save scenario',self.save),('Close',self.close)]:
            b=QPushButton(title);b.clicked.connect(fn);buttons.addWidget(b)
        layout.addLayout(buttons);self.combo.currentIndexChanged.connect(self.reset);self.view.currentIndexChanged.connect(self.change_view)
        self.preview_id=preview.id();self.project.addMapLayer(preview);self.project.layersWillBeRemoved.connect(self.on_removal)
        try:self.change_view();self.reset()
        except Exception:self.cleanup();raise

    def show_definitions(self,*_):
        dlg=QDialog(self);dlg.setWindowTitle('Campaign & criterion definitions');dlg.resize(690,650)
        layout=QVBoxLayout(dlg);txt=QPlainTextEdit();txt.setReadOnly(True)
        cfg,sc=self.current();ref=self.default['scenarios'][self.combo.currentIndex()]
        lines=['CAMPAIGN: '+self.bid, 'Objective: '+cfg.get('objective','Not documented'), 'Reference: '+ref['id'], 'Context: '+cfg['study_area']+' | '+str(self.res)+' m', 'Status: '+cfg.get('status','Not documented'), '', 'AUDIENCE FIT — selected strategic audiences; not population shares.']
        for p in cfg['audiences']:
            lines += [p.get('label',p['id'])+f" — current audience weight {p['weight']:.1%}"]
            for c in p['criteria']:
                lines += [label(cfg,c['indicator'])+f" | within audience: {c['weight']:.1%} | global: {sc['audience_weight']*p['weight']*c['weight']:.2%}",criterion_description(c,self.catalog),'']
        lines += ['CONTACT OPPORTUNITY — configured contextual proxies.']
        for c in cfg['contact_criteria']:
            lines += [label(cfg,c['indicator'])+f" | within contact: {c['weight']:.1%} | global: {sc['contact_weight']*c['weight']:.2%}",criterion_description(c,self.catalog),'']
        lines += ['FIXED MODEL RULES','Functions, breakpoints, geography, criteria and any mandatory rules are not editable here. Site feasibility: '+cfg['site_feasibility']['status'], 'Weights are maximum possible contributions; actual contribution = global weight × local utility.', 'LIMITATIONS']+cfg.get('limitations',[])
        txt.setPlainText('\n'.join(lines));layout.addWidget(txt);b=QPushButton('Close');b.clicked.connect(dlg.accept);layout.addWidget(b);(getattr(dlg,"exec",None) or dlg.exec_)()

    def layer(self):return self.project.mapLayer(self.preview_id) if self.preview_id else None
    def factors(self):return {(g,aid):{k:self.controls[(g,aid,k)].value()/100 for k in b} for g,aid,b,_ in self.groups}
    def current(self):return variant(self.default,self.combo.currentIndex(),self.groups,self.factors())
    def schedule(self,*_):
        if not self.closed:self.timer.start()
    def safe_update(self):
        try:self.update_preview()
        except Exception as e:self.summary.setText('Preview error: '+str(e));print('ERROR: '+str(e),flush=True)
    def reset(self,*_):
        if self.closed:return
        for s in self.controls.values():s.blockSignals(True);s.setValue(100);s.blockSignals(False)
        self.update_preview()
    def change_view(self,*_):
        layer=self.layer()
        if layer:
            _,f,m=VIEWS[self.view.currentIndex()];self.view_help.setText(VIEW_HELP[f] if f not in ('audience_fit','contact_opportunity') else (('Current weighted fit to the selected audiences: '+', '.join(p.get('label',p['id']) for p in self.default['audiences'])+'. Uses configured criteria, not measured campaign audience.') if f=='audience_fit' else ('Current weighted suitability under the contact criteria: '+', '.join(label(self.default,c['indicator']) for c in self.default['contact_criteria'])+'. Not measured contacts or commercial success.')));layer.setRenderer(rule_renderer(f,m));layer.triggerRepaint()
            try:iface.layerTreeView().refreshLayerSymbology(layer.id())
            except Exception:pass
    def update_preview(self):
        self.timer.stop();layer=self.layer();need(layer is not None,'Preview layer removed; reopen explorer')
        cfg,sc=self.current();ref=self.default['scenarios'][self.combo.currentIndex()];factors=self.factors()
        for g,aid,b,labels in self.groups:
            orig=group_items(self.default,ref,g,aid);cur=group_items(cfg,sc,g,aid)
            for k,(lo,hi) in b.items():
                self.weight_labels[(g,aid,k)].setText(f'{labels[k]} | {factors[(g,aid)][k]:.2f}×\nWeight: {orig[k]*100:.1f}% → {cur[k]*100:.1f}% (allowed {lo*100:.0f}–{hi*100:.0f}%)')
        calculated=[];pairs=[]
        for fid,(gid,u,scores) in self.rows.items():
            a,c,v=calculate(u,cfg,sc);d=scores[ref['id']];delta=None if d is None or v is None else v-d
            if delta is not None:pairs.append((gid,d,v))
            calculated.append((fid,gid,d,v,delta,a,c))
        before=top_ids([(g,d) for g,d,v in pairs]);after=top_ids([(g,v) for g,d,v in pairs]);changes={}
        for fid,gid,d,v,delta,a,c in calculated:
            x,y=int(gid in before),int(gid in after);flag=1 if x and y else 2 if y else 3 if x else 0
            changes[fid]={2:d,3:v,4:delta,5:a,6:c,7:x if delta is not None else None,8:y if delta is not None else None,9:flag if delta is not None else None}
        need(layer.dataProvider().changeAttributeValues(changes),'Cannot update preview');layer.triggerRepaint()
        eff=[(label(cfg,t['indicator']),sc['audience_weight']*p['weight']*t['weight']) for p in cfg['audiences'] for t in p['criteria']]+[(label(cfg,t['indicator']),sc['contact_weight']*t['weight']) for t in cfg['contact_criteria']]
        self.effective.setText('Effective global criterion weights (maximum contribution):\n'+'\n'.join(f'{k}: {100*w:.2f}%' for k,w in eff))
        self.summary.setText(f'Scored: {len(pairs)}/{len(self.rows)} | Max score change: {max((abs(v-d) for g,d,v in pairs),default=0):.4f}\nTop 10% retained: {len(before&after)}/{len(before)}. New: {len(after-before)}.\nNo site feasibility or dynamic sensitivity/zone recalculation.')
        self.last_changes=changes

    def refresh_saved(self):
        base=self.paths['explorations']
        self.saved_combo.clear();self.saved_combo.addItem('Select a saved scenario',None)
        for p in sorted(base.glob('*/exploration_manifest.json')):
            self.saved_combo.addItem(p.parent.name,str(p))

    def load_saved(self,*_):
        path=self.saved_combo.currentData()
        if not path:return
        try:
            meta=load_json(path);cfg=meta['configuration'];prov=cfg['exploration_provenance']
            need(prov['parent_manifest_sha256']==self.manifest_hash and prov['policy_sha256']==self.policy_hash,'Saved scenario belongs to a different reference or policy')
            need(cfg['resolution_m']==self.res,'Saved resolution mismatch')
            if 'source_fingerprint' in meta:need(meta['source_fingerprint']==self.source_fingerprint and meta['catalogue_sha256']==self.catalog_hash and meta.get('territory_profile_sha256')==self.contract['profile_sha256'],'Source assessment, profile or catalogue changed since save')
            else:print('NOTICE: legacy saved scenario has no logical source fingerprint; weights and original manifest still checked.',flush=True)
            cp=(self.root/meta['configuration_path'].replace('\\','/')).resolve();need(cp.is_relative_to(self.root.resolve()),'Configuration path outside project');need(digest(cp)==meta['config_sha256'] and load_json(cp)==cfg,'Saved configuration mismatch')
            need(re.fullmatch(r'exploration_[a-z0-9_]+',meta['output_layer']),'Invalid snapshot layer');snapshot=Path(path).parent/(meta['output_layer']+'.gpkg');need(snapshot.is_file(),'Saved spatial snapshot missing')
            index=next(i for i,s in enumerate(self.scenarios) if s['id']==prov['reference_scenario'])
            factors={(r['group'],r.get('audience_id')):r['factors'] for r in prov['importance_factors']}
            need(set(factors)=={(g,aid) for g,aid,_,_ in self.groups},'Saved control groups mismatch')
            for g,aid,b,_ in self.groups:
                need(set(factors[(g,aid)])==set(b),'Saved controls mismatch')
                need(all(.25<=v<=4 and abs(v*100-round(v*100))<1e-8 for v in factors[(g,aid)].values()),'Saved factors out of range')
            predicted,_=variant(self.default,index,self.groups,factors)
            need(all(predicted[k]==cfg[k] for k in ('audiences','contact_criteria','scenarios','site_feasibility','study_area','resolution_m','modality')),'Saved weights or fixed configuration mismatch')
            self.verify_snapshot(snapshot,meta['output_layer'],cfg,index)
            self.combo.blockSignals(True);self.combo.setCurrentIndex(index);self.combo.blockSignals(False)
            for (g,aid,k),slider in self.controls.items():
                slider.blockSignals(True);slider.setValue(round(factors[(g,aid)][k]*100));slider.blockSignals(False)
            self.update_preview()
            print('VERIFIED & LOADED: '+str(path)+' | no new files',flush=True)
        except Exception as e:QMessageBox.warning(self,'Cannot load saved scenario',str(e))

    def verify_snapshot(self,path,name,cfg,index):
        """Independent evaluation from registered raw values, with spatial read-back.
        No formal publication or other persistent files are produced.
        """
        contract=runpy.run_path(str(self.root/'07_scripts'/'territory_profile_v01.py'))['select_grid'](self.root,self.default)
        need(contract['profile_sha256']==self.contract['profile_sha256'],'Territorial profile changed; reopen explorer')
        need(digest(self.mp)==self.manifest_hash and digest(self.policy_path)==self.policy_hash,'Reference or policy changed; reopen explorer')
        expected=snapshot_expected(self.engine['evaluate'],self.registered_raw,self.default,cfg,index)
        with closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True)) as db:
            need(db.execute('PRAGMA quick_check').fetchall()==[('ok',)],'Snapshot SQLite integrity failed')
            verify_snapshot_rows(db,name,expected)
        check=QgsVectorLayer(f'{path}|layername={name}','read-back verification','ogr')
        need(check.isValid() and check.crs().authid()==contract['grid']['crs'],'Invalid saved geometry/CRS')
        original={str(f['grid_id']):(QgsGeometry(f.geometry()),val(f['grid_area_m2'])) for f in self.layer().getFeatures()}
        seen=set()
        for f in check.getFeatures():
            gid=str(f['grid_id']);need(gid in original and gid not in seen,'Saved geometry key mismatch');seen.add(gid)
            geo,area=original[gid];need(same_number(val(f['grid_area_m2']),area) and (geo.equals(f.geometry()) or geo.isGeosEqual(f.geometry())),'Saved area or geometry differs: '+gid)
        need(seen==set(original),'Saved geometry coverage mismatch')
        del check
        print(f'VERIFIED SNAPSHOT: {len(expected)} cells | independent engine reproduction, priorities, areas and geometries',flush=True)

    def save(self,*_):
        try:self.save_impl()
        except Exception as e:QMessageBox.warning(self,'Save failed',str(e));print('ERROR saving exploration: '+str(e),flush=True)
    def save_impl(self):
        self.update_preview();cfg,sc=self.current();
        if self.managed:
            ref=self.default['scenarios'][self.combo.currentIndex()];need(any(abs(v-group_items(self.default,ref,g,aid)[k])>1e-10 for g,aid,b,_ in self.groups for k,v in group_items(cfg,sc,g,aid).items()),'No effective change from reference; nothing to save')
        bid,ok=QInputDialog.getText(self,'Save scenario','Unique scenario ID (lowercase, underscores):')
        if not ok:return
        need(identifier(bid) and bid!=self.bid,'Use a new valid ID');need(digest(self.mp)==self.manifest_hash and digest(self.policy_path)==self.policy_hash and digest(self.catalog_path)==self.catalog_hash,'Reference, policy or catalogue changed on disk; reopen explorer')
        cfg['briefing_id']=bid;cfg['status']='exploratory_variant_not_recommendation';cfg['exploration_provenance']={'parent_briefing_id':self.bid,'parent_config_sha256':self.manifest['config_sha256'],'parent_manifest_sha256':self.manifest_hash,'reference_scenario':sc['id'],'policy_sha256':self.policy_hash,'policy':self.policy,'importance_factors':[{'group':g,'audience_id':aid,'factors':f} for (g,aid),f in self.factors().items()],'normalization':'bounded_proportional_v02','source_fingerprint':self.source_fingerprint,'catalogue_sha256':self.catalog_hash}
        base=self.paths['explorations'];base.mkdir(parents=True,exist_ok=True);name=f'exploration_{bid}_{self.res}m';folder=base/bid
        config=folder/f'briefing_{bid}_{self.res}m.json';legacy_config=self.root/'05_scenarios'/config.name;formal=self.root/'04_models'/f'territorial_assessment_{bid}_{self.res}m.gpkg';formal_manifest=self.root/'04_models'/f'manifest_{bid}_{self.res}m.json'
        need(not any(p.exists() for p in (folder,legacy_config,formal,formal_manifest)),'Scenario ID already used; no overwrite')
        folder.mkdir();created_config=False;dest=folder/(name+'.gpkg');metadata=folder/'exploration_manifest.json';raw=json.dumps(cfg,indent=2,ensure_ascii=False).encode('utf-8')
        try:
            with tempfile.TemporaryDirectory(prefix='ww_explore_',dir=str(base),ignore_cleanup_errors=True) as tmp:
                staged=Path(tmp)/dest.name;opt=QgsVectorFileWriter.SaveVectorOptions();opt.driverName='GPKG';opt.fileEncoding='UTF-8';opt.layerName=name
                r=QgsVectorFileWriter.writeAsVectorFormatV3(self.layer(),str(staged),self.project.transformContext(),opt);need(r[0]==QgsVectorFileWriter.NoError,'Write failed: '+str(r));save_backup(staged,dest)
            self.verify_snapshot(dest,name,cfg,self.combo.currentIndex())
            with config.open('xb') as f:created_config=True;f.write(raw)
            metadata.write_text(json.dumps({'type':'exploratory_spatial_snapshot','explorer_version':'02.3','verification':'Independent engine evaluation from registered raw values; persisted scores, priority flags, areas and geometries checked before save','saved_at_utc':datetime.now(timezone.utc).isoformat(),'source_fingerprint':self.source_fingerprint,'source_fingerprint_method':'sorted grid_id, raw criteria, utilities, published scores, area and geometry WKB SHA256','source_assessment':self.source_path.relative_to(self.root).as_posix(),'catalogue_sha256':self.catalog_hash,'engine_schema_version':1,'territory_profile_sha256':self.contract['profile_sha256'],'registered_grid_content_sha256':self.contract['grid']['content_sha256'],'explorer_script_sha256':digest(self.root/'07_scripts'/'explore_assessment_weights_v02.py'),'configuration':cfg,'configuration_path':config.relative_to(self.root).as_posix(),'config_sha256':hashlib.sha256(raw).hexdigest(),'output_layer':name,'gpkg_sha256_at_publication':digest(dest),'reference_manifest':self.mp.relative_to(self.root).as_posix(),'status':'exploratory_not_validated','notes':'Saved current and original score, delta and top-10% comparison. No recalculated robustness or zones.'},indent=2,ensure_ascii=False),encoding='utf-8')
        except Exception:
            if created_config:config.unlink(missing_ok=True)
            shutil.rmtree(folder,ignore_errors=True)
            if folder.exists():print('REVIEW: incomplete scenario folder retained; close QGIS and inspect '+str(folder),flush=True)
            raise
        self.refresh_saved()
        saved=QgsVectorLayer(f'{dest}|layername={name}',f'SAVED — {bid} — {self.res}m','ogr')
        if not saved.isValid():QMessageBox.warning(self,'Saved on disk','Snapshot saved, but QGIS could not load it automatically. Open '+str(dest));return
        _,field,mode=VIEWS[self.view.currentIndex()];saved.setRenderer(rule_renderer(field,mode));self.project.addMapLayer(saved);node=self.project.layerTreeRoot().findLayer(saved.id());node.setItemVisibilityChecked(False)
        print('SAVED: '+str(dest)+' | '+str(config),flush=True);QMessageBox.information(self,'Scenario saved','Spatial snapshot and reproducible configuration saved and verified.\nThe saved layer is in Layers (unchecked to keep the live map visible). Enable it after closing the explorer to compare with the original.\n'+str(dest))

    def on_removal(self,ids):
        keys=[v if isinstance(v,str) else v.id() for v in ids]
        if self.preview_id and self.preview_id in keys:
            self.preview_id=None;self.timer.stop();QTimer.singleShot(0,self.close)
    def cleanup(self):
        if self.closed:return
        self.closed=True;self.timer.stop();pid=self.preview_id;self.preview_id=None
        try:self.project.layersWillBeRemoved.disconnect(self.on_removal)
        except (TypeError,RuntimeError):pass
        if pid and self.project.mapLayer(pid) is not None:self.project.removeMapLayer(pid)
    def closeEvent(self,event):self.cleanup();super().closeEvent(event)


def main(root=None,path=None):
    from qgis import utils
    global iface
    iface=utils.iface
    project=QgsProject.instance();need(bool(project.fileName()),'Save project first');actual=Path(project.fileName()).resolve().parent.parent
    if path is None:
        runpy.run_path(str(actual/'07_scripts'/'wherewhy_workspace_v01.py'),init_globals={'WW_LIBRARY_MODE':True})['main']('explore');return
    root=Path(root).resolve();path=Path(path).resolve();need(root==actual and (path.parent==root/'04_models' or runpy.run_path(str(root/'07_scripts/campaign_store_v01.py'))['managed_manifest'](root,path,load_json(path)['configuration'])),'Reference is outside active workspace')
    old=getattr(utils,'ww_weight_explorer',None)
    if old is not None:
        try:old.close()
        except RuntimeError:pass
    print('START: where&why scenario explorer v02.2',flush=True)
    utils.ww_weight_explorer=Explorer(root,path);utils.ww_weight_explorer.show();print('SUCCESS: scenario explorer v02.2 open; original unchanged.',flush=True)

if not globals().get('WW_LIBRARY_MODE',False):main()
