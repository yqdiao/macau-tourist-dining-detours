"""Where does the difference between day and current-leg predictions arise?

day = minimum over the whole route; remaining = current and subsequent legs;
current = the coded leg. This is an ordered diagnostic, not causal mediation.
The current stage is provided by the narrative, not predicted by the model.
"""
from argparse import ArgumentParser
from collections import Counter
import numpy as np
from scipy.special import logsumexp
from rq1_diagnostics import build, save
from rq1_benchmark import train


def compare(rows, group, freq, suppress=False):
    # Store frequency reference is fixed within a draw. Only the route variable
    # changes across specifications. Hold out every occurrence of the same group.
    results = []
    dataset = [(i, [d, f, l], base, j, pos, count)
               for i,d,f,l,base,j,pos,count in rows]
    counts = Counter(freq)
    if len(counts) < 2:
        raise RuntimeError('Insufficient groups')
    for g in counts:
        others = [r for h,r in zip(group,dataset) if h != g for _ in range(counts[h])]
        coeff = [train([(i,xx[c],None,u,j) for i,xx,u,j,_,_ in others],1) for c in range(3)]
        for h,(i,xx,u,j,pos,count) in zip(group,dataset):
            if h != g:
                continue
            scores = [float(v[j] - logsumexp(v)) for v in [u+b*x for b,x in zip(coeff,xx)]]
            results.extend([dict(itinerary=i,position=pos+1,nlegs=count,
                                 day=xx[0][j],remaining=xx[1][j],leg=xx[2][j],
                                 remaining_change=int(np.any(xx[1]-xx[0]>1e-6)),
                                 current_change=int(np.any(xx[2]-xx[1]>1e-6)),
                                 log_day=scores[0],log_remaining=scores[1],log_current=scores[2],
                                 remove_past=scores[1]-scores[0],
                                 remove_future=scores[2]-scores[1],
                                 net=scores[2]-scores[0])] * counts[g])
    values = np.array([[r[k] for k in ['remove_past','remove_future','net']] for r in results])
    assert np.allclose(values[:,0]+values[:,1],values[:,2])
    if not suppress:
        print('n, groups, mean log scores, mean changes, wins',len(rows),len(counts),
              [round(float(np.mean([r[k] for r in results])),5)
               for k in ('log_day','log_remaining','log_current')],
              values.mean(axis=0), (values>1e-8).sum(axis=0))
        print('changed menus, target gap, first/last:',
              [sum(r[k] for r in results) for k in ['remaining_change','current_change']],
              sum(r['remaining']-r['day']>1e-6 for r in results),
              sum(r['leg']-r['remaining']>1e-6 for r in results),
              sum(r['position']==1 for r in results),sum(r['position']==r['nlegs'] for r in results))
    return results,values.mean(axis=0)


def main(reps):
    audit, single, day, segments, chosen, actual = build()
    ref = sorted(single-set(actual))
    c = np.bincount([chosen[i] for i in ref],minlength=len(next(iter(day.values()))))
    data = []
    for i in sorted(actual):
        mat = segments[i]
        if len(mat)==1:
            continue
        p = actual[i]
        mask = day[i] <= 15
        assert mask[chosen[i]]
        j = int(mask[:chosen[i]].sum())
        d,l = day[i][mask],mat[p,mask]
        f = mat[p:,mask].min(axis=0)
        assert (d <= f+1e-6).all() and (f <= l+1e-6).all()
        data.append((i,d,f,l,np.log(c[mask]+.5),j,p,len(mat)))
    for name,rows in [('按行程',data),('按店',data),
                      ('中间段',[r for r in data if 0 < r[6] < r[7]-1])]:
        groups = [chosen[r[0]] if name=='按店' else r[0] for r in rows]
        pool = sorted(set(groups))
        print(name,flush=True)
        estimates,_ = compare(rows,groups,pool)
        save('剩余路线'+name,estimates)
        if reps and name!='中间段':
            seed = 21778 if name=='按店' else 21777
            rng = np.random.default_rng(seed)
            stats,failures = [],0
            for b in range(reps):
                draw = [pool[ix] for ix in rng.integers(len(pool),size=len(pool))]
                try:
                    _,v = compare(rows,groups,draw,True)
                except RuntimeError:
                    failures += 1
                    continue
                stats.append(dict(rep=b+1,remove_past=v[0],remove_future=v[1],net=v[2]))
                if (b+1)%500==0:
                    print('completed',b+1,failures,flush=True)
            save('剩余重抽'+name,stats)
            print(seed,'failures',failures)
            for k in ('remove_past','remove_future','net'):
                print(k,np.quantile([r[k] for r in stats],[.025,.5,.975]),flush=True)


if __name__=='__main__':
    parser = ArgumentParser()
    parser.add_argument('--reps',type=int,default=0)
    main(parser.parse_args().reps)
