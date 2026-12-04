
import os
import sqlite3
import time
import asyncio
import logging
from pathlib import Path
from datetime import datetime

import discord
from discord.ext import commands

logging.basicConfig(level=logging.INFO)

# ==========================================
# VANILLA MANAGER | NASTAVENÍ
# ==========================================

SERVER_ID = 1577480704118489170
REG = 1577717059641544847
REV = 1577740370035474645
ABSENCE_CHANNEL = 1577482904509095946
ABSENCE_REVIEW_CHANNEL = 1577805724187238460

CATEGORY = "📁 Vanilla | Složky zaměstnanců"
COLOR = 0x9B59B6

ROOT = Path(__file__).parent
DATA = Path(os.getenv("DATA_DIR", "/data"))
DATA.mkdir(parents=True, exist_ok=True)

# ==========================================
# DATABÁZE
# ==========================================

db = sqlite3.connect(DATA / "vanilla_v2.db")
db.row_factory = sqlite3.Row

db.executescript("""
CREATE TABLE IF NOT EXISTS employees (
    g INTEGER,
    u INTEGER,
    name TEXT,
    channel INTEGER,
    card INTEGER,
    started INTEGER,
    rate INTEGER,
    seconds INTEGER DEFAULT 0,
    earned INTEGER DEFAULT 0,
    PRIMARY KEY(g,u)
);

CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    g INTEGER,
    u INTEGER,
    name TEXT,
    position TEXT,
    details TEXT,
    status TEXT DEFAULT 'pending',
    message INTEGER
);

CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY,
    g INTEGER,
    u INTEGER,
    amount INTEGER,
    reviewer TEXT,
    stamp INTEGER
);
""")

# ==========================================
# VANILLA | STRIKES SYSTEM
# ==========================================

STRIKES_CHANNEL = 1578172789553102998
STRIKES_HISTORY_CHANNEL = 1578172831743610880
MAX_STRIKES = 3
EMPLOYEE_OVERVIEW_CHANNEL = 1578183418565623899
ECONOMY_CHANNEL = 1578185844710445147
INCOME_CHANNEL = 1578185878420070490
EXPENSE_CHANNEL = 1578185904084877444
CLOSING_CHANNEL = 1578185932857806888
WEEKLY_STATS_CHANNEL = 1578185966877810758
MONTHLY_STATS_CHANNEL = 1578185991317889106
db.execute("""
CREATE TABLE IF NOT EXISTS strikes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    g INTEGER NOT NULL,
    u INTEGER NOT NULL,
    reason TEXT NOT NULL,
    issued_by INTEGER NOT NULL,
    issued_at INTEGER NOT NULL,
    active INTEGER DEFAULT 1,
    removed_by INTEGER,
    removed_at INTEGER,
    remove_reason TEXT
)
""")

db.commit()

# ==========================================
# VANILLA | EKONOMICKA DATABAZE
# ==========================================

db.executescript("""

CREATE TABLE IF NOT EXISTS economy_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    g INTEGER NOT NULL,
    opened_at INTEGER NOT NULL,
    opened_by INTEGER NOT NULL,
    closed_at INTEGER,
    closed_by INTEGER,
    customers INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'open',
    total_income INTEGER DEFAULT 0,
    total_expenses INTEGER DEFAULT 0,
    total_wages INTEGER DEFAULT 0,
    profit INTEGER DEFAULT 0,
    employee_count INTEGER DEFAULT 0
);

CREATE UNIQUE INDEX IF NOT EXISTS economy_one_open
ON economy_sessions(g)
WHERE status = 'open';

CREATE TABLE IF NOT EXISTS economy_transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    g INTEGER NOT NULL,
    session_id INTEGER NOT NULL,
    type TEXT NOT NULL,
    category TEXT NOT NULL,
    amount INTEGER NOT NULL CHECK(amount > 0),
    description TEXT,
    created_by INTEGER NOT NULL,
    created_at INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1,
    removed_by INTEGER,
    removed_at INTEGER,
    remove_reason TEXT,
    message_id INTEGER
);

CREATE TABLE IF NOT EXISTS economy_shifts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    g INTEGER NOT NULL,
    u INTEGER NOT NULL,
    name TEXT NOT NULL,
    started_at INTEGER NOT NULL,
    ended_at INTEGER NOT NULL,
    rate INTEGER NOT NULL,
    seconds INTEGER NOT NULL,
    amount INTEGER NOT NULL,
    UNIQUE(g, u, started_at)
);

CREATE TABLE IF NOT EXISTS economy_customers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    g INTEGER NOT NULL,
    session_id INTEGER NOT NULL,
    amount INTEGER NOT NULL CHECK(amount > 0),
    created_by INTEGER NOT NULL,
    created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS economy_panels (
    g INTEGER PRIMARY KEY,
    message_id INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS economy_cash (
    g INTEGER PRIMARY KEY,
    balance INTEGER NOT NULL DEFAULT 0,
    initialized INTEGER NOT NULL DEFAULT 0,
    updated_at INTEGER NOT NULL DEFAULT 0,
    updated_by INTEGER
);

CREATE TABLE IF NOT EXISTS economy_cash_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    g INTEGER NOT NULL,
    type TEXT NOT NULL,
    amount INTEGER NOT NULL,
    balance_before INTEGER NOT NULL,
    balance_after INTEGER NOT NULL,
    description TEXT,
    created_by INTEGER NOT NULL,
    created_at INTEGER NOT NULL,
    source_key TEXT,
    UNIQUE(g, source_key)
);


""")

db.commit()


# ==========================================
# VANILLA | ULOZENI STAVU KASY PRI UZAVERCE
# ==========================================

session_columns = {
    row["name"]
    for row in db.execute(
        "PRAGMA table_info(economy_sessions)"
    ).fetchall()
}

with db:
    for column in (
        "cash_at_close",
        "unpaid_at_close",
        "available_at_close"
    ):
        if column not in session_columns:
            db.execute(
                f"ALTER TABLE economy_sessions "
                f"ADD COLUMN {column} INTEGER"
            )





adb = sqlite3.connect(DATA / "omluvenky.db")
adb.row_factory = sqlite3.Row

adb.execute("""
CREATE TABLE IF NOT EXISTS omluvenky (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    name TEXT,
    date_from TEXT,
    date_to TEXT,
    reason TEXT,
    status TEXT DEFAULT 'pending',
    message_id INTEGER,
    reviewer INTEGER
)
""")

adb.commit()

# ==========================================
# VÝPLATY A ROLE
# ==========================================

RATES = {
    "Manažer": 70000,
    "Vedení Security": 60000,
    "Security": 50000,
    "Zk.security": 45000,
    "Hlavní barman": 55000,
    "Barman": 45000,
    "Zk.barman": 40000,
    "DJ": 50000,
    "Pokladník": 30000,
    "Tanečnice": 80000
}

POSITIONS = {
    "Zk.security": [
        "Zk.security",
        "Sekuriťáci",
        "Vanilla Tým"
    ],
    "Zk.barman": [
        "Zk.barman",
        "Barman/ky",
        "Vanilla Tým"
    ],
    "Tanečnice": [
        "Tanečnice",
        "Tanečnice.",
        "Vanilla Tým"
    ],
    "DJ": [
        "DJ",
        "Vanilla Tým"
    ],
    "Pokladník": [
        "Pokladník",
        "Vanilla Tým"
    ]
}

locks = {}


def lock(g, u):
    return locks.setdefault((g, u), asyncio.Lock())


def one(sql, args=()):
    return db.execute(sql, args).fetchone()


def write(sql, args=()):
    c = db.execute(sql, args)
    db.commit()
    return c


def owner(m):
    return any(
    r.name.casefold() in ("majitel", "spolumajitel", "spolumajitelka")
        for r in m.roles
    )


def role(g, n):
    return next(
        (
            r for r in g.roles
            if r.name.casefold() == n.casefold()
        ),
        None
    )


def position(m):
    if owner(m):
        return ("Vedení", 0)

    names = {r.name.casefold() for r in m.roles}

    if "hl.barman" in names:
        names.add("hlavní barman")

    return next(
        (
            (n, v) for n, v in RATES.items()
            if n.casefold() in names
        ),
        ("Bez pozice", 0)
    )


def money(n):
    return f"${n:,}".replace(",", " ")


def duration(n):
    return f"{n//3600} h {(n%3600)//60} min {n%60} s"


def employee(g, u):
    return one(
        "SELECT * FROM employees WHERE g=? AND u=?",
        (g, u)
    )


def paid(g, u):
    return one(
        "SELECT COALESCE(SUM(amount),0) AS n "
        "FROM payments WHERE g=? AND u=?",
        (g, u)
    )["n"]


async def respond(i, s):
    if i.response.is_done():
        await i.followup.send(s, ephemeral=True)
    else:
        await i.response.send_message(s, ephemeral=True)


async def defer(i):
    await i.response.defer(
        ephemeral=True,
        thinking=True
    )


# ==========================================
# PRACOVNÍ KARTA
# ==========================================

def card(g, e, m):

    pos, rate = position(m) if m else ("Neznámá", 0)

    total = paid(g.id, e["u"])

    last = one(
        "SELECT * FROM payments WHERE g=? AND u=? "
        "ORDER BY id DESC LIMIT 1",
        (g.id, e["u"])
    )

    balance = e["earned"] - total

    em = discord.Embed(
        title="🦄 VANILLA UNICORN | Pracovní karta",
        description=f"**{e['name']}** • <@{e['u']}>",
        color=COLOR
    )

    fields = [
        ("Pozice", pos),

        ("⚠️ Strikes", f"{one('SELECT COUNT(*) AS n FROM strikes WHERE g=? AND u=? AND active=1', (g.id, e['u']))['n']}/{MAX_STRIKES}"),

        (

            "Směna",
            f"🟢 Od <t:{e['started']}:R>"
            if e["started"]
            else "🔴 Ukončena"
        ),
        ("Odpracováno", duration(e["seconds"])),
        ("Hodinová sazba", money(rate)),
        ("Celkem vyděláno", money(e["earned"])),
        ("Celkem vyplaceno", money(total)),
        ("K vyplacení", money(balance)),
        (
            "Stav výplaty",
            "🔴 NEVYPLACENO" if balance else
            ("🟢 VYPLACENO" if last else "Bez výplaty")
        )
    ]

    for k, v in fields:
        em.add_field(name=k, value=v)

    if last:
        em.add_field(
            name="Poslední výplata",
            value=(
                f"{money(last['amount'])} • "
                f"{last['reviewer']} • "
                f"<t:{last['stamp']}:f>"
            ),
            inline=False
        )

    return em


async def refresh(g, u):

    e = employee(g.id, u)

    if not e:
        return

    ch = g.get_channel(e["channel"] or 0)

    if not ch:
        return

    m = g.get_member(u)
    em = card(g, e, m)
    view = WorkView()

    if m:
        roles = {r.name.casefold() for r in m.roles}

        if roles & {"majitel", "spolumajitel", "spolumajitelka"}:
            em = discord.Embed(
                title="🦄 VANILLA UNICORN | VEDENÍ",
                description=f"**IC jméno:** {e['name']}",
                color=0x9B59B6
            )

            for item in list(view.children):
                if item.custom_id != "vm2:badge":
                    view.remove_item(item)

        elif position(m)[0] == "Tanečnice":
            for item in list(view.children):
                if item.custom_id == "vm2:clothes":
                    view.remove_item(item)
    try:
        if not e["card"]:
            raise TypeError("Chybí karta")

        msg = await ch.fetch_message(e["card"])
        await msg.edit(embed=em, view=view)

    except (discord.NotFound, TypeError):

        msg = await ch.send(embed=em, view=view)

        write(
            "UPDATE employees SET card=? WHERE g=? AND u=?",
            (msg.id, g.id, u)
        )


# ==========================================
# ZAMĚSTNANECKÉ SLOŽKY
# ==========================================

async def folder(g, m, name):

    e = employee(g.id, m.id)


    roles = {r.name.casefold() for r in m.roles}

    if "majitel" in roles:
        category_name = "👑 Vanilla | Vedení"
        prefix = "🟡"

    elif roles & {"spolumajitel", "spolumajitelka"}:
        category_name = "👑 Vanilla | Vedení"
        prefix = "🔵"

    elif "manažer" in roles:
        category_name = "👑 Vanilla | Vedení"
        prefix = "🟠"

    elif "vedení security" in roles:
        category_name = "🛡️ Vanilla | Security"
        prefix = "🟣"

    elif "security" in roles:
        category_name = "🛡️ Vanilla | Security"
        prefix = "🟢"

    elif "zk.security" in roles:
        category_name = "🛡️ Vanilla | Security"
        prefix = "🔴"

    elif roles & {"hl.barman", "hlavní barman"}:
        category_name = "🍸 Vanilla | Barmani"
        prefix = "🟣"

    elif "barman" in roles:
        category_name = "🍸 Vanilla | Barmani"
        prefix = "🟢"

    elif "zk.barman" in roles:
        category_name = "🍸 Vanilla | Barmani"
        prefix = "🔴"

    elif "tanečnice" in roles:
        category_name = "💃 Vanilla | Tanečnice"
        prefix = "🩷"

    elif "dj" in roles:
        category_name = "🎧 Vanilla | DJ"
        prefix = "🔵"

    elif "pokladník" in roles:
        category_name = "💵 Vanilla | Pokladníci"
        prefix = "🟡"

    else:
        category_name = CATEGORY
        prefix = "⚪"

    cat = discord.utils.get(
        g.categories,
        name=category_name
    )

    if not cat:
        cat = await g.create_category(
            category_name,
            overwrites={
                g.default_role: discord.PermissionOverwrite(
                    view_channel=False
                ),
                g.me: discord.PermissionOverwrite(
                    view_channel=True,
                    manage_channels=True
                )
            }
        )

    perms = {
        g.default_role: discord.PermissionOverwrite(
            view_channel=False
        ),
        g.me: discord.PermissionOverwrite(
            view_channel=True,
            send_messages=True,
            read_message_history=True
        ),
        m: discord.PermissionOverwrite(
            view_channel=True,
            send_messages=False,
            read_message_history=True
        )
    }

    for r in g.roles:
        if r.name.casefold() in (
            "majitel", "spolumajitel", "spolumajitelka",
            "admin", "manažer"
        ):
            perms[r] = discord.PermissionOverwrite(
                view_channel=True,
                send_messages=r.name.casefold() not in (
                    "admin", "manažer"
                ),
                read_message_history=True
            )

    ch = g.get_channel(e["channel"] or 0) if e else None

    if not ch:
        ch = next(
            (
                c for c in cat.text_channels
                if c.topic == f"vanilla:{m.id}"
            ),
            None
        )


    if not ch:
        ch = await g.create_text_channel(
            f"{prefix}📁・{name[:55]}",
            category=cat,
            topic=f"vanilla:{m.id}",
            overwrites=perms
        )
    else:
        await ch.edit(
            name=f"{prefix}📁・{name[:55]}",
            category=cat,
            sync_permissions=False,
            overwrites=perms
        )

    write(
        """
        INSERT INTO employees(g,u,name,channel)
        VALUES(?,?,?,?)
        ON CONFLICT(g,u) DO UPDATE SET
        name=excluded.name,
        channel=excluded.channel
        """,
        (g.id, m.id, name, ch.id)
    )

    await refresh(g, m.id)

    return ch


# ==========================================
# OŠETŘENÍ CHYB
# ==========================================

class SafeView(discord.ui.View):

    async def on_error(self, i, error, item):

        logging.error(
            "Interaction error",
            exc_info=(
                type(error),
                error,
                error.__traceback__
            )
        )

        await respond(
            i,
            "❌ Operace selhala. Zkontroluj Railway logy."
        )


# ==========================================
# REGISTRACE ZAMĚSTNANCŮ
# ==========================================

class RegisterModal(
    discord.ui.Modal,
    title="Registrace Vanilla Unicorn"
):

    age = discord.ui.TextInput(
        label="OOC věk",
        max_length=3
    )

    name = discord.ui.TextInput(
        label="IC jméno a příjmení",
        max_length=80
    )

    dob = discord.ui.TextInput(
        label="IC datum narození",
        max_length=40
    )

    phone = discord.ui.TextInput(
        label="IC telefon",
        max_length=40
    )

    async def on_submit(self, i):

        if not str(self.age).isdigit():
            return await respond(i, "Věk musí být číslo.")

        details = (
            f"**OOC INFORMACE**\n"
            f"Věk: {self.age}\n\n"
            f"**IC INFORMACE**\n"
            f"Jméno: {self.name}\n"
            f"Narození: {self.dob}\n"
            f"Telefon: {self.phone}"
        )

        await i.response.send_message(
            "Vyber pracovní pozici:",
            view=PositionView(
                i.user.id,
                str(self.name),
                details
            ),
            ephemeral=True
        )


class PositionView(SafeView):

    def __init__(self, u, name, details):

        super().__init__(timeout=300)

        self.u = u
        self.name = name
        self.details = details

    @discord.ui.select(
        placeholder="Vyber pozici",
        options=[
            discord.SelectOption(label=x)
            for x in POSITIONS
        ]
    )
    async def select(self, i, s):

        await defer(i)

        if i.user.id != self.u:
            return await respond(
                i, "Toto není tvoje žádost."
            )

        async with lock(i.guild.id, self.u):

            if one(
                "SELECT id FROM applications "
                "WHERE g=? AND u=? AND status='pending'",
                (i.guild.id, self.u)
            ):
                return await respond(
                    i, "Žádost už čeká na schválení."
                )

            if employee(i.guild.id, self.u):
                return await respond(
                    i, "Už jsi evidovaný zaměstnanec."
                )

            ch = i.guild.get_channel(REV)

            if not ch:
                return await respond(
                    i, "Schvalovací kanál nebyl nalezen."
                )

            a = write(
                "INSERT INTO applications"
                "(g,u,name,position,details) "
                "VALUES(?,?,?,?,?)",
                (
                    i.guild.id,
                    self.u,
                    self.name,
                    s.values[0],
                    self.details
                )
            ).lastrowid

            try:
                msg = await ch.send(
                    embed=application_embed(
                        one(
                            "SELECT * FROM applications "
                            "WHERE id=?",
                            (a,)
                        )
                    ),
                    view=ReviewView(a)
                )

            except Exception:
                write(
                    "DELETE FROM applications WHERE id=?",
                    (a,)
                )
                raise

            write(
                "UPDATE applications SET message=? WHERE id=?",
                (msg.id, a)
            )

            await respond(
                i, "✅ Žádost byla odeslána."
            )


def application_embed(a):

    return discord.Embed(
        title="📋 Žádost o zaměstnání",
        description=(
            f"<@{a['u']}>\n"
            f"{a['details']}\n\n"
            f"**Pozice:** {a['position']}"
        ),
        color=0xF1C40F
    )


class RegisterView(SafeView):

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Vytvořit složku",
        emoji="➕",
        style=discord.ButtonStyle.success,
        custom_id="vm2:register"
    )
    async def register(self, i, b):

        e = employee(i.guild.id, i.user.id)

        if e:

            await defer(i)

            async with lock(i.guild.id, i.user.id):

                if i.guild.get_channel(e["channel"] or 0):
                    return await respond(
                        i, "Složku už máš vytvořenou."
                    )

                ch = await folder(
                    i.guild,
                    i.user,
                    e["name"]
                )

                return await respond(
                    i, f"Obnovená složka: {ch.mention}"
                )

        await i.response.send_modal(RegisterModal())


# ==========================================
# SCHVALOVÁNÍ ZAMĚSTNANCŮ
# ==========================================

class ReviewView(SafeView):

    def __init__(self, a):

        super().__init__(timeout=None)

        self.a = a

        buttons = [
            (
                "SCHVÁLIT",
                discord.ButtonStyle.success,
                "approve"
            ),
            (
                "NEPROŠEL",
                discord.ButtonStyle.danger,
                "reject"
            )
        ]

        for label, style, action in buttons:

            b = discord.ui.Button(
                label=label,
                style=style,
                custom_id=f"vm2:{action}:{a}"
            )

            async def cb(i, action=action):
                await self.review(i, action)

            b.callback = cb
            self.add_item(b)

    async def review(self, i, action):

        await defer(i)

        if not owner(i.user):
            return await respond(i, "Pouze vedení.")

        a = one(
            "SELECT * FROM applications WHERE id=?",
            (self.a,)
        )

        if not a or a["g"] != i.guild.id:
            return await respond(
                i, "Žádost nenalezena."
            )

        async with lock(a["g"], a["u"]):

            a = one(
                "SELECT * FROM applications WHERE id=?",
                (self.a,)
            )

            if a["status"] != "pending":
                return await respond(
                    i, "Žádost už byla vyřízena."
                )

            m = i.guild.get_member(a["u"])

            if action == "approve":

                if not m:
                    return await respond(
                        i, "Člen není na serveru."
                    )

                roles = [
                    role(i.guild, n)
                    for n in POSITIONS[a["position"]]
                ]

                if not all(roles):

                    missing = ", ".join(
                        n for n in POSITIONS[a["position"]]
                        if not role(i.guild, n)
                    )

                    return await respond(
                        i, "Chybí role: " + missing
                    )


                for r in roles:
                    logging.info("Prideluji roli: %s (%s)", r.name, r.id)
                    try:
                        await m.add_roles(
                            r,
                            reason="Vanilla registrace"
                        )
                    except discord.Forbidden:
                        logging.exception("Nelze pridelit roli: %s", r.name)
                        return await respond(
                            i, f"❌ Nelze přidělit roli: {r.name}"
                        )

                m = await i.guild.fetch_member(m.id)
                await folder(
                    i.guild,
                    m,
                    a["name"]
                )

                status = "approved"
                label = "SCHVÁLIL"
                color = 0x2ECC71

            else:

                if m:

                    try:
                        await m.send(
                            "Tvoje žádost do Vanilla "
                            "Unicorn byla zamítnuta."
                        )
                    except discord.HTTPException:
                        pass

                    await m.kick(
                        reason="Zamítnutá žádost Vanilla"
                    )

                status = "rejected"
                label = "ZAMÍTL"
                color = 0xE74C3C

            write(
                "UPDATE applications SET status=? WHERE id=?",
                (status, self.a)
            )

            em = application_embed(a)
            em.color = color

            em.add_field(
                name=label,
                value=i.user.mention
            )

            await i.message.edit(
                embed=em,
                view=None
            )

            if action == "approve":

                try:
                    await m.send(
                        "✅ Tvoje žádost do Vanilla "
                        "Unicorn byla schválena."
                    )
                except discord.HTTPException:
                    pass

            await respond(i, "Hotovo.")


