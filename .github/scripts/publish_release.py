"""Publish only pre-signed No End AI release files; never store signing keys here."""
import hashlib, json, os, pathlib, shutil, subprocess, tempfile, time, urllib.request
from verify_release import verify_manifest, version
root = pathlib.Path(__file__).resolve().parents[2]
manifest = root / 'publish-request.json'
repo = os.environ.get('GITHUB_REPOSITORY', 'halemlabeb111-web/no-end-ai-updates')

def checked_assets(folder, m, raw):
    assert (folder / 'noend-update.json').read_bytes() == raw, 'Manifest differs'
    for platform in ('android', 'windows'):
        a = m[platform]
        p = folder / a['name']
        assert p.stat().st_size == a['size'], 'Size mismatch'
        assert hashlib.sha256(p.read_bytes()).hexdigest() == a['sha256'], 'Checksum mismatch: ' + p.name

def assemble(folder):
    raw = manifest.read_bytes()
    m = verify_manifest(raw)
    folder.mkdir(parents=True, exist_ok=True)
    for platform in ('android', 'windows'):
        dest = folder / m[platform]['name']
        chunks = sorted((root / 'publish' / ('v' + m['version']) / platform).glob('[0-9][0-9][0-9]'))
        assert chunks and [p.name for p in chunks] == [f'{i:03}' for i in range(len(chunks))], 'Missing parts'
        with dest.open('wb') as out:
            for p in chunks:
                with p.open('rb') as src:
                    shutil.copyfileobj(src, out)
    (folder / 'noend-update.json').write_bytes(raw)
    checked_assets(folder, m, raw)
    return m, raw

def gh(*args, check=True):
    return subprocess.run(['gh', *args], check=check, capture_output=True, text=True)

def release_view(tag=None):
    args = ['release','view']
    if tag: args.append(tag)
    args += ['--repo', repo, '--json', 'tagName,isDraft,isPrerelease']
    r = gh(*args, check=False)
    if r.returncode: return None
    return json.loads(r.stdout)

def publish():
    with tempfile.TemporaryDirectory() as td:
        out = pathlib.Path(td)/'out'
        m, raw = assemble(out)
        tag = 'v' + m['version']
        current = release_view()
        if current is None: raise RuntimeError('Could not verify current latest release')
        if version(current['tagName'].removeprefix('v')) > version(m['version']):
            raise ValueError('Refusing to publish an older version as latest')
        assets = [out/m[k]['name'] for k in ('android','windows')] + [out/'noend-update.json']
        existing = release_view(tag)
        if existing is None:
            gh('release','create',tag,'--repo',repo,'--draft','--target',os.environ['GITHUB_SHA'],'--title','No End AI '+m['version'],'--notes','Signed independent Windows and Android update. Voice conversation and stability improvements.')
            existing = release_view(tag)
        if existing is None: raise RuntimeError('Could not confirm draft creation')
        if existing['isDraft']:
            gh('release','upload',tag,'--repo',repo,'--clobber',*[str(p) for p in assets])
            check = pathlib.Path(td)/'draft'
            gh('release','download',tag,'--repo',repo,'--dir',str(check))
            checked_assets(check,m,raw)
            print('Draft assets downloaded and verified',flush=True)
            gh('release','edit',tag,'--repo',repo,'--draft=false','--latest')
        elif existing['isPrerelease']:
            raise ValueError('Refusing to overwrite existing prerelease')
        latest = release_view()
        if latest is None or latest['tagName'] != tag or latest['isDraft'] or latest['isPrerelease']:
            raise RuntimeError('Release did not become latest')
        # Exercise exact public URLs used by clients, without GH_TOKEN.
        base = f'https://github.com/{repo}/releases/'
        check = pathlib.Path(td)/'public'
        check.mkdir()
        for p in assets:
            url = base + ('latest/download/noend-update.json' if p.name=='noend-update.json' else 'download/'+tag+'/'+p.name)
            for attempt in range(5):
                try:
                    req = urllib.request.Request(url,headers={'User-Agent':'NoEndAI-Update/5'})
                    with urllib.request.urlopen(req,timeout=60) as response, (check/p.name).open('wb') as dst:
                        shutil.copyfileobj(response,dst)
                    break
                except Exception:
                    if attempt==4: raise
                    time.sleep(5)
        checked_assets(check,m,raw)
        print(f'PUBLIC VERIFIED: {tag}; manifest signature and both installers match',flush=True)

if __name__=='__main__':
    publish()
