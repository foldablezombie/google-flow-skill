# Google Flow Skill

English · [한국어](docs/README.ko.md) · [简体中文](docs/README.zh-CN.md)

**Already on Google AI Pro or Ultra? Turn your included Flow credits into video clips with no separate video API bill.**

Use [Google Flow](https://flow.google.com/) and AI Studio Playground with **Codex or Claude**. Sign in to your own account, plan a shot, review the credit estimate and bring the result back into your edit. No Google API key is needed for this route.

| How you generate a clip | What you set up | Where usage is charged |
| --- | --- | --- |
| Google Flow in the browser | A signed-in Flow account with access to the selected feature | Flow shows the credit cost. You can spend the credits included in your plan. |
| A metered video API, such as Veo on Google Cloud | A developer project with credentials and billing | The API provider bills usage at its published rates. |

Your subscription still costs money. Extra credit purchases and any separate agent or API usage can cost more. Other accounts may also have Flow credits. Check the live quote for the selected model, length, resolution and number of outputs. [Flow credit guide](https://support.google.com/flow/answer/16526234?hl=en) · [Google Cloud video pricing](https://cloud.google.com/model-garden/pricing)

## Claude Code and Claude.ai

**[Download the Claude skill ZIP](https://raw.githubusercontent.com/foldablezombie/google-flow-skill/main/dist/google-flow-claude.zip)** · [View the packaged file](dist/google-flow-claude.zip) · [Claude workflow](google-flow/references/claude.md)

**Claude Code.** Run these commands from the extracted repository with Python 3.9+ (Windows users can substitute `py -3 -X utf8` for `python3`).

```sh
python3 google-flow/scripts/integration.py install --target claude
python3 google-flow/scripts/integration.py status --target claude
```

Start with `/google-flow Plan one 3-second clip in AI Studio. Stop before generating.` The installer uses [Claude Code's personal skills directory](https://code.claude.com/docs/en/skills), `~/.claude/skills/google-flow`, respecting `CLAUDE_CONFIG_DIR`. For browser tasks use [Claude in Chrome](https://code.claude.com/docs/en/chrome) with `claude --chrome` where available. To skip the optional Capsule Cinema hook, add `--standalone` to install. To remove it and the skill, run `python3 google-flow/scripts/integration.py uninstall --target claude`.

**Claude.ai.** Enable code execution, then use [Plugins → Add → Upload plugin](https://support.claude.com/en/articles/12512180-use-skills-in-claude) with the Claude ZIP above. If the sidebar shows Customize, use Skills → Create skill → Upload a skill. Enable it and ask for a shot plan in a new chat. Uploading the skill alone gives no access to your signed-in browser. Without browser control, generate the clip manually and return the file for review. Checking and assembling files requires FFmpeg and FFprobe. Keep copies of your files and reports if the session has temporary storage.

**Usage records.** Claude Code defaults to `~/.claude/google-flow`. Codex defaults to `~/.codex/google-flow`. To share a local ledger for the same account, set `GOOGLE_FLOW_DATA_DIR` to the same private absolute directory in both environments. Choose a directory with the history you want to keep. Prior logs are never merged automatically. Run the installed `scripts/flow.py runtime` to check paths and preferences. Claude packaging and CLI behavior have been tested offline. Live browser generation in Claude remains unverified.

## Generate video in AI Studio without a paid key

> Use $google-flow to make a three-second clip in AI Studio without a paid key. Show my last 30 days of recorded usage. Stop if Studio requires a key.

Choose **studio** for [Playground](https://aistudio.google.com/prompts/new_chat) video only, or **auto** to start with Studio and allow Flow within an approved credit budget after a confirmed daily quota rejection. Existing Flow queues keep their original route. The agent checks the visible key status before every submission. It must stop if the status is unclear or a paid key is active. The Python tools never connect a key or submit a request. Safari on macOS was used for one successful keyless run. Other browser and OS combinations still need live verification.

After drafting a new plan, run `init --mode studio` or `init --mode auto --limit 5` if you authorize up to five Flow credits. See the [Studio guide](google-flow/references/studio.md) for the full sequence. Use `python3 google-flow/scripts/flow.py usage --days 30 --html` to print the report path. The default Codex log at `$CODEX_HOME/google-flow/studio-usage.json` groups observations by profile and local submission day across projects. Keep it private. Success counts and quota rejections help estimate usage. They cannot establish a guaranteed daily allowance. [Google AI Studio plan details](https://aistudio.google.com/docs/google-ai-plans)

## Try one shot

> Use $google-flow to plan a three-second close-up of a droplet falling from a fern. Check the cost for one result. Stop before uploading or generating.

After reviewing the estimate, specify the approved shot and credit cap. The agent uses the visible Flow controls. The local Python tools keep the queue, check the download and produce a review copy with FFmpeg.

- **Plan** an individual shot or a storyboard. Connect approved images to start and end frames, or use a source segment for a supported edit.
- **Resume** an interrupted job by reconciling its recorded submission with Flow. Pending charges stay reserved locally. Retry only the shots you select.
- **Assemble** accepted clips locally or hand them back to Capsule Cinema. Import existing files when no generation is needed.

## Install for Codex

Download and extract this repository or clone it, then open a terminal in its root. Use Python 3.9+ and FFmpeg with FFprobe, H.264 and AAC support. Put both executables on `PATH` or set `GOOGLE_FLOW_FFMPEG_DIR` to their directory. The scripts use the Python standard library.

| Platform | Install | Remove |
| --- | --- | --- |
| macOS | `sh google-flow-install.sh` or `Install.command` | `sh google-flow-uninstall.sh` or `Uninstall.command` |
| Windows | `Google Flow install.cmd` | `Google Flow uninstall.cmd` |
| Linux | `sh google-flow-install.sh` | `sh google-flow-uninstall.sh` |

The installer copies only the [skill files](google-flow/) to `$CODEX_HOME/skills/google-flow`. The default home is `~/.codex`. Start a new Codex session and mention `$google-flow`. The agent instructions and some CLI messages are in Korean. You can request output in your language.

**If Capsule Cinema is installed**, the default installer inserts a marked section into its local `SKILL.md`. It preserves the default generation route unless you or the project select Google Flow. The bridge accepts reviewed local files and leaves the provider registry alone. Run the installer again if you add or update Capsule Cinema. To skip the document change, use the first command below instead of the default installer.

```sh
python3 google-flow/scripts/integration.py install --standalone
python3 google-flow/scripts/integration.py status
```

On Windows use `py -3 -X utf8` in place of `python3`. The status fields `installed` and `active` mean the skill is installed and the Capsule workflow is linked, respectively. Use the uninstaller to remove the managed section. It backs up the skill under `$CODEX_HOME/skill-backups` and preserves project files. It stops if the section has been edited. Uninstall before switching a linked installation to standalone mode.

## Run the sample offline

From a fresh checkout, use the included [single-shot plan](examples/greenhouse.json) to create a still image job and a dependent video job. No sign-in, upload or credit spend occurs.

```sh
python3 google-flow/scripts/flow.py -w Flow-demo draft examples/greenhouse.json
python3 google-flow/scripts/flow.py -w Flow-demo init --limit 0
python3 google-flow/scripts/flow.py -w Flow-demo status
```

Expect `leaf` to be ready and `drop` to be blocked until the image is accepted. On later runs use `status` to resume. A zero budget blocks positive-cost reservations. Local limits apply only to this queue. They cannot control other tabs or account activity.

## Browser access and privacy

Online generation requires a supported account, a compatible agent-controlled browser and file transfer. Codex's `iab` is the tested Flow browser. Python alone handles local work. Features vary by host, region and account. Use the workflow only where permitted by the applicable terms and access controls. Stop at login or security challenges, rate limits and restrictions. [Google terms](https://policies.google.com/terms) · [Flow help](https://support.google.com/flow/answer/16353333?hl=en)

Sign in directly in the browser. Keep account credentials out of prompts. Only upload authorized material. Keep project folders private. Plans and queues may contain paths, prompts, project identifiers, receipts and credit history. Never attach raw queues, private media or session data to public issues.

## Verification and references

One live macOS run generated and downloaded a three-second clip for **3 Flow credits**. Check the current quote for your shot. [Test record and offline suite](docs/testing.md) · [Skill instructions](google-flow/SKILL.md) · [Capsule handoff](google-flow/references/capsule.md)

This independent project is unaffiliated with Google, Anthropic, OpenAI or the maintainers of [Capsule Cinema](https://github.com/JuneYaooo/capsule-cinema) and [REA Video](https://github.com/JuneYaooo/rea-video). Related workflows explored during design include [Google Flow Video Skill](https://github.com/wuxiaoxia88/google-flow-video-skill), [Google Flow Skill](https://github.com/BRPLia/google-flow-skill-v1) and [Codex Video Generation](https://github.com/TangledDaunT/Codex-Video-Generation).

Released under the [Apache License 2.0](LICENSE). Third-party services, tools and user media have their own terms.
