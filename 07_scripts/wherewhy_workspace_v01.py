"""Single operational entry point. Discover entities from existing contracts; no persistent index.
QGIS console: import runpy; runpy.run_path(<this script>, run_name='__main__')
"""
from pathlib import Path
import json, re, runpy, hashlib


def need(ok,msg):
    if not ok: raise RuntimeError(msg)


def module(root,name):
    return runpy.run_path(str(root/'07_scripts'/name),init_globals={'WW_LIBRARY_MODE':True})


def load(p): return json.loads(p.read_text(encoding='utf-8-sig'))


def key(c):
    bid,r=c['briefing_id'],c['resolution_m']
    need(isinstance(bid,str) and re.fullmatch(r'[a-z][a-z0-9_]{0,49}',bid) and type(r) is int and r>0,'Invalid campaign identity')
    need(c['schema_version']==1 and c['modality']=='A' and isinstance(c['study_area'],str),'Unsupported configuration')
    return bid,r


def exploratory(c):
    return c.get('status')=='exploratory_variant_not_recommendation' or bool(c.get('exploration_provenance'))


def discover(root,profile):
    """Return reference/config candidates and explicit notices, without modifying files."""
    root=Path(root);models=root/'04_models';scen=root/'05_scenarios';doc=root/'08_documentation'
    refs={};drafts={};issues=[];published=set();blocked=set();store=module(root,'campaign_store_v01.py')
    def territory(c):
        need(c['study_area']==profile['study_area'] and str(c['resolution_m']) in profile['grids'],'Not in registered territory/resolutions')
    for p in store['manifests'](root):
        k=None
        try:
            m=load(p);c=m['configuration'];k=key(c);tag=f'{k[0]}_{k[1]}m'
            need(p.name==f'manifest_{tag}.json','Manifest filename/identity mismatch')
            need(k not in published,'Duplicate publication identity; review both paths')
            published.add(k)
            if exploratory(c):continue
            managed=store['managed_manifest'](root,p,c);paths=store['paths'](root,c,managed);need(p==paths['manifest'],'Manifest path mismatch')
            territory(c)
            need(m['output_layer']==f'assessment_{tag}','Unexpected output layer')
            need(paths['assessment'].is_file(),'Published spatial result missing')
            need(paths['qa'].is_file(),'Published QA missing')
            if 'territory_profile_sha256' in m:
                need(m['territory_profile_sha256']==hashlib.sha256((root/'03_indicators/territory_profile_v01.json').read_bytes()).hexdigest(),'Published profile signature differs')
            policy_path,policy,custom=store['policy_for'](root,c,managed)
            if managed:need(store['digest'](policy_path)==m['config_sha256'],'Published campaign configuration hash mismatch')
            refs[k]=(p,c)
        except Exception as e:
            if k is not None and k in refs and refs[k][0]!=p:refs.pop(k,None)
            issues.append(f'{p.relative_to(root)}: {e}')
    for p in store['configurations'](root):
        try:
            c=load(p)
            if not isinstance(c,dict):raise ValueError('JSON object required')
            if 'modality' not in c:
                if p.name.startswith('briefing_'):raise ValueError('Briefing has no modality')
                continue
            k=key(c)
            if exploratory(c):continue
            territory(c)
            tag=f'{k[0]}_{k[1]}m';managed=store['managed_config'](root,p,c);need(managed or p.parent==scen,'Configuration path mismatch');ps=store['paths'](root,c,managed);outputs=[ps[x] for x in ('manifest','assessment','qa')]
            if k in published or any(x.exists() for x in outputs):
                if k not in published:issues.append(f'{tag}: partial output exists; review, do not overwrite')
                continue
            if k in blocked:continue
            if k in drafts:
                old,_=drafts.pop(k);blocked.add(k);issues.append(f'{tag}: ambiguous expert configurations {old.name} / {p.name}; resolve before publication');continue
            drafts[k]=(p,c)
        except Exception as e:issues.append(f'{p.name}: {e}')
    return refs,drafts,issues


