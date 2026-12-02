
import os, sqlite3, time, asyncio, logging
from pathlib import Path
import discord
from discord.ext import commands
logging.basicConfig(level=logging.INFO)
ROOT=Path(__file__).parent
DATA=Path(os.getenv("DATA_DIR","/data"))
DATA.mkdir(parents=True,exist_ok=True)
db=sqlite3.connect(DATA/"vanilla_v2.db")
db.row_factory=sqlite3.Row
db.executescript("""
CREATE TABLE IF NOT EXISTS employees(g INTEGER,u INTEGER,name TEXT,channel INTEGER,card INTEGER,started INTEGER,rate INTEGER,seconds INTEGER DEFAULT 0,earned INTEGER DEFAULT 0,PRIMARY KEY(g,u));
CREATE TABLE IF NOT EXISTS applications(id INTEGER PRIMARY KEY AUTOINCREMENT,g INTEGER,u INTEGER,name TEXT,position TEXT,details TEXT,status TEXT DEFAULT 'pending',message INTEGER);
CREATE TABLE IF NOT EXISTS payments(id INTEGER PRIMARY KEY,g INTEGER,u INTEGER,amount INTEGER,reviewer TEXT,stamp INTEGER);
""")
REG=1577717059641544847
REV=1577740370035474645
CATEGORY="📁 Vanilla | Složky zaměstnanců"
RATES={"Vedení Security":60000,"Security":50000,"Zk.security":45000,"Hlavní barman":55000,"Barman":45000,"Zk.barman":40000,"DJ":50000,"Pokladník":30000,"Tanečnice":80000,"Manažer":70000}
POSITIONS={"Zk.security":["Zk.security","Sekuriťáci","Vanilla Tým"],"Zk.barman":["Zk.barman","Barman/ky","Vanilla Tým"],"Tanečnice":["Tanečnice","Tanečnice.","Vanilla Tým"],"DJ":["DJ","Vanilla Tým"],"Pokladník":["Pokladník","Vanilla Tým"]}
locks={}
def lock(g,u): return locks.setdefault((g,u),asyncio.Lock())
def one(sql,args=()): return db.execute(sql,args).fetchone()
def write(sql,args=()):
    c=db.execute(sql,args); db.commit(); return c
def owner(m): return any(r.name.casefold() in ("majitel","spolumajitel") for r in m.roles)
def role(g,n): return discord.utils.get(g.roles,name=n)
def position(m):
    if owner(m): return ("Vedení",0)
    names={r.name.casefold() for r in m.roles}
    return next(((n,v) for n,v in RATES.items() if n.casefold() in names),("Bez pozice",0))
def money(n): return f"${n:,}".replace(","," ")
def duration(n): return f"{n//3600} h {(n%3600)//60} min {n%60} s"
def employee(g,u): return one("SELECT * FROM employees WHERE g=? AND u=?",(g,u))
def paid(g,u): return one("SELECT COALESCE(SUM(amount),0) AS n FROM payments WHERE g=? AND u=?",(g,u))["n"]
async def respond(i,s):
    if i.response.is_done(): await i.followup.send(s,ephemeral=True)
    else: await i.response.send_message(s,ephemeral=True)
async def defer(i): await i.response.defer(ephemeral=True,thinking=True)
def card(g,e,m):
    pos,rate=position(m) if m else ("Neznámá",0)
    total=paid(g.id,e["u"])
    last=one("SELECT * FROM payments WHERE g=? AND u=? ORDER BY id DESC LIMIT 1",(g.id,e["u"]))
    balance=e["earned"]-total
    em=discord.Embed(title="🦄 VANILLA UNICORN | Pracovní karta",description=f"**{e['name']}** • <@{e['u']}>",color=0x9b59b6)
    for k,v in [("Pozice",pos),("Směna",f"🟢 Od <t:{e['started']}:R>" if e["started"] else "🔴 Ukončena"),("Odpracováno",duration(e["seconds"])),("Hodinová sazba",money(rate)),("Celkem vyděláno",money(e["earned"])),("Celkem vyplaceno",money(total)),("K vyplacení",money(balance)),("Stav výplaty","🔴 NEVYPLACENO" if balance else ("🟢 VYPLACENO" if last else "Bez výplaty"))]:
        em.add_field(name=k,value=v)
    if last: em.add_field(name="Poslední výplata",value=f"{money(last['amount'])} • {last['reviewer']} • <t:{last['stamp']}:f>",inline=False)
    return em
