#!/usr/bin/env python3
"""ichunqiu AWD 攻防循环 orchestrator（可选，供 agent 参考的批量编排）"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from api_client import (api_call, cmd_blue_upload, cmd_submit_flag,
                        load_config, save_config)


def fmt(r):
    if isinstance(r, dict):
        return json.dumps(r, ensure_ascii=False)
    return str(r)


def get_questions(token, k):
    st, r = api_call("/match/question/lists", {}, token, k)
    return r.get("data", {}).get("lists", []) if st == 200 else []


def get_team_info(token, k):
    st, r = api_call("/match/team/info", {}, token, k)
    return r.get("data", {}) if st == 200 else {}


def main():
    p = argparse.ArgumentParser(description="ichunqiu AWD orchestrator")
    p.add_argument("--questions", action="store_true", help="列出所有题目")
    p.add_argument("--team", action="store_true", help="队伍信息")
    p.add_argument("--submit", nargs=3, metavar=("QUESTION_ID", "FLAG", "LABEL"),
                   help="提交 flag：题目ID flag 备注标签")
    p.add_argument("--upload", nargs=3, metavar=("QUESTION_ID", "FILE", "LABEL"),
                   help="上传防御补丁：题目ID 文件路径 备注标签")
    p.add_argument("--run", action="store_true",
                   help="每轮循环：标记已提交/已防御题目，提示待办")
    p.add_argument("--loop", help="指定题目ID做循环轮询（攻击flag + 防御状态）",
                   metavar="QUESTION_ID")
    a = p.parse_args()

    cfg = load_config()
    token, k = cfg.get("token", ""), cfg.get("k", "")

    if a.questions:
        for q in get_questions(token, k):
            print(f"[{q['id']}] {q['title']} score={q['score']} "
                  f"red={q['red_score']}/blue={q['blue_score']} "
                  f"attack={'已攻' if q['red_solved']['is_solved'] else '未攻'} "
                  f"defense={'已防' if q['blue_solved']['is_solved'] else '未防'} "
                  f"limit={q['upload_limit']}")
        return 0

    if a.team:
        ti = get_team_info(token, k)
        print(f"队伍 {ti.get('team_name')} rank={ti.get('team_rank')} "
              f"total={ti.get('total_score')} red={ti.get('red_score')} "
              f"blue={ti.get('blue_score')}")
        return 0

    if a.submit:
        qid, flag, label = a.submit
        st, r = api_call("/match/red/submit",
                         {"question_id": qid, "answer": flag,
                          "img_url": __import__('hashlib').md5(
                              f"{qid}{token}{int(time.time())}".encode()).hexdigest()},
                         token, k)
        print(f"[{label}] submit -> {fmt(r)}")
        return 0 if r.get("code") == 0 else 1

    if a.upload:
        qid, fpath, label = a.upload
        return cmd_blue_upload(token, k, qid, fpath)

    if a.loop:
        # 每 60s 轮询该题状态
        while True:
            st, r = api_call("/match/team/round_questions",
                             {"question_id": a.loop}, token, k)
            print(f"[{time.strftime('%H:%M:%S')}] {fmt(r)[:500]}")
            time.sleep(60)

    if a.run:
        # 展示每个题目的攻防建议
        qs = get_questions(token, k)
        solved_map = {q["id"]: (q["red_solved"].get("is_solved"),
                                q["blue_solved"].get("is_solved")) for q in qs}
        for q in qs:
            ra, db = solved_map.get(q["id"], (False, False))
            print(f"{q['title']:<24s} 攻击={'已提交1分✓' if ra else '待拿flag'} "
                  f"防御={'已成功✓' if db else '待上传补丁'}")
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