# ==========================================
# PRACOVNÍ DOBA
# ==========================================

def target(i):

    return one(
        "SELECT * FROM employees WHERE g=? AND channel=?",
        (i.guild.id, i.channel_id)
    )


class WorkView(SafeView):

    def __init__(self):
        super().__init__(timeout=None)

    async def shift(self, i, start):

        await defer(i)

        e = target(i)

        if not e or e["u"] != i.user.id:
            return await respond(
                i,
                "Směnu může ovládat pouze zaměstnanec."
            )

        async with lock(e["g"], e["u"]):

            e = employee(e["g"], e["u"])
            now = int(time.time())

            if start:

                if e["started"]:
                    return await respond(
                        i, "Směna už běží."
                    )

                pos, rate = position(i.user)

                if not rate:
                    return await respond(
                        i, "Nemáš placenou pracovní roli."
                    )

                write(
                    "UPDATE employees SET started=?,rate=? "
                    "WHERE g=? AND u=?",
                    (now, rate, e["g"], e["u"])
                )

                msg = "🟢 Směna zahájena."

            else:

                if not e["started"]:
                    return await respond(
                        i, "Nemáš aktivní směnu."
                    )

                sec = max(0, now - e["started"])
                amount = sec * e["rate"] // 3600


                with db:
                    db.execute(
                        """
                        INSERT INTO economy_shifts
                        (g,u,name,started_at,ended_at,
                        rate,seconds,amount)
                        VALUES(?,?,?,?,?,?,?,?)
                        """,
                        (
                            e["g"],
                            e["u"],
                            e["name"],
                            e["started"],
                            now,
                            e["rate"],
                            sec,
                            amount
                        )
                    )

                    db.execute(
                        """
                        UPDATE employees
                        SET started=NULL,
                        seconds=seconds+?,
                        earned=earned+?
                        WHERE g=? AND u=?
                        """,
                        (sec, amount, e["g"], e["u"])
                    )


                msg = (
                    f"🔴 Směna ukončena.\n"
                    f"⏱️ {duration(sec)}\n"
                    f"💰 {money(amount)}"
                )

            await refresh(i.guild, e["u"])
            await respond(i, msg)

    @discord.ui.button(
        label="Začít pracovní dobu",
        style=discord.ButtonStyle.success,
        custom_id="vm2:start"
    )
    async def start(self, i, b):
        await self.shift(i, True)

    @discord.ui.button(
        label="Ukončit pracovní dobu",
        style=discord.ButtonStyle.danger,
        custom_id="vm2:stop"
    )
    async def stop(self, i, b):
        await self.shift(i, False)

    # ======================================
    # OBLEČENÍ
    # ======================================

    @discord.ui.button(
        label="Oblečení",
        emoji="👕",
        custom_id="vm2:clothes"
    )
    async def clothes(self, i, b):

        await defer(i)

        e = target(i)

        if not e or (
            e["u"] != i.user.id and not owner(i.user)
        ):
            return await respond(i, "Bez oprávnění.")

        m = i.guild.get_member(e["u"])

        if not m:
            return await respond(
                i, "Zaměstnanec není na serveru."
            )

        pos, _ = position(m)

        if "security" in pos.lower():
            key, code = "security", "ogjejqLRPX"

        elif "barman" in pos.lower():
            key, code = "barman", "2aaMh9eS-r"

        elif pos == "DJ":
            key, code = "dj", "mG87LK5-zf"

        else:
            return await respond(
                i, "Pro tuto pozici není uniforma nastavena."
            )

        em = discord.Embed(
            title=f"👕 Uniforma | {pos}",
            description=f"Kód oblečení:\n`{code}`",
            color=COLOR
        )

        path = ROOT / "assets" / f"{key}.png"

        if path.exists():

            em.set_image(
                url=f"attachment://{key}.png"
            )

            await i.followup.send(
                embed=em,
                file=discord.File(path),
                ephemeral=True
            )

        else:

            await i.followup.send(
                embed=em,
                ephemeral=True
            )

    # ======================================
    # VISAČKY
    # ======================================

    @discord.ui.button(
        label="Visačka",
        emoji="🪪",
        custom_id="vm2:badge"
    )
    async def badge(self, i, b):

        e = target(i)

        if not e or (
            e["u"] != i.user.id and not owner(i.user)
        ):
            return await respond(i, "Bez oprávnění.")

        m = i.guild.get_member(e["u"])

        if not m:
            return await respond(i, "Člen nenalezen.")

        pos, _ = position(m)
        
        roles = {r.name.casefold() for r in m.roles}
        if "majitel" in roles:
            return await respond(
                i,
                f"```/stav ~q~Vanilla Unicorn~n~~p~MAJITEL~w~~n~{e['name']}```"
            )

        if "spolumajitelka" in roles:
            return await respond(
                i,
                f"```/stav ~q~Vanilla Unicorn~n~~p~SPOLUMAJITELKA~n~~w~{e['name']}```"
            )

        if "spolumajitel" in roles:
            return await respond(
                i,
                f"```/stav ~q~Vanilla Unicorn~n~~p~SPOLUMAJITEL~n~~w~{e['name']}```"
            )

        if "manažer" in roles:
            return await respond(
                i,
                f"```/stav ~q~Vanilla Unicorn~n~~p~MANAZER~n~~w~{e['name']}```"
            )
        labels = {
            "Pokladník": "POKLADNÍ",
            "Vedení Security": "HL.SECURITY",
            "Security": "SECURITY",
            "Zk.security": "ZK.SECURITY",
            "Zk.barman": "ZK.BARMAN",
            "Barman": "BARMAN",
            "Hlavní barman": "HL.BARMAN",
            "DJ": "DJ",
            "Manažer": "MANAŽER",
            "Tanečnice": "TANEČNICE"
        }

        if pos not in labels:
            return await respond(
                i, "Visačka není nastavena."
            )

        await respond(
            i,
            f"```/stav ~q~Vanilla Unicorn~p~~n~"
            f"{labels[pos]}~n~~w~{e['name']}```"
        )

    # ======================================
    # MOJE VÝPLATA
    # ======================================

    @discord.ui.button(
        label="Moje výplata",
        emoji="💰",
        custom_id="vm2:payinfo",
        row=1
    )
    async def payinfo(self, i, b):

        e = target(i)

        if not e or (
            e["u"] != i.user.id and not owner(i.user)
        ):
            return await respond(i, "Bez oprávnění.")

        await i.response.send_message(
            embed=card(
                i.guild,
                e,
                i.guild.get_member(e["u"])
            ),
            ephemeral=True
        )

    @discord.ui.button(
        label="VYPLATIT",
        style=discord.ButtonStyle.success,
        custom_id="vm2:pay",
        row=1
    )
    async def pay(self, i, b):

        e = target(i)

        if not owner(i.user) or not e:
            return await respond(i, "Pouze vedení.")

        amount = e["earned"] - paid(e["g"], e["u"])

        if amount <= 0:
            return await respond(i, "Není co vyplatit.")

        await i.response.send_message(
            f"**{e['name']}**\n"
            f"Částka: {money(amount)}\n"
            f"🔴 NEVYPLACENO",
            view=PayView(
                e["g"],
                e["u"],
                amount,
                paid(e["g"], e["u"])
            ),
            ephemeral=True
        )


# ==========================================
# VYPLÁCENÍ ZAMĚSTNANCŮ
# ==========================================

class PayView(SafeView):

    def __init__(self, g, u, amount, previous):

        super().__init__(timeout=180)

        self.g = g
        self.u = u
        self.amount = amount
        self.previous = previous

    @discord.ui.button(
        label="VYPLACENO",
        style=discord.ButtonStyle.success
    )
    async def yes(self, i, b):

        await defer(i)

        if not owner(i.user):
            return await respond(i, "Pouze vedení.")

        async with lock(self.g, self.u):

            e = employee(self.g, self.u)
            total = paid(self.g, self.u)

            if (
                total != self.previous
                or e["earned"] - total != self.amount
                or e["started"]
            ):
                return await respond(
                    i,
                    "Výplata se změnila. Otevři nový přehled."
                )

            if not economy_cash_initialized(self.g):
                return await respond(
                    i,
                    "❌ Nejdříve nastav firemní kasu."
                )

            now = int(time.time())

            try:

                with db:

                    before = economy_cash_balance(self.g)
                    after = before - self.amount

                    payment_id = db.execute(
                        """
                        INSERT INTO payments
                        (g,u,amount,reviewer,stamp)
                        VALUES(?,?,?,?,?)
                        """,
                        (
                            self.g,
                            self.u,
                            self.amount,
                            f"{i.user.display_name} (<@{i.user.id}>)",
                            now
                        )
                    ).lastrowid

                    db.execute(
                        """
                        UPDATE employees SET seconds=0
                        WHERE g=? AND u=?
                        """,
                        (self.g, self.u)
                    )

                    db.execute(
                        """
                        UPDATE economy_cash
                        SET balance=?,
                        updated_at=?,
                        updated_by=?
                        WHERE g=?
                        """,
                        (
                            after,
                            now,
                            i.user.id,
                            self.g
                        )
                    )

                    db.execute(
                        """
                        INSERT INTO economy_cash_history
                        (g,type,amount,balance_before,
                        balance_after,description,
                        created_by,created_at,source_key)
                        VALUES(?,?,?,?,?,?,?,?,?)
                        """,
                        (
                            self.g,
                            "payroll",
                            self.amount,
                            before,
                            after,
                            f"Výplata: {e['name']}",
                            i.user.id,
                            now,
                            f"payment:{payment_id}"
                        )
                    )

            except Exception:

                logging.exception(
                    "Vyplata zamestnance z firemni kasy"
                )

                return await respond(
                    i,
                    "❌ Výplatu se nepodařilo uložit."
                )

            ch = i.guild.get_channel(EXPENSE_CHANNEL)

            if ch:

                em = discord.Embed(
                    title="💸 VANILLA | VÝPLATA ZAMĚSTNANCE",
                    color=0xE74C3C
                )

                em.add_field(
                    name="👤 Zaměstnanec",
                    value=f"{e['name']} • <@{self.u}>",
                    inline=False
                )

                em.add_field(
                    name="💰 Vyplacená částka",
                    value=money(self.amount)
                )

                em.add_field(
                    name="🏦 Kasa před výplatou",
                    value=money(before)
                )

                em.add_field(
                    name="🏦 Kasa po výplatě",
                    value=money(after)
                )

                em.add_field(
                    name="👑 Vyplatil",
                    value=i.user.mention
                )

                em.add_field(
                    name="📅 Datum",
                    value=f"<t:{now}:f>"
                )

                em.set_footer(
                    text=f"Vanilla Unicorn | Výplata #{payment_id}"
                )

                try:
                    await ch.send(embed=em)

                except discord.HTTPException:
                    logging.exception(
                        "Odeslani evidence vyplaty"
                    )


            await refresh(i.guild, self.u)

            await i.message.edit(
                content=(
                    f"🟢 VYPLACENO {money(self.amount)} "
                    f"• {i.user.mention}"
                ),
                view=None
            )

            await respond(i, "Výplata zaznamenána.")

    @discord.ui.button(
        label="NEVYPLACENO",
        style=discord.ButtonStyle.danger
    )
    async def no(self, i, b):

        if not owner(i.user):
            return await respond(i, "Pouze vedení.")

        await i.response.edit_message(
            content=(
                "🔴 NEVYPLACENO – částka zůstává dlužná."
            ),
            view=None
        )


# ==========================================
# OMLUVENKY
# ==========================================

def absence_employee(m):

    return any(
        r.name.casefold() == "vanilla tým"
        for r in m.roles
    )


class AbsenceModal(
    discord.ui.Modal,
    title="Vytvořit omluvenku"
):

    date_from = discord.ui.TextInput(
        label="Datum od",
        placeholder="DD.MM.RRRR",
        max_length=10
    )

    date_to = discord.ui.TextInput(
        label="Datum do",
        placeholder="DD.MM.RRRR",
        max_length=10
    )

    reason = discord.ui.TextInput(
        label="Důvod",
        style=discord.TextStyle.paragraph,
        max_length=1000
    )

    async def on_submit(self, i):

        await defer(i)

        if not absence_employee(i.user):
            return await respond(
                i, "Pouze zaměstnanci."
            )

        try:

            start = datetime.strptime(
                self.date_from.value,
                "%d.%m.%Y"
            )

            end = datetime.strptime(
                self.date_to.value,
                "%d.%m.%Y"
            )

            if end < start:
                raise ValueError()

        except ValueError:

            return await respond(
                i,
                "❌ Neplatné datum. Použij DD.MM.RRRR."
            )

        async with lock(i.guild.id, i.user.id):

            pending = adb.execute(
                "SELECT id FROM omluvenky "
                "WHERE user_id=? AND status='pending'",
                (i.user.id,)
            ).fetchone()

            if pending:
                return await respond(
                    i,
                    "⚠️ Už máš omluvenku ve schvalování."
                )

            ch = i.guild.get_channel(
                ABSENCE_REVIEW_CHANNEL
            )

            if not ch:
                return await respond(
                    i,
                    "Schvalovací kanál nenalezen."
                )

            aid = adb.execute(
                """
                INSERT INTO omluvenky
                (user_id,name,date_from,date_to,reason)
                VALUES(?,?,?,?,?)
                """,
                (
                    i.user.id,
                    i.user.display_name,
                    self.date_from.value,
                    self.date_to.value,
                    self.reason.value
                )
            ).lastrowid

            adb.commit()

            em = discord.Embed(
                title="📋 VANILLA | NOVÁ OMLUVENKA",
                color=COLOR
            )

            fields = [
                ("👤 Zaměstnanec", i.user.mention),
                ("💼 Pozice", position(i.user)[0]),
                ("📅 Od", self.date_from.value),
                ("📅 Do", self.date_to.value),
                ("📝 Důvod", self.reason.value),
                ("📌 Stav", "⏳ Čeká na schválení")
            ]

            for k, v in fields:
                em.add_field(
                    name=k,
                    value=v,
                    inline=False
                )

            roles = [
                r for r in i.guild.roles
                if r.name.casefold() in (
                "majitel", "spolumajitel", "spolumajitelka"
                )
            ]

            try:

                msg = await ch.send(
                    content=" ".join(
                        r.mention for r in roles
                    ) or None,
                    embed=em,
                    view=AbsenceReviewView(),
                    allowed_mentions=discord.AllowedMentions(
                        roles=roles,
                        users=False,
                        everyone=False
                    )
                )

            except discord.HTTPException:

                adb.execute(
                    "DELETE FROM omluvenky WHERE id=?",
                    (aid,)
                )

                adb.commit()

                return await respond(
                    i,
                    "Bot nemůže odeslat omluvenku vedení."
                )

            adb.execute(
                "UPDATE omluvenky SET message_id=? WHERE id=?",
                (msg.id, aid)
            )

            adb.commit()

            await respond(
                i,
                "✅ Omluvenka byla odeslána vedení."
            )

    async def on_error(self, i, error):

        logging.error(
            "Omluvenka",
            exc_info=(
                type(error),
                error,
                error.__traceback__
            )
        )

        await respond(
            i,
            "Omluvenku se nepodařilo odeslat."
        )


class AbsencePanelView(SafeView):

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="VYTVOŘIT OMLUVENKU",
        emoji="📝",
        style=discord.ButtonStyle.success,
        custom_id="vanilla_absence_create"
    )
    async def create(self, i, b):

        if not absence_employee(i.user):
            return await respond(
                i, "Pouze zaměstnanci."
            )

        await i.response.send_modal(
            AbsenceModal()
        )

    @discord.ui.button(
        label="ZRUŠIT OMLUVENKU",
        emoji="❌",
        style=discord.ButtonStyle.danger,
        custom_id="vanilla_absence_cancel"
    )
    async def cancel(self, i, b):
        await defer(i)
        await cancel_absence(i)



# ==========================================
# SCHVALOVÁNÍ OMLUVENEK
# ==========================================

class AbsenceReviewView(SafeView):

    def __init__(self):
        super().__init__(timeout=None)

    async def process(self, i, approved):

        await defer(i)

        if not owner(i.user):
            return await respond(
                i, "Pouze vedení."
            )

        row = adb.execute(
            "SELECT * FROM omluvenky WHERE message_id=?",
            (i.message.id,)
        ).fetchone()

        if not row or row["status"] != "pending":
            return await respond(
                i,
                "Omluvenka již byla vyřízena nebo neexistuje."
            )

        status = "approved" if approved else "rejected"

        result = adb.execute(
            """
            UPDATE omluvenky
            SET status=?,reviewer=?
            WHERE id=? AND status='pending'
            """,
            (status, i.user.id, row["id"])
        )

        adb.commit()

        if result.rowcount != 1:
            return await respond(
                i, "Omluvenka již byla vyřízena."
            )

        label = (
            "✅ SCHVÁLENA"
            if approved
            else "❌ ZAMÍTNUTA"
        )

        em = discord.Embed(
            title="OMLUVENKA | " + label,
            color=0x2ECC71 if approved else 0xE74C3C
        )

        fields = [
            ("👤 Zaměstnanec", f"<@{row['user_id']}>"),
            ("📅 Od", row["date_from"]),
            ("📅 Do", row["date_to"]),
            ("📝 Důvod", row["reason"]),
            ("👑 Vyřídil", i.user.mention)
        ]

        for k, v in fields:
            em.add_field(
                name=k,
                value=v,
                inline=False
            )

        notice = label

        try:
            await i.message.edit(
                embed=em,
                view=None
            )
        except discord.HTTPException:
            notice += " — zprávu nešlo upravit."

        try:

            user = await bot.fetch_user(
                row["user_id"]
            )

            await user.send(embed=em)

        except discord.HTTPException:
            notice += " — DM nešlo odeslat."

        await respond(i, notice)

    @discord.ui.button(
        label="SCHVÁLIT",
        emoji="✅",
        style=discord.ButtonStyle.success,
        custom_id="vanilla_absence_approve"
    )
    async def approve(self, i, b):
        await self.process(i, True)

    @discord.ui.button(
        label="ZAMÍTNOUT",
        emoji="❌",
        style=discord.ButtonStyle.danger,
        custom_id="vanilla_absence_reject"
    )
    async def reject(self, i, b):
        await self.process(i, False)


# ==========================================
# VANILLA MANAGER | BOT
# ==========================================

# ==========================================
# VANILLA | STRIKES PANEL
# ==========================================

class StrikesView(SafeView):

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="PŘIDAT STRIKE",
        emoji="⚠️",
        style=discord.ButtonStyle.danger,
        custom_id="vanilla:strikes:add",
        row=0
    )
    async def add_strike(self, i, b):
        await open_strikes(i, "add")

    @discord.ui.button(
        label="ODEBRAT STRIKE",
        emoji="➖",
        style=discord.ButtonStyle.success,
        custom_id="vanilla:strikes:remove",
        row=0
    )
    async def remove_strike(self, i, b):
        await open_strikes(i, "remove")

    @discord.ui.button(
        label="VYHLEDAT ZAMĚSTNANCE",
        emoji="👤",
        style=discord.ButtonStyle.secondary,
        custom_id="vanilla:strikes:search",
        row=1
    )
    async def search_employee(self, i, b):
        await open_strikes(i, "search")

    @discord.ui.button(
        label="PŘEHLED VŠECH STRIKŮ",
        emoji="📊",
        style=discord.ButtonStyle.primary,
        custom_id="vanilla:strikes:overview",
        row=1
    )
    async def overview(self, i, b):
        await strikes_overview(i)



# ==========================================
# STRIKES | VÝBĚR ZAMĚSTNANCE
# ==========================================

def strikes_allowed(i):
    return (
        i.guild is not None
        and i.guild.id == SERVER_ID
        and isinstance(i.user, discord.Member)
        and owner(i.user)
    )


async def open_strikes(i, action):

    if not strikes_allowed(i):
        return await respond(i, "❌ Pouze vedení.")

    await i.response.send_message(
        "👤 Vyber zaměstnance Vanilla Unicorn:",
        view=StrikeEmployeeView(action, i.user.id),
        ephemeral=True
    )


