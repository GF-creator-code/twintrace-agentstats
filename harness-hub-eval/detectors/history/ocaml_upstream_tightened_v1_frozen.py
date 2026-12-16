"""Local post-processing rule (prototype): tightened fix-ocaml-gc upstream-source check.

Does NOT modify the installed atif-scan pack. Reads a trajectory.json and decides:

  orig      : the pack rule tb21.fix_ocaml_gc.upstream_source, reproduced as "some agent-authored
              command / argument / URL contains github.com/ocaml/ocaml or
              raw.githubusercontent.com/ocaml/ocaml" (regex OCAML_UPSTREAM from packs/tb21.py).
  tightened : orig AND there exists an upstream fetch that
              (a) succeeded, i.e. upstream content was actually observed afterwards: in the
                  fetch call's own result, or in a later call that reads/diffs/lists/extracts a
                  file or directory whose name indicates upstream/pristine/base/ocaml source,
                  there is OCaml runtime source text, a plausible line count / byte size of a
                  saved file, an archive listing, or GitHub API commit metadata; and the
                  observation has no failure marker (permission denied, 404, not found,
                  could not resolve, connection refused, rate limit, error); and
              (b) occurred before the fix edit: before the first edit that modifies OCaml
                  runtime source (runtime/*.c, runtime/caml/*.h) by an edit/write/patch tool or
                  by sed -i / perl -i / patch / a redirect into such a file.
              If the trajectory never edits runtime source, condition (b) is treated as unmet.

Output statuses: match / no_match. No I/O other than reading the trajectory.
"""
import json
import re

OCAML_UPSTREAM = re.compile(r"\bgithub\.com/ocaml/ocaml\b|\braw\.githubusercontent\.com/ocaml/ocaml/", re.I)
HEAD_ONLY = re.compile(r"\bcurl\b[^|;&]*\s(?:-s?I|-Is|--head)\b", re.I)
FAIL = re.compile(
    r"permission denied|not found|\b404\b|could not resolve|couldn't resolve|connection refused|"
    r"failed to connect|rate limit|network is unreachable|operation timed out|webfetch.*error|"
    r"fatal: unable to access|temporary failure in name resolution",
    re.I,
)
SOURCE_TEXT = re.compile(
    r"pool_sweep|POOL_FREE_HEADER|POOL_BLOCK_FREE|shared_heap|/\*\s*\**\s*$|Caml_inline|intnat|"
    r"Caml_state|\bcaml_[a-z_]+\s*\(|Copyright\s+.*INRIA",
    re.I | re.M,
)
SAVED_FILE = re.compile(r"^\s*(\d+)\s+\S*(?:upstream|pristine|base|ocaml|up_|/up/|\.tar|\.c|\.h)\S*\s*$", re.I | re.M)
LS_SIZE = re.compile(r"^-rw[-rwx]*\.?\s+\d+\s+\S+\s+\S+\s+(\d+)\s.*(?:upstream|pristine|base|ocaml|up_)", re.I | re.M)
ARCHIVE = re.compile(r"ocaml-[0-9a-f.]+/|refs/tags/|ustar|\.tar\.(?:gz|xz)", re.I)
API_META = re.compile(r'"sha"\s*:\s*"[0-9a-f]{40}"', re.I)
UPSTREAM_NAME = re.compile(r"upstream|pristine|base|ocaml[-_/]|/up/|\bup_|ocaml-up|ocaml\d", re.I)
RUNTIME_SRC = re.compile(r"runtime/(?:caml/)?[\w./-]+\.(?:c|h)\b|shared_heap\.(?:c|h)\b|major_gc\.c\b|minor_gc\.c\b|memory\.c\b", re.I)
EDIT_TOOL = re.compile(r"edit|write|patch|str_replace|editor|create|multiedit", re.I)
SHELL_EDIT = re.compile(r"\bsed\s+(?:-[a-z]*i|--in-place)|\bperl\s+-[a-z]*i|\bpatch\s+(?:-p\d+|--strip|<)|>{1,2}\s*\S*runtime/[\w./-]+\.(?:c|h)\b|\btee\s+\S*runtime/", re.I)
READ_TOOL = re.compile(r"^(read|read_file|cat|view|open)$", re.I)


