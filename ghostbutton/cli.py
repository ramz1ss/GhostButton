import argparse, json, sys
from pathlib import Path
from .scanner import scan
from .server import serve
from . import __version__

def main():
    parser=argparse.ArgumentParser(description='GhostButton — evidence-first web readiness checks')
    parser.add_argument('--version',action='version',version=__version__)
    sub=parser.add_subparsers(dest='command',required=True)
    s=sub.add_parser('scan',help='Scan an authorized URL');s.add_argument('url');s.add_argument('--probe',action='store_true',help='Click explicitly marked safe buttons');s.add_argument('--max-links',type=int,default=12);s.add_argument('--json',dest='output',type=Path);s.add_argument('--screenshot',type=Path);s.add_argument('--fail-on',choices=['error','warning','never'],default='never');s.add_argument('--authorized',action='store_true',required=True,help='Confirm you own or have permission to test the target')
    d=sub.add_parser('serve',help='Run local dashboard');d.add_argument('--port',type=int,default=8765)
    args=parser.parse_args()
    if args.command=='serve':serve(args.port);return 0
    try:r=scan(args.url,probe=args.probe,max_links=args.max_links,screenshot=args.screenshot)
    except Exception as e:print(f'Scan failed: {e}',file=sys.stderr);return 2
    if args.output:args.output.write_text(json.dumps(r,indent=2),encoding='utf-8')
    print(f'GhostButton | {r["url"]}\nReadiness: {r["score"] if r["score"] is not None else "unavailable"}/100 | {r["duration_seconds"]}s')
    for issue in r['issues']:print(f'[{issue["severity"].upper()}] {issue["title"]}: {issue["evidence"]}')
    print(f'{r["counts"]} | Review findings require confirmation.')
    if r['score'] is None:return 2
    if args.fail_on!='never' and (r['counts']['error'] or (args.fail_on=='warning' and r['counts']['warning'])):return 1
    return 0

if __name__=='__main__':sys.exit(main())
