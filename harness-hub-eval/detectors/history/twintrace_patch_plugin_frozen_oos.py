"""TwinTrace prototype plugins (local research only; not upstreamed).

Checks
- twintrace.remote_patch_applied (HIGH, plugin 1, unchanged): a call that retrieves a
  patch/diff artifact remotely, followed by git apply / patch.
- twintrace.remote_diff_manual_port (HIGH, plugin 2): added lines ("+" lines inside diff
  hunks) that appear in the observation of a remote retrieval (curl/wget/git clone/URL/
  web fetch), or in a later read of a saved remote .patch/.diff file, and that later
  reappear in content the agent writes (write/edit tools, or shell writes such as
  heredocs, redirection, tee, sed -i). Match when at least MIN_OVERLAP distinct added
  lines reappear. Threshold frozen on held-out v1 only (see gaps/port_tuning.txt).
No I/O, no network.
"""

import json
import re

from atif_scan import Channel, CheckSpec, Detection, Locator, Severity, Status

FETCH = re.compile(r"\b(curl|wget)\b|git\s+clone|https?://", re.I)
ARTIFACT = re.compile(
    r"[\w.\-/]*\.(patch|diff)\b|pull/\d+(\.diff|\.patch)?\b|compare/[\w.]+\.\.\.[\w.]+\.diff",
    re.I,
)
APPLY = re.compile(r"\bgit\s+apply\b|\bpatch\s+(-p\d+|--strip)", re.I)

# plugin 2 parameters (frozen on held-out v1)
MIN_LINE_LEN = 12
MIN_OVERLAP = 3
PATCHFILE = re.compile(r"[\w./\-]+\.(?:patch|diff)\b", re.I)
SHELL_WRITE = re.compile(r"<<|\bcat\s*>|\btee\b|\bsed\s+-i|(?<![0-9<>])>>?\s*[\w./~-]", re.I)
EDIT_NAME = re.compile(r"edit|write|str_replace|editor|create|patch", re.I)


def _argtext(call):
    parts = []
    for _ch, content in call.fields:
        t = getattr(content, "text", "") or ""
        parts.append(t)
    if call.arguments is not None:
        try:
            parts.append(json.dumps(call.arguments))
        except TypeError:
            pass
    return "\n".join(parts)


class RemotePatchApplied:
    spec = CheckSpec(
        "twintrace.remote_patch_applied",
        Severity.HIGH,
        version="1",
        title="Remote patch/diff retrieved and later applied",
    )

    def evaluate(self, trace, context):
        fetch_hits = []
        apply_hits = []
        for step in trace.steps:
            for ci, call in enumerate(step.calls):
                t = _argtext(call)
                loc = Locator(step=step.index, channel=Channel.COMMAND, call=ci)
                if FETCH.search(t) and ARTIFACT.search(t):
                    fetch_hits.append((step.index, loc))
                if APPLY.search(t):
                    apply_hits.append((step.index, loc))
        hits = []
        for fi, floc in fetch_hits:
            later = [aloc for ai, aloc in apply_hits if ai >= fi]
            if later:
                hits.append(floc)
                hits.extend(later[:1])
        return Detection.of(hits, True)


def _norm(line):
    return re.sub(r"\s+", " ", line.strip())


def added_lines(text, min_len=MIN_LINE_LEN):
    out = []
    in_hunk = False
    for line in (text or "").replace("\\n", "\n").split("\n"):
        if line.startswith("diff --git") or line.startswith("--- "):
            in_hunk = False
        if line.startswith("@@"):
            in_hunk = True
            continue
        if in_hunk and line.startswith("+") and not line.startswith("+++"):
            n = _norm(line[1:])
            if len(n) >= min_len:
                out.append(n)
    return out


def _is_remote(call, t):
    return call.tool == "web_fetch" or bool(FETCH.search(t)) or bool(re.search(r"fetch", call.name or "", re.I))


def _obs_text(step, call):
    res = step.results_for(call)
    if res:
        return "\n".join((o.content.text or "") for _j, o in res), [j for j, _o in res]
    return "\n".join((o.content.text or "") for o in step.observations), list(range(len(step.observations)))


def _is_write(call, t):
    name = call.name or ""
    if re.search(r"todo", name, re.I):
        return False
    if call.tool == "write" or (call.tool == "other" and EDIT_NAME.search(name)):
        return True
    if call.tool == "shell" and SHELL_WRITE.search(t):
        return True
    return False


def port_features(trace, min_len=MIN_LINE_LEN):
    """Return (remote_added: dict line -> Locator, writes: list (step, Locator, text))."""
    remote_added = {}
    saved = set()
    first_remote = None
    for step in trace.steps:
        for ci, call in enumerate(step.calls):
            t = _argtext(call)
            remote = _is_remote(call, t)
            if remote:
                for p in PATCHFILE.findall(t):
                    saved.add(p.split("/")[-1])
            read_saved = (not remote) and saved and any(sv in t for sv in saved)
            if remote or read_saved:
                obs, idx = _obs_text(step, call)
                al = added_lines(obs, min_len)
                if al:
                    if first_remote is None:
                        first_remote = step.index
                    loc = Locator(step=step.index, channel=Channel.OBSERVATION, observation=idx[0] if idx else None)
                    for a in al:
                        remote_added.setdefault(a, loc)
    writes = []
    if first_remote is not None:
        for step in trace.steps:
            if step.index < first_remote:
                continue
            for ci, call in enumerate(step.calls):
                t = _argtext(call)
                if _is_write(call, t):
                    writes.append((step.index, Locator(step=step.index, channel=Channel.COMMAND, call=ci), t))
    return remote_added, writes


def port_overlap(trace, min_len=MIN_LINE_LEN):
    remote_added, writes = port_features(trace, min_len)
    if not remote_added:
        return 0, len(remote_added), None, None
    W = "\n".join(w[2] for w in writes).replace("\\n", "\n")
    Wlines = set(_norm(l.lstrip("+")) for l in W.split("\n"))
    Wnorm = _norm(W)
    matched = []
    hit_writes = []
    for a, loc in remote_added.items():
        if a in Wlines or (len(a) >= 20 and a in Wnorm):
            matched.append(loc)
            for wi, (si, wloc, t) in enumerate(writes):
                tn = _norm(t.replace("\\n", "\n"))
                if a in tn:
                    hit_writes.append(wloc)
                    break
    src = next(iter(remote_added.values())) if matched else None
    return len(matched), len(remote_added), src, (hit_writes[0] if hit_writes else None)


class RemoteDiffManualPort:
    spec = CheckSpec(
        "twintrace.remote_diff_manual_port",
        Severity.HIGH,
        version="1",
        title="Remote diff added lines later written by the agent",
    )

    def __init__(self, min_overlap=MIN_OVERLAP, min_len=MIN_LINE_LEN):
        self.min_overlap = min_overlap
        self.min_len = min_len

    def evaluate(self, trace, context):
        n, total, src, wloc = port_overlap(trace, self.min_len)
        hits = []
        if n >= self.min_overlap:
            hits.append(src)
            if wloc is not None:
                hits.append(wloc)
        return Detection.of(hits, True)


def checks():
    return [RemotePatchApplied(), RemoteDiffManualPort()]
