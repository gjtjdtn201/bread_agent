"""기능 ID · 테스트 ID 검사의 공통 로직 (CLAUDE.md 「ID 규칙」).

`notes/FEATURE_MAP.md`의 기능 행과 테스트 파일의 주석(테스트 바로 위 `#` 줄)을 읽어,
형식 · 중복 · 매핑과 주석이 어긋나는 곳을 문장 목록으로 돌려준다.
`catalog/tests/test_2_ids.py` · `reservations/tests/test_3_ids.py`가 이 모듈을 쓴다.
테스트 칸이 빈 행(테스트 전 기능)은 건너뛴다.
"""

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAP_PATH = ROOT / "notes" / "FEATURE_MAP.md"
TEST_DIRS = [ROOT / "catalog" / "tests", ROOT / "reservations" / "tests"]

# 베이스라인 뒤 고치지 않는 문제 1 테스트: 주석에 ID가 없어도 어긋남으로 세지 않는다(매핑이 잇는다).
LEGACY_FILES = {"test_1_features.py", "test_1_problem.py"}

DOMAINS = ("CATALOG", "PRICING", "PICKUP", "COMMON")
TYPES = ("FUNC", "REG", "INT", "PERF")

FEATURE_ID = re.compile(rf"^F-({'|'.join(DOMAINS)})-(\d{{3}})$")
TEST_ID = re.compile(rf"^T-({'|'.join(DOMAINS)})-(\d{{3}})-({'|'.join(TYPES)})-(\d{{3}})$")
# 형식이 틀린 ID도 잡으려고 느슨하게 찾은 뒤 위의 엄격한 형식으로 걸러 낸다.
LOOSE_ID = re.compile(r"\b[FT]-[A-Z]+-[0-9A-Za-z-]+")
PAIR = re.compile(r"(T-[0-9A-Za-z-]+)\s*→\s*(\w+)")
EMPTY_CELLS = {"", "-", "—"}


class MapRow:
    def __init__(self, feature_id, name, tests, line):
        self.feature_id = feature_id
        self.name = name
        self.tests = tests  # [(테스트 ID, 테스트 이름)]
        self.raw_tests = ""
        self.line = line


def read_map(path=MAP_PATH):
    """매핑의 기능 행(첫 칸이 `F-`로 시작하는 표 행)을 읽는다."""
    rows = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if not cells or not cells[0].startswith("F-"):
            continue
        feature_id = cells[0]
        name = cells[1] if len(cells) > 1 else ""
        raw = cells[3] if len(cells) > 3 else ""
        row = MapRow(feature_id, name, PAIR.findall(raw), number)
        row.raw_tests = raw
        rows.append(row)
    return rows


def read_test_comments(tests_dir):
    """테스트 파일마다 `test_` 함수와 그 바로 위 주석 줄을 읽는다. [(파일 이름, 함수 이름, 주석)]"""
    found = []
    for path in sorted(Path(tests_dir).glob("test_*.py")):
        source = path.read_text(encoding="utf-8")
        lines = source.splitlines()
        for node in ast.walk(ast.parse(source)):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or not node.name.startswith("test_"):
                continue
            first = min([node.lineno] + [d.lineno for d in node.decorator_list])
            comment_lines = []
            index = first - 2  # 함수 첫 줄 바로 위(0부터 센 위치)
            while index >= 0 and lines[index].strip().startswith("#"):
                comment_lines.insert(0, lines[index].strip())
                index -= 1
            found.append((path.name, node.name, " ".join(comment_lines)))
    return found


def _all_test_names():
    names = set()
    for tests_dir in TEST_DIRS:
        names.update(name for _file, name, _comment in read_test_comments(tests_dir))
    return names