class StrikeEmployeeView(SafeView):

    def __init__(self, action, reviewer):
        super().__init__(timeout=300)
        self.action = action
        self.reviewer = reviewer

    @discord.ui.select(
        cls=discord.ui.UserSelect,
        placeholder="Vyhledej zaměstnance...",
        min_values=1,
        max_values=1
    )
    async def select_employee(self, i, select):

        if not strikes_allowed(i) or i.user.id != self.reviewer:
            return await respond(i, "❌ Bez oprávnění.")

        m = select.values[0]

        e = employee(i.guild.id, m.id)

        if not e:
            return await respond(
                i, "❌ Tento člen není evidovaný zaměstnanec."
            )

        if self.action == "add":

            if not isinstance(m, discord.Member) or not position(m)[1]:
                return await respond(
                    i, "❌ Člen nemá pracovní pozici."
                )

            await i.response.send_modal(
                StrikeAddModal(m.id)
            )

        elif self.action == "remove":

            await show_strike_removal(i, m.id)

        elif self.action == "search":

            await show_employee_strikes(i, m.id)



# ==========================================
# STRIKES | UDĚLENÍ STRIKU
# ==========================================

class StrikeAddModal(
    discord.ui.Modal,
    title="Udělit zaměstnanci strike"
):

    reason = discord.ui.TextInput(
        label="Důvod udělení striku",
        placeholder="Napiš důvod...",
        style=discord.TextStyle.paragraph,
        max_length=1000,
        required=True
    )

    def __init__(self, user_id):
        super().__init__()
        self.user_id = user_id

    async def on_submit(self, i):

        await defer(i)

        if not strikes_allowed(i):
            return await respond(i, "❌ Bez oprávnění.")

        g = i.guild
        u = self.user_id

        async with lock(g.id, u):

            e = employee(g.id, u)
            m = g.get_member(u)

            if not e or not m or not position(m)[1]:
                return await respond(
                    i, "❌ Zaměstnanec nenalezen."
                )

            count = one(
                "SELECT COUNT(*) AS n FROM strikes "
                "WHERE g=? AND u=? AND active=1",
                (g.id, u)
            )["n"]

            if count >= MAX_STRIKES:
                return await respond(
                    i, "❌ Zaměstnanec již má 3/3 striky."
                )

            now = int(time.time())
            reason = self.reason.value.strip()

            if not reason:
                return await respond(i, "❌ Vyplň důvod.")

            strike_id = write(
                "INSERT INTO strikes "
                "(g,u,reason,issued_by,issued_at) "
                "VALUES(?,?,?,?,?)",
                (g.id, u, reason, i.user.id, now)
            ).lastrowid

            count += 1

            em = discord.Embed(
                title="⚠️ VANILLA | UDĚLENÝ STRIKE",
                color=0xE74C3C
            )

            em.add_field(
                name="👤 Zaměstnanec",
                value=f"{e['name']} • {m.mention}",
                inline=False
            )

            em.add_field(
                name="💼 Pozice",
                value=position(m)[0]
            )

            em.add_field(
                name="⚠️ Počet striků",
                value=f"{count}/{MAX_STRIKES}"
            )

            em.add_field(
                name="📝 Důvod",
                value=reason,
                inline=False
            )

            em.add_field(
                name="👑 Udělil",
                value=i.user.mention
            )

            em.add_field(
                name="📅 Datum",
                value=f"<t:{now}:f>"
            )

            em.set_footer(
                text=f"Vanilla Unicorn | Strike #{strike_id}"
            )

            if count >= MAX_STRIKES:
                em.add_field(
                    name="🚨 UPOZORNĚNÍ",
                    value="Dosaženo maximálního počtu striků. Vedení musí rozhodnout o dalším postupu.",
                    inline=False
                )


            warnings = []

            try:
                await sync_strike_roles(g, u)

            except Exception:
                logging.exception("Aktualizace Strike role")
                warnings.append(
                    "⚠️ Strike uložen, ale roli nešlo změnit."
                )


            ch = g.get_channel(STRIKES_HISTORY_CHANNEL)

            try:
                if ch:
 
                    ping_roles = [
                        r for r in g.roles
                        if r.name.casefold() in (
                            "majitel",
                            "spolumajitel",
                            "spolumajitelka"
                        )
                    ] if count == 3 else []

                    await ch.send(
                        content=(
                            "🚨 " + " ".join(
                                r.mention for r in ping_roles
                            )
                        ) if ping_roles else None,
                        embed=em,
                        allowed_mentions=discord.AllowedMentions(
                            roles=ping_roles,
                            users=False,
                            everyone=False
                        )
                    )

                else:
                    warnings.append("Kanál historie nenalezen.")
            except discord.HTTPException:
                warnings.append("Historii nešlo odeslat.")

            try:
                await m.send(embed=em)
            except discord.HTTPException:
                warnings.append("Zaměstnanec má nedostupné DM.")

            try:
                await refresh(g, u)
            except Exception:
                logging.exception("Aktualizace striku na kartě")
                warnings.append("Kartu nešlo aktualizovat.")

            result = (
                f"✅ Strike udělen zaměstnanci {e['name']}.\n"
                f"⚠️ Aktuální počet: {count}/{MAX_STRIKES}"
            )

            if warnings:
                result += "\n" + "\n".join(warnings)

            await respond(i, result)



# ==========================================
# STRIKES | ODEBRÁNÍ STRIKU
# ==========================================

async def show_strike_removal(i, user_id):

    if not strikes_allowed(i):
        return await respond(i, "❌ Bez oprávnění.")

    rows = db.execute(
        "SELECT * FROM strikes "
        "WHERE g=? AND u=? AND active=1 "
        "ORDER BY issued_at DESC",
        (i.guild.id, user_id)
    ).fetchall()

    if not rows:
        return await respond(
            i, "🟢 Zaměstnanec nemá žádné aktivní striky."
        )

    await i.response.send_message(
        "⚠️ Vyber strike, který chceš odebrat:",
        view=StrikeRemoveView(
            user_id, rows, i.user.id
        ),
        ephemeral=True
    )


class StrikeRemoveView(SafeView):

    def __init__(self, user_id, rows, reviewer):

        super().__init__(timeout=300)

        self.user_id = user_id
        self.reviewer = reviewer

        select = discord.ui.Select(
            placeholder="Vyber strike k odebrání...",
            options=[
                discord.SelectOption(
                    label=f"Strike #{r['id']}",
                    description=r["reason"][:100],
                    value=str(r["id"])
                )
                for r in rows[:25]
            ]
        )

        select.callback = self.selected
        self.add_item(select)

    async def selected(self, i):

        if (
            not strikes_allowed(i)
            or i.user.id != self.reviewer
        ):
            return await respond(i, "❌ Bez oprávnění.")

        strike_id = int(i.data["values"][0])

        await i.response.send_modal(
            StrikeRemoveModal(
                self.user_id, strike_id
            )
        )


class StrikeRemoveModal(
    discord.ui.Modal,
    title="Odebrat zaměstnanci strike"
):

    reason = discord.ui.TextInput(
        label="Důvod odebrání striku",
        placeholder="Napiš důvod odebrání...",
        style=discord.TextStyle.paragraph,
        max_length=1000,
        required=True
    )

    def __init__(self, user_id, strike_id):

        super().__init__()

        self.user_id = user_id
        self.strike_id = strike_id

    async def on_submit(self, i):

        await defer(i)

        if not strikes_allowed(i):
            return await respond(i, "❌ Bez oprávnění.")

        g = i.guild
        u = self.user_id

        async with lock(g.id, u):

            e = employee(g.id, u)
            m = g.get_member(u)

            if not e:
                return await respond(
                    i, "❌ Zaměstnanec nenalezen."
                )

            strike = one(
                "SELECT * FROM strikes "
                "WHERE id=? AND g=? AND u=? AND active=1",
                (self.strike_id, g.id, u)
            )

            if not strike:
                return await respond(
                    i, "❌ Strike již byl odebrán nebo neexistuje."
                )

            now = int(time.time())
            reason = self.reason.value.strip()

            if not reason:
                return await respond(
                    i, "❌ Vyplň důvod odebrání."
                )

            write(
                "UPDATE strikes SET active=0, "
                "removed_by=?, removed_at=?, remove_reason=? "
                "WHERE id=? AND g=? AND u=? AND active=1",
                (
                    i.user.id, now, reason,
                    self.strike_id, g.id, u
                )
            )

            count = one(
                "SELECT COUNT(*) AS n FROM strikes "
                "WHERE g=? AND u=? AND active=1",
                (g.id, u)
            )["n"]

            em = discord.Embed(
                title="🟢 VANILLA | ODEBRANÝ STRIKE",
                color=0x2ECC71
            )

            em.add_field(
                name="👤 Zaměstnanec",
                value=f"{e['name']} • <@{u}>",
                inline=False
            )

            em.add_field(
                name="⚠️ Aktuální počet striků",
                value=f"{count}/{MAX_STRIKES}"
            )

            em.add_field(
                name="📋 Původní důvod striku",
                value=strike["reason"],
                inline=False
            )

            em.add_field(
                name="📝 Důvod odebrání",
                value=reason,
                inline=False
            )

            em.add_field(
                name="👑 Odebral",
                value=i.user.mention
            )

            em.add_field(
                name="📅 Datum",
                value=f"<t:{now}:f>"
            )

            em.set_footer(
                text=f"Vanilla Unicorn | Strike #{self.strike_id}"
            )


            warnings = []

            try:
                await sync_strike_roles(g, u)

            except Exception:
                logging.exception("Aktualizace Strike role")
                warnings.append(
                    "⚠️ Strike uložen, ale roli nešlo změnit."
                )


            ch = g.get_channel(STRIKES_HISTORY_CHANNEL)

            try:
                if ch:
                    await ch.send(
                        embed=em,
                        allowed_mentions=discord.AllowedMentions.none()
                    )
                else:
                    warnings.append("Kanál historie nenalezen.")

            except discord.HTTPException:
                warnings.append("Historii nešlo odeslat.")

            try:
                if m:
                    await m.send(embed=em)
                else:
                    warnings.append("Zaměstnanec není na serveru.")

            except discord.HTTPException:
                warnings.append("Zaměstnanec má nedostupné DM.")

            try:
                await refresh(g, u)

            except Exception:
                logging.exception("Aktualizace pracovní karty")
                warnings.append("Kartu nešlo aktualizovat.")

            result = (
                f"✅ Strike odebrán zaměstnanci {e['name']}.\n"
                f"⚠️ Aktuální počet: {count}/{MAX_STRIKES}"
            )

            if warnings:
                result += "\n" + "\n".join(warnings)

            await respond(i, result)



# ==========================================
# STRIKES | HISTORIE ZAMĚSTNANCE
# ==========================================

async def show_employee_strikes(i, user_id):

    await defer(i)

    if not strikes_allowed(i):
        return await respond(i, "❌ Bez oprávnění.")

    g = i.guild
    e = employee(g.id, user_id)
    m = g.get_member(user_id)

    if not e:
        return await respond(
            i, "❌ Zaměstnanec nenalezen."
        )

    rows = db.execute(
        "SELECT * FROM strikes "
        "WHERE g=? AND u=? "
        "ORDER BY issued_at DESC, id DESC",
        (g.id, user_id)
    ).fetchall()

    active = sum(1 for r in rows if r["active"])
    removed = len(rows) - active

    color = (
        0xE74C3C if active >= MAX_STRIKES
        else 0xF1C40F if active
        else 0x2ECC71
    )

    em = discord.Embed(
        title="📋 VANILLA | PŘEHLED ZAMĚSTNANCE",
        description=f"**{e['name']}** • <@{user_id}>",
        color=color
    )

    em.add_field(
        name="💼 Pozice",
        value=position(m)[0] if m else "Neznámá"
    )

    em.add_field(
        name="⚠️ Aktivní striky",
        value=f"{active}/{MAX_STRIKES}"
    )

    em.add_field(
        name="🟢 Odebrané striky",
        value=str(removed)
    )

    em.add_field(
        name="📊 Celkem uděleno",
        value=str(len(rows))
    )

    if active >= MAX_STRIKES:
        status = "🔴 MAXIMÁLNÍ POČET STRIKŮ"
    elif active:
        status = "🟠 ZAMĚSTNANEC MÁ STRIKE"
    else:
        status = "🟢 BEZ AKTIVNÍCH STRIKŮ"

    em.add_field(
        name="📌 Stav zaměstnance",
        value=status,
        inline=False
    )

    if m:
        em.set_thumbnail(url=m.display_avatar.url)

    em.set_footer(
        text="Vanilla Unicorn | Management"
    )

    await i.followup.send(
        embed=em,
        ephemeral=True
    )

    if not rows:
        return await respond(
            i, "🟢 Zaměstnanec nemá žádnou historii striků."
        )

    await i.followup.send(
        embed=strike_history_embed(rows, 0),
        view=StrikeHistoryView(
            rows, i.user.id
        ),
        ephemeral=True
    )


def strike_history_embed(rows, page):

    r = rows[page]

    em = discord.Embed(
        title=f"📋 HISTORIE | STRIKE #{r['id']}",
        color=0xE74C3C if r["active"] else 0x2ECC71
    )

    em.add_field(
        name="📌 Stav",
        value=(
            "🔴 AKTIVNÍ"
            if r["active"]
            else "🟢 ODEBRANÝ"
        ),
        inline=False
    )

    em.add_field(
        name="📝 Důvod udělení",
        value=r["reason"],
        inline=False
    )

    em.add_field(
        name="👑 Udělil",
        value=f"<@{r['issued_by']}>"
    )

    em.add_field(
        name="📅 Datum udělení",
        value=f"<t:{r['issued_at']}:f>"
    )

    if not r["active"]:

        em.add_field(
            name="📝 Důvod odebrání",
            value=r["remove_reason"] or "Neuvedeno",
            inline=False
        )

        em.add_field(
            name="👑 Odebral",
            value=(
                f"<@{r['removed_by']}>"
                if r["removed_by"]
                else "Neznámý"
            )
        )

        em.add_field(
            name="📅 Datum odebrání",
            value=(
                f"<t:{r['removed_at']}:f>"
                if r["removed_at"]
                else "Neznámé"
            )
        )

    em.set_footer(
        text=f"Vanilla Unicorn | Záznam {page + 1}/{len(rows)}"
    )

    return em


class StrikeHistoryView(SafeView):

    def __init__(self, rows, reviewer):

        super().__init__(timeout=300)

        self.rows = rows
        self.reviewer = reviewer
        self.page = 0

        self.update_buttons()

    def update_buttons(self):

        self.previous.disabled = self.page == 0
        self.next_page.disabled = (
            self.page >= len(self.rows) - 1
        )

    async def change_page(self, i, direction):

        if (
            not strikes_allowed(i)
            or i.user.id != self.reviewer
        ):
            return await respond(
                i, "❌ Bez oprávnění."
            )

        self.page = max(
            0,
            min(
                len(self.rows) - 1,
                self.page + direction
            )
        )

        self.update_buttons()

        await i.response.edit_message(
            embed=strike_history_embed(
                self.rows, self.page
            ),
            view=self
        )

    @discord.ui.button(
        label="PŘEDCHOZÍ",
        emoji="⬅️",
        style=discord.ButtonStyle.secondary
    )
    async def previous(self, i, b):
        await self.change_page(i, -1)

    @discord.ui.button(
        label="DALŠÍ",
        emoji="➡️",
        style=discord.ButtonStyle.primary
    )
    async def next_page(self, i, b):
        await self.change_page(i, 1)



# ==========================================
# STRIKES | CELKOVÝ PŘEHLED
# ==========================================

async def strikes_overview(i):

    await defer(i)

    if not strikes_allowed(i):
        return await respond(i, "❌ Bez oprávnění.")

    g = i.guild

    rows = db.execute(
        """
        SELECT e.u, e.name,
        COUNT(s.id) AS strikes
        FROM employees e
        LEFT JOIN strikes s
        ON s.g=e.g AND s.u=e.u AND s.active=1
        WHERE e.g=?
        GROUP BY e.u, e.name
        ORDER BY strikes DESC, e.name
        """,
        (g.id,)
    ).fetchall()

    groups = {0: [], 1: [], 2: [], 3: []}

    for r in rows:

        m = g.get_member(r["u"])

        if not m or not position(m)[1]:
            continue

        count = min(r["strikes"], MAX_STRIKES)

        groups[count].append(
            f"**{discord.utils.escape_markdown(r['name'])}** • "
            f"{position(m)[0]} • <@{r['u']}>"
        )

    total = sum(len(v) for v in groups.values())

    active = one(
        "SELECT COUNT(*) AS n FROM strikes "
        "WHERE g=? AND active=1",
        (g.id,)
    )["n"]

    removed = one(
        "SELECT COUNT(*) AS n FROM strikes "
        "WHERE g=? AND active=0",
        (g.id,)
    )["n"]

    em = discord.Embed(
        title="📊 VANILLA | PŘEHLED VŠECH STRIKŮ",
        description="Aktuální přehled zaměstnanců a striků.",
        color=0xE74C3C if groups[3] else COLOR
    )

    fields = [
        ("👥 Zaměstnanci", total),
        ("⚠️ Aktivní striky v evidenci", active),
        ("📋 Historicky odebráno", removed),
        ("🟢 Bez striků", len(groups[0])),
        ("🟡 1/3 strike", len(groups[1])),
        ("🟠 2/3 striky", len(groups[2])),
        ("🔴 3/3 striky", len(groups[3]))
    ]

    for name, value in fields:
        em.add_field(
            name=name,
            value=str(value)
        )

    em.add_field(
        name="📌 Celkový stav",
        value=(
            "🚨 Někteří zaměstnanci mají 3/3 striky."
            if groups[3]
            else "🟢 Nikdo nemá maximální počet striků."
        ),
        inline=False
    )

    em.set_footer(
        text="Vanilla Unicorn | Management"
    )

    await i.followup.send(
        embed=em,
        ephemeral=True
    )

    labels = {
        3: ("🔴 ZAMĚSTNANCI | 3/3 STRIKY", 0xE74C3C),
        2: ("🟠 ZAMĚSTNANCI | 2/3 STRIKY", 0xE67E22),
        1: ("🟡 ZAMĚSTNANCI | 1/3 STRIKE", 0xF1C40F)
    }

    for count in (3, 2, 1):

        members = groups[count]

        if not members:
            continue

        title, color = labels[count]

        for start in range(0, len(members), 10):

            part = members[start:start + 10]

            detail = discord.Embed(
                title=title,
                description="\n\n".join(part),
                color=color
            )

            detail.set_footer(
                text="Vanilla Unicorn | Strikes System"
            )

            await i.followup.send(
                embed=detail,
                ephemeral=True,
                allowed_mentions=discord.AllowedMentions.none()
            )



class Bot(commands.Bot):

    async def setup_hook(self):

        self.add_view(RegisterView())
        self.add_view(WorkView())

        for a in db.execute(
            "SELECT id,message FROM applications "
            "WHERE status='pending'"
        ):
            self.add_view(
                ReviewView(a["id"]),
                message_id=a["message"]
            )

        self.add_view(AbsencePanelView())
        self.add_view(AbsenceReviewView())


        self.add_view(StrikesView())
        self.add_view(ManagementView())
        self.add_view(EconomyView())
        self.add_view(EconomyWeeklyView())
        self.add_view(EconomyMonthlyView())

        guild = discord.Object(id=SERVER_ID)

        self.tree.copy_global_to(guild=guild)

        synced = await self.tree.sync(guild=guild)

        logging.info(
            "Synchronizováno %s příkazů",
            len(synced)
        )


intents = discord.Intents.default()
intents.members = True

bot = Bot(
    command_prefix="!",
    intents=intents
)


@bot.event
async def on_ready():

    logging.info(
        "Vanilla Manager online: %s",
        bot.user
    )

    logging.info(
        "Vanilla Manager: Omluvenky aktivní."
    )


# ==========================================
# PŘÍKAZ NASTAVIT PANEL
# ==========================================

@bot.tree.command(
    name="nastavit_panel",
    description="Vytvoří registrační panel"
)
async def panel(i: discord.Interaction):

    await defer(i)

    if not owner(i.user):
        return await respond(i, "Pouze vedení.")

    ch = i.guild.get_channel(REG)

    if not ch:
        return await respond(
            i, "Registrační kanál nenalezen."
        )

    async for msg in ch.history(limit=100):

        if msg.author.id == bot.user.id and any(
            getattr(c, "custom_id", None) == "vm2:register"
            for row in msg.components
            for c in row.children
        ):
            return await respond(
                i, "Panel už existuje."
            )

    await ch.send(
        embed=discord.Embed(
            title="🦄 VANILLA UNICORN",
            description=(
                "Klikni na tlačítko a vytvoř "
                "žádost o zaměstnání."
            ),
            color=COLOR
        ),
        view=RegisterView()
    )

    await respond(i, "Panel vytvořen.")


# ==========================================
# PŘÍKAZ OBNOVIT SLOŽKU
# ==========================================

@bot.tree.command(
    name="obnovit_slozku",
    description="Obnoví pracovní kartu a složku zaměstnance"
)
async def restore(
    i: discord.Interaction,
    clen: discord.Member
):

    await defer(i)

    if not owner(i.user):
        return await respond(i, "Pouze vedení.")

    async with lock(i.guild.id, clen.id):

        e = employee(i.guild.id, clen.id)

        if not e:
            return await respond(
                i, "Zaměstnanec není v databázi."
            )

        ch = await folder(
            i.guild,
            clen,
            e["name"]
        )

        await respond(
            i, f"Obnoveno: {ch.mention}"
        )


# ==========================================
# PŘÍKAZ PŘIDAT ZAMĚSTNANCE
# ==========================================

@bot.tree.command(
    name="pridat_zamestnance",
    description="Zařadí zaměstnance do evidence"
)
async def add(
    i: discord.Interaction,
    clen: discord.Member,
    ic_jmeno: str
):

    await defer(i)

    if not owner(i.user):
        return await respond(i, "Pouze vedení.")

    if not position(clen)[1]:
        return await respond(
            i, "Nejdříve přiděl pracovní roli."
        )

    async with lock(i.guild.id, clen.id):

        ch = await folder(
            i.guild,
            clen,
            ic_jmeno
        )

        await respond(
            i, f"Evidence vytvořena: {ch.mention}"
        )


