# local_env_helper

오프라인에서 Python 실행 환경과 소스 파일의 import를 점검하는 도구입니다. Python 3.10 이상만 필요하며, 패키지 설치나 API 키가 필요하지 않습니다.

## 로컬 환경 보고서

```sh
python env_noticer.py
python env_noticer.py --output local-report.json
```

기본 동작은 터미널 출력뿐입니다. 보고서에는 운영체제 종류, Python 버전, Python 구현체만 들어갑니다. 환경변수의 이름과 값, 사용자 이름, 호스트 이름, 실행 인자, 로컬 경로, 전체 패키지 목록은 수집하거나 기록하지 않습니다. `--output`을 지정해도 기존 파일은 덮어쓰지 않습니다.

## 소스 import 점검

```sh
python env_helper.py example.py
python env_helper.py example.py --show-imports
```

지정한 로컬 `.py` 파일 하나만 읽고 실행하지 않습니다. 표준 라이브러리, 설치 패키지 메타데이터, 소스 파일과 같은 폴더에서 감지 가능한 절대 import를 확인합니다. 기본 출력에는 개수만 나오며, `--show-imports`를 직접 지정한 경우에만 감지하지 못한 모듈 이름이 터미널에 표시됩니다. 동적·상대 import나 패키지 버전 호환성은 판정하지 않으므로 결과는 참고용입니다.

## 개인정보 보호

Gemini 연동을 제거했습니다. 이 도구는 외부 API를 호출하지 않고, 소스 파일과 보고서를 전송하지 않습니다. 예전 버전에서 만든 보고서는 이 버전에서 읽지 않습니다. 기존 보고서에는 환경변수 값이 들어 있을 수 있으므로 공유하거나 커밋하지 마세요. 실제 키나 토큰이 외부로 전송됐다고 확인한 경우에는 해당 자격 증명을 폐기하고 재발급하세요. 보고서를 저장하려면 동기화나 공유가 되지 않는 로컬 폴더를 사용하세요.

## 테스트

```sh
python -m unittest discover -s tests -v
```
