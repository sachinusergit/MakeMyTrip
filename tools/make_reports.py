import html
import json
import os
import time
from datetime import datetime, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / 'reports'
JSON_PATH = REPORTS / 'cucumber.json'
PASS_DIR = ROOT / 'screenshots' / 'passed'
FAIL_DIR = ROOT / 'screenshots' / 'failed'
CONFIG_PATH = ROOT / 'config' / 'config.yaml'
DATES_PATH = ROOT / 'logs' / 'last_dates.json'
SOLD_LOG = ROOT / 'logs' / 'soldout.log'
PAYMENT_DETAILS = REPORTS / 'payment_details.txt'

STATUS_ICON = {'passed': '&#10004;', 'failed': '&#10008;', 'skipped': '&#8634;', 'undefined': '?', 'untested': '-'}


def safe_name(text):
    return ''.join(c if c.isalnum() or c in (' ', '_', '-') else '_' for c in text)[:120].strip().replace(' ', '_')


def rel(path):
    try:
        return os.path.relpath(str(path), str(REPORTS)).replace('\\', '/')
    except Exception:
        return str(path).replace('\\', '/')


def shots_for(label, status):
    folder = PASS_DIR if status == 'passed' else FAIL_DIR
    prefix = 'PASS_' if status == 'passed' else 'FAIL_'
    needle = f'{prefix}{safe_name(label)[:40]}'
    found = []
    if folder.exists():
        for p in sorted(folder.glob('*.png'), key=lambda x: x.stat().st_mtime, reverse=True):
            if needle in p.name:
                found.append(p)
    return found[:1]


def scenario_shot(scenario, scenario_status):
    folder = PASS_DIR if scenario_status == 'passed' else FAIL_DIR
    needles = [f'PASS_{safe_name(scenario)}', f'FAIL_SCENARIO_{safe_name(scenario)}']
    found = []
    if folder.exists():
        for p in sorted(folder.glob('*.png'), key=lambda x: x.stat().st_mtime, reverse=True):
            if any(n in p.name for n in needles):
                found.append(p)
    return found[:1]


def fmt_duration(seconds):
    if seconds is None:
        return '-'
    if seconds < 1:
        return f'{seconds * 1000:.0f} ms'
    if seconds < 60:
        return f'{seconds:.1f} s'
    return f'{int(seconds // 60)}m {seconds % 60:.0f}s'


def esc(text):
    return html.escape(str(text or ''))


def img_block(paths):
    if not paths:
        return ''
    parts = []
    for p in paths:
        href = rel(p)
        parts.append(f'<a href="{esc(href)}" target="_blank"><img src="{esc(href)}" alt="screenshot"></a>')
    return '<div class="shots">' + ''.join(parts) + '</div>'


def load():
    with open(JSON_PATH, encoding='utf-8') as f:
        return json.load(f)


def fmt_date(iso):
    try:
        return datetime.strptime(str(iso), '%Y-%m-%d').strftime('%d %b %Y')
    except Exception:
        return str(iso or '-')


def load_meta(run_start=None):
    meta = {}
    try:
        cfg = yaml.safe_load(CONFIG_PATH.read_text(encoding='utf-8')) or {}
        tr = cfg.get('travellers') or {}
        meta['pax'] = (f"{tr.get('adults', '-')} Adults / {tr.get('children', '-')} Children / "
                       f"{tr.get('infants', '-')} Infant")
        meta['email'] = tr.get('email', '-')
        meta['cabin'] = tr.get('cabin', '-')
    except Exception:
        pass
    try:
        dates = json.loads(DATES_PATH.read_text(encoding='utf-8'))
        meta['departure'] = fmt_date(dates.get('departure'))
        meta['return'] = fmt_date(dates.get('return'))
    except Exception:
        pass
    try:
        lines = [ln.strip() for ln in SOLD_LOG.read_text(encoding='utf-8').splitlines() if ln.strip()]
        if lines:
            last = lines[-1]
            try:
                sold_dt = datetime.strptime(last[:19], '%Y-%m-%d %H:%M:%S')
            except Exception:
                sold_dt = None
            if run_start is None or (sold_dt and sold_dt >= run_start):
                meta['soldout'] = last
    except Exception:
        pass
    try:
        if PAYMENT_DETAILS.exists():
            pay_dt = datetime.fromtimestamp(PAYMENT_DETAILS.stat().st_mtime)
            if run_start is None or pay_dt >= run_start:
                meta['payment'] = str(PAYMENT_DETAILS.relative_to(ROOT)).replace('\\', '/')
    except Exception:
        pass
    return meta


