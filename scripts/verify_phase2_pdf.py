"""Render the PDF and inventory every page for visual review; no data analysis."""
from pathlib import Path
import hashlib
import json
import subprocess

import pdfplumber
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / 'output/pdf/simulation_readiness_deep_dive_ar.pdf'
QA = ROOT / 'tmp/pdfs/phase2'
QA.mkdir(parents=True, exist_ok=True)
subprocess.run(['pdftoppm', '-scale-to', '1600', '-png', str(PDF), str(QA/'final-page')], check=True)
with pdfplumber.open(PDF) as pdf:
    pages = []
    for number, page in enumerate(pdf.pages, 1):
        chars = page.chars
        out_of_bounds = [c.get('text') for c in chars if c['x0'] < -0.5 or c['x1'] > page.width + 0.5
                         or c['top'] < -0.5 or c['bottom'] > page.height + 0.5]
        assert chars and not out_of_bounds, (number, out_of_bounds)
        pages.append({'page': number, 'characters': len(chars), 'images': len(page.images),
                      'links': len(page.hyperlinks), 'out_of_bounds_characters': len(out_of_bounds)})
    assert sum(p['images'] for p in pages) == 8
    assert sum(p['links'] for p in pages) >= 19
    for start in range(0, len(pages), 6):
        sheet = Image.new('RGB', (1800, 1980), '#e9e9e9')
        for offset, page in enumerate(pages[start:start+6]):
            number = page['page']
            image = Image.open(QA / f'final-page-{number:02}.png')
            image.thumbnail((880, 622))
            x, y = 10 + (offset % 2) * 900, 28 + (offset // 2) * 660
            sheet.paste(image, (x, y))
            ImageDraw.Draw(sheet).text((x, y-20), f'Page {number}', fill='black')
        sheet.save(QA / f'final-contact-{start//6+1}.jpg', quality=92)
    result = {'pdf': str(PDF), 'sha256': hashlib.sha256(PDF.read_bytes()).hexdigest(),
              'pages': len(pages), 'embedded_images': sum(p['images'] for p in pages),
              'links': sum(p['links'] for p in pages), 'page_checks': pages}
    (QA/'pdf_validation.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='page_checks'}, ensure_ascii=False))
