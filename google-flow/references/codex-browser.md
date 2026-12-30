# Codex 내장 브라우저 예시

현재 도구 설명과 지원 기능을 우선한다. 아래 예시는 해당 기능이 제공되는 경우에만 사용한다.

1. 현재 호스트의 브라우저 도구 설명을 따른다. Codex의 cua_repl에서는 처음에 `const browser = await cua.getBrowser({id:"iab"})` 한 단계로 선택한다. 이후 같은 연결을 재사용한다. 다른 호스트에서는 제공된 동등한 내장 브라우저 도구를 사용한다. 로컬 Python은 UI를 열지 않는다. `show` 또는 `reserve`가 돌려주는 browser.id는 기본 경로이며 로그인·연결 증거가 아니다.
2. `await cua.listTabs({browser:"iab"})`로 프로젝트를 찾는다. 같은 프로젝트 탭은 `await cua.getTab(tabId,{browser:"iab"})`로 재사용한다. 새 탭이 필요하면 `await cua.createBrowserTab("iab","https://flow.google.com/",{visible:true})`를 사용한다. 실제 탭 ID와 브라우저 핸들은 세션마다 다시 찾는다. 재개할 때는 큐에 지정된 프로젝트와 현재 계정을 대조한다. 소개 화면은 로그인 상태를 증명하지 않는다.
3. 인증이 필요하면 현재 도구의 수동 인계 기능으로 사용자가 해당 탭에서 직접 로그인하도록 한다. 기존 브라우저의 쿠키나 프로필을 옮기지 않는다. 내장 브라우저나 로그인, 파일 업로드, 다운로드가 지원되지 않으면 보류 사유를 알리고 가능한 로컬 작업을 계속한다. 새 창에서 중복 생성하지 않는다.
4. 현재 화면에서 보이는 버튼명과 역할로 대상을 유일하게 지정한다. 고정 좌표나 특정 UI 언어에 의존하지 않는다. 프롬프트를 입력한 후 모델, 첨부, 금액과 실제 문구를 다시 확인한다. 제출은 이후 동작으로 분리하고 아래 예약 절차를 지킨다.

### 파일 전송

호스트가 제공하는 파일 선택·다운로드 이벤트를 사용한다. Codex에서는 파일 업로드 문서를 먼저 읽고, 현재 화면에서 확인한 uploadControl과 downloadControl을 사용한다. 아래 두 동작은 생성 전과 완료 후 각각 별도로 실행한다. 프롬프트와 경로는 데이터로 전달하고 Windows 경로의 역슬래시가 손실되지 않게 JSON 문자열로 인코딩한다.

```js
const [chooser] = await Promise.all([
  tab.playwright.waitForEvent("filechooser", {timeout:10000}),
  uploadControl.click()
])
if (paths.length > 1 && !chooser.isMultiple()) throw Error("한 번에 한 파일씩 선택하세요")
await chooser.setFiles(paths)
await tab.getAXState()
```

`paths`는 show 결과의 refs, source, start_frame, end_frame 중 해당 슬롯에 올릴 자료의 절대 경로 배열이다. 실제 첨부가 확인되기 전에 제출하지 않는다. 브라우저와 로컬 작업 공간이 분리된 경우 호스트가 지원하는 파일 전달만 사용한다.

```js
const [download] = await Promise.all([
  tab.playwright.waitForEvent("download", {timeout:120000}),
  downloadControl.click()
])
const localFile = await download.path()
nodeRepl.write(localFile)
await tab.getAXState()
```

반환 경로가 로컬에서 읽히면 그 파일을 [브라우저 절차](browser.md)의 collect에 전달한다. 확장자 없는 임시 파일도 형식과 디코딩을 검증한다. 경로가 없으면 같은 결과의 다운로드 상태와 호스트의 저장 기능을 확인한다. 다운로드 폴더에서 최신 파일을 임의로 고르지 않는다. 탭을 닫기 전에 복사와 검증을 마친다.