async def refresh(g,u):
    e=employee(g.id,u)
    if not e: return
    ch=g.get_channel(e["channel"] or 0)
    if not ch: return
    m=g.get_member(u)
    em=card(g,e,m)
    view=WorkView()
    if m and position(m)[0]=="Tanečnice":
        for item in list(view.children):
            if item.custom_id in ("vm2:clothes","vm2:badge"): view.remove_item(item)
    try:
        msg=await ch.fetch_message(e["card"])
        await msg.edit(embed=em,view=view)
    except (discord.NotFound,TypeError):
        msg=await ch.send(embed=em,view=view)
        write("UPDATE employees SET card=? WHERE g=? AND u=?",(msg.id,g.id,u))
async def folder(g,m,name):
    e=employee(g.id,m.id)
    cat=discord.utils.get(g.categories,name=CATEGORY)
    if not cat: cat=await g.create_category(CATEGORY)
    perms={g.default_role:discord.PermissionOverwrite(view_channel=False),g.me:discord.PermissionOverwrite(view_channel=True,send_messages=True,read_message_history=True),m:discord.PermissionOverwrite(view_channel=True,send_messages=False,read_message_history=True)}
    for r in g.roles:
        if r.name.casefold() in ("majitel","spolumajitel","admin"):
            perms[r]=discord.PermissionOverwrite(view_channel=True,send_messages=r.name.casefold()!="admin",read_message_history=True)
    ch=g.get_channel(e["channel"] or 0) if e else None
    if not ch: ch=next((c for c in cat.text_channels if c.topic==f"vanilla:{m.id}"),None)
    if not ch: ch=await g.create_text_channel(f"📁-{m.display_name[:55]}",category=cat,topic=f"vanilla:{m.id}",overwrites=perms)
    else: await ch.edit(overwrites=perms)
    write("INSERT INTO employees(g,u,name,channel) VALUES(?,?,?,?) ON CONFLICT(g,u) DO UPDATE SET name=excluded.name,channel=excluded.channel",(g.id,m.id,name,ch.id))
    await refresh(g,m.id)
    return ch
class SafeView(discord.ui.View):
    async def on_error(self,i,error,item):
        logging.error("Interaction error",exc_info=(type(error),error,error.__traceback__))
        await respond(i,"Operace selhala. Vedení může zkontrolovat Railway logy.")
class RegisterModal(discord.ui.Modal,title="Registrace Vanilla Unicorn"):
    age=discord.ui.TextInput(label="OOC věk",max_length=3)
    name=discord.ui.TextInput(label="IC jméno a příjmení",max_length=80)
    dob=discord.ui.TextInput(label="IC datum narození",max_length=40)
    phone=discord.ui.TextInput(label="IC telefon",max_length=40)
    async def on_submit(self,i):
        if not str(self.age).isdigit(): return await respond(i,"Věk musí být číslo.")
        await i.response.send_message("Vyber pracovní pozici:",view=PositionView(i.user.id,str(self.name),f"**OOC INFORMACE**\nVěk: {self.age}\n\n**IC INFORMACE**\nJméno: {self.name}\nNarození: {self.dob}\nTelefon: {self.phone}"),ephemeral=True)
class PositionView(SafeView):
    def __init__(self,u,name,details):
        super().__init__(timeout=300); self.u=u; self.name=name; self.details=details
    @discord.ui.select(placeholder="Vyber pozici",options=[discord.SelectOption(label=x) for x in POSITIONS])
    async def select(self,i,s):
        await defer(i)
        if i.user.id!=self.u: return await respond(i,"Toto není tvoje žádost.")
        async with lock(i.guild.id,self.u):
            if one("SELECT id FROM applications WHERE g=? AND u=? AND status='pending'",(i.guild.id,self.u)): return await respond(i,"Žádost už čeká na schválení.")
            if employee(i.guild.id,self.u): return await respond(i,"Už jsi evidovaný zaměstnanec.")
            ch=i.guild.get_channel(REV)
            if not ch: return await respond(i,"Schvalovací kanál nebyl nalezen.")
            a=write("INSERT INTO applications(g,u,name,position,details) VALUES(?,?,?,?,?)",(i.guild.id,self.u,self.name,s.values[0],self.details)).lastrowid
            try:
                msg=await ch.send(embed=application_embed(one("SELECT * FROM applications WHERE id=?",(a,))),view=ReviewView(a))
            except Exception:
                write("DELETE FROM applications WHERE id=?",(a,)); raise
            write("UPDATE applications SET message=? WHERE id=?",(msg.id,a))
            await respond(i,"✅ Žádost byla odeslána.")
