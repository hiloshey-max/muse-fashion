import os
import subprocess
import sys
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from pathlib import Path
from PIL import Image, ImageTk, ImageOps
import muse as m

def panel(db):
    win=tk.Tk()
    win.title("Muse  /  服装视频工作台")
    win.geometry("1080x735")
    win.minsize(950,650)
    bg="#f2f5f5"
    win.configure(bg=bg)
    font=("Microsoft YaHei UI",10)
    win.option_add("*Font",font)
    st=ttk.Style()
    st.theme_use("clam")
    st.configure(".",font=font,background=bg,foreground="#173335")
    st.configure("Treeview",rowheight=32,background="white",fieldbackground="white",borderwidth=0)
    st.configure("Treeview.Heading",background="#e0e8e8",padding=5,relief="flat")
    st.map("Treeview",background=[("selected","#17665d")],foreground=[("selected","white")])
    st.configure("TButton",padding=(9,6),background="white",borderwidth=1)
    st.configure("Go.TButton",background="#17665d",foreground="white")
    st.map("Go.TButton",background=[("active","#0c4846")])
    win.report_callback_exception=lambda typ,exc,tb:messagebox.showerror("请检查",str(exc),parent=win)
    def bar(parent):
        b=ttk.Frame(parent)
        b.pack(fill="x",pady=6)
        return b
    def btn(parent,label,cmd,primary=False):
        ttk.Button(parent,text=label,command=cmd,style="Go.TButton" if primary else "TButton").pack(side="left",padx=(0,6))
    def table(parent,cols,widths,rows):
        wrap=ttk.Frame(parent)
        wrap.pack(fill="both",expand=True)
        tree=ttk.Treeview(wrap,show="headings",columns=cols,height=rows,selectmode="browse")
        for i,(c,w) in enumerate(zip(cols,widths)):
            tree.heading(c,text=c)
            tree.column(c,width=w,anchor="w",stretch=i==2)
        scroll=ttk.Scrollbar(wrap,orient="vertical",command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right",fill="y")
        tree.pack(side="left",expand=True,fill="both")
        return tree
    def chosen(tree):
        m.require(tree.selection(),"请先选择一行。")
        return tree.selection()[0]
    def current():
        return m.job(db,int(chosen(tasks)))
    def refresh():
        for tree,rows,keys in [(acc,m.accounts(db),("name","state","note","sent7","updated")),
                                (tasks,m.jobs(db),("id","account","title","status"))]:
            sel=tree.selection()
            tree.delete(*tree.get_children())
            for r in rows:
                tree.insert("","end",iid=str(r[0]),values=tuple(r[k] for k in keys))
            if sel and tree.exists(sel[0]):
                tree.selection_set(sel[0])
            elif rows:
                tree.selection_set(str(rows[0][0]))
        preview()
    def preview(*_):
        if not tasks.selection():return
        j=current()
        msg.configure(state="normal")
        msg.delete("1.0","end")
        msg.insert("1.0",f"#{j['id']}   {j['account']}  ·  {j['title']}\n{Path(j['image']).name}\n\n{j['prompt']}")
        msg.configure(state="disabled")
        try:
            with Image.open(j["image"]) as im:
                photo=ImageTk.PhotoImage(ImageOps.contain(im,(122,180)))
            thumb.configure(image=photo,text="")
            thumb.image=photo
        except OSError:
            thumb.configure(image="",text="图片失效")
    def create():
        s=simpledialog.askstring("新账号","输入本机别名，例如 女装店。请勿填写密码。",parent=win)
        if s:
            m.add(db,s.strip())
            refresh()
            acc.selection_set(s.strip())
            acc.see(s.strip())
    def edit():
        a=m.account(db,chosen(acc))
        dialog=tk.Toplevel(win)
        dialog.title("更新账号  /  "+a["name"])
        dialog.transient(win)
        dialog.grab_set()
        ttk.Label(dialog,text="按 Muse 网页实际情况更新，额度不会自动同步。").pack(padx=18,pady=10)
        opt=ttk.Combobox(dialog,values=m.STATES,state="readonly")
        opt.set(a["state"])
        opt.pack(fill="x",padx=18)
        ttk.Label(dialog,text="额度与重置时间备注（请勿填登录信息）").pack(pady=(14,4))
        note=ttk.Entry(dialog,width=48)
        note.insert(0,a["note"])
        note.pack(fill="x",padx=18)
        def save():
            m.update(db,a["name"],opt.get(),note.get())
            dialog.destroy()
            refresh()
        ttk.Button(dialog,text="保存",command=save).pack(pady=14)
    def new():
        name=chosen(acc)
        img=filedialog.askopenfilename(title="选择商品图片",filetypes=[("商品图片","*.png *.jpg *.jpeg *.webp")])
        if not img:return
        prompt=filedialog.askopenfilename(title="选择提示词 TXT",filetypes=[("提示词","*.txt")])
        if not prompt:return
        number=m.draft(db,name,Path(prompt).stem,img,Path(prompt).read_text(encoding="utf-8-sig"))
        refresh()
        tasks.selection_set(str(number))
        tasks.see(str(number))
    def change():
        j=current()
        name=chosen(acc)
        if messagebox.askyesno("改派草稿",f"将 #{j['id']} 从 {j['account']} 改派给 {name}？",parent=win):
            m.assign(db,j["id"],name)
            refresh()
    def run():
        j=current()
        m.require(j["status"]==m.DRAFT,"仅草稿可提交。")
        m.require(m.account(db,j["account"])["state"]=="可用","请先登录并核对额度，关闭该账号窗口后更新状态为可用。")
        if messagebox.askokcancel("打开 Muse",f"任务 #{j['id']} 将使用账号 {j['account']}。\n请先关闭该账号的登录窗口。接下来可核对网页账号并决定是否上传。",default="cancel"):
            subprocess.Popen([sys.executable,"-X","utf8",str(Path(m.__file__).resolve()),"submit",str(j["id"]),j["account"]])
    def view():
        j=current()
        m.browse(m.account(db,j["account"]),j["link"] or m.HOME)
    def record():
        j=current()
        targets={m.BUSY:[m.UNCERTAIN],m.UNCERTAIN:[m.SENT,m.DONE,m.FAILED],m.SENT:[m.DONE,m.FAILED]}
        m.require(j["status"] in targets,"此状态无需核对。")
        dialog=tk.Toplevel(win)
        dialog.transient(win)
        dialog.grab_set()
        dialog.title("登记结果")
        ttk.Label(dialog,text=f"任务 #{j['id']}   {j['account']}  /  {j['status']}\n请先查看 Muse 记录。若准备过程已中断，可标记待核对。").pack(padx=15,pady=14)
        def store(target):
            m.mark(db,j["id"],target)
            dialog.destroy()
            refresh()
        row=bar(dialog)
        for t in targets[j["status"]]:
            btn(row,t,lambda target=t:store(target))
    body=ttk.Frame(win,padding=(22,14))
    body.pack(fill="both",expand=True)
    top=bar(body)
    ttk.Label(top,text="Muse   /   服装视频工作台",font=(font[0],17,"bold")).pack(side="left")
    ttk.Label(top,text="本机资料分开保存    ·    只使用任务绑定的账号",foreground="#456665").pack(side="right")
    ab=bar(body)
    btn(ab,"新增账号",create)
    btn(ab,"打开 / 登录 Muse",lambda:m.browse(m.account(db,chosen(acc))),True)
    btn(ab,"更新状态与额度",edit)
    btn(ab,"刷新",refresh)
    acc=table(body,["账号别名","手动状态","额度与重置时间备注","近 7 天发送","上次更新"],[130,110,210,110,175],3)
    ttk.Label(body,text="先在各自窗口登录并核对额度，关闭该窗口后标为可用。发送数只统计本机记录，不代表扣款或剩余额度。",foreground="#476363").pack(anchor="w",pady=7)
    low=ttk.Frame(body)
    low.pack(fill="both",expand=True,pady=(6,0))
    left=ttk.Frame(low,width=460)
    left.pack(side="left",fill="both",expand=True,padx=(0,14))
    right=ttk.Frame(low,width=390)
    right.pack(side="left",fill="both",expand=True)
    row=bar(left)
    btn(row,"导入图片和提示词",new)
    btn(row,"改派给上方账号",change)
    tasks=table(left,["编号","账号","视频任务","状态"],[52,86,190,85],6)
    row=bar(left)
    btn(row,"核对并提交",run,True)
    btn(row,"查看会话",view)
    btn(row,"登记结果",record)
    ttk.Label(right,text="任务预览",font=(font[0],12,"bold")).pack(anchor="w",pady=10)
    area=ttk.Frame(right)
    area.pack(expand=True,fill="both")
    thumb=ttk.Label(area)
    thumb.pack(side="left",anchor="n",padx=(0,8))
    msg=tk.Text(area,width=29,height=12,wrap="char",font=font,relief="flat",padx=9,pady=9,spacing2=3,fg="#173335")
    sb=ttk.Scrollbar(area,command=msg.yview)
    msg.configure(yscrollcommand=sb.set)
    sb.pack(side="right",fill="y")
    msg.pack(fill="both",expand=True)
    tasks.bind("<<TreeviewSelect>>",preview)
    refresh()
    version=db.execute("pragma data_version").fetchone()[0]
    def watch():
        nonlocal version
        latest=db.execute("pragma data_version").fetchone()[0]
        if version!=latest:
            refresh()
            version=latest
        win.after(2000,watch)
    watch()
    win.mainloop()
