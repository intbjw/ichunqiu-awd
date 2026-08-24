# ichunqiu-awd

春秋云境 (match.ichunqiu.com) AWD 攻防赛自动化工具。

> 从逆向比赛平台前端 JS 得到的签名协议实现的 API 客户端，
> 支持查题、申请/查询靶机容器、提交 flag、上传防御补丁、查询排名/剩余轮次等。
> 纯 Python 标准库实现，无第三方依赖。

## 特性

- 自动处理平台签名协议（SIGN = SHA1(排序参数 + 密钥)，`rs`、`stamp` 自动注入）
- 题目/队伍/排名/剩余轮次查询
- 靶机容器申请、查询、重置、创建进度
- flag 提交与提交记录复查
- 防御补丁上传、已传补丁/防御状态查询、手动触发 check
- 批量编排 `orchestrator.py`（循环轮询待办）

## 安装

```bash
git clone <repo-url> && cd ichunqiu-awd
# 无第三方依赖，Python 3.8+ 直接运行
python3 -m ichunqiu_awd.api_client --help
```

## 认证配置

token 从浏览器登录平台后的 localStorage 获取（键名 `Lsl1rVpV9cE` 的 `token` 字段）。
签名密钥 `SIGN_SECRET` 与 url_key `k` 已从仓库中移除，需自行从平台前端 JS
（`index.<hash>.js` 中 `&<32位hex>` 后缀）提取后配置：

```bash
python3 -m ichunqiu_awd.api_client set \
    --token "login:match_<id>:<hash>" \
    --k "<url_key>" \
    --sign-secret "<SIGN_SECRET>"
```

三者也可用环境变量 `ICHUNQIU_TOKEN` / `ICHUNQIU_K` / `ICHUNQIU_SIGN_SECRET` 覆盖
（优先级高于配置文件），配置文件位于 `~/.cache/ichunqiu_awd/config.json`。
未配置时命令会直接报错提示，不会发出空请求。

## 命令速查

```bash
# 题目/状态
python3 -m ichunqiu_awd.api_client questions
python3 -m ichunqiu_awd.api_client question-detail --question-id <qid>
python3 -m ichunqiu_awd.api_client team-info
python3 -m ichunqiu_awd.api_client round-questions [--question-id <qid>]
python3 -m ichunqiu_awd.api_client ranking
python3 -m ichunqiu_awd.api_client surplus-time
python3 -m ichunqiu_awd.api_client detail

# 靶机容器
python3 -m ichunqiu_awd.api_client docker-apply --question-id <qid>
python3 -m ichunqiu_awd.api_client docker-info --question-id <qid>
python3 -m ichunqiu_awd.api_client docker-reset --question-id <qid>
python3 -m ichunqiu_awd.api_client docker-process --uuid <uuid>
python3 -m ichunqiu_awd.api_client network-lists

# 攻击：提交 flag
python3 -m ichunqiu_awd.api_client submit-flag --question-id <qid> --flag flag{...}
python3 -m ichunqiu_awd.api_client submit-record --question-id <qid>

# 防御：上传补丁（每题上传次数有限，勿测试性上传）
python3 -m ichunqiu_awd.api_client blue-upload --question-id <qid> --file patch.tar.gz
python3 -m ichunqiu_awd.api_client blue-files --question-id <qid>
python3 -m ichunqiu_awd.api_client blue-status
python3 -m ichunqiu_awd.api_client blue-check
```

### 批量编排

```bash
python3 -m ichunqiu_awd.orchestrator --questions   # 精简题目表格
python3 -m ichunqiu_awd.orchestrator --team        # 队伍信息
python3 -m ichunqiu_awd.orchestrator --submit <qid> <flag> <label>
python3 -m ichunqiu_awd.orchestrator --upload <qid> <patch.tar.gz> <label>
python3 -m ichunqiu_awd.orchestrator --run         # 每轮循环待办
python3 -m ichunqiu_awd.orchestrator --loop <qid>  # 单题循环轮询
```

## 防御补丁规范

补丁包 = `update.sh` + 需替换文件，打成 `.tar.gz`：

```sh
#!/bin/sh
cp -f app.py /opt/<service>/app.py
```

- 平台白名单校验：`update.sh` 内只允许 `mv` / `cp` / `rm` 命令
  （不能有管道、变量、条件判断、echo 等），否则直接拒绝。
- `update.sh` 语法错误 → 拒绝；内容重复的包 → 拒绝。
- 每次合法上传后平台会用各队 exp 探测你的实例：打不进 = 防御成功。

## 目录结构

```
ichunqiu-awd/
├── ichunqiu_awd/
│   ├── __init__.py
│   ├── api_client.py     # 平台 API 客户端（签名协议实现）
│   └── orchestrator.py   # 批量编排
├── README.md
└── LICENSE
```

## 免责声明

本项目仅用于授权的安全竞赛与学习研究，请遵守比赛规则与当地法律法规。
不要将攻击目标指向平台或他人容器，不用于任何未授权环境。
