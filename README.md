# Ikb-Trend

把各个平台的热榜和 RSS 订阅整理成早晚两份飞书简报。平时也可以私聊机器人或在群里 @它，按需查看完整新闻、精选和 GitHub 热门项目。

**致谢**　Ikb-Trend 基于 [sansan0/TrendRadar](https://github.com/sansan0/TrendRadar) v6.12.0 [上游源码](https://github.com/sansan0/TrendRadar/tree/c4dd6063814018585399bcbc3d1a3d06c02bc7aa) 二次开发。感谢原作者 sansan0 和所有贡献者提供新闻采集、关键词筛选、存储和通知框架。本项目独立维护，保留原有版权声明，按 [GNU GPL v3](LICENSE) 分发。

## 这个版本改了什么

- 增加飞书长连接指令、个人绑定和可选的群机器人回复。
- 区分完整分类报告和精选简报，展示来源、匹配数量、热门话题和原文链接。
- 早晚简报附带 GitHub 今日热门前三。访问日榜失败时保留入口。
- 支持无模型热度排序，可选择让模型根据候选标题筛选事件。
- 面向宝塔和 Linux 服务器，使用 SQLite，无需 Docker 或单独安装数据库。保留内部 Python 包名 trendradar，方便复用上游代码。

## 先看你是哪种情况

已有 /opt/TrendRadar 服务的用户可以继续使用原目录和 trendradar-bot 服务。仓库改名不会迁移服务器。请勿让两个实例同时监听同一个飞书应用或同时推送。以下安装命令面向全新部署。

## 1. 安装定时简报

准备 Linux、Bash、Python 3.12（含 venv 和 pip）、Git 及 flock。指令机器人另需 systemd。宝塔终端以下按 root 用户操作，项目放在网站根目录之外。

~~~bash
python3.12 --version
cd /opt
git clone https://github.com/clarehjh/Ikb-Trend.git
cd /opt/Ikb-Trend
bash install.sh
~~~

私有仓库需要 GitHub 读取权限。也可以下载 ZIP，解压到 /opt/Ikb-Trend，确认 install.sh 在该目录内，再执行安装命令。若 Python 安装在其他路径，可用 PYTHON=/实际路径/python3.12 bash install.sh。

先在飞书目标群添加自定义机器人，按安装提示粘贴 Webhook，输入时不会回显。安装脚本创建虚拟环境，首次从 config/config.example.yaml 生成本地 config/config.yaml，把 Webhook 存入 .feishu。最后展示调度状态，不发送测试消息。

## 2. 在宝塔添加计划任务

选择「计划任务 → Shell 脚本」，执行周期设为每小时的第 0、30 分钟。脚本内容为

~~~bash
bash /opt/Ikb-Trend/run.sh
~~~

使用系统 cron 时可改用下面一行。两种方式选一个即可。

~~~cron
0,30 * * * * /bin/bash /opt/Ikb-Trend/run.sh
~~~

| 北京时间 | 行为 |
| --- | --- |
| 08:00–10:00 | 首次成功推送实时早报，最多 20 条 |
| 20:00–22:00 | 首次成功推送全天晚报，最多 30 条 |
| 其他时间 | 采集，不推送 |

窗口内没有匹配内容或任务没运行时，不能保证整点收到消息。数据按日期存入 push-data，默认在任务清理阶段删除超过 7 天的数据库。可在 config/timeline.yaml 调整时段，在 config/frequency_words.txt 修改关键词。

~~~bash
cd /opt/Ikb-Trend
bash run.sh --show-schedule
bash run.sh
~~~

第一条脚本命令只检查状态。第二条实际采集，处于推送窗口时可能向群里发送简报。

## 3. 可选，接入飞书指令

只想收定时简报可以跳过本节。群自定义机器人用于推送，接收指令需要单独创建飞书应用机器人。

1. 在[飞书开发者后台](https://open.feishu.cn/app)创建企业自建应用，添加机器人能力，取得 App ID 和 App Secret。
2. 在服务器执行下方命令。按提示输入凭据，保存终端显示的一次性绑定指令。脚本安装飞书 SDK 并启动 ikb-trend-bot 服务，设置开机自启。
3. 在应用权限管理申请接收私聊、接收群内 @ 和以机器人身份发送消息的权限，分别为 im:message.p2p_msg:readonly、im:message.group_at_msg:readonly、im:message:send_as_bot。
4. 在「事件与回调」选择长连接，订阅接收消息事件 im.message.receive_v1。创建版本，确认可用范围包含自己，发布并完成必要审核。
5. 私聊应用机器人，发送终端显示的完整绑定指令。不要把绑定码发到群里。首次绑定后仅响应绑定账号。群聊使用前还需将应用机器人加入群。

~~~bash
cd /opt/Ikb-Trend
bash install-bot.sh
~~~

默认在原会话回复。若希望统一通过已配置的群机器人回复，且群成员可以查看所有查询结果，可开启群回复。即使私聊发指令，结果也会进入 .feishu 指向的群。

~~~bash
cd /opt/Ikb-Trend
touch .bot-group-replies
systemctl restart ikb-trend-bot
~~~

关闭群回复可把 .bot-group-replies 改名为 .bot-group-replies.off 后重启服务。切换回复方式不会重新绑定账号。

## 4. 日常指令

私聊直接发指令，群里先 @应用机器人。第一次建议发送「状态」。

| 指令 | 返回内容 |
| --- | --- |
| 新闻 | 实时全部关键词匹配新闻，按话题分组 |
| 精选 | 最多 20 条实时精选 |
| 今日汇总 | 当天全部匹配新闻，长报告分卡发送 |
| 热榜 | 每个平台前 5 条 |
| AI、科技 | 分别查询相关主题，最多 20 条 |
| GitHub | 当日热门前三和原项目链接 |
| 状态、帮助 | 最近采集记录或指令说明 |

手动查询不消耗定时推送次数。采集任务冲突时请稍后再试。GitHub 项目说明保留原文。

## 5. 可选，模型精选

默认无需 API Key。未配置模型或调用失败时按排名、上榜次数排序并做标题去重。启用后，精选会把最多 150 条候选标题发送给所选模型服务，可能产生费用。完整报告不依赖模型。

编辑服务器本地 config/config.yaml 文件中已有的 ai 段，保留其他字段。示例使用 DeepSeek，模型名以账号实际可用列表为准。

~~~yaml
ai:
  model: "deepseek/deepseek-v4-flash"
  api_base: "https://api.deepseek.com"
  api_key: ""
~~~

建议保留 api_key 为空，将密钥单独写入项目目录的 .ai-key 文件并设置权限 600。已有 .ai-key 时精选优先读取它。也可以通过进程环境变量 AI_API_KEY 提供密钥。脚本不会自动加载 .env。消息标为「AI 精选」时才表示使用了模型结果。

## 6. 检查与维护

~~~bash
cd /opt/Ikb-Trend
systemctl is-active ikb-trend-bot
test -s .bot-owner && echo "已绑定"
journalctl -u ikb-trend-bot -n 20 --no-pager
~~~

- 服务在线但没有回复时，核对应用发布范围、事件订阅、绑定状态和权限。鉴权错误 21001 表示平台策略拒绝令牌申请，具体原因请咨询飞书支持。
- 更新前备份本地配置、绑定文件和 push-data。修改机器人代码后重启服务。旧版 /opt/TrendRadar 部署对应的服务名为 trendradar-bot。
- 不要公开日志中的连接参数、绑定码、Webhook、App Secret 或 API Key。不要把运行目录整体上传。仓库只提供配置模板，.gitignore 排除了本地配置、凭据、数据库、输出目录和虚拟环境。
