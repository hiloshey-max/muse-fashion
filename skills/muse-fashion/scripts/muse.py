"""Local Muse accounts and single-job web submission. No background service."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
from urllib.parse import urlsplit
import uuid
from contextlib import closing

ROOT = Path(os.environ["LOCALAPPDATA"]) / "MuseFashion"
CHROME = Path(os.environ["ProgramFiles"]) / "Google/Chrome/Application/chrome.exe"
HOME = "https://muse.ai/"
NEW = HOME + "thread/new"
DRAFT, BUSY, UNCERTAIN, SENT, DONE, FAILED = "草稿", "准备中", "待核对", "已发送", "已完成", "未生成"
STATES = ["待核实", "可用", "已达限额", "暂停"]
ATTACH = 'button[aria-label*="remove attachment" i]:visible,button[aria-label*="移除附件"]:visible,button[aria-label*="删除附件"]:visible,[role="button"][aria-label*="Remove attachment" i]:visible'
SEND = ','.join('button'+s+':visible' for s in (
    '[data-testid="hatch-composer-send-button"]','[data-testid="composer-send-button"]',
    '[aria-label="Send"]','[aria-label="Send message"]','[aria-label="发送"]','[aria-label="发送消息"]'))
def require(condition, message):
    if not condition:
        raise ValueError(message)

def connect():
    ROOT.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(ROOT/"tasks.db", timeout=8)
    db.row_factory = sqlite3.Row
    db.executescript("""
        PRAGMA foreign_keys=ON;
        CREATE TABLE IF NOT EXISTS accounts(
            name TEXT PRIMARY KEY COLLATE NOCASE, profile TEXT UNIQUE NOT NULL,
            state TEXT DEFAULT '待核实', note TEXT DEFAULT '', updated TEXT DEFAULT (datetime('now','localtime')));
        CREATE TABLE IF NOT EXISTS jobs(
            id INTEGER PRIMARY KEY, account TEXT REFERENCES accounts(name), title TEXT, image TEXT,
            digest TEXT, prompt TEXT, status TEXT DEFAULT '草稿', link TEXT DEFAULT '',
            created TEXT DEFAULT (datetime('now','localtime')), sent TEXT);
        CREATE UNIQUE INDEX IF NOT EXISTS active ON jobs(account) WHERE status='准备中';
    """)
    return db

def account(db, name):
    a = db.execute("SELECT * FROM accounts WHERE name=?", (name,)).fetchone()
    require(a, "找不到账号别名，请先新增。")
    return a

def add(db, name):
    require(re.fullmatch(r'[\w-]{1,30}', name), "请用 1 至 30 个汉字、字母、数字、下划线或短横线作为别名。")
    with db:
        db.execute("INSERT INTO accounts(name,profile) VALUES(?,?)", (name, uuid.uuid4().hex))

def update(db, name, state, note):
    require(state in STATES and len(note)<=120, "请选择账号状态，备注最多 120 字。")
    account(db, name)
    with db:
        db.execute("UPDATE accounts SET state=?,note=?,updated=datetime('now','localtime') WHERE name=?",
                   (state,note,name))

def accounts(db):
    return db.execute("""SELECT name,state,note,updated,
        (SELECT count(*) FROM jobs WHERE account=name AND sent >= datetime('now','localtime','-7 days')) AS sent7
        FROM accounts ORDER BY name""").fetchall()

def jobs(db):
    return db.execute("SELECT id,account,title,status,created,sent,link FROM jobs ORDER BY id DESC").fetchall()

def job(db, number):
    item = db.execute("SELECT * FROM jobs WHERE id=?", (number,)).fetchone()
    require(item, "任务不存在。")
    return item

def picture(path):
    from PIL import Image
    require(path.is_file() and path.stat().st_size <= 40*1024**2, "图片不存在或大于 40 MB。")
    with Image.open(path) as im:
        require(im.format in ("PNG","JPEG","WEBP") and not getattr(im,"is_animated",False), "请选择静态 PNG、JPEG 或 WebP。")
        im.verify()
    return hashlib.sha256(path.read_bytes()).hexdigest()

def draft(db, name, title, image, prompt):
    a = account(db,name)
    path = Path(image).resolve(strict=True)
    digest = picture(path)
    require(title.strip() and prompt.strip() and len(prompt)<=10000, "请填写片名及提示词，提示词最多 10000 字。")
    with db:
        return db.execute("INSERT INTO jobs(account,title,image,digest,prompt) VALUES(?,?,?,?,?)",
            (a["name"],title.strip(),str(path),digest,prompt.strip())).lastrowid

def assign(db, number, name):
    a = account(db,name)
    with db:
        require(db.execute("UPDATE jobs SET account=? WHERE id=? AND status=?", (a['name'],number,DRAFT)).rowcount,
                "只能改派草稿。")

def transition(db, number, before, after, link=""):
    with db:
        require(db.execute("""UPDATE jobs SET status=?,link=CASE WHEN ?='' THEN link ELSE ? END,
          sent=CASE WHEN ?='已发送' THEN coalesce(sent,datetime('now','localtime')) ELSE sent END
          WHERE id=? AND status=?""",(after,link,link,after,number,before)).rowcount==1, "任务状态已变化，请刷新。")

def mark(db, number, target):
    current = job(db,number)["status"]
    valid = {BUSY:[UNCERTAIN],UNCERTAIN:[SENT,DONE,FAILED],SENT:[DONE,FAILED]}
    require(target in valid.get(current,[]), "请先核对网页。只可处理卡住、待核对或已发送的任务。")
    transition(db,number,current,target)

def profile(a):
    require(re.fullmatch("[a-f0-9]{32}",a['profile']),"无效的资料夹编号。")
    return ROOT/"profiles"/a['profile']

def thread(url):
    u=urlsplit(url)
    return u.scheme=="https" and u.netloc=="muse.ai" and re.fullmatch(r"/thread/[\w-]+/?",u.path)

def browse(a, url=HOME):
    require(url==HOME or thread(url),"只允许访问 Muse 官网或对应会话。")
    path=profile(a)
    path.mkdir(parents=True, exist_ok=True)
    subprocess.Popen([str(CHROME),f"--user-data-dir={path}","--no-first-run","--no-default-browser-check","--new-window",url])

def reserve(db,number,expected):
    with db:
        db.execute("BEGIN IMMEDIATE")
        j=job(db,number)
        require(j["account"]==expected and j["status"]==DRAFT,"账号不匹配，或任务已处理。请刷新。")
        a=account(db,expected)
        require(a["state"]=="可用","请先登录并核对账号、额度，在账号管理中标为可用。")
        require(not db.execute("SELECT 1 FROM jobs WHERE account=? AND status IN (?,?)",(expected,BUSY,UNCERTAIN)).fetchone(),
                "此账号有正在准备或待核对的任务，请先查看。")
        require(picture(Path(j['image']))==j['digest'],"图片已变化，请重新建稿。")
        db.execute("UPDATE jobs SET status=? WHERE id=?",(BUSY,number))
        return a,j

def clean_page(page):
    require(page.url.rstrip('/')==NEW,"没有进入 Muse 新对话，请检查登录或页面地址。")
    field = page.locator('textarea:visible')
    field.first.wait_for(state="visible",timeout=15000)
    require(field.count()==1 and field.input_value()=="" and page.locator(ATTACH).count()==0,
            "输入框不唯一或已有草稿、附件，已停止。")
    inputs=page.locator('input[type=file]')
    require(inputs.count()==1, "未找到唯一的附件上传控件，已停止。")
    return field,inputs

def send_one(db, page, j, confirm):
    number=j["id"]
    field,files=clean_page(page)
    if not confirm(j):
        return False
    field,files=clean_page(page)
    img=Path(j["image"])
    data=img.read_bytes()
    require(hashlib.sha256(data).hexdigest()==j["digest"],"文件内容改变。")
    from mimetypes import guess_type
    require(account(db,j["account"])["state"]=="可用" and job(db,number)["status"]==BUSY, "账号或任务状态已改变。")
    files.set_input_files({"name":img.name,"mimeType":guess_type(img.name)[0] or 'image/png',"buffer":data})
    badge=page.locator(ATTACH)
    badge.first.wait_for(state="visible",timeout=30000)
    field.fill(j["prompt"])
    button=page.locator(SEND)
    button.first.wait_for(state="visible",timeout=15000)
    from playwright.sync_api import expect
    expect(button).to_be_enabled(timeout=45000)
    require(page.url.rstrip('/')==NEW and badge.count()==1 and button.count()==1 and
            field.input_value().replace('\r\n','\n')==j['prompt'].replace('\r\n','\n'),"附件或提示词无法核对，已停止。")
    require(account(db,j["account"])["state"]=="可用","账号状态已改变。")
    # Commit the uncertainty marker before the only send attempt, even if Chrome crashes.
    transition(db, number, BUSY, UNCERTAIN)
    button.click(timeout=8000)
    for _ in range(60):
        page.wait_for_timeout(500)
        if thread(page.url) and urlsplit(page.url).path.rstrip('/')!='/thread/new' and field.count()==1 and not field.input_value():
            transition(db,number,UNCERTAIN,SENT,"https://muse.ai"+urlsplit(page.url).path)
            return True
    raise ValueError("网页未明确返回会话，请在 Muse 核对记录，不要再次提交。")

def submit(db, number, expected):
    from playwright.sync_api import sync_playwright, Error
    import tkinter as tk
    from tkinter import messagebox
    root=tk.Tk()
    root.withdraw()
    root.attributes("-topmost",True)
    def confirm(j):
        return messagebox.askokcancel("核对 Muse 账号与本次上传",
            f"账号别名  {j['account']}    任务 #{number}  {j['title']}\n图片  {j['image']}\n\n{j['prompt']}\n\n"
            "请核对浏览器里的实际账号。确定后将向 Muse 上传此图和提示词、发送一次，可能消耗额度。",parent=root,default="cancel")
    try:
        a,j=reserve(db,number,expected)
        try:
            with sync_playwright() as pw:
                ctx=pw.chromium.launch_persistent_context(str(profile(a)),executable_path=str(CHROME),
                    headless=False,no_viewport=True,accept_downloads=True)
                try:
                    page=ctx.pages[0] if ctx.pages else ctx.new_page()
                    page.set_default_timeout(15000)
                    page.goto(NEW,wait_until="domcontentloaded",timeout=45000)
                    sent=send_one(db,page,j,confirm)
                finally:
                    ctx.close()
            if sent:
                # Use normal Chrome for the result so downloads survive closing the browser.
                browse(a,job(db,number)["link"])
                messagebox.showinfo("已发送","已打开对应会话。请在 Muse 核对生成进度、下载成片，再回面板登记结果。",parent=root)
        finally:
            if job(db,number)["status"]==BUSY:
                transition(db,number,BUSY,DRAFT)
    except Exception as exc:
        status=job(db,number)['status']
        if status in (SENT,DONE):
            messagebox.showinfo("已发送","请在面板点击查看会话，检查进度和下载结果。",parent=root)
            return
        reason=str(exc) if not isinstance(exc,Error) else "无法操作网页。请检查登录、是否已关闭该账号的其他窗口，以及网页是否改版。"
        messagebox.showerror("已停止",f"{reason}\n任务状态为 {status}。若已上传，附件可能留在网页。发送结果不明时先查历史记录。",parent=root)
        raise SystemExit(1)
    finally:
        root.destroy()

def main():
    p=argparse.ArgumentParser(description="Muse 服装视频 · 本机管理")
    sub=p.add_subparsers(dest="cmd",required=True)
    for cmd,args in {"list":[],"panel":[],"add":["name"],"open":["name"],"update":["name","state","note"],
                     "draft":["name","title","image","prompt_file"],"show":["id"],"assign":["id","name"],
                     "submit":["id","name"],"mark":["id","state"],"view":["id"]}.items():
        s=sub.add_parser(cmd)
        for arg in args:
            s.add_argument(arg,type=int if arg=="id" else str)
    v=p.parse_args()
    with closing(connect()) as db:
        if v.cmd=="panel":
            from panel import panel
            panel(db)
        elif v.cmd=="list":
            print(json.dumps(dict(accounts=list(map(dict,accounts(db))),jobs=list(map(dict,jobs(db)))),ensure_ascii=False,indent=2))
        elif v.cmd=="add": add(db,v.name)
        elif v.cmd=="open": browse(account(db,v.name))
        elif v.cmd=="update": update(db,v.name,v.state,v.note)
        elif v.cmd=="draft": print(draft(db,v.name,v.title,v.image,Path(v.prompt_file).read_text(encoding="utf-8-sig")))
        elif v.cmd=="show": print(json.dumps(dict(job(db,v.id)),ensure_ascii=False,indent=2))
        elif v.cmd=="assign": assign(db,v.id,v.name)
        elif v.cmd=="submit": submit(db,v.id,v.name)
        elif v.cmd=="mark": mark(db,v.id,v.state)
        elif v.cmd=="view":
            j=job(db,v.id)
            browse(account(db,j["account"]),j["link"] or HOME)

if __name__=="__main__":
    sys.modules["muse"]=sys.modules[__name__]
    try:
        main()
    except (ValueError,OSError,sqlite3.Error) as exc:
        sys.exit(str(exc))
