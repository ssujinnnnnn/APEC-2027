import sys, numpy as np
z=np.load(sys.argv[1])
def unpack(raw):
    raw=raw.astype(np.uint64)
    a=(raw&np.uint64(0xFFF)).astype(np.int64)
    sg=lambda x: np.where(x&(1<<19), x-(1<<20), x)
    dn=sg(((raw>>np.uint64(12))&np.uint64(0xFFFFF)).astype(np.int64)); df=sg(((raw>>np.uint64(32))&np.uint64(0xFFFFF)).astype(np.int64))
    per=((raw>>np.uint64(52))&np.uint64(0xFFF)).astype(np.int64); return a,dn,df,per
a,dn,df,per=unpack(z["raw"]); b,_,_,_=unpack(z["base_raw"])
N=int(z["N"]); w=2*np.arange(N)-(N-1)
print("settings: Q_th", int(z["q_threshold"]), "| doff_min", int(z["doff_min"]), "| vref", int(z["vref"]), "| period_in", int(z["period_in"]))
print("baseline ADC mean %.2f std %.2f | period %.1f (%.1f kHz)" % (b.mean(), b.std(), per.mean(), 1e5/per.mean()))
ch=np.flatnonzero((np.diff(dn)!=0)|(np.diff(df)!=0))+1
print("changes", len(ch), "| first", dn[0], df[0], "-> final", dn[-1], df[-1])
for k,i in enumerate(ch):
    if dn[i]!=dn[i-1]: ax,f0,f1="DON ",dn[i-1],dn[i]
    else: ax,f0,f1="DOFF",df[i-1],df[i]
    typ="PROBE" if f1<f0 else "ROLLBACK"
    q=int(np.dot(w,a[i:i+N])) if i+N<=len(a) else None
    nxt=int(ch[k+1]-i) if k+1<len(ch) else -1
    print(f"{i:5d}  {ax}  {f0:3d}->{f1:3d}  {typ:8s}  Q={q}  next={nxt}")
qn=[int(np.dot(w,b[s:s+N])) for s in range(0,len(b)-N,N)]
print("noise Q baseline: std %.0f, 1%%/99%% %.0f/%.0f" % (np.std(qn), np.percentile(qn,1), np.percentile(qn,99)))
i0,i1=ch[0],ch[-1]
print("Vo during tuning ADC %d..%d (baseline %.1f), span %.2f ms" % (a[i0:i1+N].min(), a[i0:i1+N].max(), b.mean(), (i1+N-i0)*per.mean()/1e8*1e3))
