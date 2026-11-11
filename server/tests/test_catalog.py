from pathlib import Path

import signals.domain.checking as checking
from signals.domain.checking.catalog import GROUPS, ready_systems


def test_groups_and_only_fujimoto_runs():
    assert [group.key for group in GROUPS] == [
        "breakout",
        "chart",
        "structure",
        "scale",
        "quant",
        "wave",
        "macro",
    ]
    assert [system.name for system in ready_systems()] == ["후지모토 시게루"]
    names = [system.name for group in GROUPS for system in group.systems]
    assert names == [
        "래리 윌리엄스",
        "니콜라스 다바스",
        "리처드 돈치안",
        "리처드 데니스",
        "윌리엄 에크하르트",
        "마크 미너비니",
        "데이비드 라이언",
        "댄 쟁거",
        "스탠 와인스타인",
        "안드레아스 클레노우",
        "후지모토 시게루",
        "존 볼린저",
        "코테가와 타카시",
        "조지프 그랜빌",
        "제럴드 아펠",
        "웰스 와일더",
        "알렉산더 엘더",
        "호소다 고이치",
        "조지 레인",
        "래리 코너스",
        "린다 라쉬케",
        "마크 차이킨",
        "존 엘러스",
        "찰스 다우",
        "리처드 와이코프",
        "제시 리버모어",
        "하야시 테루타로",
        "다치바나 요시마사",
        "야마자키 타네지",
        "에드워드 소프",
        "클리프 애스니스",
        "메브 파버",
        "게리 안토나치",
        "페리 카우프만",
        "로버트 카버",
        "랠프 넬슨 엘리엇",
        "W. D. 갠",
        "톰 드마크",
        "J. M. 허스트",
        "마틴 츠바이크",
        "빅터 스페란데오",
    ]


def test_every_system_file_is_in_groups():
    """그룹 폴더에 파일만 만들고 GROUPS에 넣지 않으면 매일 검사에서 조용히 빠지므로 이를 잡아낸다."""
    root = Path(checking.__file__).parent

    on_disk = set()
    for folder in root.iterdir():
        if not folder.is_dir() or folder.name.startswith("__"):
            continue
        for file in folder.glob("*.py"):
            if file.name.startswith("__"):
                continue
            on_disk.add((folder.name, file.stem))

    registered = {(system.group, system.key) for group in GROUPS for system in group.systems}

    assert on_disk == registered
