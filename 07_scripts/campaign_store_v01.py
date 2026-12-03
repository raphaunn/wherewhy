"""Canonical managed campaign paths. Legacy demo remains read-only compatible."""
from pathlib import Path
import json, re, hashlib, os, tempfile, shutil
from datetime import datetime, timezone

def need(ok,msg):
    if not ok: raise RuntimeError(msg)

def load(p): return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def identity(c):
    bid,r=c['briefing_id'],c['resolution_m']
    need(isinstance(bid,str) and re.fullmatch(r'[a-z][a-z0-9_]{0,49}',bid) and type(r) is int and r>0,'Invalid campaign identity')
    return bid,r

def paths(root,c,managed):
    root=Path(root).resolve();bid,r=identity(c);tag=f'{bid}_{r}m';models=root/'04_models';folder=models/'campaigns'/bid/f'{r}m' if managed else models
    need(folder.resolve().is_relative_to(root),'Campaign path outside workspace')
    return {'folder':folder,'configuration':folder/'campaign.json' if managed else None,'manifest':folder/f'manifest_{tag}.json','assessment':folder/f'territorial_assessment_{tag}.gpkg','qa':(folder if managed else root/'08_documentation')/f'qa_assessment_{tag}.csv','explorations':folder/'explorations' if managed else models/'explorations'/bid/f'{r}m'}

def manifests(root):
    m=Path(root)/'04_models';return sorted(m.glob('manifest_*.json'))+sorted(m.glob('campaigns/*/*/manifest_*.json'))
def configurations(root):
    m=Path(root)/'04_models';return sorted((Path(root)/'05_scenarios').glob('*.json'))+sorted(m.glob('campaigns/*/*/campaign.json'))
def managed_config(root,p,c):
    p=Path(p).resolve();return p==paths(root,c,True)['configuration'].resolve()
def managed_manifest(root,p,c):
    p=Path(p).resolve();return p==paths(root,c,True)['manifest'].resolve()
def policy_for(root,c,managed):
    if managed:
        p=paths(root,c,True)['configuration'];disk=load(p)
        need(disk==c,'Published configuration differs from campaign.json')
        return p,c['explorer_policy'],True
    bid,_=identity(c);custom=Path(root)/'05_scenarios'/f'explorer_policy_{bid}.json';legacy=Path(root)/'05_scenarios'/f'interaction_policy_{bid}.json'
    p=custom if custom.exists() else legacy;return p,load(p),custom.exists()

def write_draft(root,c,expected=None):
    """One authoritative JSON. New bundle is committed by directory rename; edit only unpublished draft."""
    p=paths(root,c,True);folder=p['folder'];cp=p['configuration'];legacy=paths(root,c,False)
    need(not any(legacy[k].exists() for k in ('manifest','assessment','qa')),'Identity already used by legacy publication')
    for q in configurations(root):
        if q.resolve()==cp.resolve():continue
        try: other=load(q);same=identity(other)==identity(c)
        except Exception:continue
        need(not same,'Identity already used by another configuration: '+str(q))
    need(not any(p[k].exists() for k in ('manifest','assessment','qa')) and not p['explorations'].exists(),'Published or partial campaign cannot be edited; create a new revision ID')
    raw=json.dumps(c,ensure_ascii=False,indent=2,allow_nan=False).encode('utf-8')+b'\n'
    if expected is not None:
        need(cp.is_file() and digest(cp)==expected,'Draft changed since opening; reopen')
        need(set(folder.iterdir())=={cp},'Draft has unexpected contents; inspect before editing')
        if cp.read_bytes()==raw:return cp
        fd,t=tempfile.mkstemp(prefix='.campaign_',dir=str(folder))
        try:
            with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
            need(digest(cp)==expected,'Draft changed during save');os.replace(t,cp)
        finally:Path(t).unlink(missing_ok=True)
    else:
        need(not folder.exists(),'Campaign folder already exists; edit draft or use new ID')
        archived=root/'00_admin/archive/campaigns'/folder.parent.name
        need(not any(archived.glob(folder.name+'_*')),'Identity already archived; restore it or choose a new revision ID')
        folder.parent.mkdir(parents=True,exist_ok=True)
        tmp=Path(tempfile.mkdtemp(prefix='.ww_draft_',dir=str(folder.parent)))
        try:
            (tmp/cp.name).write_bytes(raw);need(not folder.exists(),'Campaign folder already exists');tmp.rename(folder)
        finally:
            if tmp.exists():shutil.rmtree(tmp)
    return cp

def archive_bundle(root,folder):
    root=Path(root).resolve();folder=Path(folder).resolve();base=root/'04_models/campaigns'
    need(folder.is_relative_to(base) and len(folder.relative_to(base).parts)==2 and folder.is_dir(),'Only a managed campaign/resolution bundle may be archived')
    c=load(folder/'campaign.json');need(paths(root,c,True)['folder']==folder,'Campaign identity/path mismatch')
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ');dst=root/'00_admin/archive/campaigns'/folder.parent.name/f'{folder.name}_{stamp}'
    dst.parent.mkdir(parents=True,exist_ok=True);need(not dst.exists(),'Archive destination exists');folder.rename(dst)
    if not any(folder.parent.iterdir()):folder.parent.rmdir()
    return dst