def application_embed(a):
    return discord.Embed(title="📋 Žádost o zaměstnání",description=f"<@{a['u']}>\n{a['details']}\n\n**Pozice:** {a['position']}",color=0xf1c40f)
class RegisterView(SafeView):
    def __init__(self): super().__init__(timeout=None)
    @discord.ui.button(label="Vytvořit složku",emoji="➕",style=discord.ButtonStyle.success,custom_id="vm2:register")
    async def register(self,i,b):
        e=employee(i.guild.id,i.user.id)
        if e:
            await defer(i)
            async with lock(i.guild.id,i.user.id):
                if i.guild.get_channel(e["channel"] or 0): return await respond(i,"Složku už máš vytvořenou.")
                ch=await folder(i.guild,i.user,e["name"])
                return await respond(i,f"Obnovená složka: {ch.mention}")
        await i.response.send_modal(RegisterModal())
class ReviewView(SafeView):
    def __init__(self,a):
        super().__init__(timeout=None); self.a=a
        for label,style,action in [("SCHVÁLIT",discord.ButtonStyle.success,"approve"),("NEPROŠEL",discord.ButtonStyle.danger,"reject")]:
            b=discord.ui.Button(label=label,style=style,custom_id=f"vm2:{action}:{a}")
            async def cb(i,action=action): await self.review(i,action)
            b.callback=cb; self.add_item(b)
    async def review(self,i,action):
        await defer(i)
        if not owner(i.user): return await respond(i,"Pouze vedení.")
        a=one("SELECT * FROM applications WHERE id=?",(self.a,))
        if not a or a["g"]!=i.guild.id: return await respond(i,"Žádost nenalezena.")
        async with lock(a["g"],a["u"]):
            a=one("SELECT * FROM applications WHERE id=?",(self.a,))
            if a["status"]!="pending": return await respond(i,"Žádost už byla vyřízena.")
            m=i.guild.get_member(a["u"])
            if action=="approve":
                if not m: return await respond(i,"Člen není na serveru.")
                roles=[role(i.guild,n) for n in POSITIONS[a["position"]]]
                if not all(roles): return await respond(i,"Chybí role: "+", ".join(n for n in POSITIONS[a["position"]] if not role(i.guild,n)))
                await m.add_roles(*roles,reason="Vanilla registrace")
                await folder(i.guild,m,a["name"])
                status="approved"; label="SCHVÁLIL"; color=0x2ecc71
            else:
                if m:
                    try: await m.send("Tvoje žádost do Vanilla Unicorn byla zamítnuta.")
                    except discord.HTTPException: pass
                    await m.kick(reason="Zamítnutá žádost Vanilla")
                status="rejected"; label="ZAMÍTL"; color=0xe74c3c
            write("UPDATE applications SET status=? WHERE id=?",(status,self.a))
            em=application_embed(a); em.color=color; em.add_field(name=label,value=i.user.mention)
            await i.message.edit(embed=em,view=None)
            if action=="approve":
                try: await m.send("Tvoje žádost do Vanilla Unicorn byla schválena.")
                except discord.HTTPException: pass
            await respond(i,"Hotovo.")
