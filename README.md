# ichunqiu-awd

春秋云境 (match.ichunqiu.com) AWD 攻防赛自动化 **Agent Skill**。

> 逆向比赛平台前端 JS 得到的签名协议实现，支持查题、申请/查询靶机容器、
> 提交 flag、上传防御补丁、查询排名/剩余轮次等。
> 纯 Python 标准库实现，无第三方依赖。

本仓库即一个 skill：`SKILL.md`（agent 使用说明 + 元数据）+ `scripts/`（可执行脚本）。
clone 下来复制到 agent 的 skills 目录即可安装。

## 安装

```bash
git clone <repo-url> && cd ichunqiu-awd

# 安装到 agent（按你的 agent 选其一）
cp -r . ~/.copilot/skills/ichunqiu-awd          # GitHub Copilot
cp -r . ~/.agents/skills/ichunqiu-awd           # Claude Code 等
```

验证：`python3 scripts/api_client.py --help` 应正常输出命令列表。

## 认证配置

签名密钥 `SIGN_SECRET`、url_key `k`、登录 `token` 均**不写死在仓库**，首次使用需配置：

- `token`：浏览器登录平台后，localStorage 键 `Lsl1rVpV9cE` 的 `token` 字段
- `k`：比赛首页 URL 的 `?k=` 查询参数
- `SIGN_SECRET`：平台前端 JS（`index.<hash>.js`）中 `&<32位hex>` 后缀的签名密钥

```bash
python3 scripts/api_client.py set \
    --token "login:match_<id>:<hash>" \
    --k "<url_key>" \
    --sign-secret "<SIGN_SECRET>"
```

配置写入 `~/.cache/ichunqiu_awd/config.json`；也可用环境变量
`ICHUNQIU_TOKEN` / `ICHUNQIU_K` / `ICHUNQIU_SIGN_SECRET` 覆盖（优先级更高）。
未配置时命令直接报错提示，不会发出空请求。

## 命令速查

```bash
# 题目/状态
python3 scripts/api_client.py questions
python3 scripts/api_client.py question-detail --question-id <qid>
python3 scripts/api_client.py team-info
python3 scripts/api_client.py round-questions [--question-id <qid>]
python3 scripts/api_client.py ranking
python3 scripts/api_client.py surplus-time
python3 scripts/api_client.py detail

# 靶机容器
python3 scripts/api_client.py docker-apply --question-id <qid>
python3 scripts/api_client.py docker-info --question-id <qid>
python3 scripts/api_client.py docker-reset --question-id <qid>
python3 scripts/api_client.py docker-process --uuid <uuid>
python3 scripts/api_client.py network-lists

# 攻击：提交 flag
python3 scripts/api_client.py submit-flag --question-id <qid> --flag flag{...}
python3 scripts/api_client.py submit-record --question-id <qid>

# 防御：上传补丁（每题上传次数有限，勿测试性上传）
python3 scripts/api_client.py blue-upload --question-id <qid> --file patch.tar.gz
python3 scripts/api_client.py blue-files --question-id <qid>
python3 scripts/api_client.py blue-status
python3 scripts/api_client.py blue-check
```

### 批量编排

```bash
python3 scripts/orchestrator.py --questions   # 精简题目表格
python3 scripts/orchestrator.py --team        # 队伍信息
python3 scripts/orchestrator.py --submit <qid> <flag> <label>
python3 scripts/orchestrator.py --upload <qid> <patch.tar.gz> <label>
python3 scripts/orchestrator.py --run         # 每轮循环待办
python3 scripts/orchestrator.py --loop <qid>  # 单题循环轮询
```

## 防御补丁规范

补丁包 = `update.sh` + 需替换文件，打成 `.tar.gz`：

```sh
#!/bin/sh
# 只允许 mv/cp/rm！不能有管道/变量/条件判断/echo 等
cp -f app.py /opt/starling-support/app.py
```

- 白名单校验：`mv` / `cp` / `rm` 之外命令直接拒绝。
- 语法校验：`update.sh` 语法错误拒绝。
- 文件去重：内容相同的包重复上传报 `文件重复`。
- 每题上传次数有限（15 次），上传前先 `blue-files` 查看剩余次数。

完整攻防工作流见 [SKILL.md](SKILL.md)。
