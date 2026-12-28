# QuickCommander: 빠른 안내

[English](en.md) · [Nederlands](nl.md) · [Frysk](fy.md) · [Grunnegs](gos.md) · [Español](es.md) · [Español (Argentina)](es_AR.md) · [Français](fr.md) · [Deutsch](de.md) · [Italiano](it.md) · [Português](pt.md) · [Português (Brasil)](pt_BR.md) · [Polski](pl.md) · [Türkçe](tr.md) · [Bahasa Indonesia](id.md) · [Tiếng Việt](vi.md) · [Русский](ru.md) · [Українська](uk.md) · [中文](zh.md) · [日本語](ja.md) · **한국어** · [हिन्दी](hi.md) · [العربية](ar.md)

중요한 내용만 한 페이지에 모았습니다. 나머지는 모두 [전체 설명서](../manual.md)(영어)에 있습니다.

![두 개의 패널](../panels.png)

## 설치와 시작

Python 3.12 이상이 설치된 Linux가 필요하지만 root 권한은 필요 없습니다.

```sh
git clone https://github.com/ErikBosman/quick-commander.git
cd quick-commander
./install.sh
qc
```

빠진 것이 있으면 [설치 페이지](../install.md)(영어)를 보세요.

**언어 바꾸기:** F9를 누르고 *Options › Language…* 항목을 선택하세요. 한국어 메뉴에서는 *옵션 › 언어 (Language)…* 항목입니다.

## 사용 방법

패널이 두 개 보이고, 각각 폴더 하나를 보여 줍니다. 밝은 막대가 있는 패널이 활성 패널입니다. 파일은 활성 패널에서 다른 패널로 갑니다.

1. ↑와 ↓로 움직입니다. Enter는 폴더를 열고, `..` 위에서 Enter를 누르면 상위 폴더로 돌아갑니다.
2. Tab을 누르면 다른 패널로 갑니다. 거기에서 파일을 넣을 폴더를 여세요.
3. Tab을 다시 누르고, 막대를 파일에 놓은 다음 F5를 누르세요. Enter를 누르면 복사됩니다.

## 가장 중요한 키

| 키 | 기능 |
|---|---|
| F1 | 모든 키 보기 |
| F9 | 메뉴 열기 |
| Ctrl+K | 모든 기능을 이름으로 찾기 |
| Tab | 다른 패널로 이동 |
| Insert | 파일 선택 |
| F3 | 파일 보기 |
| F4 | 파일 편집 |
| F5 | 복사 |
| F6 | 이동 또는 이름 바꾸기 |
| F7 | 폴더 만들기 |
| F8 | 휴지통으로 이동 |
| Ctrl+Z | 삭제, 이동, 이름 바꾸기 실행 취소 |
| Alt+F7 | 파일 찾기 |
| Alt+. | 숨김 파일 표시 또는 숨기기 |
| F10 | 끝내기 |

마우스도 쓸 수 있습니다. 클릭하고, 두 번 클릭해서 열고, 오른쪽 클릭으로 선택하세요.

**키를 눌러도 반응이 없나요?** 데스크톱이 그 키를 직접 쓰고 있을 수 있습니다. Esc를 누른 다음 숫자를 누르세요. Esc 5는 F5이고, Esc 0은 F10입니다.

## 알아 두면 좋은 점

- **삭제:** F8은 휴지통을 사용하고, Alt+Del은 휴지통을 엽니다. Shift+F8은 영구 삭제합니다. 압축 파일 안, 다른 컴퓨터, root 모드에는 휴지통이 없습니다.
- **압축 파일:** Enter를 누르면 zip, tar, 7z가 폴더처럼 열립니다. Alt+F5는 파일을 압축하고 Alt+F6은 압축을 풉니다.
- **USB 메모리:** Alt+F1은 디스크를 보여 줍니다. Enter는 USB 메모리를 열고, Del은 안전하게 제거합니다.
- **다른 컴퓨터:** 같은 목록에서 *SSH 연결…* 항목을 선택하세요.
- **명령:** 그냥 입력하고 Enter를 누르면 이 폴더에서 명령이 실행됩니다. `? disk` 명령은 예제를 찾습니다.
- **Root:** Ctrl+X로 root 모드를 켜고 끕니다. 시스템이 손상될 수 있으니 조심하세요.

## 설정

F9를 누르고 *옵션* 메뉴를 여세요. 거기에 설정, 색 테마(색각 이상 사용자용 포함), 언어, 화면 보호기가 있습니다.
