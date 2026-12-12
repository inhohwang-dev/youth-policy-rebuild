"""3단계-2 첨부 다운로드 — attach_queue.csv의 첨부를 받아 실제 형식을 판정한다. 네트워크 요청은 여기서만.

입력: data/collection/archive/s2_attachments/attach_queue.csv (07 출력)
출력: data/collection/archive/s2_attachments/docs/files/<att_id>.<형식>   받은 파일. 여러 정책이 공유하는 첨부도 파일은 하나
      data/collection/archive/s2_attachments/attach_log.csv               첨부 1행. 한 줄씩 바로 기록하므로 끊겨도 다시 실행하면 이어받는다
      (첨부 ↔ 정책 연결은 attach_queue.csv의 plcyNos. 정책별 정리는 09가 한다)

대상: url 있음 + review=0 + ext_hint ∈ {pdf, hwp, hwpx, unknown, zip}  (docx·xlsx·doc는 받지 않음)
실제 형식은 확장자가 아니라 파일 앞부분(매직 바이트)으로 판정한다. 이미지·HTML 등 문서가 아니면 저장하지 않는다.
규칙: robots.txt 준수, 같은 도메인 1.5초 간격(05와 같음), 로그인 페이지로 가면 중단, 파일당 50MB 상한

실행 (프로젝트 루트, venv 켠 상태):
  python data_collection/08_download_attachments.py --limit 15   # 시범
  python data_collection/08_download_attachments.py              # 전체(이어받기)
  python data_collection/08_download_attachments.py --retry      # ok가 아닌 것만 다시 시도
"""
import argparse
import csv
import importlib
import re
import time
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urlparse

import requests

from common import DATA

_s = importlib.import_module("05_survey_links")       # robots.txt·도메인 간격·UA는 05와 공유

TARGET_EXT = {"pdf", "hwp", "hwpx", "unknown", "zip"}
SAVE_TYPES = {"pdf", "hwp", "hwpx", "zip", "ole"}       # 저장하는 실제 형식 (ole = 확장자 없는 hwp/doc 등)
MAX_MB = 50
TIMEOUT = 30
CHUNK = 64 * 1024

QUEUE = DATA / "archive" / "s2_attachments" / "attach_queue.csv"
LOG = DATA / "archive" / "s2_attachments" / "attach_log.csv"
OUT_DIR = DATA / "archive" / "s2_attachments" / "docs" / "files"
FIELDS = ["att_id", "status", "real_type", "bytes", "filename", "saved", "http", "final_url",
          "ext_hint", "domain", "elapsed_s", "error"]
# status: ok / not_document(이미지·HTML 등, 저장 안 함) / too_large / login_redirect / robots_blocked /
#         not_found / forbidden / http_error / timeout / ssl_error / conn_error / error


def sniff(head, name=""):
    """파일 앞부분 → 실제 형식."""
    n = name.lower()
    if head.startswith(b"%PDF"):
        return "pdf"
    if head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):          # OLE 복합문서: hwp(5.0)·doc·xls
        return "hwp" if ".hwp" in n else "ole"                     # 이름이 .hwpx여도 내용이 OLE면 hwp(5.0)
    if head.startswith(b"PK\x03\x04"):
        if b"hwp+zip" in head[:200] or n.endswith(".hwpx"):
            return "hwpx"
        if n.endswith((".docx", ".xlsx", ".pptx")):
            return n.rsplit(".", 1)[1]
        return "zip"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head.startswith(b"\x89PNG"):
        return "png"
    if head[:4] in (b"GIF8",):
        return "gif"
    if head.lstrip()[:15].lower().startswith((b"<!doctype", b"<html", b"<?xml", b"<script", b"<head")):
        return "html"
    return "other"


def cd_filename(header):
    """Content-Disposition에서 파일명. 한글이 latin-1로 깨져 오는 경우(utf-8/cp949)를 되살린다."""
    if not header:
        return ""
    m = re.search(r"filename\*\s*=\s*[^']*''([^;]+)", header, re.I)
    if m:
        return unquote(m.group(1)).strip('" ')
    m = re.search(r'filename\s*=\s*"?([^";]+)"?', header, re.I)
    if not m:
        return ""
    raw = m.group(1).strip()
    for enc in ("utf-8", "cp949"):
        try:
            return unquote(raw.encode("latin-1").decode(enc))
        except (UnicodeEncodeError, UnicodeDecodeError):
            continue
    return unquote(raw)


