"""Import source documents without publishing or silently resolving uncertainty."""
from __future__ import annotations
from dataclasses import asdict, dataclass, replace
from pathlib import Path
import hashlib
import json
import re

from . import pdftext, records_io
from .adapters import hytek_pdf, hytek_swim, scorebook_csv, dual_card
from .resolve import Resolver, Resolution, apply_to_contest
from .shapes import Meet, Dual, Game, Contest, ReviewState, SourceType, score_meet

class UnsupportedFormat(ValueError):
    pass

def supported_formats():
    return {
        "hytek_pdf": "Hy-Tek track and field results PDF with a text layer",
        "hytek_swim": "Hy-Tek swimming results as text",
        "scorebook_csv": "Scorebook CSV with GAME, TEAM, and PLAYER rows",
        "dual_card": "Fixed-width dual match card",
    }

@dataclass(frozen=True)
class Check:
    code: str
    status: str
    detail: str

@dataclass
class ImportResult:
    adapter: str
    source_sha256: str
    contests: list[Contest]
    checks: list[list[Check]]
    resolutions: list[list[Resolution]]

    def to_dict(self):
        return {"format": "varsityapex.import/0.1", "adapter": self.adapter,
                "sourceSha256": self.source_sha256, "reviewState": "needs_review",
                "records": [{"contest": records_io.contest_to_dict(c, sequence=i),
                             "checks": [asdict(x) for x in self.checks[i]],
                             "resolutions": [asdict(x) for x in self.resolutions[i]]}
                            for i,c in enumerate(self.contests)]}

    def to_json(self, path=None):
        result = json.dumps(self.to_dict(), ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        if path is not None:
            Path(path).write_text(result, encoding="utf-8")
        return result

def _check(code, value, detail):
    return Check(code, "not_checked" if value is None else "pass" if value else "fail", detail)

def validate(contest, *, placing_table=None):
    """Report only checks implemented by the inherited model."""
    out = [_check("name", bool(contest.name.strip()), "Contest has a name"),
           _check("source", bool(contest.provenance and contest.provenance.source_sha256),
                  "Source file hash recorded. Confirm results against the source.")]
    p = contest.provenance
    if p and p.notes and ("disagree" in p.notes.lower() or p.confidence < 0.9):
        out.append(_check("adapter_warning", False, p.notes))
    if isinstance(contest, Game):
        out.append(_check("teams", bool(contest.home and contest.away and contest.home != contest.away), "Two different teams listed"))
        if contest.status == "final":
            out.append(_check("final_score", contest.home_score is not None and contest.away_score is not None, "Both final scores listed"))
        out.append(_check("period_totals", contest.periods_agree() if contest.periods else None, "Period scores agree with the final score"))
        if contest.box and not contest.box.sections:
            for col in contest.box.columns:
                out.append(_check("box_total:" + col, contest.box.totals_agree(col), "Printed total matches the sum of player rows. Averages and percentages report not_checked."))
        else:
            out.append(_check("box_totals", None, "Needs a single-section box score"))
    elif isinstance(contest, Dual):
        out.append(_check("teams", bool(contest.home and contest.away and contest.home != contest.away), "Two different teams listed"))
        out.append(_check("lines", bool(contest.lines), "Match lines listed"))
        actual = contest.compute_points()
        printed = (contest.home_points, contest.away_points)
        out.append(_check("dual_totals", None if None in printed else actual == printed, f"Computed score {actual}; printed score {printed}"))
    elif isinstance(contest, Meet):
        out.append(_check("entries", bool(contest.events and any(e.entries for e in contest.events)), "Meet has results"))
        if placing_table is None or not contest.team_scores:
            out.append(_check("meet_totals", None, "Needs printed team totals and a placing table"))
        else:
            if placing_table not in ("track_16", "track_dual", "swim_16"):
                raise ValueError("Unknown placing table. Use track_16, track_dual, or swim_16.")
            def totals(rows):
                return {(r.school,r.gender,r.division):r.points for r in rows}
            out.append(_check("meet_totals", totals(score_meet(contest, placing_table)) == totals(contest.team_scores),
                              "Placing-table totals match printed team totals. Check federation rules by hand."))
    else:
        raise TypeError("Expected Meet, Dual, or Game")
    return out

def _detect(raw):
    if raw.startswith(b"%PDF-"):
        return "hytek_pdf"
    head = raw[:4000].decode("utf-8", errors="replace")
    if "HY-TEK" in head.upper():
        return "hytek_swim"
    if re.search(r"^GAME,", head, re.M) or "LINESCORE" in head:
        return "scorebook_csv"
    if "DUAL MATCH CARD" in head.upper() or re.search(r"^S1\s", head, re.M):
        return "dual_card"
    raise UnsupportedFormat("Unknown format. Name an adapter: hytek_pdf, hytek_swim, scorebook_csv, or dual_card.")

def ingest(path, *, adapter=None, source_uri=None, sport=None, season=None,
           schools=None, aliases=None, placing_table=None):
    path = Path(path)
    raw = path.read_bytes()
    if not raw:
        raise UnsupportedFormat("The file is empty")
    chosen = adapter or _detect(raw)
    if chosen not in supported_formats():
        raise UnsupportedFormat("Unknown adapter: " + chosen)
    uri = str(path) if source_uri is None else source_uri
    digest = hashlib.sha256(raw).hexdigest()
    if chosen == "hytek_pdf":
        if not raw.startswith(b"%PDF-"):
            raise UnsupportedFormat("The hytek_pdf adapter reads PDF files")
        contests = hytek_pdf.parse_pages(pdftext.pages(raw), source_uri=uri)
    else:
        if raw.startswith(b"%PDF-"):
            raise UnsupportedFormat("This adapter reads text files. Use hytek_pdf for PDFs.")
        text = raw.decode("utf-8-sig", errors="strict")
        if chosen == "hytek_swim":
            contests = hytek_swim.parse_text(text, source_uri=uri)
        elif chosen == "scorebook_csv":
            contests = scorebook_csv.parse_text(text, source_uri=uri, sha256=digest)
        else:
            contests = dual_card.parse_text(text, source_uri=uri, sha256=digest)
    if not contests or not any(
        (isinstance(c, Meet) and c.events and any(e.entries for e in c.events))
        or (isinstance(c, Dual) and c.lines)
        or (isinstance(c, Game) and c.home and c.away) for c in contests):
        raise UnsupportedFormat("No results found in a layout this adapter reads")
    if aliases is not None and schools is None:
        raise ValueError("Aliases need a school list")
    if schools is not None and any(not isinstance(s, dict) or not isinstance(s.get("name"), str) or not s["name"].strip() for s in schools):
        raise ValueError("Each school in the list needs a name")
    if aliases and any(v not in {s["name"] for s in schools} for v in aliases.values()):
        raise ValueError("Each alias must point to a school in the list")
    checks, resolutions = [], []
    for c in contests:
        p = c.provenance
        if p is None:
            raise ValueError("Adapter returned record without provenance")
        c.sport = c.sport or sport
        c.season = c.season or season
        c.provenance = replace(p, source_sha256=digest,
            source_type=SourceType.HYTEK_PDF if chosen in ("hytek_pdf","hytek_swim") else p.source_type,
            adapter_version=p.adapter_version if p.adapter_version != "0" else "0.1.0",
            review_state=ReviewState.REJECTED if p.review_state == ReviewState.REJECTED else ReviewState.NEEDS_REVIEW)
        if schools is not None:
            resolver = Resolver(schools, aliases)
            apply_to_contest(c, resolver)
            report = list(resolver.report.resolutions.values())
            unresolved = [r for r in report if not r.ok]
            fuzzy = [r for r in report if r.method == "fuzzy"]
            identity = _check("school_resolution", not unresolved and not fuzzy,
                              f"{len(unresolved)} unmatched, {len(fuzzy)} fuzzy. Review the resolutions.")
        else:
            report = []
            identity = _check("school_resolution", None, "Names kept as printed. Pass a school list to match them.")
        resolutions.append(report)
        checks.append(validate(c, placing_table=placing_table) + [identity])
    return ImportResult(chosen, digest, list(contests), checks, resolutions)
