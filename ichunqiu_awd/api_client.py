#!/usr/bin/env python3
"""
ichunqiu AWD 比赛平台 API 客户端 (春秋云境 match.ichunqiu.com)
=== 签名协议（从前端 index.cdde6800.js 逆向） ===
所有请求 POST https://apiterminator.ichunqiu.com/<path>
body 自动注入:
  k     = URL 查询参数 k (url_key)
  stamp = 当前毫秒时间戳
  token = 登录 token (login:match_<id>:<hash>)
  rs    = MD5(str(time.time()*1000 + random.random()) + "icq")
headers:
  SIGN  = SHA1("&".join(sorted(f"{k}={v}" for k,v in data.items())) + "&<SIGN_SECRET>")
  X-Lang = zh-CN
签名密钥与 k 不写死在仓库，见下方配置说明。
"""
import argparse
import hashlib
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request

API_BASE = "https://apiterminator.ichunqiu.com"

# 敏感值不入仓库：留空，由用户通过环境变量 ICHUNQIU_SIGN_SECRET / ICHUNQIU_K
# 或 `set` 子命令写入 ~/.cache/ichunqiu_awd/config.json；未配置时 api_call 会报错提示。
SIGN_SECRET = os.environ.get("ICHUNQIU_SIGN_SECRET", "")
DEFAULT_K = os.environ.get("ICHUNQIU_K", "")

CONFIG_FILE = os.path.expanduser("~/.cache/ichunqiu_awd/config.json")


def md5(s: str) -> str:
    return hashlib.md5(s.encode()).hexdigest()


def sha1(s: str) -> str:
    return hashlib.sha1(s.encode()).hexdigest()


def make_rs() -> str:
    # JS: dGe(new Date().getTime() + Math.random() + "icq")
    return md5(f"{time.time() * 1000 + random.random()}icq")


def sign(data: dict, secret: str = None) -> str:
    secret = secret or SIGN_SECRET
    s = "&".join(
        sorted(f"{k}={v}" for k, v in data.items())) + f"&{secret}"
    return sha1(s)


def load_config():
    cfg = {}
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE) as f:
                cfg = json.load(f)
        except Exception:
            cfg = {}
    # 环境变量优先
    for key in ("token", "k", "sign_secret"):
        env = os.environ.get(f"ICHUNQIU_{key.upper()}")
        if env:
            cfg[key] = env
    return cfg


