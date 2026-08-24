---
name: ichunqiu-awd
description: "春秋云境 (match.ichunqiu.com) AWD 攻防赛自动化：自动获取题目/靶机信息、自动提交 flag、自动上传防御补丁、查询提交记录/排名/剩余轮次。当用户在 2026东盟人工智能安全攻防大赛等 ichunqiu AWD 比赛中需要自动化攻防（自己靶机上打 exploit 拿 flag 提交 + 上传补丁防御）时使用。"
---

# ichunqiu-awd：春秋云境 AWD 攻防自动化

## Overview

本次比赛是 **AWD（攻防对抗）** 模式，关键特征（和传统 AWD 不同）：

- **没有别人的靶机列表** —— 每个队伍只有自己的靶机（题目容器地址），攻防都发生在自己的靶机上。
- **攻击**：对题目容器地址跑 exploit（prompt injection / agent 逃逸等），拿回自己靶机里的动态 flag，然后提交到平台得分。攻击得分很低（每轮 1 分左右，题目分值 350/500）。
- **防御**：上传 patch 补丁（`.tar.gz` 内含 `update.sh`），平台会分发到 `/opt/<服务目录>` 执行，并用其他队伍的 exp 打你的补丁环境；打不穿 = 防御成功（蓝队得分较高）。
- **15 次上传限制/题**：平台静态检查 update.sh（语法、白名单命令 `['mv','cp','rm']`），不要乱传浪费次数。
- 轮次 30 分钟/轮，共 12 轮。题目分批上线（9:00 / 11:00 / 13:00）。

## 关键资源

- 前端：`https://match.ichunqiu.com/index?k=<url_key>`
- API：`https://apiterminator.ichunqiu.com/`（全部 POST + SIGN 签名）
- 客户端：`scripts/api_client.py`、批量编排 `scripts/orchestrator.py`
- 前次题目源码/exp 参考：工作区 `kefu/`、`release_chain/`、`SentinelDesk-AgentOps_*/`（远程 exploit 可复用改 BASE）
- 关卡下载附件：`https://ichunqiu-fujian.oss-cn-beijing.aliyuncs.com/<hash>/<file>` （题目 content 里带链接）

## 认证配置

签名密钥 `SIGN_SECRET` 与 url_key `k` **不写死在仓库**，需从平台前端 JS 提取后配置
（token 从浏览器 localStorage 取，登录后 localStorage 键 `Lsl1rVpV9cE` 的 token 字段）：

```bash
# 首次配置（token / k / 签名密钥都写进 ~/.cache/ichunqiu_awd/config.json）
python3 scripts/api_client.py set \
    --token "login:match_1437:<hash>" \
    --k "<url_key>" \
    --sign-secret "<SIGN_SECRET>"
# 也可用环境变量 ICHUNQIU_TOKEN / ICHUNQIU_K / ICHUNQIU_SIGN_SECRET 覆盖（优先级更高）
```

未配置时会直接报错提示，不会发出空请求。

## 命令速查

```bash
# 题目/状态
python3 scripts/api_client.py questions                        # 全部题目+攻防得分
python3 scripts/api_client.py question-detail --question-id <qid>  # 单题详情（含附件/补丁目录）
python3 scripts/api_client.py team-info                        # 队伍信息/排名/得分
python3 scripts/api_client.py round-questions [--question-id <qid>]  # 本轮题目
python3 scripts/api_client.py ranking                          # 排行榜
python3 scripts/api_client.py surplus-time                     # 剩余轮次倒计时
python3 scripts/api_client.py detail                           # 赛事详情
python3 scripts/orchestrator.py --questions                    # 精简表格
python3 scripts/orchestrator.py --team

# 自己的靶机
python3 scripts/api_client.py docker-apply --question-id <qid>  # 申请容器/靶机
python3 scripts/api_client.py docker-info --question-id <qid>  # 容器地址 uuid 剩余时间
python3 scripts/api_client.py docker-reset --question-id <qid> # 重置容器
python3 scripts/api_client.py docker-process --uuid <uuid>     # 容器创建进度
python3 scripts/api_client.py network-lists                    # 网络列表

# 攻击：提交拿到的 flag（拿题分）
python3 scripts/api_client.py submit-flag --question-id <qid> --flag flag{...}
python3 scripts/api_client.py submit-record --question-id <qid>  # 提交记录

# 防御：上传补丁（每题仅 15 次！）
python3 scripts/api_client.py blue-upload --question-id <qid> --file patch.tar.gz
python3 scripts/api_client.py blue-files --question-id <qid>   # 已上传补丁/状态
python3 scripts/api_client.py blue-status                       # 防御状态
python3 scripts/api_client.py blue-check                        # 申请check（手动触发防御检查，对应提交记录里'申请check'操作）
```

## 防御补丁规范（平台校验）

补丁包 = `update.sh` + 需替换文件，打成 `.tar.gz`：

```sh
#!/bin/sh
# 只允许 mv/cp/rm！不能有管道/变量/条件判断/echo 等
cp -f app.py /opt/starling-support/app.py
```

- **白名单校验**：`mv`、`cp`、`rm` 之外的命令 → 直接拒绝（`update.sh存在白名单外命令`）。
- **语法校验**：`update.sh` 语法错误 → 拒绝。
- **文件去重**：内容相同的包重复上传 → `文件重复，请编辑后重新上传`。
- 每次合法上传后平台用各队 exp 探测你的实例：打不进 = `防御成功`；被打穿 = `exp利用成功`。
- 上传前先 `blue-files` 看剩余次数（`data.total`）和之前的状态，参考历史成功包（如 kefu 的 `kefu_patch.tar.gz` 曾防御成功）。

## 攻击工作流（agent 操作指引）

1. `questions` 拿全部题目（含 `id`、`content` 里附件链接、`defend` 里补丁目录）。
2. 对未拿分题目：`docker-info` 拿容器地址 → 分析题目源码/附件（工作区已有 `kefu/`、`release_chain/` 源码时直接审）→ 写 exploit 对容器地址跑 → 提取 flag。
3. `submit-flag` 提交 → 期望 `code:0`（得 1 分基础分）。`答案错误` 说明格式对了但 flag 不对；注意 flag 是动态的，可能每轮/每容器不同。
4. 用 `submit-record` 复查。

## 防御工作流（agent 操作指引）

1. `blue-files` 看历史提交与剩余次数；若尚无成功防御，这是蓝队分大头。
2. 审计源码找漏洞点（kefu 的 asset 路径穿越、agent tool 校验缺失等），改一份 app.py。
3. 写 `update.sh`（仅 mv/cp/rm）+ 替换后的文件 → `tar zcf patch.tar.gz update.sh app.py`。
4. `blue-upload` 上传，反复阅读返回信息（语法/白名单/重复/等待检查）。
5. `blue-files` 轮询状态直到出现 `防御成功`；失败则按原因修改重传（注意次数）。

## 注意事项

- SIGN 客户端已实现，不要手工调 API。所有请求必须带 `k`（url_key）与登录 token。
- token 有时效/掉线：`need_login` / 返回 401 时提示用户重新登录浏览器并更新 token。
- 上传只有 15 次/题，**严禁测试性上传**（探索接口时已消耗过 1 次）。
- EXP 只在题目容器自己的地址上打；不要把 target 设成平台或他人容器（无他人靶机）。