def meta_bar(meta):
    items = []
    if meta.get('departure'):
        items.append(f"<span><b>Departure:</b> {esc(meta['departure'])}</span>")
    if meta.get('return'):
        items.append(f"<span><b>Return:</b> {esc(meta['return'])}</span>")
    if meta.get('pax'):
        items.append(f"<span><b>Travellers:</b> {esc(meta['pax'])}</span>")
    if meta.get('cabin'):
        items.append(f"<span><b>Cabin:</b> {esc(meta['cabin'])}</span>")
    if meta.get('email'):
        items.append(f"<span><b>Email:</b> {esc(meta['email'])}</span>")
    if not items:
        return ''
    return '<div class="meta-bar">' + ' &middot; '.join(items) + '</div>'


def notes_block(meta):
    parts = []
    if meta.get('soldout'):
        parts.append('<div class="note info"><b>Business outcome:</b> "Sold out!" captured and stored by the flow '
                     '&mdash; treated as expected completion (PASS).<br>'
                     f'<span class="meta">{esc(meta["soldout"])}</span></div>')
    if meta.get('payment'):
        parts.append('<div class="note info"><b>Payment page details:</b> stored in '
                     f'<span class="meta">{esc(meta["payment"])}</span> '
                     '(page screenshot: reports/payment_page.png).</div>')
    return ''.join(parts)


def summarize(features):
    stats = {'scenarios': 0, 'passed': 0, 'failed': 0, 'skipped': 0, 'steps': 0,
             'steps_passed': 0, 'steps_failed': 0, 'steps_skipped': 0, 'duration': 0.0}
    for feature in features:
        for el in feature.get('elements', []):
            if el.get('type') != 'scenario':
                continue
            stats['scenarios'] += 1
            status = (el.get('status') or 'untested').lower()
            if status == 'passed':
                stats['passed'] += 1
            elif status == 'failed':
                stats['failed'] += 1
            else:
                stats['skipped'] += 1
            for step in el.get('steps', []):
                stats['steps'] += 1
                result = step.get('result') or {}
                st = (result.get('status') or 'untested').lower()
                stats['duration'] += float(result.get('duration') or 0)
                if st == 'passed':
                    stats['steps_passed'] += 1
                elif st == 'failed':
                    stats['steps_failed'] += 1
                else:
                    stats['steps_skipped'] += 1
    return stats


BASE_CSS = """
:root{--green:#16a34a;--red:#dc2626;--amber:#d97706;--gray:#6b7280;--bg:#0f172a;--card:#ffffff;}
*{box-sizing:border-box}body{margin:0;font-family:'Segoe UI',Arial,sans-serif;background:#f1f5f9;color:#0f172a}
.header{background:linear-gradient(135deg,#0f172a,#1e3a8a);color:#fff;padding:22px 30px}
.header h1{margin:0;font-size:24px}.header p{margin:4px 0 0;opacity:.8;font-size:13px}
.wrap{max-width:1200px;margin:0 auto;padding:20px}
.cards{display:flex;flex-wrap:wrap;gap:12px;margin-bottom:20px}
.card{background:#fff;border-radius:10px;padding:14px 18px;min-width:130px;box-shadow:0 1px 3px rgba(0,0,0,.08)}
.card .num{font-size:24px;font-weight:700}.card .lbl{font-size:12px;color:var(--gray);text-transform:uppercase;letter-spacing:.04em}
.num.green{color:var(--green)}.num.red{color:var(--red)}.num.amber{color:var(--amber)}
.scenario{background:#fff;border-radius:10px;margin-bottom:16px;overflow:hidden;box-shadow:0 1px 3px rgba(0,0,0,.08)}
.scenario-head{display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid #e2e8f0;flex-wrap:wrap}
.scenario-head h2{font-size:16px;margin:0;flex:1}
.pill{display:inline-block;border-radius:999px;padding:3px 10px;font-size:12px;font-weight:700;color:#fff}
.pill.passed{background:var(--green)}.pill.failed{background:var(--red)}.pill.skipped{background:var(--amber)}.pill.untested{background:var(--gray)}
.meta{font-size:12px;color:var(--gray)}
.steps{padding:6px 18px 14px}
.step{display:flex;gap:10px;align-items:flex-start;padding:8px 0;border-bottom:1px dashed #e2e8f0}
.step:last-child{border-bottom:0}
.step .icon{font-weight:700;width:18px;text-align:center}
.step.passed .icon{color:var(--green)}.step.failed .icon{color:var(--red)}.step.skipped .icon{color:var(--amber)}.step.untested .icon{color:var(--gray)}
.step .body{flex:1;min-width:0}
.step .name{font-size:14px}.step .kw{color:var(--gray);font-weight:600;margin-right:6px}
.step .dur{font-size:12px;color:var(--gray);white-space:nowrap}
.err{background:#fef2f2;border-left:3px solid var(--red);padding:8px 10px;margin-top:6px;font-size:12px;white-space:pre-wrap;color:#7f1d1d;border-radius:4px;overflow-x:auto}
.shots{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}
.shots img{height:110px;border:1px solid #cbd5e1;border-radius:6px;display:block}
.scenario-shot{margin-top:8px}
.meta-bar{background:#fff;border-radius:10px;padding:10px 16px;margin-bottom:14px;font-size:13px;color:#334155;box-shadow:0 1px 3px rgba(0,0,0,.06)}
.note{border-radius:8px;padding:10px 14px;margin-bottom:16px;font-size:13px}
.note.info{background:#eff6ff;border-left:4px solid #2563eb;color:#1e3a8a}
.note .meta{font-size:12px;color:#475569;word-break:break-all}
.tags{margin-top:2px}
.tag{display:inline-block;background:#e0e7ff;color:#3730a3;border-radius:4px;padding:1px 7px;font-size:11px;margin-right:5px}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{border:1px solid #e2e8f0;padding:7px 9px;text-align:left;vertical-align:top}
th{background:#f8fafc;font-size:12px;text-transform:uppercase;letter-spacing:.03em;color:#475569}
tr.passed td.status{color:var(--green);font-weight:700}tr.failed td.status{color:var(--red);font-weight:700}tr.skipped td.status{color:var(--amber);font-weight:700}
.footer{text-align:center;color:var(--gray);font-size:12px;padding:18px}
"""


