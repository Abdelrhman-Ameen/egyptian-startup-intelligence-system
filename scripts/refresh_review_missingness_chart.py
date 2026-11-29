"""Correct one stale saved chart without retraining or changing first-pass numbers."""
from pathlib import Path
import base64
import hashlib
import json
import nbformat

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'reports/phase2_review'
first=ROOT/'reports/dataset_review'
old=first/'figures/poland_missingness_control.png'
new=OUT/'figures/05_verified_missingness_control.png'
before,after=old.read_bytes(),new.read_bytes()
old64=base64.b64encode(before).decode();new64=base64.b64encode(after).decode()
record={'date':'2026-11-06','scope':'Rendering correction only. Benchmark tables and prediction files are unchanged.',
        'old_chart_sha256':hashlib.sha256(before).hexdigest(),'new_chart_sha256':hashlib.sha256(after).hexdigest(),
        'verified_horizon5_missingness_auc':0.87576193035465}
if before!=after:
    # Keep the image actually reviewed, including the mismatching old point.
    (OUT/'evidence/prior_missingness_chart.png').write_bytes(before)
    report=first/'dataset_simulation_review_ar.html'
    html=report.read_text(encoding='utf-8')
    assert html.count(old64)==1
    html=html.replace(old64,new64)
    report.write_text(html,encoding='utf-8')
    path=ROOT/'notebooks/02_datasets_simulation_review.ipynb'
    notebook=nbformat.read(path,as_version=4);replaced=0
    for cell in notebook.cells:
        for output in cell.get('outputs',[]):
            if 'image/png' in output.get('data',{}):
                payload=output.data['image/png']
                joined=''.join(payload) if isinstance(payload,list) else payload
                if joined==old64:output.data['image/png']=new64;replaced+=1
    assert replaced==1
    notebook.metadata['review_correction']={'date':'2026-11-06','detail':'Missingness-control figure refreshed from verified prediction metrics. No models retrained.'}
    nbformat.write(notebook,path);old.write_bytes(after)
    record['notebook_images_replaced']=replaced
    (OUT/'rendering_correction.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
    print(json.dumps(record,indent=2))
else:print('Corrected chart already present; no changes.')
