"""Package connected labs' seven public files as page data for the `institute` collection.
Reads only the files the connector's serve_public.py allows; never private/ or other files.
Usage: python copy_institute.py DEMO_DIR OUT.json   (DEMO_DIR holds labs.json and <lab>/public/)
Reads files on disk; it does not change or run the connector."""
import json, sys, os, re, datetime
SEVEN = ['copi', 'lab', 'claims', 'collaborators', 'tools', 'requests', 'broadcasts']
CAP = 30 * 1024  # the connector's own per-file limit
demo, out = sys.argv[1], sys.argv[2]
labs = json.load(open(os.path.join(demo, 'labs.json'), encoding='utf-8'))
today = datetime.date.today().isoformat()
data = {}
for order, entry in enumerate(labs):
    name = entry['name']
    folder = re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')   # "Alder Lab" -> alder-lab
    pub = os.path.join(demo, folder, 'public')
    files = {}
    for f in SEVEN:
        p = os.path.join(pub, f + '.md')
        if os.path.isfile(p):
            files[f] = open(p, encoding='utf-8', errors='replace').read()[:CAP]
    data[folder] = {'name': name, 'order': order, 'files': files, 'copied': today,
                    'source': 'lab-brain connector demo (made-up labs)'}
json.dump(data, open(out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print({k: sorted(v['files']) for k, v in data.items()})
