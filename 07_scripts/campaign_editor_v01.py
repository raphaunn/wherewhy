"""Expert configuration UI; no independent analytical implementation."""
from pathlib import Path
import csv, json, math, runpy, sqlite3
from contextlib import closing

def need(ok,msg):
    if not ok:raise RuntimeError(msg)

class FormError(RuntimeError):
    def __init__(self, tab, message, row=None):
        super().__init__(message); self.tab=tab; self.row=row

def require(ok,tab,msg,row=None):
    if not ok: raise FormError(tab,msg,row)


def catalogue_label(k,cat):
    # The registered definition is authoritative; never invent a measure.
    return cat[k].get('definition','').strip() or k


def audience_presets(cat):
    result=[]
    for key,label,prefix in [('residents_all','All residents','pop_'),('residents_0_14','Residents aged 0–14','pop_0_14_'),('residents_15_24','Residents aged 15–24','pop_15_24_'),('residents_25_64','Residents aged 25–64','pop_25_64_'),('residents_65_plus','Residents aged 65+','pop_65_mais_')]:
        ids=[prefix+x for x in ('est','density_km2','share') if prefix+x in cat]
        if ids:result.append((key,label,ids))
    return result


MEASURE_GUIDE={
 'estimate':'Estimated residents in the cell; not a direct survey of that cell.',
 'density':'Quantity divided by effective cell area. Check unit; not a total count.',
 'share':'Fraction from 0 to 1, not 0 to 100. Check the denominator in the definition.',
 'count':'Mapped records inside the cell; not numbers of people.',
 'context_count':'Mapped records within a radius of the anchor; not a count within the cell or observed footfall.',
 'area':'Union area of mapped polygons within the cell; not available or permitted space.',
 'distance':'Straight-line distance from the anchor; not a walking distance. Smaller is not always preferable.',
 'length':'Mapped line length in the cell; not traffic volume.',
 'network_distance':'Experimental shortest-path distance including estimated connectors; not observed journey or verified access.',
 'network_count':'Mapped destinations reachable in the experimental graph; not measured visitors.'}

def indicator_help(m):
    return MEASURE_GUIDE.get(m.get('measurement',''),'Read the registered definition, unit and limits before choosing a function.')

def check_row_inputs(r,criterion=False):
    try:
        w=float(r['weight_pct']);need(math.isfinite(w) and 0<w<=100,'Reference % must be greater than 0 and at most 100.')
        a,b=r.get('min_pct',''),r.get('max_pct','');need(bool(a)==bool(b),'Fill both bounds or leave both blank (fixed).')
        if a:
            a,b=float(a),float(b);need(math.isfinite(a) and math.isfinite(b) and 0<a<b<=100,'Bounds: 0 < Min < Max <= 100.');need(a<=w<=b,'Reference % must be between Min % and Max %.')
        if criterion:
            a,b=float(r['low']),float(r['high']);need(math.isfinite(a) and math.isfinite(b) and a<b,'Lower breakpoint must be less than upper breakpoint.')
            need(r['function'] in ('increasing_saturation','decreasing_saturation'),'Choose a preference direction explicitly.')
    except (ValueError,TypeError):raise RuntimeError('Enter numeric reference, bounds (if authorized) and breakpoints (for criteria).')

def suggested_bounds(ref):
    # Explicit optional starting point, not a recommended or validated policy.
    v=float(ref);need(math.isfinite(v) and 0<v<100,'Enter a reference weight strictly between 0 and 100 first. A 100% single member stays fixed.')
    return min(20.,v),max(80.,v)


