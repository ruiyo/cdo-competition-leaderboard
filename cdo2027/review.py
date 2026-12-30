"""Private checks on validated complete roots. No threshold changes."""
def version(reports):
    versions = {r.get("evaluation_version", "1.0") for r in reports.values()}
    if len(versions) != 1 or not versions <= {"1.0", "1.1"}:
        raise ValueError("Mixed or unknown evaluation versions")
    return next(iter(versions))

def review(reports, approved=False):
    version(reports)
    runs = [s for r in reports.values() for s in r["seed_results"]
            if s["run_status"] == "complete"]
    if not runs:
        return "review_no_completed_runs"
    if not approved and all(s["communication_cost_total"] == 0 and
                            s.get("fes_total", float("inf")) <= 3*s["nodes"] for s in runs):
        return "review_minimal_activity"
    return None

def check_field(track, entries):
    versions = {version(e["reports"]) for e in entries}
    if track == "test" and versions - {"1.1"}:
        raise ValueError("Rescore all Test entries under one evaluation version")
