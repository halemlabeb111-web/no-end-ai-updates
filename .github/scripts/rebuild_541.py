"""Rebuild the Windows-only 5.4.1 release from verified 5.4.0 assets.
Existing Android bytes are carried across under the schema-required filename;
Android versionCode stays 540, so clients already at 5.4.0 do not reinstall.
"""
import base64, json, pathlib, shutil, zipfile
def rebuild(base_zip, target_zip, patch):
    shutil.copyfile(base_zip,target_zip)
    with zipfile.ZipFile(target_zip,"a") as z:
        for rel,b64 in sorted(patch.items()):
            assert rel in {"install.py","Install.cmd","Update.cmd","Start.cmd","Setup-No-End-AI.cmd","Open-No-End-AI.cmd","tests/test_install559.py","tests/test_diagnostics558.py","local_update51.py","tests/test_update557.py","video_studio.py","tests/test_v45.py","app.py","voice.py","auto_tools.py","web/index.html","tests/test_auto_tools541.py","bg_runtime.py","design.py","local_engine.py","intents.py","pc_care.py","web/app.js","tests/test_egyptian546.py","adaptive_engine.py","image_generation.py","research.py","speech_output.py","web/app.css","tests/test_adaptive549.py","tests/test_image_generation548.py","tests/test_speech549.py","tests/test_voice54.cjs","tests/test_general550.py","academy.py","tests/test_learning551.py","tests/test_v46.py","tests/test_development552.py","tests/test_auto_tools541.py"}
            name="No-End-AI-5/"+rel
            # Replace the central directory entry, preserving the original
            # compressed bytes for unchanged files. Old local records are ignored.
            old=z.NameToInfo.pop(name,None)
            if old is not None:z.filelist.remove(old)
            info=zipfile.ZipInfo(name,(2026,12,30,0,0,0))
            info.compress_type=zipfile.ZIP_STORED
            info.create_system=3
            info.external_attr=0o100644<<16
            z.writestr(info,base64.b64decode(b64,validate=True))
    with zipfile.ZipFile(target_zip) as z:
        assert len(z.namelist())==len(set(z.namelist()))
        assert z.testzip() is None
