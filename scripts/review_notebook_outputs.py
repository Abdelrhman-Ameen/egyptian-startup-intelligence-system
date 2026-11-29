"""Extract saved notebook outputs for human review; never execute or edit sources."""
from pathlib import Path
import base64
import hashlib
import json
from PIL import Image, ImageOps, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'reports/phase2_review'
EVIDENCE = OUT / 'evidence'
EVIDENCE.mkdir(parents=True, exist_ok=True)
records, figures = [], []
for path in sorted((ROOT / 'notebooks').glob('*.ipynb')):
    notebook = json.loads(path.read_text(encoding='utf-8'))
    cells = notebook['cells']
    entries, imgs, errors = [], [], []
    code = [c for c in cells if c['cell_type'] == 'code']
    for idx, cell in enumerate(cells):
        src = ''.join(cell.get('source', []))
        entry = {'cell_index': idx, 'type': cell['cell_type'], 'source': src,
                 'execution_count': cell.get('execution_count'), 'outputs': []}
        for oi, output in enumerate(cell.get('outputs', [])):
            item = {'type': output['output_type']}
            if output['output_type'] == 'error':
                errors.append({'cell': idx, 'name': output.get('ename'), 'value': output.get('evalue')})
            if 'text' in output:
                item['text'] = ''.join(output['text'])
            data = output.get('data', {})
            for mime in ['text/plain', 'text/html']:
                if mime in data:
                    item[mime] = ''.join(data[mime])
            if 'image/png' in data:
                dest = EVIDENCE / f'{path.stem}_cell{idx:03d}_out{oi:02d}.png'
                dest.write_bytes(base64.b64decode(''.join(data['image/png'])))
                item['image'] = str(dest.relative_to(ROOT))
                imgs.append(dest)
                figures.append({'notebook': path.name, 'cell': idx, 'path': item['image']})
            entry['outputs'].append(item)
        entries.append(entry)
    (EVIDENCE / f'{path.stem}_outputs.json').write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding='utf-8')
    # Two figures per sheet retain enough chart detail for a first visual pass.
    sheets = []
    for start in range(0, len(imgs), 2):
        tiles = []
        for p in imgs[start:start+2]:
            im = Image.open(p).convert('RGB')
            im.thumbnail((1400, 850))
            tile = Image.new('RGB', (1440, im.height + 70), 'white')
            ImageDraw.Draw(tile).text((20, 15), p.name, fill='black')
            tile.paste(im, ((1440-im.width)//2, 50))
            tiles.append(tile)
        sheet = Image.new('RGB', (1440, sum(t.height for t in tiles)), '#dddddd')
        y = 0
        for tile in tiles:
            sheet.paste(tile, (0, y)); y += tile.height
        dest = EVIDENCE / f'{path.stem}_sheet{start//2+1:02d}.jpg'
        sheet.save(dest, quality=92)
        sheets.append(str(dest.relative_to(ROOT)))
    records.append({'path': str(path.relative_to(ROOT)), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                    'cells': len(cells), 'code_cells': len(code),
                    'executed_cells': sum(c.get('execution_count') is not None for c in code),
                    'image_outputs': len(imgs), 'error_outputs': errors, 'contact_sheets': sheets})
(OUT / 'notebook_output_inventory.json').write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding='utf-8')
(OUT / 'figure_inventory.json').write_text(json.dumps(figures, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps([{k:v for k,v in r.items() if k not in ['contact_sheets','sha256']} for r in records], indent=2))
