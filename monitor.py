"""Government VHIS public data only. Python standard library, Hong Kong time."""
import csv, datetime as dt, gzip, hashlib, io, json, math, pathlib, re, time, urllib.request, zipfile
P=pathlib.Path
ROOT='https://www.vhis.gov.hk/public/data/'
FILES=['plan-premium.zip','standard-plans.csv','flexi-plans.csv']
DAY=dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date().isoformat()
def check(condition,msg):
    if not condition: raise ValueError(msg)
def packed(x):
    return json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':')).encode()
def sha(raw): return hashlib.sha256(raw).hexdigest()
def download(name):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(ROOT+name,timeout=35) as response:
                body=response.read(8_000_001)
                check(response.url.startswith(ROOT) and 0<len(body)<=8_000_000,'download')
                return body
        except OSError:
            if attempt==2: raise
            time.sleep(4)
def parse(files,day,prior=None,unavailable=None):
    reg={}
    for pref,data in zip('SF',files[1:]):
        for r in csv.DictReader(io.StringIO(data.decode('utf-8-sig'))):
            key=r['plan-info-certified-certification-no']
            check(re.fullmatch(pref+r'\d{5}-\d\d-\d{3}-\d\d',key) and key not in reg,'invalid registry')
            reg[key]=[r[k].strip() for k in ['company-name-zh-hk','plan-name-zh-hk','plan-info-certified-plan-level-zh-hk','remarks-zh-hk','plan-info-certified-premium-doc-url-zh-hk','plan-info-certified-plan-doc-url-zh-hk']]
    with zipfile.ZipFile(io.BytesIO(files[0])) as z:
        check(z.namelist()==['plan-premium.json'] and z.infolist()[0].file_size<=24_000_000,'ZIP structure')
        plans=json.loads(z.read('plan-premium.json'))['certified-plans']
    rows={}
    for a in plans:
        key=a['certification-no']
        check(key in reg and key not in rows,'missing or duplicate ID')
        c,n,l,notes,d,terms=reg[key]
        k,u=a['age-counting-method'],a['currency']
        e=dt.datetime.strptime(str(a['prem-date']),'%Y%m%d').date().isoformat()
        check(c and n and k in ('A','N','R') and u in ('HKD','USD'),'metadata')
        p={}
        for cond,table in a['premium'].items():
            if not table: continue
            check(re.fullmatch('[SR][MF][NY]',cond) and isinstance(table,dict),'rate class')
            values=[]
            for age,v in table.items():
                check(age.isdigit() and str(int(age))==age and int(age)<=120 and type(v) in (int,float) and math.isfinite(v) and v>=0,'rate value')
                i=int(age)
                values.extend([None]*(i+1-len(values)))
                values[i]=v
            p[cond]=values
        check(p,'empty table')
        rows[key]=dict(c=c,n=n,l=l,k=k,u=u,e=e,notes=notes,d=d,terms=terms,p=p)
    # A registry may retain renewal-only or deregistered products omitted
    # from the ZIP. Preserve their history, never treat missing prices as a
    # withdrawal or as a current quote. Fail closed on any unexplained gap.
    check(len(rows)>480,'incomplete government snapshot')
    for key in sorted(reg.keys()-rows.keys()):
        old=(prior or {}).get(key)
        meta=reg[key]
        note=meta[3]
        expected=note=='(只供現有保單續保)' or (note.startswith('#提供本認可產品的保險公司由') and '終止註冊' in note)
        check(unavailable is not None and old and expected and
              [old[k] for k in ('c','n','l','notes','d','terms')]==meta,
              'unexplained registry gap '+key)
        rows[key]=old
        unavailable.append(key)
    check(rows.keys()==reg.keys(),'incomplete government snapshot')
    return rows
def compare(old,rows,day):
    events=[]
    for id in sorted(old.keys()|rows.keys()):
        a,b=old.get(id),rows.get(id)
        if a==b: continue
        r=b or a
        event=dict(id=id,company=r['c'],plan=r['n'],level=r['l'],effective=r['e'],currency=r['u'])
        if not a or not b:
            peers=[i for i in (old if b else rows) if i[:-2]==id[:-2] and i!=id]
            event.update(kind=('version' if peers else 'new') if b else 'removed',related=sorted(peers))
        else:
            pairs=[]
            for cond,t in a['p'].items():
                for age,(x,y) in enumerate(zip(t,b['p'].get(cond,[]))):
                    if x and y and x!=y: pairs.append(((y/x-1)*100,cond,age,x,y))
            same=all(a[f]==b[f] for f in ['c','n','l','k','u','notes','terms','d'])
            shape=lambda z:{k:[i for i,x in enumerate(v) if x] for k,v in z['p'].items()}
            valid=same and shape(a)==shape(b) and a['e']<b['e']<=day
            rising=[v for v in pairs if v[0]>0]
            event.update(kind='review' if not valid else 'increase' if rising else 'decrease' if pairs else 'date')
            if valid and pairs:
                group=rising or pairs
                pct,key,age,x,y=min(group,key=lambda v:(v[1] not in ('SMN','SFN'),abs(v[2]-30)))
                event.update(minPct=round(min(group)[0],4),maxPct=round(max(group)[0],4),count=len(group),sample=dict(key=key,age=age,before=x,after=y))
        events.append(event)
    return events
def advance(db,rows,day):
    old=db['current']
    check(not old or len(rows)>=len(old)*.9,'coverage drop')
    check(day>=db.get('checked',''),'clock reversal')
    events=compare(old,rows,day) if old else []
    changed={i:rows.get(i) for i in old.keys()|rows.keys() if old.get(i)!=rows.get(i)}
    if changed or not db['days'] or db['days'][-1]['date'][:7]!=day[:7]:
        if db['days'] and db['days'][-1]['date']==day:
            check(not changed,'conflicting observations on same day')
        else:
            db['days'].append(dict(date=day,changes=changed,events=events))
    db.update(checked=day,current=rows)
    return events
def main():
    path=P('market.json.gz')
    db=json.loads(gzip.decompress(path.read_bytes())) if path.exists() else {'format':1,'days':[],'current':{}}
    files=[download(n) for n in FILES]
    unavailable=[]
    rows=parse(files,DAY,db['current'],unavailable)
    db['unavailable']=unavailable
    events=advance(db,rows,DAY)
    db['hashes']=[sha(b) for b in files]
    # History consists of an initial snapshot, all changes and monthly checkpoints.
    raw=gzip.compress(packed(db),compresslevel=6,mtime=0)
    check(json.loads(gzip.decompress(raw))==db,'verification')
    path.write_bytes(raw)
    summary=dict(date=DAY,priced=len(rows)-len(unavailable),unavailable=unavailable,count=len(rows),sha256=sha(raw),hashes=db['hashes'],sources=[ROOT+n for n in FILES],observations=len(db['days']),recent=[dict(date=d['date'],events=d['events']) for d in db['days'] if d['events']][-15:])
    P('status.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    print('Checked',DAY,len(rows),'IDs',len(events),'events',len(raw),'bytes')
if __name__=='__main__': main()
