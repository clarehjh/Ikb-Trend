"""Feishu event listener. Run from the TrendRadar project root."""
import json
import re
import secrets
import sqlite3
import threading
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import requests

HELP = "可用指令：新闻、精选、热榜、AI、科技、今日汇总、GitHub、状态、帮助。群里请先 @我。"
OWNER = Path(".bot-owner")
PAIR = Path(".bot-pair")
pool = ThreadPoolExecutor(1)
guard = threading.Lock()
seen = {}
busy = False
aliases = {"精选":"精选","ai精选":"精选","新闻":"新闻","最新新闻":"新闻","热榜":"热榜","ai":"AI","科技":"科技",
           "今日汇总":"今日汇总","github":"GitHub","状态":"状态","帮助":"帮助","help":"帮助"}


def reply(mid, text):
    if Path(".bot-group-replies").is_file():
        url = Path(".feishu").read_text().strip()
        if not re.fullmatch(r"https://open[.]feishu[.]cn/open-apis/bot/v2/hook/[A-Za-z0-9_-]+",url):
            raise RuntimeError("请检查 .feishu 地址")
        if isinstance(text,list):
            for i,part in enumerate(text):
                if i:
                    time.sleep(1.2)
                card={"schema":"2.0","body":{"elements":[{"tag":"markdown","content":part}]}}
                res=requests.post(url,json={"msg_type":"interactive","card":card},timeout=20,allow_redirects=False)
                res.raise_for_status()
                body=res.json()
                code=body.get("code",body.get("StatusCode"))
                if code!=0:
                    raise RuntimeError("群卡片失败 "+str(code))
            print("分类报告发送成功",len(text))
            return
        for i in range(0,len(text),3500):
            if i:
                time.sleep(1)
            res = requests.post(url,json={"msg_type":"text","content":{"text":"Ikb-Trend · 查询结果\n"+text[i:i+3500]}},
                                timeout=15,allow_redirects=False)
            res.raise_for_status()
            body=res.json()
            code=body.get("code",body.get("StatusCode"))
            if code!=0:
                raise RuntimeError("群推送失败 "+str(code))
        print("群推送成功")
        return
    if isinstance(text,list):
        text="\n".join(text)
    api = "https://open.feishu.cn/open-apis/"
    auth = requests.post(api+"auth/v3/tenant_access_token/internal", json=credentials, timeout=10).json()
    if auth.get("code") != 0:
        raise RuntimeError("鉴权失败 " + str(auth.get("code")))
    for i in range(0,len(text),3800):
        res = requests.post(api+"im/v1/messages/"+mid+"/reply",
            headers={"Authorization":"Bearer "+auth["tenant_access_token"]},
            json={"msg_type":"text","content":json.dumps({"text":text[i:i+3800]},ensure_ascii=False)},
            timeout=15).json()
        if res.get("code") != 0:
            raise RuntimeError("回复失败 " + str(res.get("code")))


def status():
    files = sorted(Path("push-data/news").glob("????-??-??.db"), reverse=True)
    for path in files[:2]:
        with sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True) as db:
            row = db.execute("SELECT crawl_time,total_items FROM crawl_records WHERE total_items>0 ORDER BY id DESC LIMIT 1").fetchone()
            if row:
                return f"机器人在线。最近一次热榜采集 {path.stem} {row[0]}，共 {row[1]} 条。"
    return "机器人在线，暂无热榜记录。"


def fetch(cmd):
    from trendradar.__main__ import NewsAnalyzer
    app = NewsAnalyzer()
    try:
        app.report_mode = "daily" if cmd=="今日汇总" else "current"
        results, names, failed = app._crawl_data()
        rows = [dict(t,title=title,source_name=names.get(src,src))
                for src, group in results.items() for title,t in group.items()]
        if cmd!="热榜":
            try:
                rss = app._crawl_rss_data()[0]
                rows.extend(t for g in rss or [] for t in g["titles"])
            except Exception as exc:
                print("RSS", type(exc).__name__)
        return rows, {}, len(failed)
    finally:
        app.ctx.cleanup()