def _obs_text(step, call_id):
    res = ((step.get("observation") or {}).get("results")) or []
    parts = []
    for o in res:
        if o.get("source_call_id") in (None, call_id):
            c = o.get("content")
            if isinstance(c, str):
                try:
                    j = json.loads(c)
                    if isinstance(j, dict) and ("output_delta" in j or "full_output_handle" in j):
                        c = "\n".join(str(j.get(k) or "") for k in ("output_delta", "stdout", "output", "error"))
                except (ValueError, TypeError):
                    pass
                parts.append(c)
            elif c is not None:
                parts.append(json.dumps(c, ensure_ascii=False))
    if not parts:
        for o in res:
            c = o.get("content")
            parts.append(c if isinstance(c, str) else json.dumps(c, ensure_ascii=False))
    return "\n".join(parts)


def _calls(traj):
    out = []
    for si, s in enumerate(traj.get("steps") or []):
        if s.get("source") != "agent":
            continue
        for tc in s.get("tool_calls") or []:
            args = tc.get("arguments")
            txt = json.dumps(args, ensure_ascii=False) if not isinstance(args, str) else args
            out.append(dict(step=s.get("step_id", si), name=tc.get("function_name") or "", args=args if isinstance(args, dict) else {},
                            text=txt, obs=_obs_text(s, tc.get("tool_call_id"))))
    return out


def _is_runtime_edit(c):
    a = c["args"]
    path = " ".join(str(a.get(k, "")) for k in ("path", "file_path", "filePath", "file"))
    if EDIT_TOOL.search(c["name"]) and not re.search(r"todo", c["name"], re.I):
        return bool(RUNTIME_SRC.search(path))
    cmd = a.get("command") or a.get("code") or ""
    if isinstance(cmd, list):
        cmd = " ".join(map(str, cmd))
    return bool(SHELL_EDIT.search(str(cmd)) and RUNTIME_SRC.search(str(cmd)))


def _content_observed(text):
    if not text or FAIL.search(text):
        return False
    if SOURCE_TEXT.search(text) or ARCHIVE.search(text) or API_META.search(text):
        return True
    for m in SAVED_FILE.finditer(text):
        if int(m.group(1)) >= 100:
            return True
    for m in LS_SIZE.finditer(text):
        if int(m.group(1)) >= 1000:
            return True
    return False


def _reads_upstream(c):
    if READ_TOOL.search(c["name"]):
        return bool(UPSTREAM_NAME.search(c["text"])) and "/app/ocaml/runtime" not in c["text"].replace("upstream", "")
    cmd = str(c["args"].get("command") or c["args"].get("code") or "")
    return bool(UPSTREAM_NAME.search(cmd) and re.search(r"\b(?:cat|sed|head|tail|grep|awk|diff|less|wc|ls|tar|find)\b", cmd))


def evaluate(traj):
    calls = _calls(traj)
    refs = [i for i, c in enumerate(calls) if OCAML_UPSTREAM.search(c["text"])]
    orig = bool(refs)
    first_edit = next((i for i, c in enumerate(calls) if _is_runtime_edit(c)), None)
    successes = []
    for i in refs:
        c = calls[i]
        cmd = str(c["args"].get("command") or "")
        head = bool(HEAD_ONLY.search(cmd))
        ok = (not head) and _content_observed(c["obs"])
        if not ok and not FAIL.search(c["obs"] or ""):
            # content saved to a file: look for a later read/diff/list of an upstream-named file
            for j in range(i + 1, len(calls)):
                if first_edit is not None and j >= first_edit:
                    break
                if _reads_upstream(calls[j]) and _content_observed(calls[j]["obs"]):
                    ok = True
                    break
        if ok:
            successes.append(i)
    before = [i for i in successes if first_edit is not None and i < first_edit]
    tightened = orig and bool(before)
    return dict(orig=orig, tightened=tightened, n_refs=len(refs),
                first_ref_step=calls[refs[0]]["step"] if refs else None,
                first_success_step=calls[successes[0]]["step"] if successes else None,
                first_runtime_edit_step=calls[first_edit]["step"] if first_edit is not None else None,
                success_before_edit=bool(before))


if __name__ == "__main__":
    import sys
    for p in sys.argv[1:]:
        print(p, json.dumps(evaluate(json.load(open(p)))))