def compile_configuration(meta, audiences, criteria, dimensions, profile, catalog=None):
    """Form rows -> existing engine schema. No automatic analytical selections."""
    import re
    tab=0; row=None
    def check(ok,msg):require(ok,tab,msg,row)
    def text(x,msg):
        x=str(x).strip();check(bool(x),msg);return x
    def num(x,name):
        try:v=float(x)
        except (ValueError,TypeError):raise FormError(tab,name+' must be a number.',row)
        check(math.isfinite(v),name+' must be finite.');return v
    def pct(x,name):
        v=num(x,name);check(0<v<=100,name+' must be greater than 0 and at most 100.');return v/100
    def bounds(r,id,label,ref):
        lo,hi=str(r.get('min_pct','')).strip(),str(r.get('max_pct','')).strip()
        if not lo and not hi:return None
        check(bool(lo and hi),'Enter both Min % and Max %, or leave both blank for a fixed weight: '+label)
        a,b=num(lo,'Min %'),num(hi,'Max %');check(0<a<b<=100,'Bounds must satisfy 0 < Min < Max <= 100: '+label)
        check(a-1e-8<=ref*100<=b+1e-8,f'Reference {ref*100:g}% must be inside [{a:g}, {b:g}]%: {label}')
        return {'id':id,'label':label,'min_pct':a,'max_pct':b}
    bid=text(meta['briefing_id'],'Enter Campaign ID in Decision & context.');check(re.fullmatch(r'[a-z][a-z0-9_]{0,49}',bid) is not None,'Campaign ID: use lowercase letters, digits and underscores; start with a letter (max 50).');r=int(meta['resolution_m']);check(str(r) in profile['grids'],'Unregistered resolution')
    cfg={'schema_version':1,'briefing_id':bid,'title':text(meta['title'],'Enter Campaign title.'),'modality':'A','status':'expert_configuration_not_commercially_validated','purpose':meta['purpose'],'study_area':profile['study_area'],'resolution_m':r,'objective':text(meta['objective'],'Enter Decision objective (documentation, not a scoring input).'),'briefing_context':text(meta['context'],'Enter Briefing context / assumptions.'),'audiences':[],'contact_criteria':[],'site_feasibility':{'status':'not_assessed','hard_constraints':[],'diagnostic_fields':[],'notes':'Territorial pre-selection only; operational feasibility not assessed.'},'scenarios':[],'limitations':[text(meta['limitations'],'Enter Campaign-specific limitations.'),'Scores are modelled preferences, not observed contacts, probabilities or ROI. Missing criterion produces an unscored result.']}
    policy={'schema_version':1,'briefing_id':bid,'groups':[]};cfg['explorer_policy']=policy
    def group(g,rows,weights,aid=None):
        members=[m for m in rows if m is not None];name=g+(' / '+aid if aid else '')
        check(bool(weights),f'{name}: add at least one member.');check(abs(sum(weights.values())-1)<1e-9,f'{name}: reference weights must total 100%; current total {sum(weights.values())*100:g}%.')
        if members:
            check(len(members)>=2,'Authorize at least two members in '+name+' or leave all bounds blank (fixed).')
            record={'group':g,'members':members}
            if aid is not None:record['audience_id']=aid
            policy['groups'].append(record)
    amap={};ab=[];tab=1
    check(bool(audiences),'Add an audience using Add audience. Select a registered demographic starting point or define a custom profile.')
    for row,r0 in enumerate(audiences):
        aid=text(r0['id'],'Audience ID required.');check(re.fullmatch(r'[a-z][a-z0-9_]{0,49}',aid) is not None and aid!='contact' and aid not in amap,'Invalid, reserved or duplicate audience ID: '+aid);lab=text(r0['label'],'Enter a display name for '+aid);w=pct(r0['weight_pct'],lab+' Reference %')
        p={'id':aid,'label':lab,'weight':w,'rationale':text(r0['rationale'],f'{lab}: explain why this audience is relevant, its priority and allowed range (Why this choice / limits?).'),'criteria':[]};amap[aid]=p;cfg['audiences'].append(p);ab.append(bounds(r0,aid,lab,w))
    row=None;group('audiences',ab,{k:v['weight'] for k,v in amap.items()});cb=[];pounds={k:[] for k in amap};tab=2;used=set()
    for row,r0 in enumerate(criteria):
        k=text(r0['indicator'],'Select an indicator from the catalogue.');check(catalog is None or k in catalog,'Indicator is not in the registered catalogue: '+k);check(k not in used,'Repeated indicator: '+k+' (schema v1 does not permit double weighting).');used.add(k)
        lab=str(r0.get('label','')).strip() or (catalogue_label(k,catalog) if catalog is not None else k);g=r0['group'];check(g=='contact' or g in amap,'Choose Contact Opportunity or an existing audience: '+g)
        w=pct(r0['weight_pct'],lab+' Reference %');fn=r0['function'];check(fn in ('increasing_saturation','decreasing_saturation'),'Choose a supported preference function: '+k);lo=num(r0['low'],lab+' Lower breakpoint');hi=num(r0['high'],lab+' Upper breakpoint');check(lo<hi,'Lower breakpoint must be less than upper breakpoint: '+k)
        c={'indicator':k,'label':lab,'weight':w,'function':{'type':fn,'low':lo,'high':hi},'null_policy':'unscored','rationale':text(r0['rationale'],f'{lab}: explain the relationship to the briefing, direction, breakpoints, weight and limits (Rationale).')}
        b=bounds(r0,k,lab,w)
        if g=='contact':cfg['contact_criteria'].append(c);cb.append(b)
        else:amap[g]['criteria'].append(c);pounds[g].append(b)
    row=None;group('contact_criteria',cb,{c['indicator']:c['weight'] for c in cfg['contact_criteria']})
    for aid,b in pounds.items():group('audience_criteria',b,{c['indicator']:c['weight'] for c in amap[aid]['criteria']},aid)
    tab=3;check(len(dimensions)==2 and {d['id'] for d in dimensions}=={'audience_weight','contact_weight'},'Two supported strategic dimensions are required')
    sc={'id':'recommended'};db=[]
    for row,d in enumerate(dimensions):sc[d['id']]=pct(d['weight_pct'],d['label']+' Reference %');db.append(bounds(d,d['id'],d['label'],sc[d['id']]))
    row=None;group('dimensions',db,{k:sc[k] for k in ('audience_weight','contact_weight')});tab=0;sc['rationale']=text(meta['dimension_rationale'],'Explain Why these dimension weights? in Decision & context.');cfg['scenarios']=[sc]
    return cfg

