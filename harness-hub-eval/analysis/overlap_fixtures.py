import json, glob
src=open('/workspace/harness-hub-survey/gaps/overlap.py').read()
exec(src.split('res=[]\nfor r in rows')[0])
for f in sorted(glob.glob('/workspace/harness-hub-survey/fixtures/*/*/trajectory.json')):
    print(f.split('fixtures/')[1], analyze(json.load(open(f))))