class Downloader(_s.Surveyor):
    def get(self, row):
        url = row["url"]
        out = {"real_type": "", "bytes": "", "filename": "", "saved": "", "http": "", "final_url": "", "error": ""}
        if not self.allowed(url):
            return {**out, "status": "robots_blocked"}
        self.wait(urlparse(url).netloc.lower())
        try:
            r = self.s.get(url, timeout=TIMEOUT, stream=True, allow_redirects=True,
                           headers={"Referer": row["page_url"]})
        except requests.exceptions.SSLError as e:
            return {**out, "status": "ssl_error", "error": str(e)[:150]}
        except requests.exceptions.Timeout:
            return {**out, "status": "timeout"}
        except requests.exceptions.ConnectionError as e:
            return {**out, "status": "conn_error", "error": str(e)[:150]}
        except Exception as e:
            return {**out, "status": "error", "error": f"{type(e).__name__}: {str(e)[:150]}"}
        try:
            out.update(http=r.status_code, final_url=r.url if r.url != url else "")
            if _s.LOGIN_HINT.search(urlparse(r.url).path):
                return {**out, "status": "login_redirect"}
            if r.status_code == 404:
                return {**out, "status": "not_found"}
            if r.status_code in (401, 403):
                return {**out, "status": "forbidden"}
            if r.status_code >= 400:
                return {**out, "status": "http_error"}
            size = int(r.headers.get("Content-Length") or 0)
            if size > MAX_MB * 2**20:
                return {**out, "status": "too_large", "bytes": size}
            name = cd_filename(r.headers.get("Content-Disposition", "")) or row["name_hint"]
            buf, total = [], 0
            for chunk in r.iter_content(CHUNK):
                buf.append(chunk)
                total += len(chunk)
                if total > MAX_MB * 2**20:
                    return {**out, "status": "too_large", "bytes": total}
            data = b"".join(buf)
            kind = sniff(data[:4096], name)
            out.update(real_type=kind, bytes=total, filename=name[:120])
            if kind not in SAVE_TYPES:
                return {**out, "status": "not_document"}
            path = OUT_DIR / f"{row['att_id']}.{kind}"
            path.write_bytes(data)
            out["saved"] = (path.relative_to(DATA) if path.is_relative_to(DATA) else path).as_posix()
            return {**out, "status": "ok"}
        except Exception as e:                       # 한 건의 예외로 전체 실행이 멈추지 않게 기록만 한다
            return {**out, "status": "error", "error": f"{type(e).__name__}: {str(e)[:150]}"}
        finally:
            r.close()


def main():
    global QUEUE, LOG, OUT_DIR
    ap = argparse.ArgumentParser(description="3단계-2 첨부 다운로드")
    ap.add_argument("--limit", type=int, default=0, help="이번에 받을 개수 (0=전부)")
    ap.add_argument("--retry", action="store_true", help="로그에서 ok가 아닌 것만 다시 시도")
    ap.add_argument("--include-review", action="store_true", help="review=1(게시판 목록 의심)도 받음")
    # 아래는 로컬 테스트용
    ap.add_argument("--queue", type=Path, default=QUEUE)
    ap.add_argument("--log", type=Path, default=LOG)
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    ap.add_argument("--gap", type=float, default=_s.GAP)
    a = ap.parse_args()
    QUEUE, LOG, OUT_DIR, _s.GAP = a.queue, a.log, a.out_dir, a.gap
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    with open(QUEUE, encoding="utf-8") as f:
        queue = [r for r in csv.DictReader(f)
                 if r["url"] and r["ext_hint"] in TARGET_EXT and (a.include_review or r["review"] == "0")]
    logged = {}
    if LOG.exists():
        with open(LOG, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                logged[r["att_id"]] = r["status"]        # 같은 att_id가 여러 번이면 마지막 기록이 최신
    if a.retry:
        todo = [r for r in queue if logged.get(r["att_id"], "ok") != "ok"]
    else:
        todo = [r for r in queue if r["att_id"] not in logged]
    by_url = {r["url"]: r for r in todo}
    todo = [by_url[u] for u in _s.round_robin(list(by_url))]
    if a.limit:
        todo = todo[: a.limit]
    print(f"대상 {len(queue)}개 / 기록 있음 {len(logged)}개 / 이번 {len(todo)}개")

    new = not LOG.exists()
    dl, cnt = Downloader(), Counter()
    with open(LOG, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        for i, row in enumerate(todo, 1):
            t0 = time.time()
            res = dl.get(row)
            w.writerow({"att_id": row["att_id"], "ext_hint": row["ext_hint"], "domain": row["domain"],
                        "elapsed_s": round(time.time() - t0, 2), **res})
            f.flush()
            cnt[res["status"] + (f":{res['real_type']}" if res["real_type"] else "")] += 1
            if i % 10 == 0 or i == len(todo):
                print(f"  {i}/{len(todo)}  " + ", ".join(f"{k} {v}" for k, v in cnt.most_common()))
    print(f"저장: {LOG.relative_to(DATA.parent) if LOG.is_relative_to(DATA.parent) else LOG}"
          "  → 정리: python data_collection/09_summarize_docs.py (작성 예정)")


if __name__ == "__main__":
    main()