def load_rows(cfg):
    groups={(g['group'],g.get('audience_id')):{m['id']:m for m in g['members']} for g in cfg['explorer_policy']['groups']}
    def b(g,aid,k):
        m=groups.get((g,aid),{}).get(k,{});return {'min_pct':m.get('min_pct',''),'max_pct':m.get('max_pct','')}
    aud=[];crit=[]
    for p in cfg['audiences']:
        aud.append({'id':p['id'],'label':p['label'],'weight_pct':format(p['weight']*100,'.12g'),'rationale':p.get('rationale',''),**b('audiences',None,p['id'])})
        for c in p['criteria']:crit.append(_criterion_row(c,p['id'],b('audience_criteria',p['id'],c['indicator'])))
    for c in cfg['contact_criteria']:crit.append(_criterion_row(c,'contact',b('contact_criteria',None,c['indicator'])))
    s=cfg['scenarios'][0];dims=[{'id':k,'label':l,'weight_pct':format(s[k]*100,'.12g'),**b('dimensions',None,k)} for k,l in [('audience_weight','Audience Fit'),('contact_weight','Contact Opportunity')]]
    return aud,crit,dims

def _criterion_row(c,g,b):return {'group':g,'indicator':c['indicator'],'label':c.get('label',c['indicator']),'weight_pct':format(c['weight']*100,'.12g'),'function':c['function']['type'],'low':c['function']['low'],'high':c['function']['high'],'rationale':c.get('rationale',''),**b}

