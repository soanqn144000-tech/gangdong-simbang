# -*- coding: utf-8 -*-
"""심방봇 허용 명단 만들기 — 교회 텔레그램 방 인원의 사용자 번호를 뽑아 명단 파일에 쓴다.

뇌(아델) 프로젝트 폴더에서 돌린다 — 부장님 텔레그램 세션과 동기화 잠금을 같이 쓴다.
    venv\\Scripts\\python.exe C:\\simbang\\simbang_allow.py
명단은 공개 저장소에 올리지 않는다(개인정보). 비밀 폴더에만 쓴다.
"""
import os, sys, asyncio
from pathlib import Path

sys.path.insert(0, os.getcwd())
from scripts import telegram_sync as tg          # noqa: E402  (뇌 프로젝트 폴더에서 실행)

OUT = Path(os.environ.get("ALLOW_FILE", r"C:\Users\USER\simbang_secret\allowed_ids.txt"))
MIN_IDS = 50                                     # 이보다 적으면 뭔가 잘못 — 옛 명단을 지킨다

# 교회 방으로 치는 낱말 / 성도 아닌 분이 섞일 수 있는 방은 뺀다
KEEP = ("강동", "내무부", "네생물", "청년회", "부녀회", "장년회", "자문회", "교역자",
        "총무", "구역장", "사명자", "서무", "부과장")
DROP = ("인교섬", "수료식", "오픈하우스", "MVP", "박람회", "기도부스", "추억", "수강",
        "센터", "전도대상", "새신자 교육생")


def pick(title: str) -> bool:
    return any(k in title for k in KEEP) and not any(d in title for d in DROP)


async def run():
    from telethon import TelegramClient
    api_id, api_hash = tg._credentials()
    # 동기화가 같은 세션 파일을 열고 있으면 database is locked 로 멈춘다 → 임시 사본으로 연다
    import shutil, tempfile
    tmp = Path(tempfile.mkdtemp()) / "simbang_allow"
    shutil.copy2(str(tg.SESSION_PATH) + ".session", str(tmp) + ".session")
    client = TelegramClient(str(tmp), api_id, api_hash)
    await client.start()
    ids, used, skipped = set(), [], []
    try:
        me = await client.get_me()
        ids.add(me.id)
        async for d in client.iter_dialogs():
            if not d.is_group or not pick(d.name or ""):
                continue
            try:
                async for u in client.iter_participants(d.entity):
                    if not u.bot:
                        ids.add(u.id)
                used.append(d.name)
            except Exception as e:               # noqa: BLE001 — 인원 못 보는 방은 건너뜀
                skipped.append(f"{d.name} ({type(e).__name__})")
    finally:
        await client.disconnect()
    return ids, used, skipped


def main():
    if not tg.acquire_lock("simbang_allow", wait=600):
        sys.exit("동기화 잠금을 못 얻음 — 다음에 다시")
    try:
        ids, used, skipped = asyncio.run(run())
    finally:
        tg.release_lock()
    print(f"방 {len(used)}개 · 사람 {len(ids)}명 · 못 읽은 방 {len(skipped)}개")
    for s in skipped:
        print("  건너뜀:", s)
    if len(ids) < MIN_IDS:
        sys.exit(f"사람이 {len(ids)}명뿐 — 옛 명단을 그대로 둔다")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text("\n".join(str(i) for i in sorted(ids)) + "\n", encoding="utf-8")
    os.replace(tmp, OUT)
    print("명단 저장:", OUT)


if __name__ == "__main__":
    main()
