"""Summarize GhostButton reports without forwarding screenshots or request logs."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys


def load(path):
    p = Path(path)
    if p.suffix.lower() != '.json' or p.is_symlink() or not p.is_file():
        raise ValueError('Select a regular local JSON report.')
    with p.open('rb') as f:
        data = f.read(32 * 1024 * 1024 + 1)
    if len(data) > 32 * 1024 * 1024:
        raise ValueError('Report exceeds 32 MiB.')
    obj = json.loads(data.decode('utf-8-sig'))
    validate(obj)
    return obj


def validate(obj):
    if not isinstance(obj, dict) or not isinstance(obj.get('url'), str) or not obj['url']:
        raise ValueError('Expected a GhostButton scan with a URL.')
    if type(obj.get('score')) not in (float, int) or not 0 <= obj['score'] <= 100:
        raise ValueError('Scan unavailable or invalid score.')
    if type(obj.get('probe')) is not bool:
        raise ValueError('Missing probe setting.')
    for key in ('issues','observations'):
        if not isinstance(obj.get(key), list) or not all(isinstance(v,dict) for v in obj[key]):
            raise ValueError('Missing or invalid ' + key)
    for issue in obj['issues']:
        if issue.get('severity') not in ('error','warning','review'):
            raise ValueError('Invalid issue severity.')
    for row in obj['observations']:
        if (row.get('viewport') not in ('desktop','mobile')
                or row.get('status') not in ('pass','fail','inconclusive')
                or not all(isinstance(row.get(k),str) and row[k] for k in ('kind','classification'))
                or row.get('selector') is not None and not isinstance(row['selector'],str)):
            raise ValueError('Invalid observation.')


def summary(obj):
    rows = obj['observations']
    return {'score':obj['score'], 'probe':obj['probe'],
            'issues':dict(Counter(x['severity'] for x in obj['issues'])),
            'observations':dict(Counter(x['status'] for x in rows)),
            'views':sorted({x['viewport'] for x in rows}),
            'review':[{'row':i,'viewport':x['viewport'],'status':x['status'],
                       'classification':x['classification'][:80]}
                      for i,x in enumerate(rows,1) if x['status']!='pass'],
            'empty':not rows}


def index(obj):
    groups = defaultdict(list)
    for i, row in enumerate(obj['observations'],1):
        # Layout is a page-level measurement. The overflowing selector may disappear.
        target = '@page' if row['kind']=='layout' else row.get('selector') or ''
        groups[(row['viewport'],row['kind'],target)].append((i,row))
    return groups


def compare(old, new):
    if old['url'] != new['url'] or old['probe'] != new['probe']:
        raise ValueError('Compare the same URL and probe setting.')
    a, b = index(old), index(new)
    changes = []
    for key in sorted(set(a) | set(b)):
        left, right = a[key], b[key]
        if not key[2] or len(left)>1 or len(right)>1:
            change='ambiguous'
        elif not right:
            change='not_observed'
        elif not left:
            change='new_observation'
        else:
            before, after = left[0][1], right[0][1]
            if before['status']==after['status']:
                if before['classification']==after['classification']:
                    continue
                change='signal_changed'
            elif after['status']=='fail':
                change='new_failure'
            elif after['status']=='pass':
                change='now_passing'
            else:
                change='needs_review'
        changes.append({'viewport':key[0], 'kind':key[1][:64], 'change':change,
                        'before_rows':[i for i,_ in left], 'after_rows':[i for i,_ in right]})
    return {'before':summary(old),'after':summary(new),'changes':changes}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report')
    parser.add_argument('after', nargs='?')
    args=parser.parse_args()
    try:
        first=load(args.report)
        output=compare(first, load(args.after)) if args.after else summary(first)
        print(json.dumps(output, indent=2, ensure_ascii=True))
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(ascii(str(exc)))


if __name__=='__main__':
    main()
