# Google Flow Skill

[English](../README.md) · 한국어 · [简体中文](README.zh-CN.md)

**Google AI Pro나 Ultra를 이미 구독 중이라면, 구독에 포함된 Flow 크레딧으로 별도 영상 생성 API 요금 없이 영상을 만들 수 있습니다.**

Codex 또는 Claude에 연결된 브라우저에서 [Google Flow 웹](https://flow.google.com/)에 로그인하면 됩니다. Google API 키를 발급할 필요가 없습니다. 한 컷의 비용을 확인하고, 완성된 영상을 내려받아 기존 편집에 이어 붙일 수 있습니다.

| 생성 방식 | 준비할 것 | 비용이 발생하는 곳 |
| --- | --- | --- |
| 이 스킬로 Flow 웹 이용 | 해당 기능을 사용할 수 있는 Google 계정 | 화면에 표시된 Flow 크레딧을 사용합니다. 구독에 포함된 잔여분으로 충당할 수 있습니다. |
| Google Cloud의 Veo 같은 종량제 영상 API 이용 | 개발자 프로젝트, 인증 정보, 결제 설정 | API 사용량에 따라 별도 요금이 발생합니다. |

구독료는 그대로이며 추가 크레딧 구매, 별도 API 호출, 에이전트 이용에는 비용이 들 수 있습니다. 다른 요금제에서도 크레딧이 제공될 수 있습니다. 모델, 길이, 해상도, 결과 수에 따라 달라지는 비용은 생성 직전에 확인하세요. [Google Flow 크레딧 안내](https://support.google.com/flow/answer/16526234?hl=ko) · [Google Cloud 영상 요금](https://cloud.google.com/model-garden/pricing?hl=ko)

## Claude Code와 Claude.ai

**[Claude 스킬 ZIP 다운로드](https://raw.githubusercontent.com/foldablezombie/google-flow-skill/main/dist/google-flow-claude.zip)** · [패키지 보기](../dist/google-flow-claude.zip) · [Claude 작업 절차](../google-flow/references/claude.md)

**Claude Code**에서는 저장소를 풀고 최상위 폴더에서 실행하세요. Python 3.9 이상이 필요합니다. Windows에서는 `python3`를 `py -3 -X utf8`로 바꿀 수 있습니다.

```sh
python3 google-flow/scripts/integration.py install --target claude
python3 google-flow/scripts/integration.py status --target claude
```

[개인 스킬 경로](https://code.claude.com/docs/en/skills)인 `~/.claude/skills/google-flow`에 설치합니다. `CLAUDE_CONFIG_DIR`도 지원합니다. `/google-flow AI Studio로 3초짜리 한 컷을 기획하고 생성 전 멈춰 줘`로 시작하세요. 온라인 작업에는 지원되는 환경에서 [Claude in Chrome](https://code.claude.com/docs/en/chrome)을 연결하고 `claude --chrome`으로 시작하세요. Capsule Cinema 연동을 건너뛰려면 설치 명령에 `--standalone`을 추가합니다. 제거 명령은 `python3 google-flow/scripts/integration.py uninstall --target claude`입니다.

**Claude.ai**에서는 코드 실행을 활성화하고 [Plugins → Add → Upload plugin](https://support.claude.com/en/articles/12512180-use-skills-in-claude)에서 위 Claude 전용 ZIP을 업로드하세요. Customize 메뉴가 보이면 Skills → Create skill → Upload a skill을 사용하세요. 스킬을 켜고 새 대화에서 자연어로 요청하면 됩니다. 브라우저 연결이 없으면 프롬프트를 받아 직접 생성한 영상을 올려 검토할 수 있습니다. 파일 검증과 조립에는 FFmpeg와 FFprobe가 필요합니다. 세션 저장소가 임시라면 영상과 보고서를 별도로 보관하세요.

**사용량 기록**은 Claude Code에서 `~/.claude/google-flow`, Codex에서 `~/.codex/google-flow`에 따로 저장합니다. 두 도구에서 같은 계정을 쓴다면 양쪽의 `GOOGLE_FLOW_DATA_DIR`을 같은 비공개 절대 경로로 지정해 기록을 공유할 수 있습니다. 기존 기록은 자동 병합되지 않습니다. 설치한 `scripts/flow.py runtime`으로 실제 경로를 확인할 수 있습니다. Claude용 패키지와 스크립트는 오프라인에서 검증했으며 Claude 브라우저에서의 실제 생성은 아직 확인하지 않았습니다.

## 유료 API 키 없이 AI Studio 사용하기

> $google-flow로 AI Studio에서 유료 키 없이 영상 한 컷을 만들고 최근 30일 사용량을 보여 줘. 키를 요구하면 멈춰 줘.

새 계획을 등록할 때 Studio 전용은 `init --mode studio`를 사용합니다. 일일 한도 도달 후 Flow에 최대 5크레딧을 쓰도록 승인했다면 `init --mode auto --limit 5`를 사용합니다. 기존 Flow 큐는 그대로 유지됩니다. macOS Safari에서 키를 연결하지 않고 영상 한 컷을 만들었습니다. 다른 환경은 추가 확인이 필요합니다. 에이전트가 실제 화면의 키 상태를 확인하며 유료 키가 연결돼 있거나 상태가 불분명하면 멈춥니다. 로컬 Python은 요청을 전송하지 않습니다.

`python3 google-flow/scripts/flow.py usage --days 30 --html`로 일별 보고서 경로를 확인합니다. Codex의 기본 프로젝트 기록이 `$CODEX_HOME/google-flow/studio-usage.json`에 계정 별칭과 제출 현지 날짜에 따라 저장됩니다. 개인 기록은 공개하지 마세요. 한도에 도달했을 때까지의 성공 수와 공식 일일 한도는 다를 수 있습니다. [Studio 사용 절차](../google-flow/references/studio.md) · [구독 안내](https://aistudio.google.com/docs/google-ai-plans)

## 첫 장면 만들기

> $google-flow로 고사리 잎 끝의 물방울이 떨어지는 3초짜리 영상 한 컷을 기획해 줘. 결과 한 개에 필요한 크레딧을 확인하고, 업로드나 생성 전에 멈춰 줘.

견적을 보고 진행할 컷과 사용할 크레딧 한도를 알려 주세요. 장면별 참조 이미지, 시작·종료 프레임, 원본 영상의 편집 구간을 계획할 수 있습니다. 중단되면 기록과 화면을 대조한 뒤 이어서 작업합니다. 수정할 컷만 다시 만들고, 검토한 영상은 로컬에서 조립하거나 Capsule Cinema에 전달할 수 있습니다.

## Codex 설치와 제거

저장소를 내려받아 압축을 풀고 최상위 폴더에서 실행합니다. Python 3.9 이상이 필요합니다. 미디어 검증과 조립에는 H.264와 AAC를 지원하는 FFmpeg, FFprobe를 준비합니다. 두 파일의 폴더를 `PATH`에 추가하거나 `GOOGLE_FLOW_FFMPEG_DIR`로 지정하세요.

| 운영체제 | 설치 | 제거 |
| --- | --- | --- |
| macOS | `Install.command` 또는 `sh google-flow-install.sh` | `Uninstall.command` 또는 `sh google-flow-uninstall.sh` |
| Windows | `Google Flow install.cmd` | `Google Flow uninstall.cmd` |
| Linux | `sh google-flow-install.sh` | `sh google-flow-uninstall.sh` |

기본 설치 위치는 `~/.codex/skills/google-flow`입니다. `CODEX_HOME`을 설정했다면 해당 폴더 아래에 설치됩니다. 설치 후 새 Codex 대화에서 `$google-flow`를 호출하세요.

**Capsule Cinema가 설치되어 있으면** 설치 프로그램이 로컬 `SKILL.md`에 연동 안내를 자동으로 추가합니다. 사용자나 프로젝트가 Google Flow를 선택할 때만 작동합니다. 원래 기본 생성 방식과 제공자 등록 정보는 유지됩니다. Capsule Cinema를 나중에 설치하거나 업데이트했다면 설치 프로그램을 다시 실행하세요.

연동 안내 없이 설치하려면 일반 설치 대신 첫 줄을 실행합니다. 두 번째 줄은 상태 확인용입니다. Windows에서는 `python3`를 `py -3 -X utf8`로 바꾸세요.

```sh
python3 google-flow/scripts/integration.py install --standalone
python3 google-flow/scripts/integration.py status
```

`installed`는 스킬 설치 여부이고 `active`는 Capsule Cinema 연동 여부입니다. 제거 프로그램은 연동 안내를 지우고 스킬을 `$CODEX_HOME/skill-backups`에 백업합니다. 프로젝트는 보존됩니다. 연동 구간을 직접 수정했다면 제거가 중단됩니다. 이미 연동했다면 제거한 후 독립 모드로 다시 설치하세요.

## 크레딧을 쓰지 않고 확인하기

```sh
python3 google-flow/scripts/flow.py -w Flow-demo draft examples/greenhouse.json
python3 google-flow/scripts/flow.py -w Flow-demo init --limit 0
python3 google-flow/scripts/flow.py -w Flow-demo status
```

새 폴더에서 실행하면 잎 이미지 `leaf`가 준비되고 영상 `drop`은 이미지 승인 전까지 대기합니다. 로그인이나 업로드는 없습니다. 다시 확인할 때는 마지막 줄만 실행하세요. 한도는 해당 작업 폴더의 예약에만 적용됩니다. 다른 탭이나 계정 전체의 사용량은 통제하지 않습니다.

macOS의 Codex 내장 브라우저에서 영상 한 컷을 생성하고 내려받아 검증했습니다. 3초, 640×360, 24fps 영상에 3크레딧이 들었습니다. 이 수치는 당시 한 건의 관측값입니다. Windows와 Linux에서의 실제 웹 생성은 아직 확인하지 않았습니다. [검증 기록과 테스트 방법](testing.md)

## 사용 전 확인

온라인 생성에는 로그인과 파일 전송을 지원하는 브라우저와 사용 가능한 Flow 계정이 필요합니다. [Google 약관](https://policies.google.com/terms?hl=ko)과 [Flow 안내](https://support.google.com/flow/answer/16353333?hl=ko)를 지키고 접근 제한이나 보안 확인이 나타나면 중단하세요. 로그인은 직접 하고 허가된 자료만 업로드하세요. 작업 폴더에는 경로, 프롬프트, 프로젝트 식별자와 크레딧 기록이 남으므로 공개하지 마세요.

독립적으로 개발한 비공식 프로젝트입니다. [Apache-2.0 라이선스](../LICENSE) · [Capsule Cinema 연동](../google-flow/references/capsule.md) · [작업 예시](../examples/greenhouse.json)
