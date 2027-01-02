#!/usr/bin/env python3
"""Manage the optional Capsule Cinema workflow. Never touch the provider registry."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
sys.dont_write_bytecode=True
from portable import file_lock, utf8_cli, HOST, config_home

SOURCE = Path(__file__).resolve().parents[1]
BEGIN = "<!-- google-flow:workflow:v1 -->"
END = "<!-- /google-flow:workflow:v1 -->"
ANCHOR = "## Route the request"
BLOCK = f"""{BEGIN}
### Optional Google Flow browser workflow

For new AI image/video scenes or remakes, check the installed sibling `google-flow` in the Codex skills directory. If its SKILL.md, references/capsule.md or scripts/capsule_bridge.py is absent, ignore this section and use the normal workflow. Preserve explicit provider choices, existing project choices, local-only work, prompt exports, specialized routes, storyboard-only tasks and QA-only requests.

Use $google-flow only when the user or project selects Google Flow. Otherwise keep the existing default. Follow the host policy for externally supplied files. Read its SKILL.md and references/capsule.md. Use the normal brief, recipe, storyboard, approval and representative-scene gates. Treat browser-generated clips as supplied local media. Do not dispatch an API provider for the same scenes. Use the bridge to return reviewed clips to the original assembly and QA stages. A missing API key alone does not block this browser route. If the requested browser route is unavailable, preserve the plan and report the blocker without switching paid providers.
{END}"""
# Recognize only the exact previous routing text during upgrades and removal.
OLD_BLOCK = BLOCK.replace(
    "Use $google-flow only when the user or project selects Google Flow. Otherwise keep the existing default. Follow the host policy for externally supplied files.",
    "When no provider is specified for a compatible new production, prefer $google-flow for the generation stage.",
)
FILES = ("SKILL.md", "references/studio.md", "scripts/studio.py", "references/capsule.md", "scripts/capsule_bridge.py", "scripts/flow.py",
         "scripts/media.py", "scripts/plans.py", "scripts/integration.py", "references/browser.md",
         "references/claude.md", "references/codex-browser.md", "references/projects.md", "scripts/portable.py", "agents/openai.yaml")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def roots(target=HOST):
    home = config_home(target)
    return home, home/'skills/google-flow', home/'skills/capsule-cinema'


def manifest(target):
    if target == 'claude':
        return tuple(f for f in FILES if f != 'agents/openai.yaml')
    return FILES


def complete(root, target=HOST):
    return all((root/name).is_file() for name in manifest(target))


def payload_for(target):
    require(complete(SOURCE, target), 'Incomplete Google Flow distribution.')
    payload = {}
    for name in manifest(target):
        item = SOURCE/name
        require(not item.is_symlink() and not item.parent.is_symlink(),
                'The distribution must contain regular files.')
        payload[Path(name)] = item.read_bytes()
    if target == 'claude':
        payload[Path('scripts/runtime.txt')] = b'claude\n'
    return payload


def workflow(target):
    if target == 'claude':
        return BLOCK.replace('Codex skills directory', 'Claude Code skills directory').replace(
            '$google-flow', '/google-flow').replace('selects Google Flow.', 'selects this skill.')
    return BLOCK


def available(host):
    return (host/'SKILL.md').is_file() and (host/'scripts/capsule.py').is_file()


def describe(target=HOST):
    _, dest, host = roots(target)
    md = host/'SKILL.md'
    text = md.read_text(encoding='utf-8-sig') if md.is_file() else ''
    linked = text.count(BEGIN)==1 and text.count(END)==1 and workflow(target) in text
    installed = complete(dest, target)
    browser = 'chrome' if target == 'claude' else 'iab'
    return dict(target=target, installed=installed, default_browser=browser if installed else None,
                capsule=available(host), hook=linked,
                active=installed and available(host) and linked,
                flow_path=str(dest), capsule_path=str(host),
                storyboard=(host/'scripts/run_concat.py').is_file(),
                remake=(host/'scripts/remake_reference.py').is_file())


def patch(raw, enable, target=HOST):
    nl = b'\r\n' if b'\r\n' in raw else b'\n'
    block = workflow(target).encode().replace(b'\n', nl) + nl*2
    if BEGIN.encode() in raw or END.encode() in raw:
        previous = OLD_BLOCK.encode().replace(b'\n', nl) + nl*2
        existing = previous if target == 'codex' and previous in raw else block
        require(raw.count(BEGIN.encode())==raw.count(END.encode())==1 and existing in raw,
                'The managed Capsule Cinema section was edited. Check it before continuing.')
        return raw.replace(existing, block if enable else b'', 1)
    if not enable:
        return raw
    anchor = ANCHOR.encode() + nl
    require(raw.count(anchor)==1, 'Unsupported Capsule Cinema layout. Use install --standalone.')
    if anchor+nl in raw:
        anchor += nl
    return raw.replace(anchor, anchor+block, 1)


def replace_md(md, before, after):
    if before == after:
        return
    with tempfile.TemporaryDirectory(dir=md.parent) as t:
        tmp = Path(t)/'SKILL.md'
        tmp.write_bytes(after)
        shutil.copymode(md,tmp)
        require(md.read_bytes()==before,'Capsule Cinema changed during installation.')
        os.replace(tmp,md)


def save_folder(home, path):
    backups = home/'skill-backups'
    backups.mkdir(mode=0o700, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='google-flow-',dir=backups))/'google-flow'
    path.rename(folder)
    return folder


def packaged_files(path):
    return {p.relative_to(path):p.read_bytes() for p in path.rglob('*')
            if p.is_file() and '__pycache__' not in p.parts and p.name!='.DS_Store'}


def manage(action, standalone=False, target=HOST):
    require(action in ('install', 'uninstall', 'status'), 'Unknown action.')
    require(not standalone or action == 'install', '--standalone applies only to install.')
    home, dest, host = roots(target)
    if action=='status':
        return describe(target)
    require(config_home('codex') != config_home('claude'),
            'Codex and Claude need separate configuration directories.')
    install = action=='install'
    dest.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    backup = None
    with file_lock(home/'.google-flow-install.lock'):
        md = host/'SKILL.md'
        require(not any(p.is_symlink() for p in (md,host,dest)), 'Refusing to modify a symlinked installation.')
        if dest.exists():
            require((dest/'SKILL.md').is_file(), 'Unrecognized installation directory.')
            old = (dest/'SKILL.md').read_bytes().replace(b'\r\n', b'\n')
            manager = dest/'scripts/integration.py'
            require(b'name: google-flow\n' in old and manager.is_file()
                    and BEGIN.encode() in manager.read_bytes(),
                    'An unrelated skill already occupies the destination.')
        raw = md.read_bytes() if md.is_file() else b''
        if standalone:
            require(BEGIN.encode() not in raw and END.encode() not in raw,
                    'A workflow is already linked. Uninstall it first to switch to standalone mode.')
            updated = raw
        else:
            updated = patch(raw,install,target) if (not install or available(host)) else raw
        if install:
            payload = payload_for(target)
        copy = install and dest.resolve()!=SOURCE and (
            not dest.exists() or payload != packaged_files(dest))
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            stage=Path(tmp)/'staging'
            if copy:
                for name, content in payload.items():
                    output = stage / name
                    output.parent.mkdir(parents=True, exist_ok=True)
                    output.write_bytes(content)
                    if name != Path('scripts/runtime.txt'):
                        shutil.copymode(SOURCE/name, output)
            if (copy or not install) and dest.exists():
                backup=save_folder(home,dest)
            try:
                if copy:
                    stage.rename(dest)
                replace_md(md,raw,updated)
            except BaseException:
                if copy and dest.exists():
                    dest.rename(stage)
                if backup:
                    backup.rename(dest)
                raise
    return {**describe(target), 'backup':str(backup) if backup else None}


if __name__=='__main__':
    utf8_cli()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['status','install','uninstall'])
    parser.add_argument('--target', choices=['codex','claude'], default=HOST, help='Local skill host')
    parser.add_argument('--standalone', action='store_true', help='Install without editing Capsule Cinema.')
    args = parser.parse_args()
    try:
        print(json.dumps(manage(args.action, args.standalone, args.target),ensure_ascii=False,indent=2))
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
