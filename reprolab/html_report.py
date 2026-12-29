"""Offline HTML view of the report model."""

from html import escape


HEAD = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>ReproLab | Execution report</title>
<style>
*{box-sizing:border-box}
body{margin:auto;padding:clamp(12px,4vw,48px);max-width:1080px;background:#f3f6f8;
color:#172d42;font:16px/1.55 system-ui,sans-serif;overflow-wrap:anywhere}
header{background:#102b45;color:white;padding:clamp(16px,4vw,36px);border-radius:16px;
border-top:5px solid #35c2ab}
header b{font-size:.8rem;letter-spacing:.14em;color:#94f3df}
h1,h2,h3,p{margin:.4rem 0}h1{font-size:clamp(1.6rem,4vw,2.4rem);line-height:1.2}
h2{margin:2rem 0 .75rem;letter-spacing:-.025em}h3{color:#075b60;font-size:1.1rem}
nav{display:flex;gap:1.25rem;flex-wrap:wrap;margin:1rem 0}a{color:#075b60;font-weight:650}
article,.table{background:white;border:1px solid #d4dfe6;border-radius:12px;margin:.8rem 0}
article{padding:1rem 1.25rem;break-inside:avoid}
small,footer{color:#476179}code,pre{font:13px/1.5 ui-monospace,monospace;white-space:pre-wrap}
pre{background:#edf3f7;padding:.8rem}section{border-top:1px solid #cedbe3;margin-top:1rem}
.table{overflow:auto}table{border-collapse:collapse;width:100%;text-align:left;font-size:.92rem}
th,td{padding:.85rem;vertical-align:top;border-bottom:1px solid #e3ebee}
thead{background:#e4edf2}tbody tr:last-child>*{border:0}table small{display:block;margin-top:.3rem}
span{display:inline-block;padding:.15rem .6rem;border-radius:6px;background:#e8edf2;
color:#394d62;font-size:.84rem;font-weight:650}
.match{color:#075344;background:#d6f5eb}.review{color:#89380f;background:#fff0d7}
footer{padding:1.2rem 0}
@media(max-width:680px){table{min-width:600px}article{padding:.75rem}}
@media print{body,header,header b{color:black;background:white}nav{display:none}
.table{overflow:visible}table{min-width:0;font-size:9pt}th,td{padding:.35rem}}
</style></head><body>"""


def show(value):
    return escape(str(value)) if value is not None else "Unavailable"


def trial_table(trials: list[dict]) -> str:
    labels = {
        "as_expected": ("match", "As expected"),
        "review_needed": ("review", "Unexpected · review"),
        "not_evaluated": ("", "Not evaluated"),
        "unspecified": ("", "No prediction"),
    }
    if not trials:
        return "<p>No trial results recorded.</p>"
    rows = ['<div class="table" role="region" aria-label="Trial outcomes" tabindex="0">'
            '<table><thead><tr><th>Trial</th><th>Predicted</th><th>Observed</th>'
            '<th>Assessment</th></tr></thead><tbody>']
    for trial in trials:
        style, label = labels.get(trial.get("assessment"), ("", "No assessment"))
        predicted = show(trial["expected"]) if trial.get("expected") else "—"
        changed = ", ".join(map(show, trial["changed_fields"]))
        notes = ""
        if changed:
            notes += f"<small>Changed · {changed}</small>"
        if trial["reason"]:
            notes += f"<small>{show(trial['reason'])}</small>"
        rows.append(f'<tr><th scope="row">{show(trial["id"])}'
                    f'<small>{show(trial["ref"])} · {show(trial["factor"])}</small></th>'
                    f'<td>{predicted}</td><td><strong>{show(trial["finding"])}</strong>{notes}</td>'
                    f'<td><span class="{style}">{label}</span></td></tr>')
    return "".join(rows) + "</tbody></table></div>"


def render(report: dict) -> str:
    parts = [HEAD, "<header><b>REPROLAB &nbsp; / &nbsp; EXECUTION REPORT</b>",
             f"<h1>{show(report['source_kind']).title()} · {show(report['outcome'])}</h1>",
             f"<p>Recorded runs · {len(report['runs'])} &nbsp; Diagnostics · {len(report['diagnostics'])}</p>",
             f"Record SHA-256 <code>{show(report['source_sha256'])}</code></header>",
             '<nav aria-label="Report sections">']
    if report["source_kind"] == "experiment":
        parts.append('<a href="#trials">Trials</a>')
    parts.append('<a href="#findings">Findings</a><a href="#evidence">Evidence</a></nav>')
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
        parts.append('<h2 id="trials">Trial outcomes</h2>')
        parts.append("<p>Completion describes the experiment. A trial can fail as predicted. "
                     "A dash means no prediction was recorded.</p>")
        parts.append(trial_table(report["trials"]))
    parts.append('<h2 id="findings">Runtime findings</h2>')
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
    parts.append('<h2 id="evidence">Execution evidence</h2>')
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
