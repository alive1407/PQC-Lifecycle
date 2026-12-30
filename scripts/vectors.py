"""Recreate the public known-answer subset. Run with two downloaded NIST files in a directory."""
import hashlib,json,sys
from pathlib import Path
REV='3adf0837732eab0f801b387692b2db2166687208'
CASES=[
 ('ML-KEM-encapDecap-FIPS203','42d4cf0816c9998fd43259ffd28773944be096a94dff2140346fa3f6de75f055',5,[86,87],['dk','c','k']),
 ('ML-DSA-sigVer-FIPS204','4854f7925098fab1a5d934ad9d18c7173588257fded326749977630d5fe9173a',3,[32,33],['pk','context','message','signature'])]
if __name__=='__main__':
    lines=['# PUBLIC NIST ACVP test data only. '+REV]
    for name,digest,group,ids,fields in CASES:
        url=f'https://raw.githubusercontent.com/usnistgov/ACVP-Server/{REV}/gen-val/json-files/{name}/internalProjection.json'
        print(url)
        data=(Path(sys.argv[1])/(name+'.json')).read_bytes()
        if hashlib.sha256(data).hexdigest()!=digest: raise ValueError(name)
        g,=[g for g in json.loads(data)['testGroups'] if g['tgId']==group]
        lines.append('# '+url)
        for i in ids:
            case,=[t for t in g['tests'] if t['tcId']==i]
            lines.extend(f'{i}.{field}={case[field]}' for field in fields)
    (Path(__file__).resolve().parents[1]/'src/test/resources/acvp.properties').write_text('\n'.join(lines)+'\n')