def render(cmd, rows, ai, failed):
    from trendradar.digest import select, clean
    pattern = r"(?<![a-z])ai(?![a-z])|人工智能|大模型|智能体|GPT|Claude|Gemini|DeepSeek|OpenAI|通义|豆包|机器人"
    if cmd=="科技":
        pattern += "|芯片|半导体|科技|苹果|华为|手机|英伟达|航天|量子|自动驾驶|计算机|软件|开源|互联网"
    if cmd=="热榜":
        from trendradar.digest import platform_cards
        return platform_cards(rows,failed)
    unique = {}
    def score(t):
        return (max(1,t.get("count") or 1)**0.5)/(4+min(t.get("ranks") or [12]))
    for t in sorted(rows,key=score,reverse=True):
        if cmd in ("AI","科技") and not re.search(pattern,t["title"],re.I):
            continue
        unique.setdefault(re.sub(r"\W","",t["title"].lower()),t)
    rows = list(unique.values())
    limit = 20
    chosen = None
    label = "AI 精选" if chosen else "热度排序"
    lines = [f"{cmd} · {label}"] if rows else ["这次没有匹配的新闻。"]
    if failed:
        lines.append(f"有 {failed} 个热榜平台未能刷新。")
    for i,t in enumerate(chosen or rows[:limit],1):
        url = t.get("url") or t.get("mobileUrl") or t.get("mobile_url") or ""
        if not re.fullmatch(r"https?://[^\s<>]{1,500}",url):
            url = ""
        lines.append(f"{i}. {clean(t['title'])[:110]} · {clean(t.get('source_name') or 'RSS')[:24]}\n{url}")
    return "\n".join(lines)


def query(cmd):
    if cmd=="帮助":
        return HELP
    if cmd=="状态":
        return status()
    if cmd=="GitHub":
        from trendradar.digest import trending
        return ["\n".join(trending())]
    import fcntl
    with open(".run.lock","a") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            return "正在采集，请稍后重试。"
        if cmd in ("新闻","今日汇总","精选"):
            from trendradar.digest import manual
            return manual(cmd)
        data = fetch(cmd)
    return render(cmd,*data)


def work(mid,cmd,notice):
    global busy
    try:
        try:
            answer = notice or query(cmd)
        except Exception as exc:
            print("查询失败",type(exc).__name__)
            answer = "查询失败，请查看服务器服务日志。"
        reply(mid,answer)
    except Exception as exc:
        print(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__)
    finally:
        with guard:
            busy = False


def receive(data):
    global busy
    event = data.event
    m = event.message
    if event.sender.sender_type!="user" or m.message_type!="text":
        return
    uid = event.sender.sender_id.open_id
    if not uid or m.chat_type not in ("p2p","group"):
        return
    text = json.loads(m.content).get("text","").strip()
    if m.chat_type=="group":
        if not m.mentions:
            return
        for mention in m.mentions:
            text = text.replace(mention.key,"").strip()
    with guard:
        now = time.time()
        for key in list(seen):
            if seen[key]<now:
                del seen[key]
        if m.message_id in seen:
            return
        notice = None
        if OWNER.exists():
            if OWNER.read_text().strip()!=uid:
                return
        elif m.chat_type=="p2p" and PAIR.exists():
            code = PAIR.read_text().strip()
            if not code or not secrets.compare_digest(text.replace(" ","").encode(),("绑定"+code).encode()):
                return
            with OWNER.open("x") as f:
                f.write(uid)
            PAIR.unlink()
            notice = "绑定成功。"+HELP
        else:
            return
        seen[m.message_id]=now+3600
        if busy:
            print("已有任务，跳过重复指令")
            return
        busy=True
        pool.submit(work,m.message_id,aliases.get(text.lower(),"帮助"),notice)


if __name__=="__main__":
    import lark_oapi as lark
    credentials=json.loads(Path(".bot-config").read_text())
    handler=lark.EventDispatcherHandler.builder("","").register_p2_im_message_receive_v1(receive).build()
    lark.ws.Client(credentials["app_id"],credentials["app_secret"],event_handler=handler,
                   log_level=lark.LogLevel.ERROR).start()