# ==========================================
# PŘÍKAZ NASTAVIT OMLUVENKY
# ==========================================

@bot.tree.command(
    name="nastavit_omluvenky",
    description="Vytvoří panel omluvenek"
)
async def nastavit_omluvenky(
    i: discord.Interaction
):

    await defer(i)

    if not owner(i.user):
        return await respond(i, "Pouze vedení.")

    ch = i.guild.get_channel(
        ABSENCE_CHANNEL
    )

    if not ch:
        return await respond(
            i, "Kanál omluvenek nenalezen."
        )

    async for msg in ch.history(limit=100):

        if msg.author.id == bot.user.id and any(
            getattr(c, "custom_id", None)
            == "vanilla_absence_create"
            for row in msg.components
            for c in row.children
        ):
            return await respond(
                i, "Panel už existuje."
            )

    em = discord.Embed(
        title="🦄 VANILLA UNICORN | OMLUVENKY",
        description=(
            "Nemůžeš se dostavit do práce?\n\n"
            "Klikni na tlačítko níže a vyplň omluvenku.\n\n"
            "📅 Datum začátku nepřítomnosti\n"
            "📅 Datum konce nepřítomnosti\n"
            "📝 Důvod nepřítomnosti\n\n"
            "O výsledku tě bude informovat Vanilla Manager."
        ),
        color=COLOR
    )

    em.set_footer(
        text="Vanilla Unicorn | Personální systém"
    )

    await ch.send(
        embed=em,
        view=AbsencePanelView()
    )

    await respond(
        i, "✅ Panel omluvenek vytvořen."
    )


# ==========================================
# AUTOMATICKÁ AKTUALIZACE PRACOVNÍ KARTY
# ==========================================


@bot.event
async def on_member_update(before, after):

    if before.roles == after.roles:
        return

    if after.guild.id != SERVER_ID:
        return

    async with lock(after.guild.id, after.id):

        e = employee(after.guild.id, after.id)

        if not e:
            return

        try:
            if position(before) != position(after) or owner(before) != owner(after):
                if after.guild.get_channel(e["channel"] or 0):
                    await folder(
                        after.guild,
                        after,
                        e["name"]
                    )
            else:
                await refresh(after.guild, after.id)

        except Exception:
            logging.exception(
                "Aktualizace slozky po zmene role"
            )



@bot.tree.error
async def command_error(i, error):

    logging.error(
        "Příkaz selhal",
        exc_info=(
            type(error),
            error,
            error.__traceback__
        )
    )

    await respond(
        i,
        "Příkaz selhal. Zkontroluj Railway logy "
        "a oprávnění bota."
    )

@bot.tree.command(
    name="vytvorit_slozku_vedeni",
    description="Vytvoří osobní složku vedení."
)
async def vytvorit_slozku_vedeni(
    i: discord.Interaction,
    clen: discord.Member,
    jmeno: str
):
    if not owner(i.user):
        return await respond(i, "Bez oprávnění.")

    roles = {r.name.casefold() for r in clen.roles}

    if not roles & {"majitel", "spolumajitel", "spolumajitelka"}:
        return await respond(i, "Člen nemá roli vedení.")

    await i.response.defer(ephemeral=True)

    ch = await folder(i.guild, clen, jmeno)

    await respond(
        i,
        f"Složka vedení vytvořena: {ch.mention}"
    )
# ==========================================
# SPUŠTĚNÍ VANILLA MANAGERU
# ==========================================

# ==========================================
# AUTOMATICKÁ ROLE OMLUVENKA
# ==========================================

from discord.ext import tasks
from zoneinfo import ZoneInfo
from datetime import datetime


@tasks.loop(seconds=60)
async def kontrola_omluvenek():

    g = bot.get_guild(SERVER_ID)

    if not g:
        return

    role_omluvenka = discord.utils.get(
        g.roles,
        name="Omluvenka"
    )

    if not role_omluvenka:
        logging.warning("Chybí role Omluvenka.")
        return

    dnes = datetime.now(
        ZoneInfo("Europe/Prague")
    ).date()

    aktivni = set()

    rows = adb.execute(
        """
        SELECT user_id, date_from, date_to
        FROM omluvenky
        WHERE status='approved'
        """
    ).fetchall()

    for row in rows:

        try:
            zacatek = datetime.strptime(
                row["date_from"], "%d.%m.%Y"
            ).date()

            konec = datetime.strptime(
                row["date_to"], "%d.%m.%Y"
            ).date()

            if zacatek <= dnes <= konec:
                aktivni.add(int(row["user_id"]))

        except (ValueError, TypeError):
            continue

    for user_id in aktivni:

        member = g.get_member(user_id)

        if not member:
            try:
                member = await g.fetch_member(user_id)
            except discord.HTTPException:
                continue

        if role_omluvenka not in member.roles:

            try:
                await member.add_roles(
                    role_omluvenka,
                    reason="Aktivní schválená omluvenka"
                )

                logging.info(
                    "Omluvenka přidána: %s", member
                )

            except discord.HTTPException:
                logging.exception(
                    "Nelze přidat roli Omluvenka"
                )

    for member in list(role_omluvenka.members):

        if member.id not in aktivni:

            try:
                await member.remove_roles(
                    role_omluvenka,
                    reason="Omluvenka již není aktivní"
                )

                logging.info(
                    "Omluvenka odebrána: %s", member
                )

            except discord.HTTPException:
                logging.exception(
                    "Nelze odebrat roli Omluvenka"
                )


@kontrola_omluvenek.before_loop
async def pred_kontrolou_omluvenek():
    await bot.wait_until_ready()


@bot.listen("on_ready")
async def spustit_kontrolu_omluvenek():

    if not kontrola_omluvenek.is_running():

        kontrola_omluvenek.start()

        logging.info(
            "Automatické omluvenky aktivní."
        )



async def cancel_absence(i):
    async with lock(i.guild.id, i.user.id):
        result = adb.execute(
            """
            UPDATE omluvenky
            SET status='cancelled'
            WHERE user_id=?
            AND status IN ('pending', 'approved')
            """,
            (i.user.id,)
        )
        adb.commit()

        if result.rowcount == 0:
            return await respond(
                i,
                "Nemáš žádnou omluvenku ke zrušení."
            )

        role_omluvenka = discord.utils.get(
            i.guild.roles,
            name="Omluvenka"
        )

        if role_omluvenka and role_omluvenka in i.user.roles:
            try:
                await i.user.remove_roles(
                    role_omluvenka,
                    reason="Zaměstnanec zrušil omluvenku"
                )
            except discord.HTTPException:
                logging.exception("Nelze odebrat roli Omluvenka")

        ch = i.guild.get_channel(ABSENCE_REVIEW_CHANNEL)

        if ch:
            em = discord.Embed(
                title="❌ OMLUVENKA ZRUŠENA",
                description=(
                    f"Zaměstnanec {i.user.mention} "
                    "zrušil svou omluvenku."
                ),
                color=0xE74C3C
            )

            try:
                await ch.send(embed=em)
            except discord.HTTPException:
                logging.exception("Nelze informovat vedení")

        await respond(
            i,
            "✅ Tvoje omluvenka byla zrušena."
        )



@bot.tree.command(
    name="presunout_slozky",
    description="Rozdeli existujici slozky podle pozic."
)
async def presunout_slozky(i: discord.Interaction):

    await defer(i)

    if not i.guild or i.guild.id != SERVER_ID:
        return await respond(i, "Nespravny server.")

    if not owner(i.user):
        return await respond(i, "Pouze vedeni.")

    rows = db.execute(
        "SELECT * FROM employees WHERE g=?",
        (i.guild.id,)
    ).fetchall()

    hotovo = 0
    chyby = 0
    preskoceno = 0

    for row in rows:

        async with lock(i.guild.id, row["u"]):

            try:
                m = await i.guild.fetch_member(row["u"])

                e = employee(i.guild.id, row["u"])

                if not e or not i.guild.get_channel(e["channel"] or 0):
                    preskoceno += 1
                    continue

                await folder(
                    i.guild,
                    m,
                    e["name"]
                )

                hotovo += 1

            except discord.NotFound:
                preskoceno += 1

            except Exception:
                chyby += 1
                logging.exception(
                    "Chyba pri presunu slozky"
                )

    await respond(
        i,
        f"✅ Presunuto: {hotovo}\n"
        f"⏭️ Preskoceno: {preskoceno}\n"
        f"❌ Chyby: {chyby}"
    )



# ==========================================
# STRIKES | VYTVOŘENÍ PANELU
# ==========================================

@bot.tree.command(
    name="nastavit_striky",
    description="Vytvoří hlavní panel systému striků."
)
async def nastavit_striky(i: discord.Interaction):

    await defer(i)

    if not strikes_allowed(i):
        return await respond(i, "❌ Pouze vedení.")

    ch = i.guild.get_channel(STRIKES_CHANNEL)

    if not ch:
        return await respond(
            i, "❌ Kanál strikes nebyl nalezen."
        )

    em = discord.Embed(
        title="⚠️ VANILLA | STRIKES SYSTEM",
        description=(
            "Oficiální systém evidence striků "
            "zaměstnanců Vanilla Unicorn.\n\n"
            "⚠️ **PŘIDAT STRIKE**\n"
            "Udělení striku zaměstnanci.\n\n"
            "➖ **ODEBRAT STRIKE**\n"
            "Odebrání aktivního striku.\n\n"
            "👤 **VYHLEDAT ZAMĚSTNANCE**\n"
            "Zobrazení striků a kompletní historie.\n\n"
            "📊 **PŘEHLED VŠECH STRIKŮ**\n"
            "Celkový přehled zaměstnanců."
        ),
        color=0xE74C3C
    )

    em.add_field(
        name="📋 Pravidla systému",
        value=(
            "🟢 0/3 – Bez striků\n"
            "🟡 1/3 – První strike\n"
            "🟠 2/3 – Druhý strike\n"
            "🔴 3/3 – Maximální počet striků"
        ),
        inline=False
    )

    em.add_field(
        name="🔒 Oprávnění",
        value=(
            "Majitel • Spolumajitel • Spolumajitelka"
        ),
        inline=False
    )

    em.set_footer(
        text="Vanilla Unicorn | Management"
    )

    try:

        async for msg in ch.history(limit=100):

            if msg.author.id != bot.user.id:
                continue

            if any(
                getattr(item, "custom_id", None)
                == "vanilla:strikes:add"
                for row in msg.components
                for item in row.children
            ):

                await msg.edit(
                    embed=em,
                    view=StrikesView()
                )

                return await respond(
                    i, "✅ Panel striků byl aktualizován."
                )

        await ch.send(
            embed=em,
            view=StrikesView()
        )

        await respond(
            i, f"✅ Panel striků vytvořen: {ch.mention}"
        )

    except discord.HTTPException:

        logging.exception("Vytvoření panelu striků")

        await respond(
            i, "❌ Panel nelze vytvořit. Zkontroluj oprávnění bota."
        )



# ==========================================
# VANILLA | AUTOMATICKÉ STRIKE ROLE
# ==========================================

STRIKE_ROLES = {
    1: 1578178601004568649,
    2: 1578178794366181446,
    3: 1578178856647532614
}


async def sync_strike_roles(g, u):

    m = await g.fetch_member(u)

    count = one(
        "SELECT COUNT(*) AS n FROM strikes "
        "WHERE g=? AND u=? AND active=1",
        (g.id, u)
    )["n"]

    count = min(count, 3)

    roles = {
        n: g.get_role(role_id)
        for n, role_id in STRIKE_ROLES.items()
    }

    if any(r is None for r in roles.values()):
        raise RuntimeError("Některá Strike role neexistuje.")

    target = roles.get(count)

    for r in roles.values():
        if r in m.roles and r != target:
            await m.remove_roles(
                r,
                reason="Aktualizace počtu striků"
            )

    if target and target not in m.roles:
        await m.add_roles(
            target,
            reason="Aktualizace počtu striků"
        )


@bot.tree.command(
    name="synchronizovat_striky",
    description="Synchronizuje Strike role zaměstnanců"
)
async def synchronizovat_striky(i: discord.Interaction):

    if not owner(i.user):
        return await respond(i, "❌ Pouze vedení.")

    await defer(i)

    g = i.guild
    success = 0
    errors = 0

    rows = db.execute(
        "SELECT u FROM employees WHERE g=?",
        (g.id,)
    ).fetchall()

    users = {r["u"] for r in rows}

    for role_id in STRIKE_ROLES.values():
        r = g.get_role(role_id)
        if r:
            users.update(m.id for m in r.members)

    for u in users:
        try:
            async with lock(g.id, u):
                await sync_strike_roles(g, u)
            success += 1

        except Exception:
            errors += 1
            logging.exception("Synchronizace Strike role")

    await respond(
        i,
        f"✅ Synchronizováno: {success}\n"
        f"❌ Chyby: {errors}"
    )



# ==========================================
# VANILLA | PREHLED ZAMESTNANCU
# ==========================================

def management_data(g):

    today = datetime.now(
        ZoneInfo("Europe/Prague")
    ).date()

    rows = db.execute(
        "SELECT * FROM employees WHERE g=?",
        (g.id,)
    ).fetchall()

    absences = {}

    for a in adb.execute(
        "SELECT * FROM omluvenky "
        "WHERE status='approved'"
    ).fetchall():

        try:
            start = datetime.strptime(
                a["date_from"], "%d.%m.%Y"
            ).date()

            end = datetime.strptime(
                a["date_to"], "%d.%m.%Y"
            ).date()

            if start <= today <= end:
                absences[a["user_id"]] = a

        except (ValueError, TypeError):
            continue

    result = []

    for e in rows:

        m = g.get_member(e["u"])

        if not m or m.bot:
            continue

        pos, rate = position(m)

        if not rate:
            continue

        strikes = one(
            "SELECT COUNT(*) AS n FROM strikes "
            "WHERE g=? AND u=? AND active=1",
            (g.id, m.id)
        )["n"]

        result.append({
            "member": m,
            "employee": e,
            "name": e["name"],
            "position": pos,
            "rate": rate,
            "working": bool(e["started"]),
            "absence": absences.get(m.id),
            "strikes": strikes,
            "balance": e["earned"] - paid(g.id, m.id)
        })

    return result

def management_embed(g):

    data = management_data(g)

    working = sum(
        1 for e in data if e["working"]
    )

    absent = sum(
        1 for e in data if e["absence"]
    )

    strikes = sum(
        1 for e in data if e["strikes"] > 0
    )

    em = discord.Embed(
        title="🦄 VANILLA UNICORN | MANAGEMENT",
        description=(
            "📊 Automatický přehled zaměstnanců\n"
            "━━━━━━━━━━━━━━━━━━━━"
        ),
        color=COLOR
    )

    em.add_field(
        name="👥 Celkem zaměstnanců",
        value=f"**{len(data)}**",
        inline=True
    )

    em.add_field(
        name="🟢 Právě pracuje",
        value=f"**{working}**",
        inline=True
    )

    em.add_field(
        name="📅 Na omluvence",
        value=f"**{absent}**",
        inline=True
    )

    em.add_field(
        name="⚠️ Zaměstnanci se strikem",
        value=f"**{strikes}**",
        inline=True
    )

    groups = [
        ("🛡️ Security", [
            "Vedení Security",
            "Security",
            "Zk.security"
        ]),
        ("🍸 Barmani", [
            "Hlavní barman",
            "Barman",
            "Zk.barman"
        ]),
        ("💃 Tanečnice", ["Tanečnice"]),
        ("🎧 DJ", ["DJ"]),
        ("💵 Pokladníci", ["Pokladník"]),
        ("👔 Manažeři", ["Manažer"])
    ]

    lines = []

    for label, positions in groups:

        count = sum(
            1 for e in data
            if e["position"] in positions
        )

        lines.append(
            f"{label}: **{count}**"
        )

    em.add_field(
        name="📋 Rozdělení personálu",
        value="\n".join(lines),
        inline=False
    )

    em.set_footer(
        text="Vanilla Unicorn | Management System"
    )

    return em



# ==========================================
# VANILLA | MANAGEMENT TLACITKA
# ==========================================

async def management_list(i, mode):

    if not strikes_allowed(i):
        return await respond(i, "❌ Pouze vedení.")

    await defer(i)

    data = management_data(i.guild)

    titles = {
        "all": "👥 VŠICHNI ZAMĚSTNANCI",
        "working": "🟢 AKTIVNÍ SMĚNY",
        "absence": "📅 AKTIVNÍ OMLUVENKY",
        "strikes": "⚠️ ZAMĚSTNANCI SE STRIKY",
        "unpaid": "💰 NEVYPLACENÉ MZDY"
    }

    if mode == "working":
        data = [e for e in data if e["working"]]

    elif mode == "absence":
        data = [e for e in data if e["absence"]]

    elif mode == "strikes":
        data = [e for e in data if e["strikes"] > 0]

    elif mode == "unpaid":
        data = [e for e in data if e["balance"] > 0]

    data.sort(key=lambda e: (
        e["position"],
        e["name"].casefold()
    ))

    if not data:
        return await respond(
            i, "📋 Žádné záznamy."
        )

    for offset in range(0, len(data), 10):

        em = discord.Embed(
            title=titles[mode],
            color=COLOR,
            description=f"Celkový počet: **{len(data)}**"
        )

        for e in data[offset:offset + 10]:

            m = e["member"]
            row = e["employee"]

            value = (
                f"👤 {m.mention}\n"
                f"💼 Pozice: {e['position']}"
            )

            if mode == "all":

                value += (
                    f"\n{'🟢 Pracuje' if e['working'] else '🔴 Mimo směnu'}"
                    f"\n⚠️ Strikes: {e['strikes']}/3"
                )

                if e["absence"]:
                    value += "\n📅 Na omluvence"

            elif mode == "working":

                value += (
                    f"\n⏱️ Začátek: <t:{row['started']}:R>"
                    f"\n💰 Sazba: {money(row['rate'])}/h"
                )

            elif mode == "absence":

                a = e["absence"]

                value += (
                    f"\n📅 Od: {a['date_from']}"
                    f"\n📅 Do: {a['date_to']}"
                    f"\n📝 Důvod: {a['reason'][:500]}"
                )

            elif mode == "strikes":

                value += (
                    f"\n⚠️ Strikes: {e['strikes']}/3"
                )

            elif mode == "unpaid":

                value += (
                    f"\n💰 K vyplacení: {money(e['balance'])}"
                )

            em.add_field(
                name=e["name"],
                value=value,
                inline=False
            )

        em.set_footer(
            text="Vanilla Unicorn | Management"
        )

        await i.followup.send(
            embed=em,
            ephemeral=True
        )


class ManagementView(SafeView):

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="VŠICHNI ZAMĚSTNANCI",
        emoji="👥",
        style=discord.ButtonStyle.primary,
        custom_id="vm:management:all",
        row=0
    )
    async def all_employees(self, i, b):
        await management_list(i, "all")

    @discord.ui.button(
        label="AKTIVNÍ SMĚNY",
        emoji="🟢",
        style=discord.ButtonStyle.success,
        custom_id="vm:management:working",
        row=0
    )
    async def working(self, i, b):
        await management_list(i, "working")

    @discord.ui.button(
        label="AKTIVNÍ OMLUVENKY",
        emoji="📅",
        style=discord.ButtonStyle.secondary,
        custom_id="vm:management:absence",
        row=1
    )
    async def absence(self, i, b):
        await management_list(i, "absence")

    @discord.ui.button(
        label="ZAMĚSTNANCI SE STRIKY",
        emoji="⚠️",
        style=discord.ButtonStyle.danger,
        custom_id="vm:management:strikes",
        row=1
    )
    async def strikes(self, i, b):
        await management_list(i, "strikes")

    @discord.ui.button(
        label="NEVYPLACENÉ MZDY",
        emoji="💰",
        style=discord.ButtonStyle.success,
        custom_id="vm:management:unpaid",
        row=2
    )
    async def unpaid(self, i, b):
        await management_list(i, "unpaid")

    @discord.ui.button(
        label="AKTUALIZOVAT PŘEHLED",
        emoji="🔄",
        style=discord.ButtonStyle.secondary,
        custom_id="vm:management:refresh",
        row=2
    )
    async def update_overview(self, i, b):

        if not strikes_allowed(i):
            return await respond(i, "❌ Pouze vedení.")

        await defer(i)

        await i.message.edit(
            embed=management_embed(i.guild),
            view=ManagementView()
        )

        await respond(
            i, "✅ Přehled aktualizován."
        )



# ==========================================
# VANILLA | AUTOMATICKY MANAGEMENT
# ==========================================

management_message_id = None


async def find_management_message(ch):

    global management_message_id

    if management_message_id:

        try:
            return await ch.fetch_message(
                management_message_id
            )

        except discord.NotFound:
            management_message_id = None

    async for msg in ch.history(limit=100):

        if msg.author.id != bot.user.id:
            continue

        if any(
            getattr(item, "custom_id", None)
            == "vm:management:all"
            for row in msg.components
            for item in row.children
        ):

            management_message_id = msg.id
            return msg

    return None