def project_root():
    from qgis.core import QgsProject
    name=QgsProject.instance().fileName();need(bool(name),'Open saved where&why QGIS project first')
    p=Path(name).resolve();root=p.parent.parent
    need(p.parent.name=='09_qgis' and all((root/k).is_dir() for k in ('03_indicators','04_models','05_scenarios','07_scripts','08_documentation')),'Open the project from the where&why workspace (09_qgis)')
    return root


def main(initial_action=None):
    from qgis.PyQt.QtWidgets import QInputDialog,QMessageBox,QDialog,QVBoxLayout,QLabel,QPushButton,QPlainTextEdit,QComboBox
    from qgis.core import QgsProject
    from qgis.utils import iface
    import io,contextlib
    parent=iface.mainWindow();root=project_root();profile_path=root/'03_indicators/territory_profile_v01.json'
    store=module(root,'campaign_store_v01.py')
    try:
        if not profile_path.exists():
            answer=QMessageBox.question(parent,'Register territory — expert setup','Register the current Lisbon integrated library and catalogue? One-time expert action. For another territory use expert registration.',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)
            if answer!=QMessageBox.Yes:return
            module(root,'territory_profile_v01.py')['build'](root,'Lisboa','03_indicators/ww_lisboa_indicator_library.gpkg','08_documentation/indicator_catalogue_v01.csv')
        profile=load(profile_path);need(profile['schema_version']==1,'Unsupported territorial profile')
        refs,drafts,issues=discover(root,profile)
        if issues:print('WORKSPACE — REVIEW NOTICES:\n'+'\n'.join(issues),flush=True)
        actions=[('create','1 · Create expert campaign','Translate the briefing into indicators, preferences, weights and allowed interaction. Review, save draft or publish.'),('edit','2 · Continue managed draft','Edit an unpublished campaign; no spatial output until publication.'),('explore','3 · Explore published reference','Change authorized priorities, compare with the original and save alternatives.'),('publish','4 · Publish saved configuration','Run the engine for an eligible expert draft. Existing publications are protected.'),('inventory','5 · Inspect campaigns & files','Read-only inventory of managed campaigns, legacy references and saved tests.'),('archive','6 · Archive managed campaign','Move a complete managed campaign/resolution and its explorations out of active use.'),('audit','7 · Audit Lisbon demonstrator','Check the existing pilot; does not validate new campaigns commercially.')]
        if initial_action is None:
            dlg=QDialog(parent);dlg.setWindowTitle('where&why | Campaign Workspace');dlg.resize(660,500);box=QVBoxLayout(dlg)
            h=QLabel(f'{profile["study_area"]} | {profile["indicator_count"]} registered indicators | {len(refs)} published references | {len(drafts)} drafts');h.setWordWrap(True);box.addWidget(h)
            selected={}
            def choose(a):selected['action']=a;dlg.accept()
            for k,title,desc in actions:
                b=QPushButton(title);b.clicked.connect(lambda checked=False,k=k:choose(k));box.addWidget(b);lab=QLabel(desc);lab.setWordWrap(True);box.addWidget(lab)
            if issues:lab=QLabel(f'{len(issues)} items need review. Use Inspect campaigns & files; details also in console.');lab.setWordWrap(True);box.addWidget(lab)
            (getattr(dlg,'exec',None) or dlg.exec_)();action=selected.get('action')
            if action is None:return
        else:action=initial_action
        def select(candidates,title):
            if not candidates:QMessageBox.information(parent,title,'No eligible items.');return None
            entries=sorted(candidates.items(),key=lambda x:(x[0][0],x[0][1]));labels=[f'{c.get("title",k[0])} | {k[0]} | {k[1]} m | {c.get("purpose","legacy")}' for k,(p,c) in entries]
            idx=next((i for i,(k,v) in enumerate(entries) if k[1]==125),0);choice,ok=QInputDialog.getItem(parent,title,'Campaign and resolution:',labels,idx,False)
            return entries[labels.index(choice)][1] if ok else None
        def publish(p):
            mp=module(root,'run_territorial_assessment_v01.py')['main'](root=root,config=p)
            if QMessageBox.question(parent,'Reference published','Publication complete. Open the reference in Scenario Explorer now?',QMessageBox.Yes|QMessageBox.No,QMessageBox.Yes)==QMessageBox.Yes:module(root,'explore_assessment_weights_v02.py')['main'](root=root,path=mp)
        if action in ('create','edit'):
            p=None
            if action=='edit':
                chosen=select({k:v for k,v in drafts.items() if store['managed_config'](root,v[0],v[1])},'Continue managed draft')
                if not chosen:return
                p=chosen[0]
            result=module(root,'campaign_editor_v01.py')['editor'](root,profile,p)
            if result:
                if result['publish']:publish(result['path'])
                else:QMessageBox.information(parent,'Draft saved','Saved one configuration. Continue managed draft or publish when ready.\n'+str(result['path']))
            return
        if action=='inventory':
            buf=io.StringIO()
            with contextlib.redirect_stdout(buf):module(root,'inspect_model_files_v01.py')['inventory'](root)
            txt=buf.getvalue()+'\nWORKSPACE NOTICES\n'+'\n'.join(issues);print(txt,flush=True)
            d=QDialog(parent);d.setWindowTitle('Campaign & file inventory — read only');d.resize(950,650);l=QVBoxLayout(d);w=QPlainTextEdit();w.setReadOnly(True);w.setPlainText(txt);l.addWidget(w);b=QPushButton('Close');b.clicked.connect(d.accept);l.addWidget(b);(getattr(d,'exec',None) or d.exec_)();return
        if action=='audit':module(root,'audit_mvc_v01.py')['main']();QMessageBox.information(parent,'Audit complete','See console and 08_documentation. A completed audit is not necessarily a passed audit.');return
        if action=='archive':
            chosen=select({k:v for k,v in {**refs,**drafts}.items() if (store['managed_config'](root,v[0],v[1]) or store['managed_manifest'](root,v[0],v[1]))},'Archive managed campaign')
            if not chosen:return
            p,c=chosen;folder=store['paths'](root,c,True)['folder']
            from qgis import utils
            old=getattr(utils,'ww_weight_explorer',None)
            if old is not None and not getattr(old,'closed',True):raise RuntimeError('Close the active Scenario Explorer first')
            for layer in QgsProject.instance().mapLayers().values():
                src=Path(layer.source().split('|')[0]).resolve()
                need(not src.is_relative_to(folder),'Remove this campaign layer from the project and save first: '+layer.name())
            if QMessageBox.question(parent,'Archive campaign',f'Move this complete campaign bundle to 00_admin/archive/campaigns? No permanent deletion. Restore to its exact original path before reuse.\n{folder}',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:
                dst=store['archive_bundle'](root,folder);QMessageBox.information(parent,'Archived','Moved complete bundle to:\n'+str(dst))
            return
        chosen=select(refs if action=='explore' else drafts,'Explore published reference' if action=='explore' else 'Publish expert configuration')
        if not chosen:return
        p,c=chosen
        if action=='explore':module(root,'explore_assessment_weights_v02.py')['main'](root=root,path=p)
        elif QMessageBox.question(parent,'Confirm expert publication',f'{c["briefing_id"]} | {c["resolution_m"]} m\n{c.get("objective","Objective not documented")}\nPublish a new immutable reference?',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:publish(p)
    except Exception as e:
        print('WORKSPACE ERROR: '+str(e),flush=True);QMessageBox.critical(parent,'Operation stopped',str(e));raise

if not globals().get('WW_LIBRARY_MODE',False):main()