def target(i): return one("SELECT * FROM employees WHERE g=? AND channel=?",(i.guild.id,i.channel_id))
class WorkView(SafeView):
    def __init__(self): super().__init__(timeout=None)
    async def shift(self,i,start):
        await defer(i); e=target(i)
        if not e or e["u"]!=i.user.id: return await respond(i,"Směnu může ovládat pouze zaměstnanec.")
        async with lock(e["g"],e["u"]):
            e=employee(e["g"],e["u"]); now=int(time.time())
            if start:
                if e["started"]: return await respond(i,"Směna už běží.")
                pos,rate=position(i.user)
                if not rate: return await respond(i,"Nemáš placenou pracovní roli.")
                write("UPDATE employees SET started=?,rate=? WHERE g=? AND u=?",(now,rate,e["g"],e["u"]))
                msg="🟢 Směna zahájena."
            else:
                if not e["started"]: return await respond(i,"Nemáš aktivní směnu.")
                sec=max(0,now-e["started"]); amount=sec*e["rate"]//3600
                write("UPDATE employees SET started=NULL,seconds=seconds+?,earned=earned+? WHERE g=? AND u=?",(sec,amount,e["g"],e["u"]))
                msg=f"🔴 Směna ukončena. {duration(sec)} • {money(amount)}"
            await refresh(i.guild,e["u"]); await respond(i,msg)
    @discord.ui.button(label="Začít pracovní dobu",style=discord.ButtonStyle.success,custom_id="vm2:start")
    async def start(self,i,b): await self.shift(i,True)
    @discord.ui.button(label="Ukončit pracovní dobu",style=discord.ButtonStyle.danger,custom_id="vm2:stop")
    async def stop(self,i,b): await self.shift(i,False)
    @discord.ui.button(label="Oblečení",emoji="👕",custom_id="vm2:clothes")
    async def clothes(self,i,b):
        await defer(i); e=target(i)
        if not e or (e["u"]!=i.user.id and not owner(i.user)): return await respond(i,"Bez oprávnění.")
        m=i.guild.get_member(e["u"])
        if not m: return await respond(i,"Zaměstnanec není na serveru.")
        pos,_=position(m)
        key,code=("security","ogjejqLRPX") if "security" in pos.lower() else ("barman","2aaMh9eS-r") if "barman" in pos.lower() else ("dj","mG87LK5-zf") if pos=="DJ" else (None,None)
        if not key: return await respond(i,"Pro tuto pozici není uniforma nastavena.")
        em=discord.Embed(title=f"👕 Uniforma | {pos}",description=f"Kód oblečení:\n`{code}`",color=0x9b59b6)
        em.set_image(url=f"attachment://{key}.png")
        await i.followup.send(embed=em,file=discord.File(ROOT/"assets"/f"{key}.png"),ephemeral=True)
    @discord.ui.button(label="Visačka",emoji="🪪",custom_id="vm2:badge")
    async def badge(self,i,b):
        e=target(i)
        if not e or (e["u"]!=i.user.id and not owner(i.user)): return await respond(i,"Bez oprávnění.")
        m=i.guild.get_member(e["u"])
        if not m: return await respond(i,"Člen nenalezen.")
        pos,_=position(m)
        labels={"Pokladník":"POKLADNÍ","Vedení Security":"HL.SECURITY","Security":"SECURITY","Zk.security":"ZK.SECURITY","Zk.barman":"ZK.BARMAN","Barman":"BARMAN","Hlavní barman":"HL.BARMAN","DJ":"DJ","Manažer":"MANAŽER"}
        if pos not in labels: return await respond(i,"Visačka není nastavena.")
        await respond(i,f"```/stav ~q~Vanilla Unicorn~p~~n~{labels[pos]}~n~~w~{e['name']}```")
    @discord.ui.button(label="Moje výplata",emoji="💰",custom_id="vm2:payinfo",row=1)
    async def payinfo(self,i,b):
        e=target(i)
        if not e or (e["u"]!=i.user.id and not owner(i.user)): return await respond(i,"Bez oprávnění.")
        await i.response.send_message(embed=card(i.guild,e,i.guild.get_member(e["u"])),ephemeral=True)
    @discord.ui.button(label="VYPLATIT",style=discord.ButtonStyle.success,custom_id="vm2:pay",row=1)
    async def pay(self,i,b):
        e=target(i)
        if not owner(i.user) or not e: return await respond(i,"Pouze vedení.")
        amount=e["earned"]-paid(e["g"],e["u"])
        if amount<=0: return await respond(i,"Není co vyplatit.")
        await i.response.send_message(f"**{e['name']}**\nČástka: {money(amount)}\n🔴 NEVYPLACENO",view=PayView(e["g"],e["u"],amount,paid(e["g"],e["u"])),ephemeral=True)