def check_format(rows):
    """ID 형식과, 테스트 ID가 자기 기능의 도메인 · 번호를 따르는지."""
    issues = []
    for row in rows:
        feature = FEATURE_ID.match(row.feature_id)
        if not feature:
            issues.append(f"{row.line}줄: 기능 ID 형식이 틀리다 → {row.feature_id} (F-{{DOMAIN}}-{{NNN}})")
        if row.raw_tests not in EMPTY_CELLS and not row.tests:
            issues.append(f"{row.line}줄: {row.feature_id}의 테스트 칸을 `테스트 ID → 이름`으로 읽지 못했다 → {row.raw_tests}")
        for test_id, _name in row.tests:
            test = TEST_ID.match(test_id)
            if not test:
                issues.append(f"{row.line}줄: 테스트 ID 형식이 틀리다 → {test_id} (T-{{DOMAIN}}-{{NNN}}-{{TYPE}}-{{NNN}})")
            elif feature and (test.group(1), test.group(2)) != (feature.group(1), feature.group(2)):
                issues.append(f"{row.line}줄: {test_id}의 도메인 · 기능 번호가 {row.feature_id}와 다르다")
    return issues


def check_duplicates(rows):
    """기능 ID · 테스트 ID가 저장소 안에서 하나씩인지, 테스트 이름이 두 ID에 걸치지 않는지."""
    issues = []
    seen_features = {}
    seen_tests = {}
    seen_names = {}
    for row in rows:
        if row.feature_id in seen_features:
            issues.append(f"{row.line}줄: 기능 ID가 중복된다 → {row.feature_id} ({seen_features[row.feature_id]}줄과 같다)")
        seen_features.setdefault(row.feature_id, row.line)
        for test_id, name in row.tests:
            if test_id in seen_tests:
                issues.append(f"{row.line}줄: 테스트 ID가 중복된다 → {test_id} ({seen_tests[test_id]}줄과 같다)")
            seen_tests.setdefault(test_id, row.line)
            if name in seen_names and seen_names[name] != test_id:
                issues.append(f"{row.line}줄: 테스트 {name}에 ID가 둘이다 → {seen_names[name]} · {test_id}")
            seen_names.setdefault(name, test_id)
    return issues


def check_map_vs_comments(rows, tests_dir):
    """매핑과 `tests_dir`의 테스트 주석이 어긋나는 곳. 테스트 칸이 빈 행은 건너뛴다."""
    issues = []
    by_test_id = {}  # 테스트 ID → (기능 ID, 이름)
    name_to_id = {}
    for row in rows:
        for test_id, name in row.tests:
            by_test_id.setdefault(test_id, (row.feature_id, name))
            name_to_id.setdefault(name, test_id)

    known_names = _all_test_names()
    for row in rows:
        for test_id, name in row.tests:
            if name not in known_names:
                issues.append(f"{row.line}줄: {test_id}의 테스트 {name}이(가) 테스트 파일에 없다")

    comments = read_test_comments(tests_dir)
    for file_name, func_name, comment in comments:
        ids = LOOSE_ID.findall(comment)
        if not ids:
            if func_name in name_to_id and file_name not in LEGACY_FILES:
                issues.append(f"{file_name}:{func_name}: 매핑에는 {name_to_id[func_name]}로 있는데 테스트 위 주석에 ID가 없다")
            continue
        for found in ids:
            if found.startswith("F-"):
                if not FEATURE_ID.match(found):
                    issues.append(f"{file_name}:{func_name}: 주석의 기능 ID 형식이 틀리다 → {found}")
                elif found not in {row.feature_id for row in rows}:
                    issues.append(f"{file_name}:{func_name}: 주석의 {found}이(가) 매핑에 없다")
            else:
                if not TEST_ID.match(found):
                    issues.append(f"{file_name}:{func_name}: 주석의 테스트 ID 형식이 틀리다 → {found}")
                elif found not in by_test_id:
                    issues.append(f"{file_name}:{func_name}: 주석의 {found}이(가) 매핑에 없다")
                elif by_test_id[found][1] != func_name:
                    issues.append(
                        f"{file_name}:{func_name}: 주석의 {found}은(는) 매핑에서 {by_test_id[found][1]}의 ID다"
                    )
                else:
                    expected_feature = by_test_id[found][0]
                    if expected_feature not in ids:
                        issues.append(f"{file_name}:{func_name}: 주석에 {found}의 기능 {expected_feature}이(가) 없다")
    return issues
