"""검수한 영상을 TikTok Studio에서 예약한다."""
import json
import os
import re
import sys
from datetime import date, datetime
from pathlib import Path

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from marketing.main import load_env
from marketing.upload_schedule import KOREA_TIME

ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = ROOT / "fasion" / "output"
RESULT_DIR = ROOT / "fasion" / "test" / "results" / "tiktok"
PROFILE_DIR = ROOT / "fasion" / "test" / ".tiktok_browser_profiles"
UPLOAD_URL = "https://www.tiktok.com/tiktokstudio/upload?from=creator_center&tab=video"
COUNTRY = "vn"  # 틱톡 계정에 맞게 vn, kr, en 중 하나를 지정합니다.


def save_log(log, log_file):
    log_file.parent.mkdir(parents=True, exist_ok=True)
    temporary = log_file.with_suffix(".tmp")
    temporary.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(log_file)


def videos(country):
    try:
        start = date.fromisoformat(os.environ.get("YOUTUBE_START_DATE", "").strip())
        end = date.fromisoformat(os.environ.get("YOUTUBE_END_DATE", "").strip())
    except ValueError as exc:
        raise ValueError("YOUTUBE_START_DATE와 YOUTUBE_END_DATE를 YYYY-MM-DD 형식으로 설정하세요") from exc
    if end < start:
        raise ValueError("종료 날짜는 시작 날짜보다 빠를 수 없습니다")
    source = OUTPUT_DIR / country
    for day in sorted(source.iterdir()) if source.is_dir() else []:
        try:
            day_value = date.fromisoformat(day.name)
        except ValueError:
            continue
        if not day.is_dir() or not start <= day_value <= end:
            continue
        for slot in sorted(day.iterdir()):
            if not slot.is_dir() or not re.fullmatch(r"[0-9]{4}", slot.name):
                continue
            try:
                scheduled = datetime.strptime(day.name + slot.name, "%Y-%m-%d%H%M").replace(tzinfo=KOREA_TIME)
            except ValueError:
                continue
            for folder in [slot, *(p for p in sorted(slot.iterdir()) if p.is_dir())]:
                if folder.name.startswith("08_재생성_백업_"):
                    continue
                video = folder / "07_final.mp4"
                if not video.is_file():
                    video = folder / "final.mp4"
                if not video.is_file() or not video.stat().st_size:
                    continue
                metadata = folder / "03_metadata.json"
                if not metadata.is_file():
                    metadata = folder / "metadata.json"
                data = json.loads(metadata.read_text(encoding="utf-8-sig"))
                if data.get("country", "kr") != country:
                    raise ValueError(f"영상 폴더의 언어와 메타데이터가 다릅니다: {folder}")
                yield video, scheduled, data


def caption_for(video, data):
    title, description, tags = data.get("youtube_title"), data.get("description"), data.get("tags")
    if not isinstance(title, str) or not title.strip() or not isinstance(description, str) or not isinstance(tags, list) or any(not isinstance(tag, str) for tag in tags):
        raise ValueError(f"제목이나 태그가 올바르지 않습니다: {video}")
    hashtags = []
    for tag in tags:
        name = "".join(c for c in tag.strip().lstrip("#") if c.isalnum() or c == "_")
        if name and "#" + name not in hashtags:
            hashtags.append("#" + name)
    caption = title.strip() + ("\n\n" + description.strip() if description.strip() else "") + ("\n\n" + " ".join(hashtags) if hashtags else "")
    if len(caption) > 4000:
        raise ValueError(f"틱톡 설명이 4000자를 초과합니다: {video}")
    return caption


def open_upload(page):
    page.goto(UPLOAD_URL, wait_until="domcontentloaded", timeout=60000)
    print("로그인이 필요하면 열린 브라우저에서 로그인하세요. 업로드 화면이 열릴 때까지 기다립니다.", flush=True)
    page.locator('input[type="file"][accept="video/*"]').wait_for(state="attached", timeout=0)


def schedule_video(page, video, scheduled, data, entry, log, log_file):
    if scheduled <= datetime.now(KOREA_TIME):
        raise ValueError("예약 시간이 이미 지났습니다")
    if scheduled.minute % 5:
        raise ValueError("틱톡 예약 시간은 5분 단위여야 합니다")
    caption = caption_for(video, data)
    open_upload(page)
    page.locator('input[type="file"][accept="video/*"]').set_input_files(str(video))
    editor = page.locator('[contenteditable="true"].public-DraftEditor-content')
    expect(editor).to_be_visible(timeout=300000)
    editor.fill(caption)
    page.locator('label').filter(has=page.locator('input[name="postSchedule"][value="schedule"]')).click()
    dialog = page.get_by_role("dialog", name="예약 게시를 위해 동영상을 저장하도록 허용할까요?")
    try:
        dialog.wait_for(state="visible", timeout=3000)
    except PlaywrightTimeoutError:
        pass
    else:
        dialog.get_by_role("button", name="허용", exact=True).click()
    expect(page.locator('input[name="postSchedule"][value="schedule"]')).to_be_checked(timeout=30000)
    fields = page.locator('input.TUXTextInputCore-input[readonly]')
    expect(fields).to_have_count(2, timeout=30000)
    time_field, date_field = fields.nth(0), fields.nth(1)
    target_time, target_date = scheduled.strftime("%H:%M"), scheduled.strftime("%Y-%m-%d")
    print(f"브라우저에서 예약 날짜와 시간을 {target_date} {target_time}으로 선택하세요.", flush=True)
    expect(date_field).to_have_value(target_date, timeout=0)
    expect(time_field).to_have_value(target_time, timeout=0)
    expect(page.locator('input[name="postSchedule"][value="schedule"]')).to_be_checked()
    button = page.locator('[data-e2e="post_video_button"]')
    expect(button).to_have_text("예약")
    expect(button).to_be_enabled(timeout=300000)
    entry.update({"상태": "예약_결과_확인_필요", "예약시간": scheduled.isoformat(), "시간": datetime.now(KOREA_TIME).isoformat()})
    save_log(log, log_file)
    button.click(timeout=30000)
    print("예약 요청을 보냈습니다. 틱톡에서 예약 결과를 확인하세요. 중복 방지를 위해 실행을 중지합니다.", flush=True)


def main():
    country = COUNTRY
    if country not in ("vn", "kr", "en"):
        raise ValueError("COUNTRY는 vn, kr, en 중 하나여야 합니다")
    load_env(ROOT / ".env")
    candidates = list(videos(country))
    if not candidates:
        print(f"해당 기간에 {country} 업로드 영상이 없습니다.", flush=True)
        return
    log_file = RESULT_DIR / country / "업로드_결과.json"
    log = json.loads(log_file.read_text(encoding="utf-8")) if log_file.exists() else {}
    with sync_playwright() as playwright:
        context = playwright.chromium.launch_persistent_context(PROFILE_DIR / country, headless=False)
        try:
            page = context.pages[0] if context.pages else context.new_page()
            for video, scheduled, data in candidates:
                key = str(video.relative_to(OUTPUT_DIR))
                entry = log.setdefault(key, {"영상": key})
                if entry.get("상태") in ("예약_결과_확인_필요", "완료"):
                    print(f"기존 예약 이력 확인 필요: {key}", flush=True)
                    continue
                print(f"{country} 계정 예약 준비: {key} ({scheduled:%Y-%m-%d %H:%M} 한국 시간)", flush=True)
                schedule_video(page, video, scheduled, data, entry, log, log_file)
                break
        finally:
            context.close()


if __name__ == "__main__":
    main()
