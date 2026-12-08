import argparse
import json
import sys
from pathlib import Path
from .sdk import ingest, supported_formats

def main(argv=None):
    p=argparse.ArgumentParser(prog="varsityapex",
        description="Turn published sports results into structured, checked data.")
    sub=p.add_subparsers(dest="command", required=True)
    sub.add_parser("formats", help="List the source formats this SDK reads")
    imp=sub.add_parser("import", help="Import a results file and run checks")
    imp.add_argument("source", help="Results file to import")
    imp.add_argument("--adapter", choices=sorted(supported_formats()),
                     help="Source format. Leave it off to detect the format.")
    imp.add_argument("--schools", help="JSON file of known schools, used to match names")
    imp.add_argument("--sport", help="Sport label for records that lack one")
    imp.add_argument("--season", help="Season label for records that lack one")
    imp.add_argument("--placing-table", choices=["track_16","track_dual","swim_16"],
                     help="Placing table for scoring a meet")
    imp.add_argument("--out", help="Write JSON to this file. Default: standard output.")
    imp.add_argument("--fail-on-findings", action="store_true",
                     help="Exit with code 1 when any check fails")
    args=p.parse_args(argv)
    if args.command=="formats":
        print(json.dumps(supported_formats(),indent=2))
        return 0
    try:
        schools=None
        if args.schools:
            doc=json.loads(Path(args.schools).read_text(encoding="utf-8"))
            schools=doc["schools"] if isinstance(doc,dict) else doc
            if not isinstance(schools,list):
                raise ValueError("The school file must hold a list of schools")
        result=ingest(args.source,adapter=args.adapter,schools=schools,sport=args.sport,
                      season=args.season,placing_table=args.placing_table)
        output=result.to_json(args.out)
        if args.out is None:
            sys.stdout.write(output)
        return int(args.fail_on_findings and any(c.status=="fail" for group in result.checks for c in group))
    except (OSError,ValueError,TypeError,KeyError,IndexError) as exc:
        print("varsityapex: "+str(exc),file=sys.stderr)
        return 2

if __name__=="__main__":
    raise SystemExit(main())