def build_extent(features, stats, started, meta):
    rows = []
    for feature in features:
        for el in feature.get('elements', []):
            if el.get('type') != 'scenario':
                continue
            s_status = (el.get('status') or 'untested').lower()
            tags = ' '.join(f'<span class="tag">{esc(t)}</span>' for t in el.get('tags', []))
            steps_html = []
            for step in el.get('steps', []):
                result = step.get('result') or {}
                st = (result.get('status') or 'untested').lower()
                err = result.get('error_message')
                shots = shots_for(step.get('name', ''), 'passed' if st == 'passed' else 'failed')
                steps_html.append(
                    f'<div class="step {esc(st)}"><span class="icon">{STATUS_ICON.get(st, "?")}</span>'
                    f'<div class="body"><span class="name"><span class="kw">{esc(step.get("keyword"))}</span>{esc(step.get("name"))}</span>'
                    f'{f"<div class=err>{esc(err)}</div>" if err else ""}{img_block(shots)}</div>'
                    f'<span class="dur">{fmt_duration(result.get("duration"))}</span></div>'
                )
            sc_shots = img_block(scenario_shot(el.get('name', ''), s_status))
            rows.append(
                f'<section class="scenario"><div class="scenario-head">'
                f'<h2>{esc(el.get("name"))}</h2>'
                f'<span class="pill {esc(s_status)}">{esc(s_status.upper())}</span>'
                f'<span class="meta">{esc(feature.get("name"))} &middot; {esc(el.get("location"))}</span>'
                f'</div><div class="steps"><div class="tags">{tags}</div>'
                f'<div class="scenario-shot">{sc_shots}</div>{"".join(steps_html)}</div></section>'
            )
    pass_rate = (stats['passed'] / stats['scenarios'] * 100) if stats['scenarios'] else 0
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>Extent Report - MakeMyTrip BDD</title><style>{BASE_CSS}</style></head><body>
<div class="header"><h1>Test Execution Report (Extent)</h1>
<p>MakeMyTrip BDD &middot; generated {esc(started)} &middot; source: reports/cucumber.json</p></div>
<div class="wrap">
<div class="cards">
<div class="card"><div class="num">{stats['scenarios']}</div><div class="lbl">Scenarios</div></div>
<div class="card"><div class="num green">{stats['passed']}</div><div class="lbl">Passed</div></div>
<div class="card"><div class="num red">{stats['failed']}</div><div class="lbl">Failed</div></div>
<div class="card"><div class="num amber">{stats['skipped']}</div><div class="lbl">Skipped</div></div>
<div class="card"><div class="num">{pass_rate:.0f}%</div><div class="lbl">Pass Rate</div></div>
<div class="card"><div class="num">{stats['steps']}</div><div class="lbl">Steps</div></div>
<div class="card"><div class="num green">{stats['steps_passed']}</div><div class="lbl">Steps Passed</div></div>
<div class="card"><div class="num red">{stats['steps_failed']}</div><div class="lbl">Steps Failed</div></div>
<div class="card"><div class="num">{fmt_duration(stats['duration'])}</div><div class="lbl">Duration</div></div>
</div>
{meta_bar(meta)}
{notes_block(meta)}
{''.join(rows)}
<div class="footer">Screenshots: screenshots/passed (PASS_*) and screenshots/failed (FAIL_*)</div>
</div></body></html>"""


def build_cucumber(features, stats, started, meta):
    blocks = []
    for feature in features:
        rows = []
        for el in feature.get('elements', []):
            if el.get('type') != 'scenario':
                continue
            s_status = (el.get('status') or 'untested').lower()
            step_rows = []
            for step in el.get('steps', []):
                result = step.get('result') or {}
                st = (result.get('status') or 'untested').lower()
                err = result.get('error_message')
                shots = shots_for(step.get('name', ''), 'passed' if st == 'passed' else 'failed')
                step_rows.append(
                    f'<tr class="{esc(st)}"><td class="status">{STATUS_ICON.get(st, "?")} {esc(st)}</td>'
                    f'<td>{esc(step.get("keyword"))} {esc(step.get("name"))}'
                    f'{f"<div class=err>{esc(err)}</div>" if err else ""}{img_block(shots)}</td>'
                    f'<td>{fmt_duration(result.get("duration"))}</td></tr>'
                )
            sc_shots = img_block(scenario_shot(el.get('name', ''), s_status))
            tags = ' '.join(esc(t) for t in el.get('tags', []))
            rows.append(
                f'<h3>{esc(el.get("name"))} <span class="pill {esc(s_status)}">{esc(s_status.upper())}</span></h3>'
                f'<div class="meta">{esc(el.get("location"))} {tags}</div>{sc_shots}'
                f'<table><thead><tr><th style="width:110px">Status</th><th>Step</th><th style="width:90px">Duration</th></tr></thead>'
                f'<tbody>{"".join(step_rows)}</tbody></table>'
            )
        blocks.append(f'<section class="scenario"><div class="scenario-head"><h2>{esc(feature.get("name"))}</h2>'
                      f'<span class="meta">{esc(feature.get("location"))}</span></div>'
                      f'<div class="steps">{"".join(rows)}</div></section>')
    pass_rate = (stats['passed'] / stats['scenarios'] * 100) if stats['scenarios'] else 0
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>Cucumber Report - MakeMyTrip BDD</title><style>{BASE_CSS}</style></head><body>
<div class="header"><h1>Cucumber Report</h1>
<p>MakeMyTrip BDD &middot; generated {esc(started)} &middot; source: reports/cucumber.json</p></div>
<div class="wrap">
<div class="cards">
<div class="card"><div class="num">{stats['scenarios']}</div><div class="lbl">Scenarios</div></div>
<div class="card"><div class="num green">{stats['passed']}</div><div class="lbl">Passed</div></div>
<div class="card"><div class="num red">{stats['failed']}</div><div class="lbl">Failed</div></div>
<div class="card"><div class="num">{pass_rate:.0f}%</div><div class="lbl">Pass Rate</div></div>
<div class="card"><div class="num">{fmt_duration(stats['duration'])}</div><div class="lbl">Duration</div></div>
</div>
{meta_bar(meta)}
{notes_block(meta)}
{''.join(blocks)}
<div class="footer">Screenshots: screenshots/passed (PASS_*) and screenshots/failed (FAIL_*)</div>
</div></body></html>"""


def main():
    REPORTS.mkdir(parents=True, exist_ok=True)
    if not JSON_PATH.exists():
        print(f'No cucumber JSON found at {JSON_PATH}; skipping report generation')
        return 0
    features = load()
    stats = summarize(features)
    try:
        run_start = datetime.fromtimestamp(JSON_PATH.stat().st_mtime) - timedelta(seconds=stats['duration'] + 120)
    except Exception:
        run_start = None
    meta = load_meta(run_start=run_start)
    started = time.strftime('%Y-%m-%d %H:%M:%S')
    extent = REPORTS / 'extent-report.html'
    cucumber = REPORTS / 'cucumber-report.html'
    extent.write_text(build_extent(features, stats, started, meta), encoding='utf-8')
    cucumber.write_text(build_cucumber(features, stats, started, meta), encoding='utf-8')
    print(f'Reports written: {extent}')
    print(f'Reports written: {cucumber}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
