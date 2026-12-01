import random
from datetime import date, timedelta
from pathlib import Path

from utils.config import load_config

GENDER_SEQUENCE = ('MALE', 'FEMALE')
GENDER_BY_NAME = {
    'aman sharma': 'MALE',
    'raj thakur': 'MALE',
    'raj kapoor': 'MALE',
    'om birla': 'MALE',
    'sita kapoor': 'FEMALE',
    'riya saxena': 'FEMALE',
    'rajeshwar sisodia': 'MALE',
}
HEADER_ALIASES = {
    'adults': ('adults', 'adult'),
    'children': ('childs', 'children', 'child'),
    'infants': ('infants', 'infant'),
}
DEFAULT_XLSX = r'C:\Users\sachi\Downloads\data.xlsx'
INFANT_DOB_MIN_DAYS = 20
INFANT_DOB_MAX_DAYS = 729


def _read_columns(path):
    try:
        import openpyxl
        wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    except Exception:
        return None
    try:
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
    finally:
        wb.close()
    if not rows:
        return None
    headers = [str(h or '').strip().lower() for h in rows[0]]
    columns = {}
    for group, aliases in HEADER_ALIASES.items():
        for alias in aliases:
            if alias in headers:
                idx = headers.index(alias)
                values = [
                    str(row[idx]).strip()
                    for row in rows[1:]
                    if idx < len(row) and row[idx] is not None and str(row[idx]).strip()
                ]
                if values:
                    columns[group] = values
                break
    return columns or None


def _split_name(full_name):
    parts = str(full_name).split()
    if not parts:
        return '', ''
    if len(parts) == 1:
        return parts[0], parts[0]
    return parts[0], ' '.join(parts[1:])


def _person(full_name, index):
    first, last = _split_name(full_name)
    key = f'{first} {last}'.strip().lower()
    gender = GENDER_BY_NAME.get(key, GENDER_SEQUENCE[index % len(GENDER_SEQUENCE)])
    return {'first': first, 'last': last, 'gender': gender}


def _random_infant_dob(travel_date=None):
    today = date.today()
    latest = today - timedelta(days=INFANT_DOB_MIN_DAYS)
    if travel_date is None:
        return latest - timedelta(days=random.randint(0, 669))
    earliest = travel_date - timedelta(days=INFANT_DOB_MAX_DAYS)
    if earliest > latest:
        earliest = latest
    return earliest + timedelta(days=random.randint(0, (latest - earliest).days))


def _from_columns(names, count):
    if not names:
        return []
    return [_person(names[i % len(names)], i) for i in range(count)]


def _from_config(travellers, group, count):
    people = []
    singular = {'adults': 'adult', 'children': 'child', 'infants': 'infant'}[group]
    for i in range(1, count + 1):
        first = travellers.get(f'{singular}{i}_first')
        if not first:
            break
        people.append({
            'first': first,
            'last': travellers.get(f'{singular}{i}_last', ''),
            'gender': GENDER_BY_NAME.get((travellers.get(f'{singular}{i}_first','') + ' ' + travellers.get(f'{singular}{i}_last','')).strip().lower(), travellers.get(f'{singular}{i}_gender', GENDER_SEQUENCE[(i - 1) % len(GENDER_SEQUENCE)])),
        })
    return people


def get_travellers(travel_date=None):
    cfg = load_config()
    travellers = cfg.get('travellers') or {}
    counts = {
        'adults': int(travellers.get('adults', 2)),
        'children': int(travellers.get('children', 3)),
        'infants': int(travellers.get('infants', 1)),
    }
    path = Path(cfg.get('traveller_data_file') or DEFAULT_XLSX)
    columns = _read_columns(path) if path.is_file() else None
    if columns:
        source = str(path)
        adult_names = columns.get('adults')
        child_names = columns.get('children')
        infant_names = columns.get('infants') or []
        adults = _from_columns(adult_names, counts['adults']) or _from_config(travellers, 'adults', counts['adults'])
        children = _from_columns(child_names, counts['children']) or _from_config(travellers, 'children', counts['children'])
        infants = _from_columns(infant_names, counts['infants']) or _from_config(travellers, 'infants', counts['infants'])
        extra_infants = [_person(infant_names[i], i) for i in range(counts['infants'], len(infant_names))]
    else:
        source = 'config.yaml'
        adults = _from_config(travellers, 'adults', counts['adults'])
        children = _from_config(travellers, 'children', counts['children'])
        infants = _from_config(travellers, 'infants', counts['infants'])
        extra_infants = []
    for infant in infants:
        infant['dob'] = _random_infant_dob(travel_date)
    return {
        'source': source,
        'adults': adults,
        'children': children,
        'infants': infants,
        'extra_infants': extra_infants,
        'email': travellers.get('email', 'reverify.mmt@mailinator.com'),
    }