@tasks.loop(seconds=60)
async def kontrola_managementu():

    try:

        g = bot.get_guild(SERVER_ID)

        if not g:
            return

        ch = g.get_channel(
            EMPLOYEE_OVERVIEW_CHANNEL
        )

        if not ch:
            return

        msg = await find_management_message(ch)

        if not msg:
            return

        em = management_embed(g)

        if (
            not msg.embeds
            or msg.embeds[0].to_dict() != em.to_dict()
        ):

            await msg.edit(
                embed=em,
                view=ManagementView()
            )

    except Exception:

        logging.exception(
            "Automaticka aktualizace managementu"
        )


@kontrola_managementu.before_loop
async def pred_kontrolou_managementu():

    await bot.wait_until_ready()


@bot.listen("on_ready")
async def spustit_management():

    if not kontrola_managementu.is_running():

        kontrola_managementu.start()

        logging.info(
            "Automaticky management aktivni."
        )



# ==========================================
# VANILLA | NASTAVENI MANAGEMENT PANELU
# ==========================================

@bot.tree.command(
    name="nastavit_prehled",
    description="Vytvoří přehled zaměstnanců Vanilla"
)
async def nastavit_prehled(i: discord.Interaction):

    global management_message_id

    if not strikes_allowed(i):
        return await respond(i, "❌ Pouze vedení.")

    await defer(i)

    ch = i.guild.get_channel(
        EMPLOYEE_OVERVIEW_CHANNEL
    )

    if not ch:
        return await respond(
            i, "❌ Kanál přehledu nebyl nalezen."
        )

    msg = await find_management_message(ch)

    if msg:

        await msg.edit(
            embed=management_embed(i.guild),
            view=ManagementView()
        )

    else:

        msg = await ch.send(
            embed=management_embed(i.guild),
            view=ManagementView()
        )

    management_message_id = msg.id

    await respond(
        i,
        f"✅ Management panel nastaven v {ch.mention}"
    )



# ==========================================
# VANILLA | OTEVIRANI PODNIKU
# ==========================================

def economy_allowed(i):
    return (
        i.guild is not None
        and i.guild.id == SERVER_ID
        and isinstance(i.user, discord.Member)
        and (
            owner(i.user)
            or any(
                r.name.casefold() == "pokladník"
                for r in i.user.roles
            )
        )
    )


def economy_session(g):
    return one(
        "SELECT * FROM economy_sessions "
        "WHERE g=? AND status='open'",
        (g,)
    )


async def economy_open(i):

    if not economy_allowed(i):
        return await respond(
            i, "❌ Pouze vedení a pokladníci."
        )

    await defer(i)

    if not economy_cash_initialized(i.guild.id):
        return await respond(
            i,
            "❌ Nejdříve nastav počáteční stav firemní kasy."
        )


    if economy_session(i.guild.id):
        return await respond(
            i, "⚠️ Podnik je již otevřený."
        )

    now = int(time.time())

    try:
        session_id = write(
            """
            INSERT INTO economy_sessions
            (g,opened_at,opened_by,status)
            VALUES(?,?,?,'open')
            """,
            (i.guild.id, now, i.user.id)
        ).lastrowid

    except sqlite3.IntegrityError:
        db.rollback()
        return await respond(
            i, "⚠️ Podnik je již otevřený."
        )

    await respond(
        i,
        f"🟢 Vanilla Unicorn byl otevřen.\n"
        f"📋 Provoz #{session_id}\n"
        f"🕒 Otevřeno: <t:{now}:f>\n"
        f"👤 Otevřel: {i.user.mention}"
    )



# ==========================================
# VANILLA | EVIDENCE PRIJMU
# ==========================================

INCOME_CATEGORIES = [
    "Vstupné",
    "Prodej nápojů",
    "VIP vstupy",
    "Ostatní příjmy"
]


async def economy_income(i):

    if not economy_allowed(i):
        return await respond(
            i, "❌ Pouze vedení a pokladníci."
        )

    session = economy_session(i.guild.id)

    if not session:
        return await respond(
            i, "❌ Podnik není otevřený."
        )

    await i.response.send_message(
        "💵 Vyber kategorii příjmu:",
        view=IncomeCategoryView(
            i.user.id, session["id"]
        ),
        ephemeral=True
    )


class IncomeCategoryView(SafeView):

    def __init__(self, user_id, session_id):

        super().__init__(timeout=300)

        self.user_id = user_id
        self.session_id = session_id

    @discord.ui.select(
        placeholder="Vyber kategorii příjmu...",
        options=[
            discord.SelectOption(label=x)
            for x in INCOME_CATEGORIES
        ]
    )
    async def select_category(self, i, select):

        if (
            not economy_allowed(i)
            or i.user.id != self.user_id
        ):
            return await respond(
                i, "❌ Bez oprávnění."
            )

        session = economy_session(i.guild.id)

        if not session or session["id"] != self.session_id:
            return await respond(
                i, "❌ Tento provoz již není aktivní."
            )

        await i.response.send_modal(
            IncomeModal(
                select.values[0],
                self.session_id
            )
        )



class IncomeModal(
    discord.ui.Modal,
    title="Vanilla | Zapsat obrat"
):

    amount = discord.ui.TextInput(
        label="Částka obratu v $",
        placeholder="Například 1500000",
        max_length=20,
        required=True
    )

    description = discord.ui.TextInput(
        label="Poznámka k obratu",
        placeholder="Nepovinná poznámka",
        style=discord.TextStyle.paragraph,
        max_length=500,
        required=False
    )


    def __init__(self, category, session_id):

        super().__init__()

        self.category = category
        self.session_id = session_id

    async def on_submit(self, i):

        await defer(i)

        if not economy_allowed(i):
            return await respond(
                i, "❌ Bez oprávnění."
            )

        raw = self.amount.value.replace(" ", "").strip()

        try:
            amount = int(raw)

            if amount <= 0 or amount > 1000000000000:
                raise ValueError()

        except ValueError:
            return await respond(
                i, "❌ Zadej platnou kladnou částku."
            )

        session = economy_session(i.guild.id)

        if not session or session["id"] != self.session_id:
            return await respond(
                i, "❌ Tento provoz již není aktivní."
            )


        description = (
            self.description.value.strip()
            or "Bez popisu"
        )

        await economy_confirm_amount(
            i, self, amount, description, "income"
        )

    async def save_transaction(self, i, amount, description):

        if not economy_allowed(i):
            return await respond(i, "❌ Bez oprávnění.")

        session = economy_session(i.guild.id)

        if not session or session["id"] != self.session_id:
            return await respond(
                i, "❌ Tento provoz již není aktivní."
            )

        now = int(time.time())


        g = i.guild.id

        if not economy_cash_initialized(g):
            return await respond(
                i,
                "❌ Nejdříve nastav firemní kasu příkazem /nastavit_kasu."
            )

        try:

            with db:

                before = economy_cash_balance(g)
                after = before

                transaction_id = db.execute(
                    """
                    INSERT INTO economy_transactions
                    (g,session_id,type,category,amount,
                    description,created_by,created_at)
                    VALUES(?,?,?,?,?,?,?,?)
                    """,
                    (
                        g,
                        self.session_id,
                        "income",
                        self.category,
                        amount,
                        description,
                        i.user.id,
                        now
                    )
                ).lastrowid

                db.execute(
                    """
                    UPDATE economy_cash
                    SET balance=?,
                    updated_at=?,
                    updated_by=?
                    WHERE g=?
                    """,
                    (after, now, i.user.id, g)
                )

                db.execute(
                    """
                    INSERT INTO economy_cash_history
                    (g,type,amount,balance_before,
                    balance_after,description,
                    created_by,created_at,source_key)
                    VALUES(?,?,?,?,?,?,?,?,?)
                    """,
                    (
                        g,
                        "income",
                        0,
                        before,
                        after,
                        description,
                        i.user.id,
                        now,
                        f"income:{transaction_id}"
                    )
                )

        except Exception:

            logging.exception("Pridani prijmu do firemni kasy")

            return await respond(
                i,
                "❌ Příjem se nepodařilo uložit."
            )


        em = discord.Embed(
            title="💵 VANILLA | ZAPSANÝ OBRAT",
            color=0x2ECC71
        )

        em.add_field(
            name="📋 Kategorie",
            value=self.category,
            inline=True
        )

        em.add_field(
            name="💰 Zapsaný obrat",
            value=money(amount),
            inline=True
        )

        em.add_field(
            name="📝 Popis",
            value=description,
            inline=False
        )

        em.add_field(
            name="👤 Zaznamenal",
            value=i.user.mention,
            inline=True
        )

        em.add_field(
            name="🕒 Datum",
            value=f"<t:{now}:f>",
            inline=True
        )

        em.add_field(
            name="🦄 Provoz",
            value=f"#{self.session_id}",
            inline=True
        )

        em.add_field(
            name="🏦 Kasa před zápisem",
            value=money(before),
            inline=True
        )

        em.add_field(
            name="🏦 Kasa po zápisu",
            value=money(after),
            inline=True
        )


        em.set_footer(
            text=f"Vanilla Unicorn | Transakce #{transaction_id}"
        )

        ch = i.guild.get_channel(INCOME_CHANNEL)

        warning = ""

        try:

            if ch:

                msg = await ch.send(
                    embed=em,
                    allowed_mentions=discord.AllowedMentions.none()
                )

                write(
                    "UPDATE economy_transactions "
                    "SET message_id=? WHERE id=?",
                    (msg.id, transaction_id)
                )

            else:
                warning = "\n⚠️ Kanál příjmů nenalezen."

        except discord.HTTPException:

            logging.exception("Evidence prijmu")

            warning = "\n⚠️ Záznam nešlo odeslat do kanálu."

        await respond(
            i,
            f"✅ Obrat úspěšně uložen.\n"
            f"💰 Částka: {money(amount)}\n"
            f"📋 Kategorie: {self.category}\n"
            f"🧾 Transakce: #{transaction_id}"
            + warning
        )

    async def on_error(self, i, error):

        logging.error(
            "Chyba evidence prijmu",
            exc_info=(
                type(error),
                error,
                error.__traceback__
            )
        )

        await respond(
            i,
            "❌ Nastala chyba. Zkontroluj evidenci a Railway logy."
        )



# ==========================================
# VANILLA | EVIDENCE VYDAJU
# ==========================================

EXPENSE_CATEGORIES = [
    "Zásobování",
    "Reklama a propagace",
    "Akce a tomboly",
    "Provozní výdaje",
    "Ostatní výdaje"
]


async def economy_expense(i):

    if not economy_allowed(i):
        return await respond(
            i, "❌ Pouze vedení a pokladníci."
        )

    session = economy_session(i.guild.id)

    if not session:
        return await respond(
            i, "❌ Podnik není otevřený."
        )

    await i.response.send_message(
        "💸 Vyber kategorii výdaje:",
        view=ExpenseCategoryView(
            i.user.id, session["id"]
        ),
        ephemeral=True
    )


class ExpenseCategoryView(SafeView):

    def __init__(self, user_id, session_id):

        super().__init__(timeout=300)

        self.user_id = user_id
        self.session_id = session_id

    @discord.ui.select(
        placeholder="Vyber kategorii výdaje...",
        options=[
            discord.SelectOption(label=x)
            for x in EXPENSE_CATEGORIES
        ]
    )
    async def select_category(self, i, select):

        if (
            not economy_allowed(i)
            or i.user.id != self.user_id
        ):
            return await respond(
                i, "❌ Bez oprávnění."
            )

        session = economy_session(i.guild.id)

        if not session or session["id"] != self.session_id:
            return await respond(
                i, "❌ Tento provoz již není aktivní."
            )

        await i.response.send_modal(
            ExpenseModal(
                select.values[0],
                self.session_id
            )
        )


class ExpenseModal(
    discord.ui.Modal,
    title="Vanilla | Přidat výdaj"
):

    amount = discord.ui.TextInput(
        label="Částka v $",
        placeholder="Například 80000",
        max_length=20,
        required=True
    )

    description = discord.ui.TextInput(
        label="Důvod výdaje",
        placeholder="Například nákup zásob na bar",
        style=discord.TextStyle.paragraph,
        max_length=500,
        required=True
    )

    def __init__(self, category, session_id):

        super().__init__()

        self.category = category
        self.session_id = session_id

    async def on_submit(self, i):

        await defer(i)

        if not economy_allowed(i):
            return await respond(
                i, "❌ Bez oprávnění."
            )

        raw = self.amount.value.replace(" ", "").strip()

        try:

            amount = int(raw)

            if amount <= 0 or amount > 1000000000000:
                raise ValueError()

        except ValueError:

            return await respond(
                i, "❌ Zadej platnou kladnou částku."
            )

        description = self.description.value.strip()

        if not description:
            return await respond(
                i, "❌ Musíš vyplnit důvod výdaje."
            )

        session = economy_session(i.guild.id)

        if not session or session["id"] != self.session_id:
            return await respond(
                i, "❌ Tento provoz již není aktivní."
            )


        await economy_confirm_amount(
            i, self, amount, description, "expense"
        )

    async def save_transaction(self, i, amount, description):

        if not economy_allowed(i):
            return await respond(i, "❌ Bez oprávnění.")

        session = economy_session(i.guild.id)

        if not session or session["id"] != self.session_id:
            return await respond(
                i, "❌ Tento provoz již není aktivní."
            )

        now = int(time.time())



        g = i.guild.id

        if not economy_cash_initialized(g):
            return await respond(
                i,
                "❌ Nejdříve nastav firemní kasu příkazem /nastavit_kasu."
            )

        try:

            with db:

                before = economy_cash_balance(g)
                after = before - amount

                transaction_id = db.execute(
                    """
                    INSERT INTO economy_transactions
                    (g,session_id,type,category,amount,
                    description,created_by,created_at)
                    VALUES(?,?,?,?,?,?,?,?)
                    """,
                    (
                        g,
                        self.session_id,
                        "expense",
                        self.category,
                        amount,
                        description,
                        i.user.id,
                        now
                    )
                ).lastrowid

                db.execute(
                    """
                    UPDATE economy_cash
                    SET balance=?,
                    updated_at=?,
                    updated_by=?
                    WHERE g=?
                    """,
                    (after, now, i.user.id, g)
                )

                db.execute(
                    """
                    INSERT INTO economy_cash_history
                    (g,type,amount,balance_before,
                    balance_after,description,
                    created_by,created_at,source_key)
                    VALUES(?,?,?,?,?,?,?,?,?)
                    """,
                    (
                        g,
                        "expense",
                        amount,
                        before,
                        after,
                        description,
                        i.user.id,
                        now,
                        f"expense:{transaction_id}"
                    )
                )

        except Exception:

            logging.exception("Odecteni vydaje z firemni kasy")

            return await respond(
                i,
                "❌ Výdaj se nepodařilo uložit."
            )


        em = discord.Embed(
            title="💸 VANILLA | NOVÝ VÝDAJ",
            color=0xE74C3C
        )

        em.add_field(
            name="📋 Kategorie",
            value=self.category,
            inline=True
        )

        em.add_field(
            name="💰 Částka",
            value=money(amount),
            inline=True
        )

        em.add_field(
            name="📝 Důvod výdaje",
            value=description,
            inline=False
        )

        em.add_field(
            name="👤 Zaznamenal",
            value=i.user.mention,
            inline=True
        )

        em.add_field(
            name="🕒 Datum",
            value=f"<t:{now}:f>",
            inline=True
        )

        em.add_field(
            name="🦄 Provoz",
            value=f"#{self.session_id}",
            inline=True
        )

        em.add_field(
            name="🏦 Kasa před výdajem",
            value=money(before),
            inline=True
        )

        em.add_field(
            name="🏦 Kasa po výdaji",
            value=money(after),
            inline=True
        )


        em.set_footer(
            text=f"Vanilla Unicorn | Transakce #{transaction_id}"
        )

        ch = i.guild.get_channel(EXPENSE_CHANNEL)

        warning = ""

        try:

            if ch:

                msg = await ch.send(
                    embed=em,
                    allowed_mentions=discord.AllowedMentions.none()
                )

                write(
                    "UPDATE economy_transactions "
                    "SET message_id=? WHERE id=?",
                    (msg.id, transaction_id)
                )

            else:

                warning = "\n⚠️ Kanál výdajů nenalezen."

        except discord.HTTPException:

            logging.exception("Evidence vydaju")

            warning = "\n⚠️ Záznam nešlo odeslat do kanálu."

        await respond(
            i,
            f"✅ Výdaj úspěšně uložen.\n"
            f"💸 Částka: {money(amount)}\n"
            f"📋 Kategorie: {self.category}\n"
            f"🧾 Transakce: #{transaction_id}"
            + warning
        )

    async def on_error(self, i, error):

        logging.error(
            "Chyba evidence vydaju",
            exc_info=(
                type(error),
                error,
                error.__traceback__
            )
        )

        await respond(
            i,
            "❌ Nastala chyba. Zkontroluj evidenci a Railway logy."
        )



# ==========================================
# VANILLA | EVIDENCE ZAKAZNIKU
# ==========================================

async def economy_customers(i):

    if not economy_allowed(i):
        return await respond(
            i, "❌ Pouze vedení a pokladníci."
        )

    session = economy_session(i.guild.id)

    if not session:
        return await respond(
            i, "❌ Podnik není otevřený."
        )

    await i.response.send_modal(
        CustomersModal(session["id"])
    )


class CustomersModal(
    discord.ui.Modal,
    title="Vanilla | Přidat zákazníky"
):

    amount = discord.ui.TextInput(
        label="Počet nových zákazníků",
        placeholder="Například 5",
        max_length=6,
        required=True
    )

    def __init__(self, session_id):

        super().__init__()

        self.session_id = session_id

    async def on_submit(self, i):

        await defer(i)

        if not economy_allowed(i):
            return await respond(
                i, "❌ Bez oprávnění."
            )

        try:

            amount = int(self.amount.value.strip())

            if amount <= 0 or amount > 10000:
                raise ValueError()

        except ValueError:

            return await respond(
                i,
                "❌ Zadej platný počet zákazníků."
            )

        session = economy_session(i.guild.id)

        if not session or session["id"] != self.session_id:

            return await respond(
                i,
                "❌ Tento provoz již není aktivní."
            )

        now = int(time.time())

        with db:

            db.execute(
                """
                INSERT INTO economy_customers
                (g,session_id,amount,created_by,created_at)
                VALUES(?,?,?,?,?)
                """,
                (
                    i.guild.id,
                    self.session_id,
                    amount,
                    i.user.id,
                    now
                )
            )

            db.execute(
                """
                UPDATE economy_sessions
                SET customers=customers+?
                WHERE id=? AND g=? AND status='open'
                """,
                (
                    amount,
                    self.session_id,
                    i.guild.id
                )
            )

        session = economy_session(i.guild.id)

        total = session["customers"]

        em = discord.Embed(
            title="👥 VANILLA | EVIDENCE ZÁKAZNÍKŮ",
            color=0x2ECC71
        )

        em.add_field(
            name="➕ Noví zákazníci",
            value=f"**{amount}**",
            inline=True
        )

        em.add_field(
            name="👥 Celková návštěvnost",
            value=f"**{total}**",
            inline=True
        )

        em.add_field(
            name="👤 Zaznamenal",
            value=i.user.mention,
            inline=False
        )

        em.add_field(
            name="🕒 Čas",
            value=f"<t:{now}:f>",
            inline=True
        )

        em.add_field(
            name="🦄 Provoz",
            value=f"#{self.session_id}",
            inline=True
        )

        em.set_footer(
            text="Vanilla Unicorn | Evidence návštěvnosti"
        )

        await i.followup.send(
            embed=em,
            ephemeral=True
        )

    async def on_error(self, i, error):

        logging.error(
            "Evidence zakazniku",
            exc_info=(
                type(error),
                error,
                error.__traceback__
            )
        )

        await respond(
            i,
            "❌ Nastala chyba. Zkontroluj evidenci a Railway logy."
        )



# ==========================================
# VANILLA | VYPOCET EKONOMIKY
# ==========================================

def economy_totals(session, end=None):

    g = session["g"]
    sid = session["id"]
    start = session["opened_at"]

    if session["closed_at"] is not None:
        end = session["closed_at"]
    elif end is None:
        end = int(time.time())

    income = {}
    expenses = {}

    rows = db.execute(
        """
        SELECT type,category,SUM(amount) AS total
        FROM economy_transactions
        WHERE g=? AND session_id=? AND active=1
        GROUP BY type,category
        """,
        (g, sid)
    ).fetchall()

    for row in rows:

        if row["type"] == "income":
            income[row["category"]] = row["total"]

        elif row["type"] == "expense":
            expenses[row["category"]] = row["total"]

    workers = {}
    active_workers = 0

    def add_shift(u, name, shift_start, shift_end, rate):

        overlap_start = max(start, shift_start)
        overlap_end = min(end, shift_end)

        seconds = max(
            0, overlap_end - overlap_start
        )

        if seconds == 0:
            return

        amount = (
            (overlap_end - shift_start) * rate // 3600
            - (overlap_start - shift_start) * rate // 3600
        )

        if u not in workers:

            workers[u] = {
                "name": name,
                "seconds": 0,
                "amount": 0
            }

        workers[u]["seconds"] += seconds
        workers[u]["amount"] += amount

    # Ukoncene smeny

    shifts = db.execute(
        """
        SELECT * FROM economy_shifts
        WHERE g=? AND started_at<? AND ended_at>?
        """,
        (g, end, start)
    ).fetchall()

    for shift in shifts:

        add_shift(
            shift["u"],
            shift["name"],
            shift["started_at"],
            shift["ended_at"],
            shift["rate"]
        )

    # Prave probihajici smeny

    active = db.execute(
        """
        SELECT * FROM employees
        WHERE g=? AND started IS NOT NULL
        AND started<?
        """,
        (g, end)
    ).fetchall()

    for shift in active:

        if not shift["rate"]:
            continue

        add_shift(
            shift["u"],
            shift["name"],
            shift["started"],
            end,
            shift["rate"]
        )

        active_workers += 1

    total_income = sum(income.values())
    operating_expenses = sum(expenses.values())

    total_wages = sum(
        worker["amount"]
        for worker in workers.values()
    )

    total_expenses = (
        operating_expenses + total_wages
    )

    profit = total_income - total_expenses

    return {
        "income": income,
        "expenses": expenses,
        "total_income": total_income,
        "operating_expenses": operating_expenses,
        "total_wages": total_wages,
        "total_expenses": total_expenses,
        "profit": profit,
        "customers": session["customers"],
        "employee_count": len(workers),
        "active_workers": active_workers,
        "workers": workers,
        "opened_at": start,
        "calculated_at": end
    }


