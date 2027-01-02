"""Publish only pre-signed No End AI release files; never store signing keys here."""
import gzip, hashlib, json, os, pathlib, shutil, subprocess, tempfile, time, urllib.request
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
        if platform == 'android' and tuple(map(int,m['version'].split('.'))) >= (5,6,0):
            import zipfile
            from manifest_permission import permissions, PERMISSION
            with zipfile.ZipFile(p) as z:
                declared=permissions(z.read('AndroidManifest.xml'))
            assert PERMISSION in declared, 'Android startup regression: missing ACCESS_NETWORK_STATE'
            assert 'android.permission.INTERNET' in declared, 'Android startup regression: missing INTERNET'
            print('ANDROID PERMISSIONS VERIFIED: INTERNET and ACCESS_NETWORK_STATE')

def assemble(folder):
    raw = manifest.read_bytes()
    m = verify_manifest(raw)
    folder.mkdir(parents=True, exist_ok=True)
    if m["version"] == "5.6.4":
        import base64, zipfile
        from apply_delta import apply
        with tempfile.TemporaryDirectory() as td:
            prior = pathlib.Path(td)
            gh("release", "download", "v5.6.0", "--repo", repo, "--dir", str(prior))
            old_raw=(prior/"noend-update.json").read_bytes()
            old=verify_manifest(old_raw)
            assert old["version"]=="5.6.0"
            checked_assets(prior,old,old_raw)
            patches=root/"publish"/"v5.6.4"
            entries=json.loads(gzip.decompress(base64.b64decode((patches/"windows.json.gz.b64").read_text(),validate=True)))
            with zipfile.ZipFile(prior/old["windows"]["name"]) as src, zipfile.ZipFile(folder/m["windows"]["name"],"w",zipfile.ZIP_DEFLATED,compresslevel=6) as dst:
                for x in entries:
                    i=zipfile.ZipInfo(x["name"],tuple(x["date"]))
                    i.external_attr=x["mode"]; i.create_system=x["system"]; i.compress_type=zipfile.ZIP_DEFLATED
                    data=src.read(x["name"]) if x.get("base") else base64.b64decode(x["data"],validate=True)
                    dst.writestr(i,data,compresslevel=6)
            delta=base64.b64decode((patches/"android.bsdiff.b64").read_text(),validate=True)
            (folder/m["android"]["name"]).write_bytes(apply((prior/old["android"]["name"]).read_bytes(),delta))
        (folder/"noend-update.json").write_bytes(raw)
        checked_assets(folder,m,raw)
        return m,raw
    if m["version"] in ("5.4.1","5.4.2","5.4.3","5.4.4","5.4.5","5.4.6","5.4.7","5.4.9","5.5.0","5.5.1","5.5.2","5.5.3","5.5.4","5.5.5","5.5.6","5.5.7","5.5.8","5.5.9","5.6.0"):
        from rebuild_541 import rebuild
        with tempfile.TemporaryDirectory() as td:
            prior = pathlib.Path(td)
            gh("release", "download", "v5.4.0", "--repo", repo, "--dir", str(prior))
            old_raw=(prior/"noend-update.json").read_bytes()
            old_manifest=verify_manifest(old_raw)
            assert old_manifest["version"] == "5.4.0"
            checked_assets(prior,old_manifest,old_raw)
            if m["version"] not in ("5.4.3","5.4.4","5.4.5","5.4.6","5.4.7","5.4.9","5.5.0","5.5.1","5.5.2","5.5.3","5.5.4","5.5.5","5.5.6","5.5.7","5.5.8","5.5.9","5.6.0"):
                assert m["android"]["versionCode"] == old_manifest["android"]["versionCode"]
                assert m["android"]["sha256"] == old_manifest["android"]["sha256"]
            patch_id=m["version"].replace(".","")
            patch_path=root/"publish"/("v"+m["version"])/("patch-"+patch_id+".json")
            patch=json.loads(gzip.decompress(patch_path.with_suffix(".json.gz").read_bytes()) if m["version"] in ("5.4.9","5.5.0","5.5.1","5.5.2","5.5.3","5.5.4","5.5.5","5.5.6","5.5.7","5.5.8","5.5.9","5.6.0") else patch_path.read_bytes())
            rebuild(prior/old_manifest["windows"]["name"],folder/m["windows"]["name"],patch)
            if m["version"] in ("5.4.3","5.4.4","5.4.5","5.4.6","5.4.7","5.4.9","5.5.0","5.5.1","5.5.2","5.5.3","5.5.4","5.5.5","5.5.6","5.5.7","5.5.8","5.5.9","5.6.0"):
                from apply_delta import apply
                old=(prior/old_manifest["android"]["name"]).read_bytes()
                delta=(root/"publish"/("v"+m["version"] if m["version"] in ("5.4.5","5.4.6","5.4.7","5.4.9","5.5.0","5.5.1","5.5.2","5.5.3","5.5.4","5.5.5","5.5.6","5.5.7","5.5.8","5.5.9","5.6.0") else "v5.4.3")/"android.bsdiff").read_bytes()
                (folder/m["android"]["name"]).write_bytes(apply(old,delta))
            else:
                shutil.copyfile(prior/old_manifest["android"]["name"],folder/m["android"]["name"])
        (folder/"noend-update.json").write_bytes(raw)
        checked_assets(folder,m,raw)
        return m,raw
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
            gh('release','create',tag,'--repo',repo,'--draft','--target',os.environ['GITHUB_SHA'],'--title','No End AI '+m['version'],'--notes',('5.5.6: local content planner, optional Arabic speech and timed SRT for generated illustrated scenes, thumbnail, manual Claude free-web handoff; remote pairing and native video diffusion not implemented. No paid APIs.' if m['version']=='5.5.6' else '5.5.5: optional cached 4B local Ollama runtime with short keep-alive and bundled fallback, prompt-to-scene-video MP4 from generated stills, RustDesk installation status. No motion diffusion or remote pairing completed; no paid APIs.' if m['version']=='5.5.5' else '5.5.4: bounded short-answer mode, shorter prompts, response wait timer, camera motion for generated stills, mobile video encoding when supported, local device address book. Remote desktop not configured; no paid AI APIs.' if m['version']=='5.5.4' else '5.5.3: Egyptian spoken arithmetic and explicit in-app navigation; bounded mobile prompt context; command and local intelligence diagnostics. Windows unchanged except version. No paid APIs.' if m['version']=='5.5.3' else '5.5.2: 12 new computer science lessons; Egyptian question and contextual example handling; duplicate answer detection; model status refresh. Mobile image generation remains unavailable. No paid APIs.' if m['version']=='5.5.2' else '5.5.1: seven offline educational courses, 21 lessons, Egyptian spoken-number command parsing, percentage and descriptive statistics calculations, and cross-platform test corrections. No mobile image engine; no paid APIs.' if m['version']=='5.5.1' else '5.5.0: Android embedded UI rebuilt, Arabic speech diagnostics and offline arithmetic/units, Windows status resilience. Infinix X6812 upgrade verified; mobile image generation is not implemented. No paid APIs.' if m['version']=='5.5.0' else '5.4.9: verified local Windows image generation, Arabic speech synthesis and recognition round trip, print CMYK, background removal, and public encyclopedic research. Android retains repaired voice bridge and adds Arabic voice diagnostic; physical microphone and mobile image generation are not verified. No paid AI APIs.' if m['version']=='5.4.9' else '5.4.7: automatic native update request at idle, protected drafts and voice sessions, no-model voice commands, automatic model setup on detected Wi-Fi, and cached Windows runtime restoration. Original APK signer verified. Android may require user approval; physical mobile test outstanding. No paid services.' if m['version']=='5.4.7' else '5.4.6: Egyptian Arabic command routing, readable Windows health reports, explicit repair approval, accurate mobile background capability and original Android signing. 103 Windows tests plus simulated Android UI, voice and updater tests passed. Physical Android install and microphone not verified. No paid APIs.' if m['version']=='5.4.6' else 'Android 5.4.5: fix suppressed WebView confirmation, update installation button now invokes native Android installer, visible status messages and accessible in-app confirmations. Verified original signing certificate. Windows retains 5.4.4 runtime and background fixes; only version metadata changes. Android OS may require approval and real-device test remains open.' if m['version']=='5.4.5' else 'Windows 5.4.4: verified app-local Microsoft Visual C++ runtime compatibility; existing local model retained; background-removal and voice fixes. Android remains signed 5.4.3 (versionCode 543), so no redundant Android installation. No paid APIs.' if m['version']=='5.4.4' else '5.4.3: background-removal CPU compatibility and native crash isolation; Android versionCode 543 with the original signing certificate and Wi-Fi model preparation where supported. Windows chat engine compatibility remains unresolved on the tested home PC. Android installation requires system confirmation; physical-device tests remain open. No paid APIs.' if m['version']=='5.4.3' else 'Windows 5.4.2: tested local speech decode on Windows (English WebM and Arabic WAV); includes automatic missing tools and model setup. Android remains 5.4.0 (versionCode 540). No paid APIs. Arabic playback uses an installed Arabic system voice.' if m['version']=='5.4.2' else 'Windows 5.4.1: automatic missing tools, compatible local speech runtime, crash isolation and idle model setup. Android binary is unchanged 5.4.0 (versionCode 540); already-updated Android devices will not reinstall. Arabic text-to-speech requires an installed Arabic voice. No subscription or API key.' if m['version']=='5.4.1' else 'Signed independent Windows and Android update. Voice conversation and stability improvements.'))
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