class PayView(SafeView):
    def __init__(self,g,u,amount,previous):
        super().__init__(timeout=180); self.g=g; self.u=u; self.amount=amount; self.previous=previous
    @discord.ui.button(label="VYPLACENO",style=discord.ButtonStyle.success)
    async def yes(self,i,b):
        await defer(i)
        if not owner(i.user): return await respond(i,"Pouze vedení.")
        async with lock(self.g,self.u):
            e=employee(self.g,self.u); total=paid(self.g,self.u)
            if total!=self.previous or e["earned"]-total<self.amount: return await respond(i,"Výplata se změnila. Otevři nový přehled.")
            write("INSERT INTO payments(g,u,amount,reviewer,stamp) VALUES(?,?,?,?,?)",(self.g,self.u,self.amount,f"{i.user.display_name} (<@{i.user.id}>)",int(time.time())))
            await refresh(i.guild,self.u)
            await i.message.edit(content=f"🟢 VYPLACENO {money(self.amount)} • {i.user.mention}",view=None)
            await respond(i,"Výplata zaznamenána.")
    @discord.ui.button(label="NEVYPLACENO",style=discord.ButtonStyle.danger)
    async def no(self,i,b):
        if not owner(i.user): return await respond(i,"Pouze vedení.")
        await i.response.edit_message(content="🔴 NEVYPLACENO – částka zůstává dlužná.",view=None)
class Bot(commands.Bot):
    async def setup_hook(self):
        self.add_view(RegisterView()); self.add_view(WorkView())
        for a in db.execute("SELECT id,message FROM applications WHERE status='pending'"):
            self.add_view(ReviewView(a["id"]),message_id=a["message"])
        await self.tree.sync()
intents=discord.Intents.default(); intents.members=True
bot=Bot(command_prefix="!",intents=intents)
@bot.event
async def on_ready():
    logging.info("Vanilla Manager online: %s",bot.user)
@bot.tree.command(name="nastavit_panel",description="Vytvoří registrační panel")
async def panel(i:discord.Interaction):
    await defer(i)
    if not owner(i.user): return await respond(i,"Pouze vedení.")
    ch=i.guild.get_channel(REG)
    if not ch: return await respond(i,"Registrační kanál nenalezen.")
    async for msg in ch.history(limit=100):
        if msg.author.id==bot.user.id and any(getattr(c,"custom_id",None)=="vm2:register" for row in msg.components for c in row.children):
            return await respond(i,"Panel už existuje.")
    await ch.send(embed=discord.Embed(title="🦄 VANILLA UNICORN",description="Klikni na tlačítko a vytvoř žádost o zaměstnání.",color=0x9b59b6),view=RegisterView())
    await respond(i,"Panel vytvořen.")
@bot.tree.command(name="obnovit_slozku",description="Obnoví pracovní kartu a složku zaměstnance")
async def restore(i:discord.Interaction,clen:discord.Member):
    await defer(i)
    if not owner(i.user): return await respond(i,"Pouze vedení.")
    async with lock(i.guild.id,clen.id):
        e=employee(i.guild.id,clen.id)
        if not e: return await respond(i,"Zaměstnanec není v nové databázi.")
        ch=await folder(i.guild,clen,e["name"]); await respond(i,f"Obnoveno: {ch.mention}")
@bot.tree.command(name="pridat_zamestnance",description="Zařadí stávajícího zaměstnance do nové evidence")
async def add(i:discord.Interaction,clen:discord.Member,ic_jmeno:str):
    await defer(i)
    if not owner(i.user): return await respond(i,"Pouze vedení.")
    if not position(clen)[1]: return await respond(i,"Nejdříve přiděl pracovní roli.")
    async with lock(i.guild.id,clen.id):
        ch=await folder(i.guild,clen,ic_jmeno); await respond(i,f"Evidence vytvořena: {ch.mention}")
@bot.event
async def on_member_update(before,after):
    if before.roles!=after.roles and employee(after.guild.id,after.id):
        try: await refresh(after.guild,after.id)
        except Exception: logging.exception("Obnova karty po změně role")
if __name__=="__main__":
    token=os.getenv("DISCORD_TOKEN","").strip()
    if not token: raise RuntimeError("Chybí DISCORD_TOKEN v Railway Variables")
    bot.run(token)