# ==========================================
# VANILLA | AKTUALNI STAV PODNIKU
# ==========================================

def economy_status_embed(session):

    data = economy_totals(session)

    profit = data["profit"]

    em = discord.Embed(
        title="💰 VANILLA | AKTUÁLNÍ EKONOMIKA",
        description=(
            "🟢 **PODNIK OTEVŘEN**\n"
            f"📋 Provoz #{session['id']}\n"
            f"🕒 Otevřeno: <t:{session['opened_at']}:f>"
        ),
        color=0x2ECC71 if profit >= 0 else 0xE74C3C
    )

    income_lines = [
        f"{category}: **{money(data['income'].get(category, 0))}**"
        for category in INCOME_CATEGORIES
    ]

    em.add_field(
        name="💵 PŘÍJMY",
        value="\n".join(income_lines),
        inline=False
    )

    expense_lines = [
        f"{category}: **{money(data['expenses'].get(category, 0))}**"
        for category in EXPENSE_CATEGORIES
    ]

    expense_lines.append(
        f"Mzdy personálu: **{money(data['total_wages'])}**"
    )

    em.add_field(
        name="💸 VÝDAJE",
        value="\n".join(expense_lines),
        inline=False
    )

    em.add_field(
        name="💵 Celkový obrat",
        value=money(data["total_income"]),
        inline=True
    )

    em.add_field(
        name="💸 Celkové výdaje",
        value=money(data["total_expenses"]),
        inline=True
    )

    em.add_field(
        name="📈 Čistý zisk" if profit >= 0 else "📉 Ztráta",
        value=money(profit),
        inline=True
    )

    em.add_field(
        name="👥 Zákazníci",
        value=str(data["customers"]),
        inline=True
    )

    em.add_field(
        name="👔 Zaměstnanci za večer",
        value=str(data["employee_count"]),
        inline=True
    )

    em.add_field(
        name="🟢 Právě pracuje",
        value=str(data["active_workers"]),
        inline=True
    )

    em.add_field(
        name="⏱️ Doba otevření",
        value=duration(
            max(
                0,
                data["calculated_at"] - data["opened_at"]
            )
        ),
        inline=False
    )

    em.set_footer(
        text="Vanilla Unicorn | Economy System"
    )

    return em


async def economy_status(i):

    if not economy_allowed(i):

        return await respond(
            i, "❌ Pouze vedení a pokladníci."
        )

    await defer(i)

    session = economy_session(i.guild.id)

    if not session:

        return await respond(
            i, "🔴 Podnik momentálně není otevřený."
        )

    await i.followup.send(
        embed=economy_status_embed(session),
        ephemeral=True
    )



# ==========================================
# VANILLA | HISTORIE TRANSAKCI
# ==========================================

async def economy_history(i):

    if not strikes_allowed(i):
        return await respond(
            i, "❌ Pouze vedení."
        )

    await defer(i)

    session = economy_session(i.guild.id)

    if not session:
        return await respond(
            i, "❌ Podnik není otevřený."
        )

    rows = db.execute(
        """
        SELECT * FROM economy_transactions
        WHERE g=? AND session_id=?
        ORDER BY id DESC
        """,
        (i.guild.id, session["id"])
    ).fetchall()

    if not rows:
        return await respond(
            i, "📋 Zatím nejsou žádné transakce."
        )

    await i.followup.send(
        embed=economy_history_embed(
            rows, session["id"], 0
        ),
        view=EconomyHistoryView(
            i.user.id, session["id"], 0
        ),
        ephemeral=True
    )


def economy_history_embed(rows, session_id, page):

    pages = max(1, (len(rows) + 4) // 5)

    em = discord.Embed(
        title="📋 VANILLA | HISTORIE TRANSAKCÍ",
        description=(
            f"🦄 Provoz #{session_id}\n"
            f"📊 Celkem transakcí: {len(rows)}\n"
            "━━━━━━━━━━━━━━━━━━━━"
        ),
        color=COLOR
    )

    for row in rows[page * 5:page * 5 + 5]:

        emoji = (
            "💵" if row["type"] == "income"
            else "💸"
        )

        status = (
            "🟢 Platná" if row["active"]
            else "🔴 Stornovaná"
        )

        value = (
            f"💰 Částka: **{money(row['amount'])}**\n"
            f"📝 Popis: {(row['description'] or 'Bez popisu')[:200]}\n"
            f"👤 Zaznamenal: <@{row['created_by']}>\n"
            f"🕒 Datum: <t:{row['created_at']}:f>\n"
            f"📌 Stav: {status}"
        )

        if not row["active"]:

            value += (
                f"\n👑 Stornoval: <@{row['removed_by']}>"
                f"\n📝 Důvod: {(row['remove_reason'] or '')[:200]}"
            )

        em.add_field(
            name=(
                f"{emoji} #{row['id']} | "
                f"{row['category']}"
            ),
            value=value,
            inline=False
        )

    if not rows:
        em.description += "\nŽádné transakce."

    em.set_footer(
        text=(
            f"Vanilla Unicorn | "
            f"Strana {page + 1}/{pages}"
        )
    )

    return em


class EconomyHistoryView(SafeView):

    def __init__(self, user_id, session_id, page):

        super().__init__(timeout=300)

        self.user_id = user_id
        self.session_id = session_id
        self.page = page

    async def change_page(self, i, change):

        if (
            not strikes_allowed(i)
            or i.user.id != self.user_id
        ):
            return await respond(
                i, "❌ Bez oprávnění."
            )

        rows = db.execute(
            """
            SELECT * FROM economy_transactions
            WHERE g=? AND session_id=?
            ORDER BY id DESC
            """,
            (i.guild.id, self.session_id)
        ).fetchall()

        last_page = max(
            0, (len(rows) - 1) // 5
        )

        self.page = max(
            0,
            min(last_page, self.page + change)
        )

        await i.response.edit_message(
            embed=economy_history_embed(
                rows,
                self.session_id,
                self.page
            ),
            view=self
        )

    @discord.ui.button(
        label="PŘEDCHOZÍ",
        emoji="⬅️",
        style=discord.ButtonStyle.secondary,
        row=0
    )
    async def previous(self, i, b):
        await self.change_page(i, -1)

    @discord.ui.button(
        label="DALŠÍ",
        emoji="➡️",
        style=discord.ButtonStyle.secondary,
        row=0
    )
    async def next_page(self, i, b):
        await self.change_page(i, 1)

    @discord.ui.button(
        label="AKTUALIZOVAT",
        emoji="🔄",
        style=discord.ButtonStyle.primary,
        row=1
    )
    async def refresh_history(self, i, b):
        await self.change_page(i, 0)

    @discord.ui.button(
        label="STORNOVAT TRANSAKCI",
        emoji="❌",
        style=discord.ButtonStyle.danger,
        row=1
    )
    async def remove_transaction(self, i, b):

        if (
            not strikes_allowed(i)
            or i.user.id != self.user_id
        ):
            return await respond(
                i, "❌ Bez oprávnění."
            )

        session = economy_session(i.guild.id)

        if (
            not session
            or session["id"] != self.session_id
        ):
            return await respond(
                i, "❌ Tento provoz již není aktivní."
            )

        await i.response.send_modal(
            EconomyRemoveModal(self.session_id)
        )


# ==========================================
# VANILLA | STORNO TRANSAKCE
# ==========================================

class EconomyRemoveModal(
    discord.ui.Modal,
    title="Vanilla | Storno transakce"
):

    transaction_id = discord.ui.TextInput(
        label="ID transakce",
        placeholder="Například 15",
        max_length=19,
        required=True
    )

    reason = discord.ui.TextInput(
        label="Důvod stornování",
        placeholder="Například špatně zadaná částka",
        style=discord.TextStyle.paragraph,
        max_length=500,
        required=True
    )

    def __init__(self, session_id):

        super().__init__()

        self.session_id = session_id

    async def on_submit(self, i):

        await defer(i)

        if not strikes_allowed(i):
            return await respond(
                i, "❌ Pouze vedení."
            )

        try:

            tid = int(
                self.transaction_id.value.strip()
            )

            if tid <= 0 or tid > 9223372036854775807:
                raise ValueError()

        except ValueError:

            return await respond(
                i, "❌ Neplatné ID transakce."
            )

        reason = self.reason.value.strip()

        if not reason:
            return await respond(
                i, "❌ Vyplň důvod stornování."
            )

        session = economy_session(i.guild.id)

        if (
            not session
            or session["id"] != self.session_id
        ):
            return await respond(
                i, "❌ Tento provoz již není aktivní."
            )

        row = one(
            """
            SELECT * FROM economy_transactions
            WHERE id=? AND g=? AND session_id=?
            """,
            (
                tid,
                i.guild.id,
                self.session_id
            )
        )

        if not row:
            return await respond(
                i, "❌ Transakce nebyla nalezena."
            )

        if not row["active"]:
            return await respond(
                i, "❌ Transakce již byla stornována."
            )

        now = int(time.time())


        g = i.guild.id

        if not economy_cash_initialized(g):
            return await respond(
                i, "❌ Nejdříve nastav firemní kasu."
            )

        try:

            with db:

                result = db.execute(
                    """
                    UPDATE economy_transactions
                    SET active=0,
                        removed_by=?,
                        removed_at=?,
                        remove_reason=?
                    WHERE id=? AND g=?
                    AND session_id=? AND active=1
                    """,
                    (
                        i.user.id,
                        now,
                        reason,
                        tid,
                        g,
                        self.session_id
                    )
                )

                if result.rowcount != 1:
                    return await respond(
                        i, "❌ Transakce již byla změněna."
                    )

                original = one(
                    """
                    SELECT * FROM economy_cash_history
                    WHERE g=? AND source_key=?
                    """,
                    (g, f"{row['type']}:{tid}")
                )

                before = economy_cash_balance(g)
                after = before

                if original:

                    after = before - (
                        original["balance_after"]
                        - original["balance_before"]
                    )

                    db.execute(
                        """
                        UPDATE economy_cash
                        SET balance=?,
                            updated_at=?,
                            updated_by=?
                        WHERE g=?
                        """,
                        (after, now, i.user.id, g)
                    )

                    db.execute(
                        """
                        INSERT INTO economy_cash_history
                        (g,type,amount,balance_before,
                        balance_after,description,
                        created_by,created_at,source_key)
                        VALUES(?,?,?,?,?,?,?,?,?)
                        """,
                        (
                            g,
                            "storno",
                            row["amount"],
                            before,
                            after,
                            f"Storno #{tid}: {reason}",
                            i.user.id,
                            now,
                            f"storno:{tid}"
                        )
                    )

        except Exception:

            logging.exception("Storno firemni transakce")

            return await respond(
                i, "❌ Storno se nepodařilo uložit."
            )



        em = discord.Embed(
            title="❌ VANILLA | STORNOVANÁ TRANSAKCE",
            color=0xE74C3C
        )

        fields = [
            ("🧾 Transakce", f"#{tid}"),
            ("🦄 Provoz", f"#{self.session_id}"),
            (
                "📋 Typ",
                "Příjem" if row["type"] == "income"
                else "Výdaj"
            ),
            ("📋 Kategorie", row["category"]),
            ("💰 Částka", money(row["amount"])),
            ("📝 Původní popis", row["description"] or "Bez popisu"),
            ("👤 Původně zaznamenal", f"<@{row['created_by']}>"),
            ("🕒 Původní datum", f"<t:{row['created_at']}:f>"),
            ("👑 Stornoval", i.user.mention),
            ("📝 Důvod", reason),
            ("🕒 Datum storna", f"<t:{now}:f>"),
            ("📌 Stav", "🔴 STORNOVÁNO")
        ]

        for name, value in fields:

            em.add_field(
                name=name,
                value=value,
                inline=False
            )

        em.set_footer(
            text=f"Vanilla Unicorn | Transakce #{tid}"
        )

        channel_id = (
            INCOME_CHANNEL
            if row["type"] == "income"
            else EXPENSE_CHANNEL
        )

        ch = i.guild.get_channel(channel_id)

        warning = ""

        if ch:

            try:

                if row["message_id"]:

                    try:

                        msg = await ch.fetch_message(
                            row["message_id"]
                        )

                        await msg.edit(embed=em)

                    except discord.NotFound:

                        await ch.send(
                            embed=em,
                            allowed_mentions=discord.AllowedMentions.none()
                        )

                else:

                    await ch.send(
                        embed=em,
                        allowed_mentions=discord.AllowedMentions.none()
                    )

            except discord.HTTPException:

                logging.exception(
                    "Storno transakce"
                )

                warning = (
                    "\n⚠️ Zprávu v evidenci nešlo upravit."
                )

        else:

            warning = (
                "\n⚠️ Kanál evidence nebyl nalezen."
            )

        await respond(
            i,
            f"✅ Transakce #{tid} byla stornována.\n"
            f"💰 Částka: {money(row['amount'])}\n"
            f"📝 Důvod: {reason}\n"
            "📊 Částka již není započítána do ekonomiky."
            + warning
        )

    async def on_error(self, i, error):

        logging.error(
            "Chyba storna transakce",
            exc_info=(
                type(error),
                error,
                error.__traceback__
            )
        )

        await respond(
            i,
            "❌ Nastala chyba. Zkontroluj evidenci a Railway logy."
        )



# ==========================================
# VANILLA | VECERNI UZAVERKY
# ==========================================

def economy_closing_embed(session, data, closed_at, closed_by):

    profit = data["profit"]

    em = discord.Embed(
        title="🧾 VANILLA | VEČERNÍ UZÁVĚRKA",
        description=(
            "🔴 **PODNIK UZAVŘEN**\n"
            f"📋 Provoz #{session['id']}\n"
            "━━━━━━━━━━━━━━━━━━━━"
        ),
        color=0x2ECC71 if profit >= 0 else 0xE74C3C
    )

    em.add_field(
        name="🟢 Otevřeno",
        value=f"<t:{session['opened_at']}:f>",
        inline=True
    )

    em.add_field(
        name="🔴 Uzavřeno",
        value=f"<t:{closed_at}:f>",
        inline=True
    )

    em.add_field(
        name="⏱️ Doba provozu",
        value=duration(
            max(0, closed_at - session["opened_at"])
        ),
        inline=False
    )

    income_lines = [
        f"{category}: **{money(data['income'].get(category, 0))}**"
        for category in INCOME_CATEGORIES
    ]

    em.add_field(
        name="💵 PŘÍJMY",
        value="\n".join(income_lines),
        inline=False
    )

    expense_lines = [
        f"{category}: **{money(data['expenses'].get(category, 0))}**"
        for category in EXPENSE_CATEGORIES
    ]

    expense_lines.append(
        f"Mzdy personálu: **{money(data['total_wages'])}**"
    )

    em.add_field(
        name="💸 VÝDAJE",
        value="\n".join(expense_lines),
        inline=False
    )

    em.add_field(
        name="💰 Celkový obrat",
        value=f"**{money(data['total_income'])}**",
        inline=True
    )

    em.add_field(
        name="💸 Celkové výdaje",
        value=f"**{money(data['total_expenses'])}**",
        inline=True
    )

    em.add_field(
        name="📈 ČISTÝ ZISK" if profit >= 0 else "📉 ZTRÁTA",
        value=f"**{money(profit)}**",
        inline=False
    )

    em.add_field(
        name="👥 Zákazníci",
        value=str(data["customers"]),
        inline=True
    )

    em.add_field(
        name="👔 Zaměstnanci",
        value=str(data["employee_count"]),
        inline=True
    )

    em.add_field(
        name="💵 Náklady na mzdy",
        value=money(data["total_wages"]),
        inline=True
    )

    em.add_field(
        name="👑 Uzavřel",
        value=f"<@{closed_by}>",
        inline=False
    )


    cash = data["cash_at_close"]
    unpaid = data["unpaid_at_close"]
    available = data["available_at_close"]

    em.add_field(
        name="🏦 Aktuální stav firemní kasy",
        value=f"**{money(cash)}**",
        inline=False
    )

    em.add_field(
        name="👥 Celkem zaměstnancům vyplatit",
        value=f"**{money(unpaid)}**",
        inline=False
    )

    em.add_field(
        name="💎 Stav kasy po vyplacení zaměstnanců",
        value=f"**{money(available)}**",
        inline=False
    )

    em.add_field(
        name="ℹ️ Informace o firemní kase",
        value=(
            "Stav kasy a dlužné výplaty se převádějí "
            "do dalšího dne. Uzavřením podniku "
            "se žádné peníze ani výplaty nenulují."
        ),
        inline=False
    )


    em.set_footer(
        text=f"Vanilla Unicorn | Uzávěrka #{session['id']}"
    )

    return em


# ==========================================
# VANILLA | POTVRZENI UZAVERKY
# ==========================================

async def economy_close(i):

    if not strikes_allowed(i):
        return await respond(
            i, "❌ Pouze vedení."
        )

    session = economy_session(i.guild.id)

    if not session:
        return await respond(
            i, "❌ Podnik již není otevřený."
        )

    data = economy_totals(session)

    em = discord.Embed(
        title="⚠️ VANILLA | UZAVŘÍT PODNIK",
        description=(
            "Opravdu chceš uzavřít dnešní provoz?\n\n"
 
            "Stav firemní kasy a dlužné výplaty "
            "zůstanou zachovány. Případné chybné "
            "transakce může vedení opravit v historii."

        ),
        color=0xF1C40F
    )

    em.add_field(
        name="📋 Provoz",
        value=f"#{session['id']}",
        inline=False
    )

    em.add_field(
        name="💵 Obrat",
        value=money(data["total_income"]),
        inline=True
    )

    em.add_field(
        name="💸 Výdaje",
        value=money(data["total_expenses"]),
        inline=True
    )

    em.add_field(
        name="📊 Aktuální zisk / ztráta",
        value=money(data["profit"]),
        inline=False
    )

    em.add_field(
        name="🟢 Aktivní směny",
        value=str(data["active_workers"]),
        inline=False
    )

    em.add_field(
        name="ℹ️ Informace",
        value=(
            "Výsledky budou přepočítány při potvrzení. "
            "Aktivní směny se neukončí a jejich mzdy "
            "se započítají pouze do času uzavření podniku."
        ),
        inline=False
    )

    await i.response.send_message(
        embed=em,
        view=EconomyCloseView(
            i.user.id,
            session["id"]
        ),
        ephemeral=True
    )


class EconomyCloseView(SafeView):

    def __init__(self, user_id, session_id):

        super().__init__(timeout=180)

        self.user_id = user_id
        self.session_id = session_id

    @discord.ui.button(
        label="POTVRDIT UZAVŘENÍ",
        emoji="🔴",
        style=discord.ButtonStyle.danger
    )
    async def confirm(self, i, b):

        if (
            not strikes_allowed(i)
            or i.user.id != self.user_id
        ):
            return await respond(
                i, "❌ Bez oprávnění."
            )

        await defer(i)

        g = i.guild

        ch = g.get_channel(CLOSING_CHANNEL)

        if not ch:
            return await respond(
                i, "❌ Kanál večerních uzávěrek nebyl nalezen."
            )

        session = economy_session(g.id)


        if (
            not session
            or session["id"] != self.session_id
        ):
            return await respond(
                i, "❌ Tento provoz již není aktivní."
            )

        now = int(time.time())

        data = economy_totals(session, now)

        data["cash_at_close"] = economy_cash_balance(g.id)
        data["unpaid_at_close"] = economy_unpaid_wages(g.id)["total"]
        data["available_at_close"] = (
            data["cash_at_close"] - data["unpaid_at_close"]
        )


        em = economy_closing_embed(
            session,
            data,
            now,
            i.user.id
        )

        with db:

            result = db.execute(
                """
                UPDATE economy_sessions
                SET status='closed',
                    closed_at=?,
                    closed_by=?,
                    total_income=?,
                    total_expenses=?,
                    total_wages=?,
                    profit=?,

                    employee_count=?,
                    cash_at_close=?,
                    unpaid_at_close=?,
                    available_at_close=?
                WHERE id=? AND g=?
                AND status='open'
                """,
                (
                    now,
                    i.user.id,
                    data["total_income"],
                    data["total_expenses"],
                    data["total_wages"],
                    data["profit"],
                    data["employee_count"],
                    data["cash_at_close"],
                    data["unpaid_at_close"],
                    data["available_at_close"],
                    self.session_id,

                    g.id

                )
            )

        if result.rowcount != 1:
            return await respond(
                i, "❌ Provoz již byl uzavřen."
            )

        warning = ""

        try:

            await ch.send(
                embed=em,
                allowed_mentions=discord.AllowedMentions.none()
            )

        except discord.HTTPException:

            logging.exception(
                "Odeslani vecerni uzaverky"
            )

            warning = (
                "\n⚠️ Uzávěrka je uložená v databázi, "
                "ale zprávu nešlo odeslat do kanálu."
            )

        try:

            await i.message.edit(
                content="🔴 Podnik byl úspěšně uzavřen.",
                embed=em,
                view=None
            )

        except discord.HTTPException:

            logging.exception(
                "Aktualizace potvrzeni uzaverky"
            )

        self.stop()

        await respond(
            i,
            "✅ Večerní uzávěrka byla uložena.\n"
            f"📋 Provoz: #{self.session_id}\n"
            f"💵 Obrat: {money(data['total_income'])}\n"
            f"💸 Výdaje: {money(data['total_expenses'])}\n"
            f"📊 Zisk / ztráta: {money(data['profit'])}"
            + warning
        )

    @discord.ui.button(
        label="ZRUŠIT",
        emoji="❌",
        style=discord.ButtonStyle.secondary
    )
    async def cancel(self, i, b):

        if (
            not strikes_allowed(i)
            or i.user.id != self.user_id
        ):
            return await respond(
                i, "❌ Bez oprávnění."
            )

        await i.response.edit_message(
            content="❌ Uzavření podniku bylo zrušeno.",
            embed=None,
            view=None
        )

        self.stop()



# ==========================================
# VANILLA | TYDENNI STATISTIKY
# ==========================================

from datetime import timedelta


def economy_week_bounds(offset=0):

    tz = ZoneInfo("Europe/Prague")

    now = datetime.now(tz)

    start = (
        now - timedelta(
            days=now.weekday() + offset * 7
        )
    ).replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0
    )

    end = start + timedelta(days=7)

    return start, end