def editor(root,profile,path=None):
    from qgis.PyQt.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,QLineEdit,QPlainTextEdit,QComboBox,QTableWidget,QTableWidgetItem,QPushButton,QTabWidget,QWidget,QMessageBox,QHeaderView,QAbstractItemView,QCompleter,QScrollArea)
    from qgis.PyQt.QtCore import Qt
    from qgis.utils import iface
    store=runpy.run_path(str(root/'07_scripts/campaign_store_v01.py'));engine=runpy.run_path(str(root/'07_scripts/run_territorial_assessment_v01.py'),init_globals={'WW_LIBRARY_MODE':True});exp=runpy.run_path(str(root/'07_scripts/explore_assessment_weights_v02.py'),init_globals={'WW_LIBRARY_MODE':True});territory=runpy.run_path(str(root/'07_scripts/territory_profile_v01.py'))
    catpath=root/profile['catalogue'];need(store['digest'](catpath)==profile['catalogue_sha256'],'Catalogue changed; review territory')
    with catpath.open(encoding='utf-8-sig',newline='') as f:cat={r['indicator_id']:r for r in csv.DictReader(f)}
    original=store['load'](path) if path else None;expected=store['digest'](path) if path else None
    dlg=QDialog(iface.mainWindow());dlg.setWindowTitle('where&why | Expert campaign builder');dlg.resize(1000,760);layout=QVBoxLayout(dlg)
    header=QLabel('Start at 1, then add audiences and assign indicators to them in 3. Set dimension weights in 4, then Validate & review. Text rationales document choices; only selected data, functions and weights enter scores. Nothing is written until Save draft or Save & publish.');header.setWordWrap(True);layout.addWidget(header)
    tabs=QTabWidget();layout.addWidget(tabs,1);meta_page=QWidget();form=QFormLayout(meta_page);tabs.addTab(meta_page,'1 · Decision & context')
    fields={}
    def edit(key,label,multi=False,default=''):
        w=QPlainTextEdit() if multi else QLineEdit();v=original.get(key,default) if original else default
        if multi:w.setPlainText(str(v));w.setMaximumHeight(80)
        else:w.setText(str(v))
        fields[key]=w;form.addRow(label,w);return w
    edit('briefing_id','Campaign ID (lowercase, underscores)').setReadOnly(bool(original));edit('title','Display title');form.addRow('Registered territory',QLabel(profile['study_area']))
    res=QComboBox();res.addItems(sorted(profile['grids'],key=int));res.setCurrentText(str(original['resolution_m']) if original else ('125' if '125' in profile['grids'] else res.itemText(0)));res.setEnabled(not original);form.addRow('Resolution (m)',res)
    purpose=QComboBox();purpose.addItems(['test','operational']);purpose.setCurrentText(original.get('purpose','test') if original else 'test');form.addRow('Purpose (not validation status)',purpose)
    edit('objective','Decision objective (record only)',True);edit('briefing_context','Briefing context / assumptions (record only)',True);edit('limitations','Campaign-specific limitations (record only)',True,default='')
    if original:fields['limitations'].setPlainText(original['limitations'][0])
    edit('dimension_rationale','Why these dimension weights? (record only)',True)
    if original:fields['dimension_rationale'].setPlainText(original['scenarios'][0].get('rationale',''))
    audcols=['id','label','weight_pct','min_pct','max_pct','rationale'];ccols=['group','indicator','label','weight_pct','function','low','high','min_pct','max_pct','rationale'];dcols=['id','label','weight_pct','min_pct','max_pct']
    labels={'id':'ID','label':'Display name','weight_pct':'Reference %','min_pct':'Min %','max_pct':'Max %','rationale':'Why this choice / limits?','group':'Audience ID / contact','indicator':'Catalogue indicator','function':'Preference function','low':'Lower breakpoint','high':'Upper breakpoint'}
    def tablepage(title,helptext,cols):
        page=QWidget();box=QVBoxLayout(page);note=QLabel(helptext);note.setWordWrap(True);box.addWidget(note);table=QTableWidget(0,len(cols));table.setHorizontalHeaderLabels([labels[k] for k in cols]);table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive);table.horizontalHeader().setStretchLastSection(True);table.setSelectionBehavior(QAbstractItemView.SelectRows);box.addWidget(table);tabs.addTab(page,title);return table,box
    aud,al=tablepage('2 · Audiences','Choose a registered demographic starting point or a custom analytical profile. ID links to criteria in tab 3; it does not select data by itself. Reference % = priority within Audience Fit, not population share. Sum = 100%. Both bounds blank = fixed. Add rationale for each row.',audcols)
    crit,cl=tablepage('3 · Indicators','Choose an existing audience or Contact Opportunity, then a catalogue indicator. The display label is automatic. Reference % is within that group, not global. Explain the function, thresholds, weight and bounds. Each group totals 100%; each indicator once. Missing criterion = unscored.',ccols)
    dims,dl=tablepage('4 · Strategic priorities','Audience Fit + Contact Opportunity = 100%. Blank bounds = fixed; optional suggested bounds are not validated recommendations. Bounds are final normalized shares, not multiplier limits. Reference must lie inside them.',dcols)
    review=QPlainTextEdit();review.setReadOnly(True);rv=QWidget();rl=QVBoxLayout(rv);rl.addWidget(QLabel('Review: weights, effective contributions, assumptions and expected coverage.'));rl.addWidget(review);tabs.addTab(rv,'5 · Review')
    def rowdata(t,cols,i):return {k:t.item(i,j).text() if t.item(i,j) else '' for j,k in enumerate(cols)}
    def rows(t,cols):return [rowdata(t,cols,i) for i in range(t.rowCount())]
    def put(t,cols,d,i=None):
        if i is None:i=t.rowCount();t.insertRow(i)
        for j,k in enumerate(cols):
            item=QTableWidgetItem(str(d.get(k,'')))
            if t==dims and k in ('id','label') or t==crit and k in ('indicator','function','group') or t==aud and k=='id':item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            t.setItem(i,j,item)
    def remove(t):
        for i in sorted({x.row() for x in t.selectedIndexes()},reverse=True):t.removeRow(i)
    def btn(box,label,fn):b=QPushButton(label);b.clicked.connect(fn);box.addWidget(b);return b
    def audience_dialog(index=None):
        if isinstance(index,bool):index=None
        prev=rowdata(aud,audcols,index) if index is not None else {};d=QDialog(dlg);d.setWindowTitle('Define an analytical audience');d.resize(700,480);fl=QFormLayout(d)
        presets=audience_presets(cat);preset=QComboBox();preset.addItem('Custom profile — expert-defined',None)
        for k,l,ids in presets:preset.addItem(l,(k,l,ids))
        fl.addRow('Available demographic starting points',preset);hint=QLabel('Custom: define a profile and assign defensible catalogue criteria in tab 3. No audience observation is implied.');hint.setWordWrap(True);fl.addRow(hint)
        ed={k:QLineEdit(str(prev.get(k,''))) for k in ('id','label','weight_pct','min_pct','max_pct')};why=QPlainTextEdit(str(prev.get('rationale','')));why.setMaximumHeight(110)
        for k,w in ed.items():fl.addRow(labels[k],w)
        ed['id'].setReadOnly(index is not None)
        fl.addRow('Why this audience, weight and limits?',why)
        def pick(*_):
            x=preset.currentData()
            if x:
                if index is None:ed['id'].setText(x[0])
                ed['label'].setText(x[1]);hint.setText('Available residential evidence (not automatically selected): '+', '.join(x[2])+'. Choose the appropriate measure in tab 3; do not combine mechanically.')
            else:hint.setText('Custom: specify a profile and assign defensible catalogue evidence in tab 3. No audience observation is implied.')
        preset.currentIndexChanged.connect(pick)
        def suggest(*_):
            try:a,b=suggested_bounds(ed['weight_pct'].text());ed['min_pct'].setText(f'{a:g}');ed['max_pct'].setText(f'{b:g}')
            except Exception as e:QMessageBox.warning(d,'Bounds suggestion',str(e))
        bb=QPushButton('Suggest exploratory bounds (review before use)');bb.clicked.connect(suggest);fl.addRow(bb)
        def apply(*_):
            import re
            rr={k:w.text().strip() for k,w in ed.items()};rr['rationale']=why.toPlainText().strip();aid=rr['id']
            if not re.fullmatch(r'[a-z][a-z0-9_]{0,49}',aid) or aid=='contact' or any(aid==x['id'] for i,x in enumerate(rows(aud,audcols)) if i!=index):QMessageBox.warning(d,'Audience ID','Use a unique lowercase ID, starting with a letter; contact is reserved.');return
            if not rr['label']:QMessageBox.warning(d,'Audience name','Enter a display name.');return
            if not rr['rationale']:QMessageBox.warning(d,'Audience rationale','Explain why this profile belongs to the briefing and why its weight and bounds are appropriate.');return
            try:check_row_inputs(rr)
            except Exception as e:QMessageBox.warning(d,'Audience weight or bounds',str(e));return
            put(aud,audcols,rr,index);d.accept()
        b=QPushButton('Apply audience');b.clicked.connect(apply);fl.addRow(b);(getattr(d,'exec',None) or d.exec_)()
    def remove_audience():
        indices=sorted({x.row() for x in aud.selectedIndexes()},reverse=True)
        ids={rowdata(aud,audcols,i)['id'] for i in indices};attached=[i for i in range(crit.rowCount()) if rowdata(crit,ccols,i)['group'] in ids]
        if attached:QMessageBox.warning(dlg,'Audience has criteria','Remove its linked criteria in tab 3 before removing the audience.');return
        remove(aud)
    arow=QHBoxLayout();al.addLayout(arow);btn(arow,'Add audience',audience_dialog);btn(arow,'Edit selected audience',lambda:audience_dialog(aud.currentRow()) if aud.currentRow()>=0 else None);btn(arow,'Remove selected',remove_audience);arow.addStretch(1)
    def criterion_dialog(index=None):
        if isinstance(index,bool):index=None
        prev=rowdata(crit,ccols,index) if index is not None else {};d=QDialog(dlg);d.setWindowTitle('Select and justify criterion');d.resize(800,720);outer=QVBoxLayout(d);scroll=QScrollArea();scroll.setWidgetResizable(True);page=QWidget();fl=QFormLayout(page);scroll.setWidget(page);outer.addWidget(scroll)
        group=QComboBox();group.addItem('Contact Opportunity','contact')
        for x in rows(aud,audcols):
            if x['id'].strip():group.addItem(x['label']+' ['+x['id']+']',x['id'])
        group.setCurrentIndex(max(0,group.findData(prev.get('group','contact'))));fl.addRow('Assign criterion to',group)
        suggested=QLabel();suggested.setWordWrap(True);fl.addRow('Audience evidence suggestions',suggested)
        def hints(*_):
            gid=group.currentData();available=next((v for k,l,v in audience_presets(cat) if k==gid),[])
            suggested.setText(', '.join(available) if available else 'Choose evidence from the catalogue; no automatic match.')
        group.currentIndexChanged.connect(hints);hints()
        indicator=QComboBox();indicator.setEditable(True);indicator.setInsertPolicy(QComboBox.NoInsert);display={k:k+' — '+cat[k].get('definition','') for k in sorted(cat)};reverse={v:k for k,v in display.items()};indicator.addItems(['']+list(display.values()));indicator.setCurrentText(display.get(prev.get('indicator',''),''));indicator.completer().setCompletionMode(QCompleter.PopupCompletion);indicator.completer().setFilterMode(Qt.MatchContains);indicator.completer().setCaseSensitivity(Qt.CaseInsensitive);fl.addRow('Search indicator ID or definition',indicator)
        def selected_key():return reverse.get(indicator.currentText(),indicator.currentText())
        detail=QPlainTextEdit();detail.setReadOnly(True);detail.setMaximumHeight(180);fl.addRow('Definition & limitations',detail)
        stats=QLabel('Select indicator and request statistics. No automatic breakpoints.');stats.setWordWrap(True);fl.addRow('Grid distribution (read-only)',stats)
        def update(*_):
            m=cat.get(selected_key());detail.setPlainText((indicator_help(m)+'\n\n'+'\n'.join(f'{k}: {m.get(k,"")}' for k in ('definition','unit','source_block','measurement','null_meaning','limitation','related_group'))) if m else 'Select a catalogue indicator.');stats.setText('Statistics not requested for this selection.')
        indicator.currentTextChanged.connect(update);update()
        def distribution(*_):
            try:
                k=selected_key();need(k in cat,'Select a catalogue indicator');g=profile['grids'][res.currentText()];lib=(root/profile['library']).resolve();q=lambda s:'"'+s.replace('"','""')+'"'
                with closing(sqlite3.connect(lib.as_uri()+'?mode=ro',uri=True)) as db:vals=[v[0] for v in db.execute('SELECT '+q(k)+' FROM '+q(g['layer'])+' WHERE '+q(k)+' IS NOT NULL ORDER BY '+q(k))]
                need(all(isinstance(v,(int,float)) and math.isfinite(v) for v in vals),'Non-numeric indicator');n=len(vals)
                def quant(p):
                    if not n:return 'N/A'
                    x=(n-1)*p;i=int(x);return f'{vals[i]+(vals[min(i+1,n-1)]-vals[i])*(x-i):.6g}'
                stats.setText(f'Valid {n}/{g["cell_count"]} | min {quant(0)} | median {quant(.5)} | P95 {quant(.95)} | max {quant(1)}. Verify relevance before choosing thresholds.')
            except Exception as e:QMessageBox.warning(d,'Statistics unavailable',str(e))
        b=QPushButton('Read distribution');b.clicked.connect(distribution);fl.addRow(b)
        edits={}
        for k in ('label','weight_pct','low','high','min_pct','max_pct','rationale'):
            w=QLineEdit(str(prev.get(k,'')));edits[k]=w
        edits['label'].setReadOnly(True)
        def show_label(*_):
            k=selected_key();edits['label'].setText(catalogue_label(k,cat) if k in cat else '')
        indicator.currentTextChanged.connect(show_label);show_label();fl.addRow('Display label (from catalogue)',edits['label']);fl.addRow('Reference weight %',edits['weight_pct']);fn=QComboBox();fn.addItems(['Choose direction','increasing_saturation','decreasing_saturation']);fn.setCurrentText(prev.get('function','Choose direction'));fl.addRow('Preference',fn)
        helpfn=QLabel();helpfn.setWordWrap(True);fl.addRow('Preference meaning',helpfn)
        def explain(*_):helpfn.setText('Utility rises from 0 to 1 between the lower and upper breakpoints.' if fn.currentText()=='increasing_saturation' else 'Utility falls from 1 to 0 between the lower and upper breakpoints.' if fn.currentText()=='decreasing_saturation' else 'Choose according to the territorial hypothesis; neither direction is universally better.')
        fn.currentTextChanged.connect(explain);explain()
        for k in ('low','high','min_pct','max_pct','rationale'):fl.addRow(labels[k],edits[k])
        edits['rationale'].setPlaceholderText('Explain relevance, direction, breakpoints, weight and limits')
        def suggest(*_):
            try:a,b=suggested_bounds(edits['weight_pct'].text());edits['min_pct'].setText(f'{a:g}');edits['max_pct'].setText(f'{b:g}')
            except Exception as e:QMessageBox.warning(d,'Bounds suggestion',str(e))
        sb=QPushButton('Suggest exploratory bounds (optional)');sb.clicked.connect(suggest);fl.addRow(sb)
        def accept(*_):
            if selected_key() not in cat:QMessageBox.warning(d,'Invalid selection','Select an indicator from the registered catalogue.');return
            data={k:w.text().strip() for k,w in edits.items()};data['label']=data['label'] or catalogue_label(selected_key(),cat)
            if not data['rationale']:QMessageBox.warning(d,'Criterion rationale','Explain relevance, direction, breakpoints, reference weight and limits.');return
            data.update(group=group.currentData(),indicator=selected_key(),function=fn.currentText())
            if any(x['indicator']==data['indicator'] for i,x in enumerate(rows(crit,ccols)) if i!=index):QMessageBox.warning(d,'Repeated indicator','Schema v1 permits each indicator once. Review the existing criterion.');return
            try:check_row_inputs(data,True)
            except Exception as e:QMessageBox.warning(d,'Criterion parameters',str(e));return
            put(crit,ccols,data,index);d.accept()
        b=QPushButton('Apply criterion');b.clicked.connect(accept);outer.addWidget(b);(getattr(d,'exec',None) or d.exec_)()
    crow=QHBoxLayout();cl.addLayout(crow);btn(crow,'Add criterion',criterion_dialog);btn(crow,'Edit selected criterion',lambda:criterion_dialog(crit.currentRow()) if crit.currentRow()>=0 else None);btn(crow,'Remove selected',lambda:remove(crit));crow.addStretch(1)
    if original:
        aa,cc,dd=load_rows(original)
        for t,cols,data in ((aud,audcols,aa),(crit,ccols,cc),(dims,dcols,dd)):
            for row in data:put(t,cols,row)
    else:
        for k,l in [('audience_weight','Audience Fit'),('contact_weight','Contact Opportunity')]:put(dims,dcols,{'id':k,'label':l})
    def glossary(*_):
        d=QDialog(dlg);d.setWindowTitle('Registered indicator glossary — read only');d.resize(850,650);l=QVBoxLayout(d);search=QLineEdit();search.setPlaceholderText('Search ID, definition, unit, family or limitation');l.addWidget(search);out=QPlainTextEdit();out.setReadOnly(True);l.addWidget(out)
        def refresh(*_):
            term=search.text().casefold();records=[]
            for k,m in sorted(cat.items()):
                if term not in (k+' '+' '.join(str(v) for v in m.values())).casefold():continue
                records.append(k+'\n'+m.get('definition','')+'\nHow to read: '+indicator_help(m)+'\nUnit: '+m.get('unit','')+' | Measure: '+m.get('measurement','')+' | Block: '+m.get('source_block','')+'\nMissing: '+m.get('null_meaning','')+'\nLimit: '+m.get('limitation','')+'\nRelated group: '+m.get('related_group','')+' | Candidate role: '+m.get('candidate_role',''))
            out.setPlainText(f'{len(records)} registered indicators. Candidate role is guidance, not an automatic selection.\n\n'+'\n\n'.join(records))
        search.textChanged.connect(refresh);refresh();b=QPushButton('Close');b.clicked.connect(d.accept);l.addWidget(b);(getattr(d,'exec',None) or d.exec_)()
    btn(crow,'Browse indicator glossary',glossary)
    def dimension_suggestion():
        try:
            pending=[]
            for i in range(dims.rowCount()):
                r=rowdata(dims,dcols,i);a,b=suggested_bounds(r['weight_pct']);r.update(min_pct=f'{a:g}',max_pct=f'{b:g}');pending.append(r)
            for i,r in enumerate(pending):put(dims,dcols,r,i)
        except Exception as e:QMessageBox.warning(dlg,'Bounds suggestion',str(e))
    btn(dl,'Suggest exploratory bounds (review before use)',dimension_suggestion)
    # No automatic weights or thresholds. Show sums continuously.
    sums=QLabel();sums.setWordWrap(True);layout.addWidget(sums)
    def totals(*_):
        def total(rr):
            try:return f'{sum(float(x["weight_pct"]) for x in rr):.4g}%'
            except ValueError:return 'incomplete'
        cr=rows(crit,ccols);groups=sorted(set(x['group'] for x in cr));sums.setText('Weight totals (each must be 100%): audiences '+total(rows(aud,audcols))+' | dimensions '+total(rows(dims,dcols))+' | '+ ' | '.join(k+': '+total([x for x in cr if x['group']==k]) for k in groups))
    for t in (aud,crit,dims):t.itemChanged.connect(totals);t.model().rowsRemoved.connect(totals)
    totals();result={}
    def validated():
        m={k:(w.toPlainText() if isinstance(w,QPlainTextEdit) else w.text()) for k,w in fields.items()};m.update(resolution_m=res.currentText(),purpose=purpose.currentText(),context=m['briefing_context']);cfg=compile_configuration(m,rows(aud,audcols),rows(crit,ccols),rows(dims,dcols),profile,cat)
        contract=territory['select_grid'](root,cfg);engine['validate'](cfg,cat,set(cat)|{'grid_id','grid_area_m2'});exp['policy_groups'](cfg,cfg['explorer_policy'],True)
        # Coverage uses the same strict null policy on the registered raw input, no persistent output.
        ks=[c['indicator'] for p in cfg['audiences'] for c in p['criteria']]+[c['indicator'] for c in cfg['contact_criteria']];q=lambda s:'"'+s.replace('"','""')+'"';g=contract['grid']
        with closing(sqlite3.connect(contract['library'].as_uri()+'?mode=ro',uri=True)) as db:n=db.execute('SELECT count(*) FROM '+q(g['layer'])+' WHERE '+' AND '.join(q(k)+' IS NOT NULL' for k in ks)).fetchone()[0]
        need(n>0,'No cell can be scored with this configuration');sc=cfg['scenarios'][0];lines=[cfg['title'],cfg['objective'],f'{n}/{g["cell_count"]} cells have all selected values; missing cells unscored.', 'Reference weights (global maximum contribution):']
        for p in cfg['audiences']:
            for c in p['criteria']:lines.append(f"{p['label']} / {c['label']}: {sc['audience_weight']*p['weight']*c['weight']:.2%} | {c['function']} | {c['rationale']}")
        for c in cfg['contact_criteria']:lines.append(f"{c['label']}: {sc['contact_weight']*c['weight']:.2%} | {c['function']} | {c['rationale']}")
        related={}
        for k in ks:related.setdefault(cat[k].get('related_group') or k,[]).append(k)
        for group,items in related.items():
            if len(items)>1:lines.append('REVIEW possible related measures (not a statistical test): '+group+' — '+', '.join(items))
        lines+=['','No automatic test of redundancy, sensitivity or campaign outcomes; expert validation remains necessary.','','Authorized controls: '+json.dumps(cfg['explorer_policy']['groups'],ensure_ascii=False,indent=2),'','Limitations: '+str(cfg['limitations'])];review.setPlainText('\n'.join(lines));return cfg,n,g['cell_count']
    def action(publish=None):
        try:
            cfg,n,total=validated();tabs.setCurrentWidget(rv)
            if publish is None:return
            msg=f'{cfg["title"]} | {cfg["resolution_m"]} m\n{n}/{total} scorable cells.\n'+('Save configuration and publish a new immutable reference?' if publish else 'Save expert draft (no spatial output)?')
            if QMessageBox.question(dlg,'Confirm',msg,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
            result['path']=store['write_draft'](root,cfg,expected);result['publish']=publish;dlg.accept()
        except FormError as e:
            tabs.setCurrentIndex(e.tab)
            table={1:aud,2:crit,3:dims}.get(e.tab)
            if table is not None and e.row is not None and e.row<table.rowCount():table.selectRow(e.row);table.scrollToItem(table.item(e.row,0))
            QMessageBox.warning(dlg,'Correct configuration — '+tabs.tabText(e.tab),str(e))
        except Exception as e:QMessageBox.warning(dlg,'Review configuration',str(e))
    br=QHBoxLayout();layout.addLayout(br);btn(br,'Validate & review',lambda:action());btn(br,'Save draft',lambda:action(False));btn(br,'Save & publish',lambda:action(True));btn(br,'Cancel',dlg.reject)
    (getattr(dlg,'exec',None) or dlg.exec_)();return result or None
