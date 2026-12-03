"""Read-only inventory of published assessments and exploratory test bundles.
QGIS console, or python inspect_model_files_v01.py ROOT. No deletion, no output files.
"""
from pathlib import Path
import json, hashlib, sys

def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def inventory(root):
    root=root.resolve();models=root/'04_models';scen=root/'05_scenarios';doc=root/'08_documentation';linked=set()
    def rel(p):return p.relative_to(root).as_posix()
    def show(p):print('    '+('OK      ' if p.exists() else 'MISSING ')+rel(p))
    print('=== MANAGED CAMPAIGNS (one bundle per resolution) ===')
    for p in sorted((models/'campaigns').glob('*/*/campaign.json')):
        try:
            c=load(p);tag=f'{c["briefing_id"]}_{c["resolution_m"]}m';print(f'{tag} | {c.get("purpose","unknown")} | '+rel(p.parent))
            for q in sorted(p.parent.rglob('*')):
                if q.is_file():show(q)
            manifest=p.parent/f'manifest_{tag}.json';print('    STATE: '+('published' if manifest.exists() else 'draft / review if other outputs exist'))
        except Exception as e:print('REVIEW:',rel(p),str(e))
    print('\n=== LEGACY ORIGINAL / FORMAL ASSESSMENTS ===')
    for p in sorted(models.glob('manifest_*.json')):
        try:
            m=load(p);c=m['configuration'];bid=c['briefing_id'];r=c['resolution_m'];tag=f'{bid}_{r}m';explore=c.get('status')=='exploratory_variant_not_recommendation'
            print(('FORMAL EXPLORATORY VARIANT (review before archiving): ' if explore else 'PUBLISHED REFERENCE (preserve): ')+tag)
            for q in (p,models/f'territorial_assessment_{tag}.gpkg',doc/f'qa_assessment_{tag}.csv'):show(q)
            if bid=='demo_01_v01' and not explore:show(models/f'validation_{tag}.gpkg')
        except Exception as e:print('REVIEW:',rel(p),str(e))
    print('\n=== SAVED EXPLORATIONS (review IDs before archiving) ===')
    base=models/'explorations'
    for p in sorted(base.glob('*/*/*/exploration_manifest.json')):
        try:
            m=load(p);c=m['configuration'];bid=c['briefing_id'];r=c['resolution_m'];prov=c['exploration_provenance'];tag=f'{bid}_{r}m'
            q=(root/m['configuration_path'].replace('\\','/')).resolve()
            if not q.is_relative_to(root):raise ValueError('Config path outside project')
            linked.add(q);print(f'{bid} | {r} m | parent {prov["parent_briefing_id"]} / {prov["reference_scenario"]}')
            print('    BUNDLE  '+rel(p.parent));show(p);show(q);show(p.parent/(m['output_layer']+'.gpkg'))
            if q.exists() and digest(q)!=m['config_sha256']:print('    REVIEW: configuration digest differs')
            if q.parent!=p.parent:print('    LEGACY: external JSON, archive together with bundle if unwanted')
            for f in (models/f'manifest_{tag}.json',models/f'territorial_assessment_{tag}.gpkg',doc/f'qa_assessment_{tag}.csv'):
                if f.exists():print('    RELATED FORMAL OUTPUT: '+rel(f))
        except Exception as e:print('REVIEW:',rel(p),str(e))
    print('\n=== OTHER CONFIGURATIONS ===')
    for p in sorted(scen.glob('*.json')):
        if p.resolve() in linked:continue
        try:
            c=load(p);status=c.get('status','');is_variant=status=='exploratory_variant_not_recommendation' or bool(c.get('exploration_provenance'))
            print(('EXPLORATORY CONFIG (no linked saved bundle; review): ' if is_variant else 'EXPERT CONFIG / POLICY (preserve unless independently identified as test): ')+rel(p))
            if is_variant:
                tag=f'{c["briefing_id"]}_{c["resolution_m"]}m'
                for f in (models/f'manifest_{tag}.json',models/f'territorial_assessment_{tag}.gpkg',doc/f'qa_assessment_{tag}.csv'):
                    if f.exists():print('    RELATED FORMAL OUTPUT: '+rel(f))
        except Exception as e:print('REVIEW:',rel(p),str(e))
    print('\n=== INCOMPLETE / TEMPORARY DIRECTORIES (review only) ===')
    if base.exists():
        for p in sorted(base.glob('*/*/*')):
            if p.is_dir() and not (p/'exploration_manifest.json').exists():print('REVIEW:',rel(p))
    print('\n=== ACTUAL 04_models TREE (including unclassified files) ===')
    for p in sorted(models.rglob('*')):
        if p.is_file():print('    '+rel(p))
        elif p.is_dir() and not any(p.iterdir()):print('    EMPTY DIRECTORY '+rel(p))
    print('\n=== ACTUAL 05_scenarios TREE ===')
    for p in sorted(scen.rglob('*')):
        if p.is_file():print('    '+rel(p))
    print('Only managed bundles may be archived by workspace. Unclassified files are NOT assumed safe to delete.')
    print('COMPLETE: read-only inventory. No files changed or deleted.')

def main():
    try:
        from qgis.core import QgsProject
        name=QgsProject.instance().fileName()
        if not name:raise RuntimeError('Open saved QGIS project first')
        root=Path(name).resolve().parent.parent
    except ImportError:
        if len(sys.argv)!=2:raise RuntimeError('Provide project root')
        root=Path(sys.argv[1])
    inventory(root)
if not globals().get('WW_LIBRARY_MODE',False):main()