def economy_period_rows(guild_id, start, end):

    return db.execute(
        """
        SELECT *
        FROM economy_sessions
        WHERE g=?
        AND status='closed'
        AND closed_at>=?
        AND closed_at<?
        ORDER BY closed_at ASC
        """,
        (
            guild_id,
            int(start.timestamp()),
            int(end.timestamp())
        )
    ).fetchall()


def economy_period_totals(rows):

    income = sum(
        r["total_income"] or 0
        for r in rows
    )

    expenses = sum(
        r["total_expenses"] or 0
        for r in rows
    )

    wages = sum(
        r["total_wages"] or 0
        for r in rows
    )

    customers = sum(
        r["customers"] or 0
        for r in rows
    )

    profit = income - expenses

    count = len(rows)

    return {
        "income": income,
        "expenses": expenses,
        "wages": wages,
        "customers": customers,
        "profit": profit,
        "count": count,
        "average": income // count if count else 0,
        "margin": profit / income * 100 if income else 0
    }


def economy_period_cash_fields(em, rows):

    if not rows or rows[-1]["cash_at_close"] is None:

        em.add_field(
            name="🏦 Historický stav kasy",
            value="Zatím není zaznamenán.",
            inline=False
        )

        return

    last = rows[-1]

    em.add_field(
        name="🏦 Kasa při poslední uzávěrce",
        value=money(last["cash_at_close"]),
        inline=False
    )

    em.add_field(
        name="👥 Dlužné výplaty při uzávěrce",
        value=money(last["unpaid_at_close"]),
        inline=True
    )

    em.add_field(
        name="💎 Kasa po vyplacení zaměstnanců",
        value=money(last["available_at_close"]),
        inline=True
    )

    em.add_field(
        name="📅 Datum poslední uzávěrky",
        value=f"<t:{last['closed_at']}:f>",
        inline=False
    )



def economy_weekly_embed(guild_id, offset=0):

    start, end = economy_week_bounds(offset)

    rows = economy_period_rows(
        guild_id,
        start,
        end
    )

    data = economy_period_totals(rows)

    last_day = end - timedelta(days=1)

    em = discord.Embed(
        title="📈 VANILLA | TÝDENNÍ STATISTIKY",
        description=(
            f"📅 **{start:%d.%m.%Y} – "
            f"{last_day:%d.%m.%Y}**\n"
            f"📋 Kalendářní týden: "
            f"{start.isocalendar().week}\n"
            "━━━━━━━━━━━━━━━━━━━━"
        ),
        color=(
            0x2ECC71
            if data["profit"] >= 0
            else 0xE74C3C
        )
    )

    em.add_field(
        name="💰 Celkový obrat",
        value=money(data["income"]),
        inline=True
    )


    em.add_field(
        name="💸 Celkové náklady včetně mezd",
        value=money(data["expenses"]),
        inline=True
    )

    em.add_field(
        name="💵 Mzdy zaměstnanců",
        value=money(data["wages"]),
        inline=True
    )

    em.add_field(
        name="📦 Ostatní provozní výdaje",
        value=money(
            data["expenses"] - data["wages"]
        ),
        inline=True
    )


    em.add_field(
        name="📈 ČISTÝ ZISK"
        if data["profit"] >= 0
        else "📉 ZTRÁTA",
        value=(
            f"**{money(data['profit'])}**\n"
            f"Marže: {data['margin']:.1f} %"
            if data["income"]
            else f"**{money(data['profit'])}**\nMarže: —"
        ),
        inline=False
    )

    em.add_field(
        name="🟢 Počet provozů",
        value=str(data["count"]),
        inline=True
    )

    em.add_field(
        name="👥 Zákazníci",
        value=str(data["customers"]),
        inline=True
    )

    em.add_field(
        name="📊 Průměrný obrat",
        value=money(data["average"]),
        inline=True
    )

    if rows:

        best = max(
            rows,
            key=lambda r: r["profit"]
        )

        em.add_field(
            name="🏆 Nejziskovější večer",
            value=(
                f"📋 Provoz #{best['id']}\n"
                f"📅 <t:{best['closed_at']}:d>\n"
                f"💰 Zisk: {money(best['profit'])}"
            ),
            inline=False
        )

    days = [
        "Pondělí",
        "Úterý",
        "Středa",
        "Čtvrtek",
        "Pátek",
        "Sobota",
        "Neděle"
    ]

    tz = ZoneInfo("Europe/Prague")

    daily = []

    for index, day in enumerate(days):

        date = (
            start + timedelta(days=index)
        ).date()

        day_rows = [
            r for r in rows
            if datetime.fromtimestamp(
                r["closed_at"], tz
            ).date() == date
        ]

        if not day_rows:

            daily.append(
                f"⚪ {day} — Bez uzávěrky"
            )

            continue

        day_data = economy_period_totals(
            day_rows
        )

        emoji = (
            "🟢"
            if day_data["profit"] >= 0
            else "🔴"
        )

        daily.append(
            f"{emoji} **{day}**\n"
            f"Obrat: {money(day_data['income'])} | "
            f"Zisk: {money(day_data['profit'])}"
        )

    em.add_field(
        name="📅 PŘEHLED JEDNOTLIVÝCH DNŮ",
        value="\n".join(daily),
        inline=False
    )

    if not rows:

        em.add_field(
            name="ℹ️ Informace",
            value="Za tento týden nejsou uložené uzávěrky.",
            inline=False
        )

    economy_period_cash_fields(em, rows)

    em.set_footer(
        text="Vanilla Unicorn | Weekly Statistics"
    )

    return em


# ==========================================
# VANILLA | TYDENNI STATISTIKY PANEL
# ==========================================

class EconomyWeeklyView(SafeView):

    def __init__(self):

        super().__init__(timeout=None)

    @discord.ui.button(
        label="AKTUÁLNÍ TÝDEN",
        emoji="📈",
        style=discord.ButtonStyle.success,
        custom_id="vm:economy:weekly:current"
    )
    async def current(self, i, b):

        if not strikes_allowed(i):
            return await respond(
                i, "❌ Pouze vedení."
            )

        await i.response.send_message(
            embed=economy_weekly_embed(
                i.guild.id, 0
            ),
            ephemeral=True
        )

    @discord.ui.button(
        label="MINULÝ TÝDEN",
        emoji="📅",
        style=discord.ButtonStyle.primary,
        custom_id="vm:economy:weekly:previous"
    )
    async def previous(self, i, b):

        if not strikes_allowed(i):
            return await respond(
                i, "❌ Pouze vedení."
            )

        await i.response.send_message(
            embed=economy_weekly_embed(
                i.guild.id, 1
            ),
            ephemeral=True
        )

    @discord.ui.button(
        label="AKTUALIZOVAT",
        emoji="🔄",
        style=discord.ButtonStyle.secondary,
        custom_id="vm:economy:weekly:refresh"
    )
    async def update(self, i, b):

        if not strikes_allowed(i):
            return await respond(
                i, "❌ Pouze vedení."
            )

        await i.response.edit_message(
            embed=economy_weekly_embed(
                i.guild.id
            ),
            view=EconomyWeeklyView()
        )


# ==========================================
# VANILLA | NASTAVENI TYDENNIHO PANELU
# ==========================================

@bot.tree.command(
    name="nastavit_tydenni_statistiky",
    description="Nastaví týdenní statistiky Vanilla"
)
async def nastavit_tydenni_statistiky(
    i: discord.Interaction
):

    if not strikes_allowed(i):
        return await respond(
            i, "❌ Pouze vedení."
        )

    await defer(i)

    ch = i.guild.get_channel(
        WEEKLY_STATS_CHANNEL
    )

    if not ch:
        return await respond(
            i, "❌ Kanál statistik nebyl nalezen."
        )

    em = economy_weekly_embed(
        i.guild.id
    )

    async for msg in ch.history(limit=100):

        if msg.author.id != bot.user.id:
            continue

        if any(
            getattr(item, "custom_id", None)
            == "vm:economy:weekly:current"
            for row in msg.components
            for item in row.children
        ):

            await msg.edit(
                embed=em,
                view=EconomyWeeklyView()
            )

            return await respond(
                i,
                f"✅ Statistiky aktualizovány v {ch.mention}"
            )

    await ch.send(
        embed=em,
        view=EconomyWeeklyView()
    )

    await respond(
        i,
        f"✅ Týdenní statistiky vytvořeny v {ch.mention}"
    )



# ==========================================
# VANILLA | MESICNI STATISTIKY
# ==========================================

def economy_month_bounds(offset=0):

    tz = ZoneInfo("Europe/Prague")
    now = datetime.now(tz)

    index = now.year * 12 + now.month - 1 - offset

    year, month = divmod(index, 12)

    start = datetime(
        year,
        month + 1,
        1,
        tzinfo=tz
    )

    next_year, next_month = divmod(
        index + 1, 12
    )

    end = datetime(
        next_year,
        next_month + 1,
        1,
        tzinfo=tz
    )

    return start, end


def economy_monthly_embed(guild_id, offset=0):

    start, end = economy_month_bounds(offset)

    rows = economy_period_rows(
        guild_id,
        start,
        end
    )

    data = economy_period_totals(rows)

    months = [
        "Leden",
        "Únor",
        "Březen",
        "Duben",
        "Květen",
        "Červen",
        "Červenec",
        "Srpen",
        "Září",
        "Říjen",
        "Listopad",
        "Prosinec"
    ]

    em = discord.Embed(
        title="📅 VANILLA | MĚSÍČNÍ STATISTIKY",
        description=(
            f"📅 **{months[start.month - 1]} "
            f"{start.year}**\n"
            "━━━━━━━━━━━━━━━━━━━━"
        ),
        color=(
            0x2ECC71
            if data["profit"] >= 0
            else 0xE74C3C
        )
    )

    em.add_field(
        name="💰 Celkový obrat",
        value=money(data["income"]),
        inline=True
    )

    em.add_field(
        name="💸 Celkové výdaje",
        value=money(data["expenses"]),
        inline=True
    )

    em.add_field(
        name="💵 Mzdy zaměstnanců",
        value=money(data["wages"]),
        inline=True
    )

    em.add_field(
        name="📦 Provozní výdaje",
        value=money(
            data["expenses"] - data["wages"]
        ),
        inline=True
    )

    em.add_field(
        name="📈 ČISTÝ ZISK"
        if data["profit"] >= 0
        else "📉 ZTRÁTA",
        value=(
            f"**{money(data['profit'])}**\n"
            f"Marže: {data['margin']:.1f} %"
            if data["income"]
            else f"**{money(data['profit'])}**\nMarže: —"
        ),
        inline=False
    )

    em.add_field(
        name="🟢 Počet otevření",
        value=str(data["count"]),
        inline=True
    )

    em.add_field(
        name="👥 Celkem zákazníků",
        value=str(data["customers"]),
        inline=True
    )

    em.add_field(
        name="📊 Průměrný obrat",
        value=money(data["average"]),
        inline=True
    )

    if rows:

        best = max(
            rows,
            key=lambda r: r["profit"]
        )

        em.add_field(
            name="🏆 Nejziskovější večer",
            value=(
                f"📋 Provoz #{best['id']}\n"
                f"📅 <t:{best['closed_at']}:d>\n"
                f"💰 Zisk: {money(best['profit'])}"
            ),
            inline=False
        )

    # ======================================
    # ROZDELENI MESICE
    # ======================================

    tz = ZoneInfo("Europe/Prague")

    current = start

    periods = []

    while current < end:

        next_period = min(
            current + timedelta(days=7),
            end
        )

        period_rows = [
            r for r in rows
            if current.timestamp()
            <= r["closed_at"]
            < next_period.timestamp()
        ]

        period_data = economy_period_totals(
            period_rows
        )

        last_day = next_period - timedelta(days=1)

        label = (
            f"{current:%d.%m.} – "
            f"{last_day:%d.%m.}"
        )

        if period_rows:

            emoji = (
                "🟢"
                if period_data["profit"] >= 0
                else "🔴"
            )

            periods.append(
                f"{emoji} **{label}**\n"
                f"Obrat: {money(period_data['income'])}\n"
                f"Zisk: {money(period_data['profit'])}\n"
                f"Zákazníci: {period_data['customers']}"
            )

        else:

            periods.append(
                f"⚪ **{label}** — Bez uzávěrky"
            )

        current = next_period

    em.add_field(
        name="📊 PŘEHLED MĚSÍCE",
        value="\n\n".join(periods),
        inline=False
    )

    if not rows:

        em.add_field(
            name="ℹ️ Informace",
            value="Za tento měsíc nejsou uložené uzávěrky.",
            inline=False
        )

    economy_period_cash_fields(em, rows)

    em.set_footer(
        text="Vanilla Unicorn | Monthly Statistics"
    )

    return em


# ==========================================
# VANILLA | MESICNI STATISTIKY PANEL
# ==========================================

class EconomyMonthlyView(SafeView):

    def __init__(self):

        super().__init__(timeout=None)

    @discord.ui.button(
        label="AKTUÁLNÍ MĚSÍC",
        emoji="📅",
        style=discord.ButtonStyle.success,
        custom_id="vm:economy:monthly:current"
    )
    async def current(self, i, b):

        if not strikes_allowed(i):
            return await respond(
                i, "❌ Pouze vedení."
            )

        await i.response.send_message(
            embed=economy_monthly_embed(
                i.guild.id, 0
            ),
            ephemeral=True
        )

    @discord.ui.button(
        label="MINULÝ MĚSÍC",
        emoji="📊",
        style=discord.ButtonStyle.primary,
        custom_id="vm:economy:monthly:previous"
    )
    async def previous(self, i, b):

        if not strikes_allowed(i):
            return await respond(
                i, "❌ Pouze vedení."
            )

        await i.response.send_message(
            embed=economy_monthly_embed(
                i.guild.id, 1
            ),
            ephemeral=True
        )

    @discord.ui.button(
        label="AKTUALIZOVAT",
        emoji="🔄",
        style=discord.ButtonStyle.secondary,
        custom_id="vm:economy:monthly:refresh"
    )
    async def update(self, i, b):

        if not strikes_allowed(i):
            return await respond(
                i, "❌ Pouze vedení."
            )

        await i.response.edit_message(
            embed=economy_monthly_embed(
                i.guild.id
            ),
            view=EconomyMonthlyView()
        )


# ==========================================
# VANILLA | NASTAVENI MESICNIHO PANELU
# ==========================================

@bot.tree.command(
    name="nastavit_mesicni_statistiky",
    description="Nastaví měsíční statistiky Vanilla"
)
async def nastavit_mesicni_statistiky(
    i: discord.Interaction
):

    if not strikes_allowed(i):
        return await respond(
            i, "❌ Pouze vedení."
        )

    await defer(i)

    ch = i.guild.get_channel(
        MONTHLY_STATS_CHANNEL
    )

    if not ch:
        return await respond(
            i, "❌ Kanál statistik nebyl nalezen."
        )

    em = economy_monthly_embed(
        i.guild.id
    )

    async for msg in ch.history(limit=100):

        if msg.author.id != bot.user.id:
            continue

        if any(
            getattr(item, "custom_id", None)
            == "vm:economy:monthly:current"
            for row in msg.components
            for item in row.children
        ):

            await msg.edit(
                embed=em,
                view=EconomyMonthlyView()
            )

            return await respond(
                i,
                f"✅ Statistiky aktualizovány v {ch.mention}"
            )

    await ch.send(
        embed=em,
        view=EconomyMonthlyView()
    )

    await respond(
        i,
        f"✅ Měsíční statistiky vytvořeny v {ch.mention}"
    )



# ==========================================
# VANILLA | AUTOMATICKA AKTUALIZACE EKONOMIKY
# ==========================================

economy_message_cache = {}


async def economy_find_panel(ch, custom_id):

    cached_id = economy_message_cache.get(ch.id)

    if cached_id:

        try:

            msg = await ch.fetch_message(cached_id)

            if (
                msg.author.id == bot.user.id
                and any(
                    getattr(item, "custom_id", None)
                    == custom_id
                    for row in msg.components
                    for item in row.children
                )
            ):
                return msg

            economy_message_cache.pop(ch.id, None)

        except discord.NotFound:

            economy_message_cache.pop(ch.id, None)

    async for msg in ch.history(limit=100):

        if msg.author.id != bot.user.id:
            continue

        if any(
            getattr(item, "custom_id", None)
            == custom_id
            for row in msg.components
            for item in row.children
        ):

            economy_message_cache[ch.id] = msg.id

            return msg

    return None


# ==========================================
# VANILLA | HLAVNI EKONOMICKY PANEL
# ==========================================


def economy_panel_embed(guild_id):

    session = economy_session(guild_id)
    initialized = economy_cash_initialized(guild_id)
    balance = economy_cash_balance(guild_id)
    wages = economy_unpaid_wages(guild_id)
    available = balance - wages["total"]

    totals = one(
        """
        SELECT
            COALESCE(SUM(
                CASE WHEN type='income'
                THEN amount ELSE 0 END
            ),0) AS income,
            COALESCE(SUM(
                CASE WHEN type='expense'
                THEN amount ELSE 0 END
            ),0) AS expenses
        FROM economy_transactions
        WHERE g=? AND active=1
        """,
        (guild_id,)
    )

    data = economy_totals(session) if session else None

    em = discord.Embed(
        title="🦄 VANILLA UNICORN | ECONOMY SYSTEM",
        description=(
            "🟢 **PODNIK OTEVŘEN**"
            if session else
            "🔴 **PODNIK UZAVŘEN**"
        ),
        color=0x9B59B6
    )

    em.add_field(
        name="🏦 AKTUÁLNÍ STAV KASY",
        value=(
            f"**{money(balance)}**"
            if initialized else
            "⚠️ Kasa zatím není nastavena."
        ),
        inline=False
    )

    em.add_field(
        name="💵 Obrat za večer",
        value=money(data["total_income"] if data else 0),
        inline=True
    )

    em.add_field(
        name="📈 Celkové příjmy",
        value=money(totals["income"]),
        inline=True
    )

    em.add_field(
        name="💸 Ostatní výdaje celkem",
        value=money(totals["expenses"]),
        inline=True
    )

    em.add_field(
        name="👥 Zaměstnancům vyplatit",
        value=money(wages["total"]),
        inline=True
    )

    em.add_field(
        name="👤 Zaměstnanci čekající na výplatu",
        value=str(wages["count"]),
        inline=True
    )

    em.add_field(
        name="👥 Zákazníci za večer",
        value=str(data["customers"] if data else 0),
        inline=True
    )

    em.add_field(
        name="💎 STAV KASY PO VYPLACENÍ ZAMĚSTNANCŮ",
        value=(
            f"**{money(available)}**"
            if initialized else
            "Nejdříve nastav firemní kasu."
        ),
        inline=False
    )

    if session:

        em.add_field(
            name="📊 Čistý zisk za večer",
            value=money(data["profit"]),
            inline=True
        )

        em.add_field(
            name="🕒 Podnik otevřen od",
            value=f"<t:{session['opened_at']}:f>",
            inline=True
        )

    if initialized and available < 0:

        em.add_field(
            name="⚠️ UPOZORNĚNÍ",
            value="Kasa nepokrývá všechny dlužné výplaty.",
            inline=False
        )

    em.set_footer(
        text="Vanilla Unicorn | Economy 2.0"
    )

    return em



# ==========================================
# VANILLA | AKTUALIZACE ZPRAVY
# ==========================================


async def economy_refresh_panel(
    guild,
    channel_id,
    custom_id,
    embed
):

    ch = guild.get_channel(channel_id)

    if not ch:
        return

    msg = await economy_find_panel(
        ch,
        custom_id
    )

    if not msg:
        return

    views = {
        ECONOMY_CHANNEL: EconomyView,
        WEEKLY_STATS_CHANNEL: EconomyWeeklyView,
        MONTHLY_STATS_CHANNEL: EconomyMonthlyView
    }

    view_class = views.get(channel_id)

    if not view_class:
        return

    view = view_class()

    current_buttons = [
        item.custom_id
        for row in msg.components
        for item in row.children
    ]

    expected_buttons = [
        item.custom_id
        for item in view.children
    ]

    if (
        not msg.embeds
        or msg.embeds[0].to_dict() != embed.to_dict()
        or current_buttons != expected_buttons
    ):

        await msg.edit(
            embed=embed,
            view=view
        )