def save_config(cfg):
    os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def api_call(path: str, data: dict = None, token: str = None, k: str = None,
             timeout: int = 30, raw: bool = False):
    """调用 API。raw=True 返回 (status, body_bytes)。"""
    cfg = load_config()
    secret = cfg.get("sign_secret") or SIGN_SECRET
    if not secret:
        return None, {"error": "缺少签名密钥 SIGN_SECRET：请设置环境变量 "
                               "ICHUNQIU_SIGN_SECRET，或运行 `set --sign-secret <密钥>`"}
    token = token or cfg.get("token") or ""
    k = k or cfg.get("k") or DEFAULT_K
    if not token:
        return None, {"error": "缺少 token：请设置环境变量 ICHUNQIU_TOKEN，"
                               "或运行 `set --token <token>`"}
    if not k:
        return None, {"error": "缺少 k：请设置环境变量 ICHUNQIU_K，"
                               "或运行 `set --k <url_key>`"}
    data = dict(data or {})
    data["k"] = k if k else data.get("k", "")
    data["stamp"] = int(time.time() * 1000)
    data["token"] = token
    data["rs"] = make_rs()

    body = json.dumps(data).encode()
    headers = {
        "Content-Type": "application/json",
        "SIGN": sign(data, secret),
        "X-Lang": "zh-CN",
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        "Origin": "https://match.ichunqiu.com",
        "Referer": f"https://match.ichunqiu.com/index",
    }
    req = urllib.request.Request(API_BASE + path, data=body, headers=headers,
                                 method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            buf = resp.read()
            if raw:
                return resp.status, buf
            try:
                return resp.status, json.loads(buf)
            except Exception:
                return resp.status, buf.decode(errors="replace")
    except urllib.error.HTTPError as e:
        buf = e.read()
        if raw:
            return e.code, buf
        try:
            return e.code, json.loads(buf)
        except Exception:
            return e.code, buf.decode(errors="replace")
    except Exception as e:
        return None, {"error": str(e)}


def need_login(res):
    if isinstance(res, dict) and (res.get("status") == 401 or res.get("code") == 401
                                  or res.get("message") in ("未登录", "请先登录")):
        return True
    return False


# ---------- 业务命令 ----------

def cmd_detail(token, k):
    st, r = api_call(
        "/match/detail", {"url_key": k, "is_encrypt": False}, token, k)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if st == 200 else 1


def cmd_question_lists(token, k, is_hidden=None):
    data = {}
    if is_hidden is not None:
        data["is_hidden"] = is_hidden
    st, r = api_call("/match/question/lists", data, token, k)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if st == 200 else 1


def cmd_question_detail(token, k, question_id):
    st, r = api_call("/match/question/detail",
                     {"question_id": question_id}, token, k)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if st == 200 else 1


def cmd_submit_flag(token, k, question_id, flag):
    """提交 flag (红队)"""
    import hashlib
    img_url = hashlib.md5(
        f"{question_id}{token}{int(time.time())}".encode()).hexdigest()
    st, r = api_call("/match/red/submit",
                     {"question_id": question_id, "answer": flag, "img_url": img_url}, token, k)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if st == 200 else 1


def cmd_submit_record(token, k, question_id=None):
    data = {}
    if question_id:
        data["question_id"] = question_id
    st, r = api_call("/match/red/submit_record", data, token, k)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if st == 200 else 1


def cmd_team_info(token, k):
    st, r = api_call("/match/team/info", {}, token, k)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if st == 200 else 1


def cmd_team_round_questions(token, k, question_id=None):
    data = {}
    if question_id:
        data["question_id"] = question_id
    st, r = api_call("/match/team/round_questions", data, token, k)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if st == 200 else 1


def cmd_blue_file_lists(token, k, question_id):
    st, r = api_call("/match/blue/file_lists",
                     {"question_id": question_id}, token, k)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if st == 200 else 1


def cmd_blue_query_status(token, k):
    st, r = api_call("/match/blue/query_status", {}, token, k)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if st == 200 else 1


def cmd_blue_apply_check(token, k):
    """防御提交记录中的'申请check'（/match/blue/update_status，无参数）"""
    st, r = api_call("/match/blue/update_status", {}, token, k)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if st == 200 else 1


def cmd_ranking(token, k):
    st, r = api_call("/match/ranking/detail", {"url_key": k}, token, k)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if st == 200 else 1


def cmd_surplus_time(token, k):
    st, r = api_call("/match/surplus_time", {}, token, k)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if st == 200 else 1


def cmd_blue_upload(token, k, question_id, filepath):
    """上传防御补丁 (multipart/form-data)"""
    cfg = load_config()
    token = token or cfg.get("token") or ""
    k = k or cfg.get("k") or DEFAULT_K
    boundary = "----Boundary" + md5(f"{time.time()}{random.random()}")
    with open(filepath, "rb") as f:
        file_bytes = f.read()
    filename = os.path.basename(filepath)
    parts = (
        f'--{boundary}\r\n'
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        f'Content-Type: application/gzip\r\n\r\n'
    ).encode("utf-8") + file_bytes + (
        f'\r\n--{boundary}\r\n'
        f'Content-Disposition: form-data; name="token"\r\n\r\n{token}\r\n'
        f'--{boundary}\r\n'
        f'Content-Disposition: form-data; name="k"\r\n\r\n{k}\r\n'
        f'--{boundary}\r\n'
        f'Content-Disposition: form-data; name="question_id"\r\n\r\n{question_id}\r\n'
        f'--{boundary}--\r\n'
    ).encode("utf-8")
    headers = {
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        "Origin": "https://match.ichunqiu.com",
        "Referer": "https://match.ichunqiu.com/index",
    }
    req = urllib.request.Request(API_BASE + "/match/blue/upload",
                                 data=parts, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            buf = resp.read()
            try:
                r = json.loads(buf)
            except Exception:
                r = buf.decode(errors="replace")
            print(json.dumps(r, ensure_ascii=False, indent=2))
            return 0 if resp.status == 200 else 1
    except urllib.error.HTTPError as e:
        buf = e.read()
        try:
            r = json.loads(buf)
        except Exception:
            r = buf.decode(errors="replace")
        print(json.dumps(r, ensure_ascii=False, indent=2)
              if isinstance(r, dict) else r)
        return 1
    except Exception as e:
        print({"error": str(e)})
        return 1


def cmd_docker_info(token, k, question_id):
    st, r = api_call("/match/docker/info",
                     {"question_id": question_id}, token, k)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if st == 200 else 1


def cmd_docker_reset(token, k, question_id):
    st, r = api_call("/match/docker/reset",
                     {"question_id": question_id}, token, k)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if st == 200 else 1


def cmd_docker_apply(token, k, question_id):
    st, r = api_call("/match/docker/apply",
                     {"question_id": question_id}, token, k)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if st == 200 else 1


def cmd_docker_process(token, k, uuid):
    st, r = api_call("/match/docker/process",
                     {"uuid": uuid}, token, k)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if st == 200 else 1


def cmd_network_lists(token, k):
    st, r = api_call("/match/network/lists", {}, token, k)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if st == 200 else 1


def cmd_set(k=None, token=None, sign_secret=None):
    cfg = load_config()
    if k:
        cfg["k"] = k
    if token:
        cfg["token"] = token
    if sign_secret:
        cfg["sign_secret"] = sign_secret
    save_config(cfg)
    print(f"saved config -> {CONFIG_FILE}")


def main():
    p = argparse.ArgumentParser(description="ichunqiu AWD 平台 API 客户端")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add_common(sp):
        sp.add_argument("--token", default=None)
        sp.add_argument("--k", default=None)

    sp = sub.add_parser("set")
    sp.add_argument("--k", default=None, help="题目 url_key")
    sp.add_argument("--token", default=None, help="登录 token")
    sp.add_argument("--sign-secret", default=None, help="平台签名密钥 SIGN_SECRET")

    sp = sub.add_parser("detail")
    add_common(sp)
    sp = sub.add_parser("questions")
    add_common(sp)
    sp.add_argument("--is-hidden", type=int, default=None)
    sp = sub.add_parser("question-detail")
    add_common(sp)
    sp.add_argument("--question-id", required=True)
    sp = sub.add_parser("submit-flag")
    add_common(sp)
    sp.add_argument("--question-id", required=True)
    sp.add_argument("--flag", required=True)
    sp = sub.add_parser("submit-record")
    add_common(sp)
    sp.add_argument("--question-id", default=None)
    sp = sub.add_parser("team-info")
    add_common(sp)
    sp = sub.add_parser("round-questions")
    add_common(sp)
    sp.add_argument("--question-id", default=None)
    sp = sub.add_parser("blue-files")
    add_common(sp)
    sp.add_argument("--question-id", required=True)
    sp = sub.add_parser("blue-upload")
    add_common(sp)
    sp.add_argument("--question-id", required=True)
    sp.add_argument("--file", required=True)
    sp = sub.add_parser("blue-status")
    add_common(sp)
    sp = sub.add_parser("blue-check")
    add_common(sp)
    sp = sub.add_parser("ranking")
    add_common(sp)
    sp = sub.add_parser("surplus-time")
    add_common(sp)
    sp = sub.add_parser("docker-info")
    add_common(sp)
    sp.add_argument("--question-id", required=True)
    sp = sub.add_parser("docker-reset")
    add_common(sp)
    sp.add_argument("--question-id", required=True)
    sp = sub.add_parser("docker-apply")
    add_common(sp)
    sp.add_argument("--question-id", required=True)
    sp = sub.add_parser("docker-process")
    add_common(sp)
    sp.add_argument("--uuid", required=True)
    sp = sub.add_parser("network-lists")
    add_common(sp)

    a = p.parse_args()
    token, k = a.token, a.k

    if a.cmd == "set":
        return cmd_set(a.k, a.token, a.sign_secret)

    handlers = {
        "detail": lambda: cmd_detail(token, k),
        "questions": lambda: cmd_question_lists(token, k, a.is_hidden),
        "question-detail": lambda: cmd_question_detail(token, k, a.question_id),
        "submit-flag": lambda: cmd_submit_flag(token, k, a.question_id, a.flag),
        "submit-record": lambda: cmd_submit_record(token, k, a.question_id),
        "team-info": lambda: cmd_team_info(token, k),
        "round-questions": lambda: cmd_team_round_questions(token, k, a.question_id),
        "blue-files": lambda: cmd_blue_file_lists(token, k, a.question_id),
        "blue-upload": lambda: cmd_blue_upload(token, k, a.question_id, a.file),
        "blue-status": lambda: cmd_blue_query_status(token, k),
        "blue-check": lambda: cmd_blue_apply_check(token, k),
        "ranking": lambda: cmd_ranking(token, k),
        "surplus-time": lambda: cmd_surplus_time(token, k),
        "docker-info": lambda: cmd_docker_info(token, k, a.question_id),
        "docker-reset": lambda: cmd_docker_reset(token, k, a.question_id),
        "docker-apply": lambda: cmd_docker_apply(token, k, a.question_id),
        "docker-process": lambda: cmd_docker_process(token, k, a.uuid),
        "network-lists": lambda: cmd_network_lists(token, k),
    }
    return handlers[a.cmd]()


if __name__ == "__main__":
    sys.exit(main())
