"""Reproduce annual reference points from DATA.GOV.HK, never from private sources."""
import urllib.parse, urllib.request, time, csv, io, json, gzip, zipfile, pathlib, hashlib, datetime
P=pathlib.Path
sources={
 "20211207-1405": [
  [
   "20211207-1405",
   "87dace466e0f3b2f0d7592716ddd820c4d36ce531461520cbc8105b70355bca6"
  ],
  [
   "20211207-1405",
   "224f1b7e0f1b979119ea3e7fe113aab91fce9cce191648bd25bf12b5d37fb3fc"
  ],
  [
   "20211207-1405",
   "f64b0254870e2df3354d0bb8cdfdb29410ce981d94abe0fe3c8d35a6a24ef28f"
  ]
 ],
 "20221205-1435": [
  [
   "20221205-1435",
   "72da83cd3323dc8f293c760916c2764e75f95ae67c0f5452c44f96c6f019c7d4"
  ],
  [
   "20221101-1456",
   "b0491658ef81b915025c68adf26e43d5f4a46557f546fee6e78763df38169077"
  ],
  [
   "20221205-1422",
   "e7ecf6de4ec2729ea4da585e0b712f63b0897174d7e57dd5ac9dd1e3bd5d8fff"
  ]
 ],
 "20231211-1512": [
  [
   "20231211-1512",
   "bf186333fb6e258b200004577a85c4ff73ae74b83520b90b523d690a78a25510"
  ],
  [
   "20231201-1456",
   "50ba7000814d74751cc2b241c1f46a088ba155c6411b0fc5f4b66c9374a0516f"
  ],
  [
   "20231211-1505",
   "db3e0ce6fdd7f44c4a1586f56c53e99a16053ba77cbd76a03ab0511a4f97f9b5"
  ]
 ],
 "20241231-1046": [
  [
   "20241231-1046",
   "453cd60a38b3bf9603642c2346e4bca1c2b299e24a1b6a2f5d954dd86df2c83c"
  ],
  [
   "20241223-1043",
   "92d15589dd5e92412a946367cef3fb12bef7897cee5cba5e5cc65b8f3e6ac854"
  ],
  [
   "20241230-1056",
   "e5a55d596914c00066386b762b3fa9c7c21f3bab6428ce36ea01922c89ac74a4"
  ]
 ],
 "20251229-1053": [
  [
   "20251229-1053",
   "d3362e02b06b1a926103d44220fbf89891d9ae27d85e08a5d148822daada4b33"
  ],
  [
   "20251229-1022",
   "8113432c719f2b9441f73ff3cf62ddcde3d0f8c690d4e555e609251793c1b71d"
  ],
  [
   "20251229-1043",
   "2b98de4ca94ac3d0b333ad6980530f5640dc0035a0011c1de07c1c2287e36266"
  ]
 ],
 "20261130-1031": [
  [
   "20261130-1031",
   "7ed5ede465cdb3ed2f2e69f3335852eb79bfd203f5167bad7ab5d6d6e0720b07"
  ],
  [
   "20261123-1034",
   "3fc700b79774606698d18492a598524023c20c8d67796db284a172df1c5f7439"
  ],
  [
   "20261130-1031",
   "5302736a465ef55a19fff858e1c8584cd31d2171563d49fd0e4c16bcceb536c0"
  ]
 ]
}
files=['plan-premium.zip','standard-plans.csv','flexi-plans.csv']
def get(file,ref):
    stamp,digest=ref
    url='https://app.data.gov.hk/v1/historical-archive/get-file?'+urllib.parse.urlencode({'url':'https://www.vhis.gov.hk/public/data/'+file,'time':stamp})
    for t in range(3):
        try:
            with urllib.request.urlopen(url,timeout=30) as r: raw=r.read(8000001)
            if hashlib.sha256(raw).hexdigest()!=digest: raise ValueError('archive mismatch '+stamp+' '+file)
            return raw
        except OSError:
            if t==2: raise
            time.sleep(2)
def main():
    out={}
    for stamp,refs in sources.items():
        data=[get(f,ref) for f,ref in zip(files,refs)]
        reg={}
        for buf in data[1:]:
            for row in csv.DictReader(io.StringIO(buf.decode('utf-8-sig'))):
                id=row['plan-info-certified-certification-no']
                reg[id]=[row[k].strip() for k in ('company-name-zh-hk','plan-name-zh-hk','plan-info-certified-plan-level-zh-hk','remarks-zh-hk')]
        rows={}
        day=datetime.datetime.strptime(stamp[:8],'%Y%m%d').date().isoformat()
        with zipfile.ZipFile(io.BytesIO(data[0])) as z:
            plans=json.loads(z.read('plan-premium.json'))['certified-plans']
        for plan in plans:
            id=plan['certification-no']
            if id not in reg: continue
            c,n,l,notes=reg[id]
            e=datetime.datetime.strptime(str(plan['prem-date']),'%Y%m%d').date().isoformat()
            if e>day: continue
            p={}
            for k,v in plan['premium'].items():
                if v:
                    p[k]=[v.get(str(a)) for a in range(1+max(map(int,v)))]
            rows[id]=dict(n=n,c=c,l=l,notes=notes,e=e,k=plan['age-counting-method'],u=plan['currency'],p=p)
        print(day,len(rows),flush=True)
        if len(rows)<300: raise ValueError('coverage')
        out[day]=rows
    P('annual.json.gz').write_bytes(gzip.compress(json.dumps(out,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode(),mtime=0))
if __name__=='__main__': main()