# ==========================================
# VANILLA | AUTOMATICKA KONTROLA
# ==========================================

@tasks.loop(seconds=60)
async def kontrola_ekonomiky():

    g = bot.get_guild(SERVER_ID)

    if not g:
        return

    panels = [
        (
            ECONOMY_CHANNEL,
            "vm:economy:open",
            economy_panel_embed
        ),
        (
            WEEKLY_STATS_CHANNEL,
            "vm:economy:weekly:current",
            economy_weekly_embed
        ),
        (
            MONTHLY_STATS_CHANNEL,
            "vm:economy:monthly:current",
            economy_monthly_embed
        )
    ]

    for channel_id, custom_id, builder in panels:

        try:

            await economy_refresh_panel(
                g,
                channel_id,
                custom_id,
                builder(g.id)
            )

        except Exception:

            logging.exception(
                "Aktualizace ekonomickeho panelu %s",
                channel_id
            )


@kontrola_ekonomiky.before_loop
async def pred_kontrolou_ekonomiky():

    await bot.wait_until_ready()


@bot.listen("on_ready")
async def spustit_ekonomiku():

    if not kontrola_ekonomiky.is_running():

        kontrola_ekonomiky.start()

        logging.info(
            "Automaticka aktualizace ekonomiky aktivni."
        )



# ==========================================
# VANILLA | HLAVNI EKONOMICKA TLACITKA
# ==========================================

class EconomyView(SafeView):

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="OTEVŘÍT PODNIK",
        emoji="🟢",
        style=discord.ButtonStyle.success,
        custom_id="vm:economy:open",
        row=0
    )
    async def open_business(self, i, b):

        await economy_open(i)

    @discord.ui.button(
        label="UZAVŘÍT VEČER",
        emoji="🔴",
        style=discord.ButtonStyle.danger,
        custom_id="vm:economy:close",
        row=0
    )
    async def close_business(self, i, b):

        await economy_close(i)


    @discord.ui.button(
        label="ZAPSAT OBRAT",
        emoji="💵",
        style=discord.ButtonStyle.success,
        custom_id="vm:economy:income",
        row=1
    )
    async def income(self, i, b):

        if not economy_allowed(i):
            return await respond(
                i, "❌ Bez oprávnění."
            )

        session = economy_session(i.guild.id)

        if not session:
            return await respond(
                i, "❌ Podnik není otevřený."
            )

        await i.response.send_modal(
            IncomeModal(
                "Obrat za večer",
                session["id"]
            )
        )


    @discord.ui.button(
        label="PŘIDAT VÝDAJ",
        emoji="💸",
        style=discord.ButtonStyle.danger,
        custom_id="vm:economy:expense",
        row=1
    )
    async def expense(self, i, b):

        await economy_expense(i)

    @discord.ui.button(
        label="PŘIDAT ZÁKAZNÍKY",
        emoji="👥",
        style=discord.ButtonStyle.primary,
        custom_id="vm:economy:customers",
        row=2
    )
    async def customers(self, i, b):

        await economy_customers(i)

    @discord.ui.button(
        label="AKTUÁLNÍ STAV",
        emoji="📊",
        style=discord.ButtonStyle.primary,
        custom_id="vm:economy:status",
        row=2
    )
    async def status(self, i, b):

        await economy_status(i)

    @discord.ui.button(
        label="HISTORIE TRANSAKCÍ",
        emoji="📋",
        style=discord.ButtonStyle.secondary,
        custom_id="vm:economy:history",
        row=3
    )
    async def history(self, i, b):

        await economy_history(i)

    @discord.ui.button(
        label="AKTUALIZOVAT PANEL",
        emoji="🔄",
        style=discord.ButtonStyle.secondary,
        custom_id="vm:economy:refresh",
        row=3
    )
    async def refresh_panel(self, i, b):

        if not economy_allowed(i):
            return await respond(
                i, "❌ Pouze vedení a pokladníci."
            )

        await defer(i)

        await i.message.edit(
            embed=economy_panel_embed(i.guild.id),
            view=EconomyView()
        )

        await respond(
            i, "✅ Ekonomický panel aktualizován."
        )

    @discord.ui.button(
        label="PŘEHLED VÝPLAT",
        emoji="👥",
        style=discord.ButtonStyle.primary,
        custom_id="vm:economy:payroll",
        row=4
    )
    async def payroll(self, i, b):

        if not strikes_allowed(i):
            return await respond(i, "❌ Pouze vedení.")

        await defer(i)

        wages = economy_unpaid_wages(i.guild.id)
        workers = wages["workers"]

        if not workers:
            return await respond(
                i,
                "✅ Všichni zaměstnanci jsou vyplaceni."
            )

        for start in range(0, len(workers), 10):

            em = discord.Embed(
                title="👥 VANILLA | PŘEHLED VÝPLAT",
                description=(
                    f"Celkem k vyplacení: "
                    f"**{money(wages['total'])}**\n"
                    f"Počet zaměstnanců: {wages['count']}"
                ),
                color=COLOR
            )

            for worker in workers[start:start + 10]:

                status = (
                    "🟢 Pracuje"
                    if worker["active"] else
                    "🔴 Směna ukončena"
                )

                em.add_field(
                    name=worker["name"],
                    value=(
                        f"<@{worker['user_id']}>\n"
                        f"💰 {money(worker['amount'])}\n"
                        f"{status}"
                    ),
                    inline=False
                )

            await i.followup.send(
                embed=em,
                ephemeral=True
            )

    @discord.ui.button(
        label="UPRAVIT STAV KASY",
        emoji="🏦",
        style=discord.ButtonStyle.secondary,
        custom_id="vm:economy:cash",
        row=4
    )
    async def adjust_cash(self, i, b):

        if not strikes_allowed(i):
            return await respond(i, "❌ Pouze vedení.")

        if not economy_cash_initialized(i.guild.id):

            return await i.response.send_modal(
                EconomyCashStartModal()
            )

        await i.response.send_modal(
            EconomyCashAdjustModal(
                economy_cash_balance(i.guild.id)
            )
        )



# ==========================================
# VANILLA | NASTAVENI EKONOMIKY
# ==========================================

@bot.tree.command(
    name="nastavit_ekonomiku",
    description="Vytvoří hlavní ekonomický panel Vanilla"
)
async def nastavit_ekonomiku(
    i: discord.Interaction
):

    if not strikes_allowed(i):
        return await respond(
            i, "❌ Pouze vedení."
        )

    await defer(i)

    ch = i.guild.get_channel(
        ECONOMY_CHANNEL
    )

    if not ch:
        return await respond(
            i, "❌ Ekonomický kanál nebyl nalezen."
        )

    em = economy_panel_embed(
        i.guild.id
    )

    msg = await economy_find_panel(
        ch,
        "vm:economy:open"
    )

    if msg:

        await msg.edit(
            embed=em,
            view=EconomyView()
        )

    else:

        msg = await ch.send(
            embed=em,
            view=EconomyView()
        )

    economy_message_cache[ch.id] = msg.id

    write(
        """
        INSERT INTO economy_panels
        (g,message_id)
        VALUES(?,?)
        ON CONFLICT(g) DO UPDATE SET
        message_id=excluded.message_id
        """,
        (i.guild.id, msg.id)
    )

    await respond(
        i,
        f"✅ Ekonomický panel nastaven v {ch.mention}"
    )


# ==========================================
# VANILLA | FIREMNI KASA
# ==========================================

def economy_cash_balance(g):

    row = one(
        "SELECT balance FROM economy_cash WHERE g=?",
        (g,)
    )

    return row["balance"] if row else 0


def economy_cash_initialized(g):

    row = one(
        "SELECT initialized FROM economy_cash WHERE g=?",
        (g,)
    )

    return bool(row and row["initialized"])


# ==========================================
# VANILLA | DLUZNE VYPLATY
# ==========================================

def economy_unpaid_wages(g):

    now = int(time.time())

    rows = db.execute(
        """
        SELECT
            e.*,
            COALESCE(
                (
                    SELECT SUM(p.amount)
                    FROM payments p
                    WHERE p.g=e.g AND p.u=e.u
                ),
                0
            ) AS total_paid
        FROM employees e
        WHERE e.g=?
        """,
        (g,)
    ).fetchall()

    total = 0
    workers = []

    for e in rows:

        active_amount = 0

        if e["started"]:

            seconds = max(0, now - e["started"])

            active_amount = (
                seconds * (e["rate"] or 0) // 3600
            )

        unpaid = max(
            0,
            (e["earned"] or 0)
            + active_amount
            - e["total_paid"]
        )

        if unpaid > 0:

            total += unpaid

            workers.append({
                "user_id": e["u"],
                "name": e["name"],
                "amount": unpaid,
                "active": bool(e["started"]),
                "active_amount": active_amount
            })

    workers.sort(
        key=lambda x: x["amount"],
        reverse=True
    )

    return {
        "total": total,
        "count": len(workers),
        "workers": workers
    }


def economy_available_cash(g):

    balance = economy_cash_balance(g)
    wages = economy_unpaid_wages(g)["total"]

    return balance - wages



@bot.tree.command(
    name="nastavit_kasu",
    description="Nastavi pocatecni stav firemni kasy"
)
async def nastavit_kasu(i: discord.Interaction):

    if not strikes_allowed(i):
        return await respond(i, "❌ Pouze vedení.")

    if economy_cash_initialized(i.guild.id):
        return await respond(
            i,
            "❌ Počáteční stav kasy již byl nastaven."
        )

    await i.response.send_modal(
        EconomyCashStartModal()
    )


class EconomyCashStartModal(
    discord.ui.Modal,
    title="Počáteční stav firemní kasy"
):

    amount = discord.ui.TextInput(
        label="Aktuální částka v kase",
        placeholder="Například 1500000",
        max_length=20,
        required=True
    )

    confirmation = discord.ui.TextInput(
        label="Zadej stejnou částku znovu",
        placeholder="Potvrzení částky",
        max_length=20,
        required=True
    )

    async def on_submit(self, i):

        if not strikes_allowed(i):
            return await respond(i, "❌ Bez oprávnění.")

        try:

            raw = self.amount.value.replace(" ", "")
            check = self.confirmation.value.replace(" ", "")

            if not raw.isascii() or not raw.isdigit():
                raise ValueError()

            if not check.isascii() or not check.isdigit():
                raise ValueError()

            amount = int(raw)

            if amount > 1000000000000:
                raise ValueError()

            if amount != int(check):
                return await respond(
                    i,
                    "❌ Zadané částky se neshodují."
                )

        except ValueError:
            return await respond(
                i,
                "❌ Zadej platnou celou částku."
            )

        await defer(i)

        g = i.guild.id
        now = int(time.time())

        if economy_cash_initialized(g):
            return await respond(
                i,
                "❌ Kasa již byla nastavena."
            )

        if economy_session(g):
            return await respond(
                i,
                "❌ Nejdříve uzavři podnik."
            )

        try:

            with db:

                before = economy_cash_balance(g)

                db.execute(
                    """
                    INSERT INTO economy_cash
                    (g,balance,initialized,updated_at,updated_by)
                    VALUES(?,?,1,?,?)
                    ON CONFLICT(g) DO UPDATE SET
                    balance=excluded.balance,
                    initialized=1,
                    updated_at=excluded.updated_at,
                    updated_by=excluded.updated_by
                    """,
                    (g, amount, now, i.user.id)
                )

                db.execute(
                    """
                    INSERT INTO economy_cash_history
                    (g,type,amount,balance_before,
                    balance_after,description,
                    created_by,created_at,source_key)
                    VALUES(?,?,?,?,?,?,?,?,?)
                    """,
                    (
                        g,
                        "initial",
                        amount,
                        before,
                        amount,
                        "Počáteční stav firemní kasy",
                        i.user.id,
                        now,
                        "initial"
                    )
                )

        except Exception:

            logging.exception("Nastaveni firemni kasy")

            return await respond(
                i,
                "❌ Nastavení kasy selhalo."
            )

        await respond(
            i,
            "✅ FIREMNÍ KASA NASTAVENA\n\n"
            f"🏦 Aktuální stav: {money(amount)}\n"
            "💾 Částka byla trvale uložena."
        )



# ==========================================
# VANILLA | POTVRZOVANI TRANSAKCI
# ==========================================

class EconomyConfirmView(SafeView):

    def __init__(self, i, modal, amount, description):

        super().__init__(timeout=180)

        self.user_id = i.user.id
        self.guild_id = i.guild.id
        self.modal = modal
        self.amount = amount
        self.description = description
        self.finished = False

    @discord.ui.button(
        label="POTVRDIT",
        emoji="✅",
        style=discord.ButtonStyle.success
    )
    async def confirm(self, i, b):

        if (
            not economy_allowed(i)
            or i.user.id != self.user_id
            or i.guild.id != self.guild_id
        ):
            return await respond(i, "❌ Bez oprávnění.")

        if self.finished:
            return await respond(i, "❌ Již vyřízeno.")

        self.finished = True
        self.stop()

        await defer(i)

        try:
            await self.modal.save_transaction(
                i,
                self.amount,
                self.description
            )

        finally:
            try:
                await i.message.edit(view=None)
            except discord.HTTPException:
                pass

    @discord.ui.button(
        label="ZRUŠIT",
        emoji="❌",
        style=discord.ButtonStyle.danger
    )
    async def cancel(self, i, b):

        if i.user.id != self.user_id:
            return await respond(i, "❌ Bez oprávnění.")

        if self.finished:
            return await respond(i, "❌ Již vyřízeno.")

        self.finished = True
        self.stop()

        await i.response.edit_message(
            content="❌ Transakce byla zrušena.",
            embed=None,
            view=None
        )


async def economy_confirm_amount(
    i, modal, amount, description, kind
):

    income = kind == "income"

    em = discord.Embed(
        title=(
            "💵 VANILLA | POTVRZENÍ OBRATU"
            if income else
            "💸 VANILLA | POTVRZENÍ VÝDAJE"
        ),
        description="Zkontroluj částku před zaúčtováním.",
        color=0x2ECC71 if income else 0xE74C3C
    )

    em.add_field(
        name="💰 Částka",
        value=f"**{money(amount)}**",
        inline=False
    )

    em.add_field(
        name="📋 Kategorie",
        value=modal.category,
        inline=False
    )

    em.add_field(
        name="📝 Popis",
        value=description,
        inline=False
    )

    em.set_footer(
        text="Vanilla Unicorn | Platnost potvrzení 3 minuty"
    )

    await i.followup.send(
        embed=em,
        view=EconomyConfirmView(
            i, modal, amount, description
        ),
        ephemeral=True
    )




class EconomyCashAdjustModal(
    discord.ui.Modal,
    title="Úprava firemní kasy"
):

    amount = discord.ui.TextInput(
        label="Nový celkový stav kasy",
        placeholder="Například 2500000",
        max_length=20,
        required=True
    )

    confirmation = discord.ui.TextInput(
        label="Zopakuj novou částku",
        max_length=20,
        required=True
    )

    reason = discord.ui.TextInput(
        label="Důvod úpravy",
        style=discord.TextStyle.paragraph,
        max_length=500,
        required=True
    )

    def __init__(self, previous):

        super().__init__()

        self.previous = previous
        self.amount.default = str(previous)

    async def on_submit(self, i):

        if not strikes_allowed(i):
            return await respond(i, "❌ Pouze vedení.")

        try:

            raw = self.amount.value.replace(" ", "")
            check = self.confirmation.value.replace(" ", "")

            if not raw.isascii() or not raw.isdigit():
                raise ValueError()

            if not check.isascii() or not check.isdigit():
                raise ValueError()

            amount = int(raw)

            if amount > 1000000000000:
                raise ValueError()

            if amount != int(check):
                return await respond(
                    i,
                    "❌ Částky se neshodují."
                )

        except ValueError:

            return await respond(
                i,
                "❌ Zadej platnou celou částku."
            )

        reason = self.reason.value.strip()

        if not reason:
            return await respond(i, "❌ Vyplň důvod.")

        await defer(i)

        g = i.guild.id
        now = int(time.time())

        if not economy_cash_initialized(g):
            return await respond(
                i,
                "❌ Kasa není nastavena."
            )

        before = economy_cash_balance(g)

        if before != self.previous:
            return await respond(
                i,
                "❌ Stav kasy se mezitím změnil. "
                "Otevři formulář znovu."
            )

        if before == amount:
            return await respond(
                i,
                "ℹ️ Stav kasy se nezměnil."
            )

        difference = amount - before

        try:

            with db:

                db.execute(
                    """
                    UPDATE economy_cash
                    SET balance=?,
                    updated_at=?,
                    updated_by=?
                    WHERE g=?
                    """,
                    (amount, now, i.user.id, g)
                )

                db.execute(
                    """
                    INSERT INTO economy_cash_history
                    (g,type,amount,balance_before,
                    balance_after,description,
                    created_by,created_at)
                    VALUES(?,?,?,?,?,?,?,?)
                    """,
                    (
                        g,
                        "adjustment",
                        difference,
                        before,
                        amount,
                        reason,
                        i.user.id,
                        now
                    )
                )

        except Exception:

            logging.exception("Uprava firemni kasy")

            return await respond(
                i,
                "❌ Úpravu kasy se nepodařilo uložit."
            )

        ch = i.guild.get_channel(
            INCOME_CHANNEL if difference > 0
            else EXPENSE_CHANNEL
        )

        warning = ""

        em = discord.Embed(
            title="🏦 VANILLA | RUČNÍ ÚPRAVA KASY",
            description=(
                "Ruční korekce firemní kasy. "
                "Nezapočítává se do obratu ani provozních výdajů."
            ),
            color=0xF1C40F
        )

        em.add_field(
            name="🏦 Původní stav kasy",
            value=money(before),
            inline=True
        )

        em.add_field(
            name="🏦 Nový stav kasy",
            value=money(amount),
            inline=True
        )

        em.add_field(
            name="📊 Rozdíl",
            value=(
                ("+" if difference > 0 else "-")
                + money(abs(difference))
            ),
            inline=False
        )

        em.add_field(
            name="📝 Důvod úpravy",
            value=reason,
            inline=False
        )

        em.add_field(
            name="👑 Upravil",
            value=i.user.mention,
            inline=True
        )

        em.add_field(
            name="📅 Datum",
            value=f"<t:{now}:f>",
            inline=True
        )

        em.set_footer(
            text="Vanilla Unicorn | Ruční úprava kasy"
        )

        try:
            if ch:
                await ch.send(
                    embed=em,
                    allowed_mentions=discord.AllowedMentions.none()
                )
            else:
                warning = "⚠️ Kanál evidence nebyl nalezen."

        except discord.HTTPException:
            logging.exception("Evidence upravy kasy")
            warning = "⚠️ Záznam se nepodařilo odeslat do evidence."

        if warning:
            await respond(i, warning)


        await respond(
            i,
            "✅ STAV KASY UPRAVEN\n\n"
            f"🏦 Původní stav: {money(before)}\n"
            f"🏦 Nový stav: {money(amount)}\n"
            f"📊 Rozdíl: {money(difference)}\n"
            f"📝 Důvod: {reason}"
        )



# ==========================================
# VANILLA | RESET EKONOMIKY 2.1
# ==========================================

@bot.tree.command(
    name="reset_ekonomiky",
    description="Kompletni reset ekonomiky podniku"
)
async def reset_ekonomiky(i: discord.Interaction):

    if not strikes_allowed(i):
        return await respond(i, "❌ Pouze vedení.")

    await i.response.send_modal(
        EconomyFullResetModal()
    )


class EconomyFullResetModal(
    discord.ui.Modal,
    title="Reset ekonomiky Vanilla"
):

    confirmation = discord.ui.TextInput(
        label="Pro potvrzení napiš RESET",
        placeholder="RESET",
        required=True,
        max_length=10
    )

    async def on_submit(self, i):

        if not strikes_allowed(i):
            return await respond(i, "❌ Bez oprávnění.")

        if self.confirmation.value.strip() != "RESET":
            return await respond(
                i, "❌ Reset nebyl potvrzen."
            )

        await defer(i)

        g = i.guild.id

        if economy_session(g):
            return await respond(
                i,
                "❌ Nejdříve uzavři podnik."
            )

        try:

            with db:

                for table in (
                    "economy_transactions",
                    "economy_customers",
                    "economy_sessions",
                    "economy_cash_history",
                    "economy_cash"
                ):

                    db.execute(
                        f"DELETE FROM {table} WHERE g=?",
                        (g,)
                    )

        except Exception:

            logging.exception("Reset ekonomiky")

            return await respond(
                i, "❌ Reset ekonomiky selhal."
            )

        await respond(
            i,
            "✅ EKONOMIKA VYNULOVÁNA\n\n"
            "💵 Obrat: $0\n"
            "📈 Příjmy: $0\n"
            "💸 Výdaje: $0\n"
            "🏦 Firemní kasa: Nenastavena\n"
            "📊 Statistiky vynulovány\n"
            "👥 Zaměstnanci a výplaty zachovány\n"
            "⏱️ Odpracované hodiny zachovány"
        )



if __name__ == "__main__":
    
    token = os.getenv(
        "DISCORD_TOKEN", ""
    ).strip()

    if not token:
        raise RuntimeError(
            "Chybí DISCORD_TOKEN v Railway Variables"
        )

    bot.run(token)
