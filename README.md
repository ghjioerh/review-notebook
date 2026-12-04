# 복습 노트

받은 JLPT·토익스피킹 문제와 방송에서 배운 한자 단어를 직접 기록하고 복습하는 로컬 Django 앱입니다. 데이터를 SQLite 파일 하나에 저장합니다.

| 기록 | 저장할 수 있는 내용 |
| --- | --- |
| JLPT | 급수, 유형, 문제, 선택지, 내 답변, 정답, 해설, 청해 대본·한글 발음 |
| 토익스피킹 | 문제, 권장 답변 시간, 내 영어 답변, 문법·표현 교정, 예시 답변, 개선점 |
| 방송 한자 | 단어, 한글 발음, 한국어 뜻, 예문, 방송 이름 |

모든 기록에 학습 날짜, 출처 링크, 복습 메모를 붙일 수 있습니다. 목록은 검색어와 복습 상태로 거를 수 있습니다. 상세 화면에서는 정답과 해설 또는 단어 뜻을 필요할 때 펼쳐 보세요.

## 로컬에서 실행

Python 3.10 이상이 필요합니다. 아래 명령을 `manage.py`가 있는 폴더에서 실행하세요.

**Windows PowerShell**

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```

**macOS · Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py runserver
```

브라우저에서 [http://127.0.0.1:8000/](http://127.0.0.1:8000/)을 열고, 과목별 **기록 추가**를 선택하세요.

## 이어서 개발하기

| 위치 | 역할 |
| --- | --- |
| `study/models.py` | 과목별 필드와 복습 완료 시각 |
| `study/forms.py` | 입력 폼과 방송 한자 중복 검사 |
| `study/views.py` | 목록, 검색, 등록·수정·삭제, 복습 상태 변경 |
| `study/templates/study/` | Django 화면 템플릿 |
| `study/static/study/style.css` | 화면 스타일 |

모델을 수정한 뒤 `python manage.py makemigrations`와 `python manage.py migrate`를 실행하세요. 기본 DB는 `manage.py` 옆에 생성되는 `db.sqlite3`입니다. 백업할 때는 서버를 종료하고 이 파일을 복사하세요. `STUDY_DB_PATH` 환경 변수로 별도 SQLite 파일을 사용할 수 있습니다.

## 포트폴리오 시연

시연용 DB를 별도로 만들고 과목마다 가상의 예시를 한 건씩 넣어 보세요. 기록 추가, 검색, 정답 펼치기, 복습 완료까지 이어지는 흐름을 시연하기 좋습니다. 이 프로젝트 설정은 로컬 개발용입니다. 공개 호스팅을 추가할 때는 시연 데이터, 접속 권한, 운영 설정을 함께 준비하세요.
