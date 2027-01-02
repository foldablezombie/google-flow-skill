# What has been verified

[English](../README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md)

## Live browser run

One macOS session in the original development workflow used the Codex in-app browser, generated one video in Flow, downloaded the result and checked that it decoded locally. The generation used 3 Flow credits. A fresh quote is required for each new job.

| Video | Audio | Running time | Frames |
| --- | --- | --- | --- |
| H.264, 640 × 360 | AAC | 3 seconds of video | 72 at 24 fps |

The public package contains no recording, account data, request receipt or project URL. This run covered one shot. Browser sign-in and downloads on Windows and Linux, other hosts, multi-shot generation and source-video editing still need live verification.

## AI Studio Playground

A separate Safari session on macOS produced a three-second 640 × 360, 24 fps H.264 video with AAC audio using Gemini Omni 1.2 Flash. The UI showed no API key selected before and after the run. This observation preceded the local ledger. The new tests simulate browser outcomes, interrupted downloads, quota rejections and budgeted fallback. No live quota was exhausted. The exact daily video count remains unknown.

## Claude packaging

Build the [upload ZIP](../dist/google-flow-claude.zip) from the repository root with `python3 tools/package_claude.py`. A deterministic archive includes the allowlisted skill files and license. The offline suite checks the archive against a fresh build and exercises both hosts in temporary directories. It checks independent removal, keyless routing, quota fallback, optional shared usage logs and the Chrome preference. A separate offline exercise imported and verified a synthetic clip with no browser access. Claude Code and Claude.ai have not been tested against a signed-in live browser.

## Reproduce the offline checks

From the repository root, with Python 3.9+, FFmpeg and FFprobe available, run the suite below. On Windows replace `python3` with `py -3 -X utf8`.

```sh
python3 -B -m unittest discover -s tests -v
```

The tests use temporary directories, a mock Capsule layout and synthetic frames and audio. They cover installation, removal, customizations, Windows line endings and locking, scene dependencies, conflicting reservations, charge reconciliation, retry decisions, download validation, timeline assembly and storyboard/remake handoffs. They never sign in or submit a job. The [GitHub Actions workflow](../.github/workflows/offline.yml) sets up native runners for all three platforms. Check the workflow results for the revision you use.

## Optional manual check

1. Use a fresh private project. Ask the agent to plan one short shot without uploading or submitting.
2. Check eligibility, the exact account, model, output count, quote and budget. If a browser action is blocked, stop and record the limitation.
3. Only after authorizing the spend, submit the shot once. If interrupted, check its existing status before any retry.
4. Download the matching result. Check playback, duration, frames and sound. Reconcile the charge with Flow activity. Leave uncertain costs reserved.
5. For a public report share only the platform, observed behavior and non-identifying media properties. Keep original files and logs private.
