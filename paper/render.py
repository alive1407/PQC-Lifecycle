"""Render only the frozen study. The text refers to the included cohort."""
import csv
from pathlib import Path
from weasyprint import HTML
base=Path(__file__).resolve().parent
def read(name):
    with (base.parent/'evidence'/'summary'/name).open() as f:
        return list(csv.DictReader(f))

def table(heading,content):
    return ('<table class="compact"><tr>'+''.join(f'<th>{v}</th>' for v in heading)+'</tr>'+
            ''.join('<tr>'+''.join(f'<td>{v}</td>' for v in row)+'</tr>' for row in content)+'</table>')

names={'MANAGED':'A · Managed','BYTES':'B · Byte JNI','HANDLE':'C · Handle'}
algs={'KEM':'ML-KEM-768','SIGN':'ML-DSA-65'}
def summary(rows,cols):
    data=[]
    for alg in algs:
        for b in names:
            r,=[x for x in rows if x['backend']==b and x['algorithm']==alg]
            data.append([algs[alg],names[b]]+[f'{float(r[c]):,.2f}' for c in cols])
    return data

def graph(perf):
    svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 650 202" font-family="Lato" font-size="12" fill="#16364a">'
    colors=['#5168bb','#bd5028','#007565']
    for i,label in enumerate(names.values()):
        x=115+i*155
        svg+=f'<circle cx="{x}" cy="13" r="5" fill="{colors[i]}"/><text x="{x+12}" y="17">{label}</text>'
    for i,a in enumerate(algs):
        left=55+i*322
        cap=[50000,5000][i]
        svg+=f'<text font-weight="bold" x="{left}" y="40">{algs[a]}</text>'
        for tick in range(3):
            y=168-tick*56
            svg+=f'<text x="{left-7}" y="{y+4}" text-anchor="end">{tick*cap//2:,}</text><path d="M{left} {y}h245" stroke="#c0cdd4"/>'
        for j,b in enumerate(names):
            pts=[]
            for k,t in enumerate(['1','4','16','64']):
                row,=[r for r in perf if r['algorithm']==a and r['backend']==b and r['threads']==t]
                x=left+5+k*78
                y=168-112*float(row['ops_s'])/cap
                if j==0: svg+=f'<text x="{x}" y="188" text-anchor="middle">{t}</text>'
                pts.append(f'{x},{y}')
                svg+=f'<circle cx="{x}" cy="{y}" r="3.5" fill="{colors[j]}"/>'
            svg+='<polyline fill="none" stroke-width="2.3" stroke="'+colors[j]+'" points="'+' '.join(pts)+'"/>'
    return svg+'</svg>'

perf=read('performance.csv')
memory=table(['Algorithm','Owner','Peak RSS','Heap','glibc estimate'],
             summary(read('repeat_medians.csv'),['rss_mib','heap_mib','glibc_mib']))
lat=table(['Algorithm','Owner','Median µs','P95 µs','Operations/s'],
          summary([r for r in perf if r['threads']=='1'],['p50_us','p95_us','ops_s']))
diff=[r for r in read('paired_differences.csv') if r['metric']=='rss_mib' and r['reference']=='BYTES']
assert len(diff)==2 and all(int(r['n'])==30 for r in diff)
effects='<b>Paired peak RSS differences (C − B).</b> '+'. '.join(
    algs[r['algorithm']]+' '+f"{float(r['estimate']):+.2f} MiB (95% interval {float(r['low']):+.2f} to {float(r['high']):+.2f})"
    for r in diff)+'. These differences include runtime and allocator effects.'
source=(base/'study.html').read_text()
for k,v in dict(MEMORY=memory,LATENCY=lat,CHART=graph(perf),EFFECT=effects).items():
    source=source.replace('{{'+k+'}}',v)
HTML(string=source).write_pdf(base/'PQC_Systems_Study.pdf')
