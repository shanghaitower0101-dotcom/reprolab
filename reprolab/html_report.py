"""Offline HTML view of the report model."""

from html import escape


HEAD = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>ReproLab | Execution report</title>
<style>
body{margin:0 auto;padding:3vw;max-width:980px;background:#f3f6f9;color:#162a42;
font:16px/1.55 system-ui,sans-serif;overflow-wrap:anywhere}
header{background:#102b45;color:white;padding:1.6rem;border-radius:12px}
h1,h2,h3,p{margin:.4rem 0}h2{margin-top:2rem}h3,summary{color:#005f65}
article,details{background:white;border:1px solid #cedbe3;border-radius:10px;
padding:1rem;margin:.7rem 0;break-inside:avoid}
summary{font-weight:650;cursor:pointer}small{color:#53667a}
code,pre{font:14px/1.5 monospace;white-space:pre-wrap}
pre{background:#edf3f7;padding:.8rem}section{border-top:1px solid #cedbe3;margin-top:1rem}
@media print{body{background:white}header{color:black;background:white}}
</style></head><body>"""


def show(value):
    return escape(str(value)) if value is not None else "Unavailable"


def render(report: dict) -> str:
    parts = [HEAD, "<header>REPROLAB &nbsp; / &nbsp; EXECUTION REPORT",
             f"<h1>{show(report['source_kind']).title()} · {show(report['outcome'])}</h1>",
             f"Source SHA-256 <code>{show(report['source_sha256'])}</code></header>"]
    if report.get("project"):
        project = report["project"]
        parts.append(f"<h2>{show(project['name'])} · {show(project['version'])}</h2>"
                     f"<p>Declared provenance · {show(project['provenance'])}</p>"
                     f"<p>Source tree SHA-256 <code>{show(project['source_sha256'])}</code></p>"
                     f"<p>Configuration SHA-256 <code>{show(project['config_sha256'])}</code></p>")
        for limitation in project["limitations"]:
            parts.append(f"<p>{show(limitation)}</p>")
    if report["source_kind"] == "experiment":
        parts.append(f"<p>Baseline comparison · {show(report['baseline_check'])}</p>")
        parts.append("<h2>Trial outcomes</h2>")
        for trial in report["trials"]:
            parts.append(f"<article><h3>{show(trial['id'])} · {show(trial['finding'])}</h3>"
                         f"<small>{show(trial['ref'])} · {show(trial['factor'])}</small>")
            if trial["reason"]:
                parts.append(f"<p>{show(trial['reason'])}</p>")
            if "assessment" in trial:
                parts.append(f"<p>Expected · {show(trial['expected'])} · {show(trial['assessment'])}</p>")
            parts.append("<code> " + ", ".join(map(show, trial["changed_fields"])) + "</code></article>")
    parts.append("<h2>Runtime findings</h2>")
    if not report["diagnostics"]:
        parts.append("<p>No diagnostic entries recorded.</p>")
    for item in report["diagnostics"]:
        parts.append(f"<article><h3>{show(item['rule_id'])} · {show(item['status'])}</h3>")
        for field, label in (("trial", "Trial"), ("observation", "Observation"),
                             ("hypothesis", "Hypothesis"), ("suggestion", "Recommendation")):
            if item[field]:
                parts.append(f"<p><b>{label}</b> · {show(item[field])}</p>")
        refs = ", ".join(map(show, item["evidence"])) or "Unavailable"
        parts.append(f"<small>Source evidence · <code>{refs}</code></small></article>")
    if report["guidance"]:
        parts.append("<h2>Static guidance</h2><p>Source hints do not establish runtime behavior.</p>")
        for hint in report["guidance"]:
            parts.append(f"<article><h3>{show(hint['rule_id'])} · Line {show(hint['line'])}</h3>"
                         f"<p>{show(hint['observation'] or 'Source parsing failed.')}</p>")
            if hint["suggestion"]:
                parts.append(f"<p>{show(hint['suggestion'])} Trial · {show(hint['trial'])}</p>")
            if hint.get("source"):
                parts.append(f"<small>File · {show(hint['source'])}</small>")
            parts.append("</article>")
    parts.append("<h2>Execution evidence</h2>")
    if not report["runs"]:
        parts.append("<p>Run evidence unavailable.</p>")
    for run in report["runs"]:
        parts.append(f"<article><h3>{show(run['ref'] or 'Audit')} · {show(run['outcome'])}</h3>")
        if "cleanup" in run:
            if run.get("transfer_verified") is not None:
                parts.append(f"<p>Transfer verified · {show(run['transfer_verified'])}</p>")
            parts.append(f"<p>Cleanup · {show(run['cleanup'])}</p>"
                         f"<small>Image · {show(run['image_id'])}<br>Digest · {show(run['digest'])}</small>")
        for step in run["stages"]:
            parts.append(f"<section><h3>{show(step['ref'])} · {show(step['outcome'])}</h3>"
                         f"<p>Status {show(step['status'])} · Exit {show(step['exit_code'])} · "
                         f"Seconds {show(step['duration_seconds'])} · Limit {show(step['timeout_seconds'])}</p>")
            if step["reason"]:
                parts.append(f"<p>{show(step['reason'])}</p>")
            for key in ("stdout", "stderr"):
                stream = step[key]
                if not stream or "error" in stream:
                    note = stream["error"] if stream else "Unavailable"
                    parts.append(f"<p>{key} · {show(note)}</p>")
                    continue
                parts.append(f"<small>{key} · {stream['bytes']} bytes · SHA-256 "
                             f"<code>{show(stream['sha256'])}</code></small><br>")
                if stream["capture_truncated"]:
                    parts.append("<p>Capture truncated. The hash covers only the retained prefix.</p>")
                if "preview" in stream:
                    parts.append(f"<pre>{show(stream['preview'])}</pre>")
                    if stream["truncated"]:
                        parts.append("<small>Preview truncated</small>")
            parts.append("</section>")
        parts.append("</article>")
    parts.append("<footer>ReproLab · Report v1 · Review for sensitive content before sharing.</footer></body></html>")
    return "\n".join(parts) + "\n"
