"""Create a printable results appendix from the cohort validated by analyze.py."""
from html import escape
from pathlib import Path
import csv
import json
import hashlib
import zipfile

ALG={'KEM':'ML-KEM-768','SIGN':'ML-DSA-65'}
OWN={'MANAGED':'A · Java','BYTES':'B · Byte JNI','HANDLE':'C · Handle'}
def fmt(v,n=0):
    return f'{float(v):,.{n}f}'

def records(out,name):
    with (out/name).open() as f:
        return list(csv.DictReader(f))

def table(header,rows):
    th=''.join(f'<th>{escape(str(k))}</th>' for k in header)
    tr=''.join('<tr>'+''.join(f'<td>{escape(str(x))}</td>' for x in row)+'</tr>' for row in rows)
    return '<table><thead><tr>'+th+'</tr></thead><tbody>'+tr+'</tbody></table>'

def effect(r):
    point=fmt(r['estimate'],2)
    if not r['low']: return point
    return f"{point} [{fmt(r['low'],2)}, {fmt(r['high'],2)}]"

def create(out,facts,df,include_replication=False):
    audit=json.loads((out/'coverage.json').read_text())
    n=audit['blocks']
    results=records(out,'performance.csv')
    perf={(r['algorithm'],int(r['threads']),r['backend']):r for r in results}
    pairs=records(out,'paired_ratios.csv')
    ratios={(r['algorithm'],int(r['threads']),r['metric'],r['reference']):r for r in pairs}
    mem=records(out,'lifecycle_differences.csv')
    title='Extended' if facts['profile']=='extended' else 'Qualification'
    banner=f'{title} study · {n} block'+('s' if n!=1 else '')
    t3=df[df.stage=='T3']
    t4=df[df.stage=='T4']
    t5=df[df.stage=='T5']
    t6=df[df.stage=='T6']
    observed=(t5.gc.to_numpy()>t4.gc.to_numpy()).sum()
    def select(frame,alg,b,count=100,gc='G1',origin='GENERATE'):
        return frame[(frame.algorithm==alg)&(frame.backend==b)&(frame.operations==count)&
                     (frame.collector==gc)&(frame.path=='normal')&(frame.origin==origin)]
    def transferred(alg,b,count,origin):
        return fmt(select(t3,alg,b,count,'G1',origin).submitted_bytes.median())
    traffic=table(['Origin','Operations','B · KEM bytes','C · KEM bytes','B · DSA bytes','C · DSA bytes'],
         [[o.title(),fmt(cnt)]+[transferred(a,b,cnt,o) for a in ALG for b in ['BYTES','HANDLE']]
           for o,cnt in [('GENERATE',1),('GENERATE',100),('GENERATE',10000),('IMPORT',1)]])
    controls=[]
    for p,label in [('normal','Normal close'),('exception','Application exception'),('held','Held through T6')]:
        subset=t4[t4.path==p]
        last=t6[t6.path==p]
        controls.append([label,len(subset),int(subset.open.sum()),int(subset.slots.sum()),int(last.slots.sum())])
    states=table(['Path','Trials','Open at T4','Slots at T4','Slots at T6'],controls)
    intervals='Intervals in brackets are exploratory 95% percentile limits from 10,000 resamples of matched blocks (seed 991). No multiplicity adjustment.' if n>=10 else 'With fewer than ten blocks the analyzer suppresses interval estimates. Treat these comparisons as descriptive.'
    resource=table(['Primitive','Owner','Peak RSS','Heap','glibc estimate'],
        [[ALG[a],OWN[b],fmt(r.rss_kib.median()/1024,2),fmt(r.heap_bytes.median()/2**20,2),
          fmt(r.glibc_bytes.median()/2**20,2)] for a in ALG for b in OWN for r in [select(t6,a,b)]])
    effects=[]
    for a in ALG:
        for gc in ['Serial','G1','Z']:
            row=[ALG[a],'ZGC' if gc=='Z' else gc]
            for ref in ['BYTES','MANAGED']:
                e,=[r for r in mem if r['metric']=='rss_mib' and r['algorithm']==a and r['origin']=='GENERATE'
                    and r['operations']=='100' and r['path']=='normal' and r['collector']==gc and r['reference']==ref]
                row.append(effect(e))
            effects.append(row)
    rss=table(['Primitive','Collector','C minus B · MiB','C minus A · MiB'],effects)
    def timing_page(alg):
        rows=[]
        contrasts=[]
        for threads in [1,4,16,64]:
            for b in OWN:
                r=perf[alg,threads,b]
                rows.append([threads,OWN[b],fmt(r['p50_us'],2),fmt(r['p95_us'],2),fmt(r['ops_s'],1)])
            contrasts.append([threads]+[effect(ratios[alg,threads,m,'BYTES']) for m in ('p50_us','p95_us','ops_s')])
        return (table(['Threads','Owner','Median (µs)','P95 (µs)','Throughput (ops/s)'],rows)+
                '<h3>Paired ratios of handle to byte JNI</h3>'+
                table(['Threads','Median latency','P95 latency','Throughput'],contrasts)+
                '<p class="tiny">Ratios below one favor handles for latency. Ratios above one favor handles for throughput. '
                'Each ratio is calculated within a block before taking the median. '+intervals+'</p>')
    def bottleneck(alg):
        return f"{fmt(perf[alg,1,'HANDLE']['p50_us'],2)} µs for handles and {fmt(perf[alg,1,'BYTES']['p50_us'],2)} µs for byte JNI."
    pages=[]
    def add(name,heading,body):
        i=len(pages)+1
        pages.append(f'<section><header><span>PQC / {name}</span><span>{banner}</span></header>'
                     f'<h1>{heading}</h1>{body}<footer><span>Java and native key ownership · Results appendix</span>'
                     f'<span>{i} / 4</span></footer></section>')
    cards=''.join(f'<div><b>{fmt(audit[key])}</b>{label}</div>' for key,label in [
        ('lifecycle_jvms','Lifecycle JVMs'),('checked_calls','Checked calls'),('jmh_forks','JMH forks')])
    add('Diagnostic evidence','What crosses the JNI boundary?',f"""
    <p class="lead">A Java application can pass a private-key encoding to OpenSSL on every call or identify a reusable native key with a handle. This study measures the traffic and the lifetime of that handle.</p>
    <div class="tiles">{cards}</div>
    <p><b>A</b> uses Bouncy Castle in Java. <b>B</b> owns a Java byte array and parses the encoding in OpenSSL on each use. <b>C</b> stores an opaque identifier in Java and holds the OpenSSL key in a native table.</p>
    <h3>Private DER submitted by T3</h3>{traffic}
    <p class="tiny">Medians across {n} process block(s), G1. Each diagnostic batch includes a public-key lookup. Imported B keys also incur validation. A bypasses the JNI helper. Repeated transfers of identical data count each time.</p>
    <h3>Application access and native ownership</h3>{states}
    <p>The held control retains a strong reference until after T6. The application exception follows a checked call. The sum of GC bean counters rose from T4 to T5 in {fmt(observed)} of {fmt(len(t4))} trials. A GC request alone cannot guarantee reclamation.</p>
    <aside><b>Claim boundary.</b> These results describe application behavior. The study does not read process or heap images. Neither an empty slot nor a zero counter establishes erasure or resistance to key recovery.</aside>""")
    host=escape(' · '.join(str(facts[k]) for k in ('platform','cpu','java','openssl')))
    add('Resource use','Memory use by owner and collector',f"""
    <p class="lead">T6 measures the process after the cleanup decision, a GC request, 64 MiB of unrelated allocations and a delay. Whole-process totals include the runtime and libraries.</p>
    <h3>Generated keys · G1 · 100 checked calls</h3>{resource}
    <p class="tiny">Medians in MiB across {n} processes per row. Peak RSS uses Linux VmHWM. Heap comes from MemoryMXBean. The glibc estimate combines uordblks and hblkhd. These quantities overlap and cannot be added or attributed to private keys.</p>
    <h3>Paired differences in peak RSS</h3>{rss}
    <p class="tiny">Within each block, subtract the reference value from the handle value. A negative median indicates lower peak RSS for C in that comparison. {intervals}</p>
    <aside><b>Protocol.</b> Diagnostic JVMs used a 128–512 MiB heap. Observation windows after the GC request and allocation load were {facts['gc_wait_ms']} and {facts['load_wait_ms']} ms. Each cell used a fresh JVM. The analysis counts seven observations per trial and treats the process as the sampling unit.</aside>
    <p class="tiny">{host} · {facts['cpus']} visible CPUs · seed {facts['seed']}.</p>""")
    for a in ALG:
        operation='Decapsulation' if a=='KEM' else 'Signing'
        work=('Each thread reused one valid ciphertext. Timed operations included clearing the returned secret.'
              if a=='KEM' else 'Each operation signed a fixed 1 KiB message. Independent verification ran only in the diagnostic phase.')
        add('Performance',ALG[a]+' · '+operation,f"""
        <p class="lead">At one thread, median latency was {bottleneck(a)}</p>
        <p>{work} Each worker owned its own generated key. Generation, setup and close were outside the timed operation.</p>
        {timing_page(a)}
        <aside><b>How to read the measurements.</b> Sample time and aggregate throughput were measured in different JMH forks. Each cell used {n} fork(s), with {facts['warmup']} warmups and {facts['measurements']} measurements of {facts['iteration_ms']} ms per iteration. The table summarizes fork percentiles by their median. Thread counts above {facts['cpus']} oversubscribe the visible CPUs. Provider and decoding costs differ across designs.</aside>""")
    template=Path(__file__).with_name('brief.html').read_text()
    (out/'results.html').write_text(template.replace('<!--PAGES-->',''.join(pages)))
    # Keep the handoff small and exclude logs, unrelated files and previous runs.
    names=['coverage.json','coverage.csv','performance.csv','paired_ratios.csv','lifecycle.csv',
           'lifecycle_differences.csv','dashboard.html','results.html','environment.json']
    (out/'environment.json').write_text(json.dumps(facts,indent=2)+'\n')
    if include_replication:
        names+=['repeat_medians.csv','paired_differences.csv']
    digests={f:hashlib.sha256((out/f).read_bytes()).hexdigest() for f in names}
    tmp=out/'results.zip.tmp'
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as bundle:
        for name in names: bundle.write(out/name,'results/'+name)
        bundle.writestr('results/SHA256SUMS',''.join(f'{v}  {k}\n' for k,v in digests.items()))
    tmp.replace(out/'results.zip')
