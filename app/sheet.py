"""Reads case lists from an Excel (.xlsx) or .csv file, without any extra library."""
import io, re, csv, zipfile, datetime as dt, xml.etree.ElementTree as ET

ROWS, COLS, SIZE = 20000, 60, 80_000_000
NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'; REL = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'


class Bad(Exception): pass


def col(ref):
    n = 0
    for x in re.match(r'[A-Z]*', ref)[0]: n = n * 26 + ord(x) - 64
    return n - 1


def tables(raw):
    """[(name of the sheet, rows of text)]"""
    if raw[:4] != b'PK\x03\x04':
        if raw[:4] == b'\xd0\xcf\x11\xe0': raise Bad('This is an old Excel file. Open it in Excel and save it as .xlsx first.')
        try: t = raw.decode('utf-8-sig')
        except UnicodeDecodeError: t = raw.decode('cp1252', 'replace')
        if '\0' in t: raise Bad('Choose an Excel file (.xlsx) or a .csv file.')
        try: return [('List', [r[:COLS] for _, r in zip(range(ROWS), csv.reader(io.StringIO(t), delimiter='\t' if t[:2000].count('\t') > t[:2000].count(',') else ','))])]
        except csv.Error: raise Bad('This file could not be read.')
    try:
        z = zipfile.ZipFile(io.BytesIO(raw))
        if sum(i.file_size for i in z.infolist()) > SIZE: raise Bad('This file is too large.')
        def tree(n):
            b = z.read(n)
            if b'<!DOCTYPE' in b[:4000] or b'<!ENTITY' in b: raise Bad('This file could not be read.')
            return ET.fromstring(b)
        words = [''.join(t.text or '' for t in s.iter(NS + 't')) for s in tree('xl/sharedStrings.xml')] if 'xl/sharedStrings.xml' in z.namelist() else []
        where = {r.get('Id'): r.get('Target') for r in tree('xl/_rels/workbook.xml.rels')}; out = []
        for s in tree('xl/workbook.xml').iter(NS + 'sheet'):
            p = where.get(s.get(REL)) or ''; p = p.lstrip('/') if p.startswith('/') else 'xl/' + p
            if p not in z.namelist() or 'worksheets' not in p: continue
            R = []
            for r in tree(p).iter(NS + 'row'):
                L = []
                for i, x in enumerate(r.iter(NS + 'c')):
                    k = col(x.get('r')) if x.get('r') else i
                    if not 0 <= k < COLS: continue
                    v = x.find(NS + 'v'); t = v.text or '' if v is not None else ''.join(q.text or '' for q in x.iter(NS + 't'))
                    if x.get('t') == 's' and t: t = words[int(t)]
                    L += [''] * (k + 1 - len(L)); L[k] = t
                R.append(L)
                if len(R) >= ROWS: break
            out.append((s.get('name') or 'Sheet', R))
        return out
    except (zipfile.BadZipFile, KeyError, ValueError, IndexError, ET.ParseError, RuntimeError, NotImplementedError, TypeError, AttributeError): raise Bad('This file could not be read. Open it in Excel, save it again and try once more.')


def day(v):
    """2027-01-05 from an Excel number, 2027-01-05, 05-01-2027 or 5 Jan 2027. Indian order: the day comes first."""
    v = str(v or '').strip()
    if re.fullmatch(r'\d{5}(\.\d+)?', v): return (dt.date(1899, 12, 30) + dt.timedelta(int(float(v)))).isoformat() if 7000 < float(v) < 80000 else ''
    m = re.match(r'(\d{4})-(\d\d?)-(\d\d?)', v); n = re.match(r'(\d\d?)[-/.](\d\d?)[-/.](\d{4})$', v)
    try:
        if m: return dt.date(int(m[1]), int(m[2]), int(m[3])).isoformat()
        if n: return dt.date(int(n[3]), int(n[2]), int(n[1])).isoformat()
        for f in ('%d %b %Y', '%d %B %Y', '%d-%b-%Y'):
            try: return dt.datetime.strptime(v, f).date().isoformat()
            except ValueError: pass
    except ValueError: pass
    return ''


# the names a column may have -> our own name
HEAD = {k: n for n, L in dict(cnr='case record (cnr)|cnr|cnr number|cnr no', number='registration no|case number|case no|registration number', filing='filing no|filing number', type='type code (source)|case type|type', kind='kind of record', court='court|court name', subject='subject|matter',
    side='appeared for|side|for', status='status|case status', filed='filed on|filing date|date of filing', decided='decided on|decision date|date of decision', next='next or last date|next date|next hearing|next hearing date|date', petitioner='petitioner|petitioners|plaintiff|appellant|applicant', respondent='respondent|respondents|defendant|opposite party',
    judge='judge|judges|bench', stage='stage|purpose', client='client|client name', phone='mobile|client mobile|phone|mobile number', notes='notes|note|remarks').items() for k in L.split('|')}


def cases(raw):
    """[(sheet, [case])]: every sheet that has a heading row with a CNR, or a case number with parties."""
    out = []
    for name, R in tables(raw):
        for i, r in enumerate(R[:15]):
            H = {}
            for k, x in enumerate(r):
                n = HEAD.get(re.sub(r'\s+', ' ', str(x)).strip().lower().rstrip('.:'))
                if n and n not in H: H[n] = k
            if len(H) >= 3 and ('cnr' in H or 'number' in H): break
        else: continue
        L = []
        for r in R[i + 1:]:
            v = {n: re.sub(r'\s+', ' ', str(r[k])).strip() if k < len(r) else '' for n, k in H.items()}
            if any(v.get(k) for k in ('cnr', 'number', 'filing')): L.append(v)
        if L: out.append((name, L))
    if not out: raise Bad('No case list was found. The first row needs headings such as CNR, Case number, Court, Petitioner, Respondent and Next date.')
    return out
