# AI Studio Playground 영상

대상은 [AI Studio Playground](https://aistudio.google.com/prompts/new_chat)의 Video → Gemini Omni 1.2 Flash다. 사용자가 요청한 영상 작업만 실행한다. 유료 API 키, Cloud 프로젝트 연결, 결제 설정, 크레딧 구매, 다른 계정으로의 전환은 하지 않는다. 화면에 이미 유료 키가 선택되어 있거나 키 상태를 확인할 수 없으면 실행을 보류한다. Python은 웹에 접속하지 않는다. 키 상태는 에이전트가 실제 화면에서 확인하고 CLI에 전달한다.

## 모드와 작업 폴더

`F`와 `W`는 SKILL.md에서 정한 스크립트와 작업 폴더다. [계획](projects.md)을 먼저 검토한 후 새 큐에서만 init을 실행한다. 프로젝트별로 큐 하나를 사용한다. 기존 큐는 `status`로 재개한다. 계정마다 `--profile`에 짧은 로컬 별칭을 정해 프로젝트 간에 동일하게 쓴다. 기본값은 `default`다. 이메일, 키, 세션, URL, 로그인 정보는 사용 기록에 넣지 않는다.

```sh
python3 "$F" -w "$W" init --mode studio --studio-browser safari --profile default
python3 "$F" -w "$W" status
python3 "$F" -w "$W" show "$ID"
```

- Studio만 요청하면 `studio`를 사용한다. 이미지 작업은 기존 파일을 import하고 검토한다. 유료 키가 필요하거나 일일 한도에 도달해도 Flow로 전환하지 않는다.
- 두 서비스 이용이 허용되면 `init --mode auto --limit "$LIMIT"`으로 영상을 Studio부터 진행한다. LIMIT은 사용자가 허용한 **Flow 크레딧** 한도다. 한도 기본값은 0이다. 일일 한도 거절이 확정됐을 때만 남은 예산 범위에서 Flow로 넘긴다. 이미지는 Flow 또는 기존 파일을 사용한다. Flow 전용은 `--mode flow`다.
- `status`의 `next_route`와 `show`의 `provider`를 재확인한다. `wait`이면 사유를 보고 보류한다. `flow`이면 [Flow 절차](browser.md)에 따라 견적·잔액·모델을 확인하고 별도로 예약한다. 요청된 모델·참조 조건이 다르면 바꾸지 않는다. Studio에서 진행 중인 요청을 Flow에서 중복 생성하지 않는다.

## 화면 확인과 제출

1. `browser.id`로 지정된 브라우저에서 사용자 계정과 사이트를 확인한다. Claude 기본값은 Chrome이다. Codex 기본값은 macOS에서 Safari, 그 외에는 Chrome이다. 호스트에 따라 `chrome`, `edge`, `iab`도 명시할 수 있다. Safari에서는 호스트의 앱 제어 기능으로 현재 AI Studio 탭과 접근성 트리를 확인한다. Chrome 등은 호스트의 지원 도구를 쓴다. 다른 대화의 초안이나 결과를 덮어쓰지 않는다. 재개 시에는 원래 대화에서 결과를 찾는다.
2. 공식 화면의 Video에서 Gemini Omni 1.2 Flash를 선택한다. `No API key selected` 표시를 확인한다. 키 선택창은 열지 않는다. 지원 기능과 서비스 제한을 지키고, 로그인이나 보안 확인이 필요하면 사용자에게 넘긴다. 브라우저 차단·접근 불가 시 우회하지 않는다.
3. 승인된 참조와 소스만 `Insert images, videos or files`로 전달한다. 시작·종료 프레임이나 원본 편집이 필요한 경우 해당 슬롯과 Video Task가 맞는지 확인한다. 지원되지 않는 편집을 새 영상 생성으로 바꾸지 않는다. 영상 길이와 해상도, 비율, 모델, 프롬프트, 첨부 썸네일, 계정 및 키 상태를 최신 화면에서 대조한다. `KEY_STATE`는 실제 표시를 읽어 넣는다. 현지화된 문구는 의미가 명백할 때만 `No API key selected`로 정규화한다. 숨겨진 키값이나 인증 정보를 읽거나 전달하지 않는다.

```sh
python3 "$F" -w "$W" studio-reserve "$ID" --key-state "$KEY_STATE" --seconds "$SECONDS_REQUESTED" --resolution "$RESOLUTION"
```

4. 예약이 성공하면 새 `ticket`을 `TICKET`으로 사용한다. 동일한 실행자가 직전에 화면을 다시 확인하고 유료 키 미선택, 과금 안내 없음, 새 입력 및 설정 일치가 모두 확인될 때만 Run을 **한 번** 누른다. 새 예약 없이 재시도하지 않는다. 시간 초과, 미확인 상태, 중복 탭에서는 다시 누르지 않는다.
5. 요청 수락을 확인하면 `submitted`, 재생 가능한 새 영상이 나타나면 다운로드에 앞서 `generated`를 기록한다. RECEIPT와 EVIDENCE는 화면 시각, 결과 길이 등 민감하지 않은 짧은 근거다. 영상은 해당 응답의 Download video로 내려받아 실제 파일명과 길이를 확인한다. Drive 내보내기와 외부 공유는 하지 않는다.

```sh
python3 "$F" -w "$W" submitted "$ID" "$TICKET" --receipt "$RECEIPT"
python3 "$F" -w "$W" generated "$ID" "$TICKET" --evidence "$EVIDENCE"
python3 "$F" -w "$W" collect "$ID" "$TICKET" "$FILE" --evidence "$EVIDENCE"
```

`generated`와 `collect`는 같은 요청으로 한 번만 집계된다. 다운로드만 실패하면 원래 응답에서 다시 다운로드한다. 중단 뒤 확인한 완성 파일은 같은 예약으로 바로 collect해도 된다. Studio 요청에는 `--charged`나 `settle`을 쓰지 않는다. 검토 및 조립은 [기존 절차](projects.md)를 따른다.

## 거절과 재개

- **일일 한도 초과가 명시되고 생성 결과가 없을 때만** `failed "$ID" "$TICKET" --outcome quota --evidence "$EVIDENCE"`로 기록한다. 해당 컷은 ready로 돌아간다. `status`에서 다음 경로를 확인한다. 화면에 정확한 초기화 시각이 있으면 `--reset-at`에 시간대 포함 ISO 8601을 쓴다. 해당 시각이 없으면 현지 날짜가 바뀐 다음 실행에서 화면의 이용 가능 여부를 재확인한다. 날짜 변경은 실제 할당량 복구의 증거가 아니다. 대기 중 자동으로 브라우저를 실행하지 않는다.
- 단기 속도 제한, 장애, 콘텐츠 거절, 유료 키 요구는 일일 한도로 집계하지 않는다. 확정 실패에는 `--outcome failed`, 미제출이 확인된 예약에는 `--outcome cancelled` 또는 `--outcome key-required`를 쓴다. 사용량이나 제출 여부가 불명확하면 예약을 보존한다. 재작업은 기존 `redo` 승인 범위를 지킨다.
- 화면에 **남은 영상 생성 횟수**가 명시될 때만 generated, collect, failed에 `--remaining N`을 추가한다. 토큰 수나 API 제한을 영상 횟수로 환산하지 않는다. 0회로 확인되면 한도 도달로 처리한다.

## 사용량 확인

```sh
python3 "$F" usage --profile default --days 30 --html
```

기본 기록은 Codex에서 `~/.codex/google-flow/studio-usage.json`, Claude에서 `~/.claude/google-flow/studio-usage.json`이다. `runtime`으로 실제 위치를 확인한다. 두 호스트에서 같은 계정의 기록을 공유하려면 양쪽에 같은 비공개 절대 폴더를 `GOOGLE_FLOW_DATA_DIR`로 지정한다. 개별 기록은 자동 병합되지 않는다. 요청 현지 날짜별 시도·성공·확인 중·실패, 모델·요청 길이·해상도, 다운로드한 실제 초, 첫 거절 시각과 그때까지의 관측 성공 수를 보고한다. 잔여 횟수는 표시된 관측 시점에만 유효하다. 성공 수는 공식 상한이 아니다. 다른 기기, 수동 작업, 시간대와 서비스의 초기화 기준에 따라 달라질 수 있다. 숫자를 알아내려고 임의로 영상을 추가 생성하지 않는다.

기존 큐에서 빠진 과거의 키 미연결 생성본만 `usage-import "$FILE" --at "$WHEN" --browser safari --seconds 3 --resolution 360p --key-state "$KEY_STATE"`로 소급 기록할 수 있다. WHEN은 제출 당시 UTC 오프셋이 있는 시각이다. 일반 import는 사용량과 무관하다. 프롬프트·경로·로그인 정보는 전역 기록에 넣지 않는다. 미디어 중복 확인용 파일 해시가 포함된다. 전역 기록과 생성 보고서는 로컬에 보관한다. 새 기록을 저장하면 기본 30일 보고서가 갱신된다. [Google의 구독과 API 과금 구분](https://aistudio.google.com/docs/google-ai-plans)을 참고한다.
