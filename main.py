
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

# ==========================================
# VANILLA | SHIFT MANAGER
# ==========================================

SHIFT_ANNOUNCEMENT_CHANNEL = 1578536799943524372
SHIFT_REGISTRATION_CHANNEL = 1578536828464533746
SHIFT_ROSTER_CHANNEL = 1578536850035835051
SHIFT_MANAGEMENT_CHANNEL = 1578536874610262028
SHIFT_HISTORY_CHANNEL = 1578536893732102215

SHIFT_DEFAULT_CAPACITY = {
    "Security": 8,
    "Barman": 3,
    "Tanečnice": 4,
    "DJ": 1
}

SHIFT_CONFIRM_BEFORE = 3600
SHIFT_CONFIRM_TIMEOUT = 2700

SHIFT_OWNER_NAME = "Nico Varle"
SHIFT_COOWNER_NAME = ""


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
# VANILLA | SHIFT MANAGER DATABASE
# ==========================================

db.executescript("""

CREATE TABLE IF NOT EXISTS planned_shifts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    g INTEGER NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    starts_at INTEGER NOT NULL,
    ends_at INTEGER,
    created_by INTEGER NOT NULL,
    created_at INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    security_capacity INTEGER NOT NULL DEFAULT 8,
    barman_capacity INTEGER NOT NULL DEFAULT 3,
    dancer_capacity INTEGER NOT NULL DEFAULT 4,
    dj_capacity INTEGER NOT NULL DEFAULT 1,
    announcement_message INTEGER,
    registration_message INTEGER,
    roster_message INTEGER,
    confirmation_sent INTEGER DEFAULT 0,
    closed_at INTEGER,
    closed_by INTEGER
);

CREATE TABLE IF NOT EXISTS shift_registrations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shift_id INTEGER NOT NULL,
    g INTEGER NOT NULL,
    u INTEGER NOT NULL,
    name TEXT NOT NULL,
    position TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'registered',
    registered_at INTEGER NOT NULL,
    confirmed_at INTEGER,
    confirmation_deadline INTEGER,
    confirmation_message INTEGER,
    cancelled_at INTEGER,
    UNIQUE(shift_id, u)
);

CREATE TABLE IF NOT EXISTS shift_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shift_id INTEGER NOT NULL,
    g INTEGER NOT NULL,
    u INTEGER,
    action TEXT NOT NULL,
    description TEXT,
    created_by INTEGER,
    created_at INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS shift_registration_index
ON shift_registrations(shift_id, position, status);

CREATE INDEX IF NOT EXISTS planned_shift_index
ON planned_shifts(g, status, starts_at);

""")

db.commit()


# ==========================================
# VANILLA | SHIFT DATABASE MIGRATION
# ==========================================

shift_columns = {
    row["name"]
    for row in db.execute(
        "PRAGMA table_info(planned_shifts)"
    ).fetchall()
}

shift_registration_columns = {
    row["name"]
    for row in db.execute(
        "PRAGMA table_info(shift_registrations)"
    ).fetchall()
}

with db:

    for column, definition in (
        ("opening_at", "INTEGER"),
        ("economy_session_id", "INTEGER"),
        ("registration_closed", "INTEGER NOT NULL DEFAULT 0"),
        ("history_message", "INTEGER"),
        ("thanks_message", "INTEGER"),
        ("archived_at", "INTEGER")
    ):

        if column not in shift_columns:

            db.execute(
                f"ALTER TABLE planned_shifts "
                f"ADD COLUMN {column} {definition}"
            )

    for column, definition in (
        ("attendance_status", "TEXT"),
        ("attendance_seconds", "INTEGER DEFAULT 0"),
        ("promoted_at", "INTEGER"),
        ("confirmation_channel", "INTEGER"),
        ("confirmation_result", "TEXT"),
        ("promotion_message", "INTEGER"),
        ("promotion_channel", "INTEGER")

    ):

        if column not in shift_registration_columns:

            db.execute(
                f"ALTER TABLE shift_registrations "
                f"ADD COLUMN {column} {definition}"
            )

    db.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS
        planned_shift_economy_unique
        ON planned_shifts(g, economy_session_id)
        WHERE economy_session_id IS NOT NULL
    """)



# ==========================================
# VANILLA | DOCASNE ZPRAVY SMEN
# ==========================================

db.execute("""
CREATE TABLE IF NOT EXISTS shift_temporary_messages (
    g INTEGER NOT NULL,
    shift_id INTEGER NOT NULL,
    u INTEGER NOT NULL,
    channel_id INTEGER NOT NULL,
    message_id INTEGER NOT NULL,
    kind TEXT NOT NULL,
    created_at INTEGER NOT NULL,
    PRIMARY KEY(g, message_id)
)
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
    if career_dismissed(g.id,m.id):
        e = employee(g.id,m.id)
        return g.get_channel(e["channel"] or 0) if e else None

    e = employee(g.id, m.id)
    if career_dismissed(g.id,m.id):
        return g.get_channel(e["channel"] or 0) if e else None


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
            create_public_threads=False,
            create_private_threads=False,
            send_messages_in_threads=False,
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

                # Provoz musí být skutečně otevřený v ekonomice, ne jen naplánovaný.
                closed_message = (
                    "❌ Pracovní dobu nelze zahájit. "
                    "Unicorn je momentálně uzavřen. Vyčkej na otevření podniku."
                )

                if not economy_session(e["g"]):
                    return await respond(i, closed_message)

                if e["started"]:
                    return await respond(
                        i, "Směna už běží."
                    )

                pos, rate = position(i.user)

                if not rate:
                    return await respond(
                        i, "Nemáš placenou pracovní roli."
                    )

                # Ověř stav podniku i přímo při zápisu, aby nešlo spustit
                # směnu těsně po souběžné uzávěrce provozu.
                result = write(
                    "UPDATE employees SET started=?,rate=? "
                    "WHERE g=? AND u=? AND started IS NULL "
                    "AND EXISTS (SELECT 1 FROM economy_sessions "
                    "WHERE g=employees.g AND status='open')",
                    (now, rate, e["g"], e["u"])
                )

                if result.rowcount != 1:
                    if not economy_session(e["g"]):
                        return await respond(i, closed_message)
                    return await respond(i, "Směnu nelze zahájit. Zkus to znovu.")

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
        # Jednořádková visačka bez herních barev a formátovacích kódů.
        name = " ".join(e["name"].split())

        if "majitel" in roles:
            return await respond(
                i,
                f"```/stav UNICORN MAJITEL {name}```"
            )

        if "spolumajitelka" in roles:
            return await respond(
                i,
                f"```/stav UNICORN SPOLUMAJITELKA {name}```"
            )

        if "spolumajitel" in roles:
            return await respond(
                i,
                f"```/stav UNICORN SPOLUMAJITEL {name}```"
            )

        if "manažer" in roles:
            return await respond(
                i,
                f"```/stav UNICORN MANAZER {name}```"
            )
        labels = {
            "Pokladník": "POKLADNIK",
            "Vedení Security": "HL SECURITY",
            "Security": "SECURITY",
            "Zk.security": "ZK SECURITY",
            "Zk.barman": "ZK BARMAN",
            "Barman": "BARMAN",
            "Hlavní barman": "HL BARMAN",
            "DJ": "DJ",
            "Manažer": "MANAZER",
            "Tanečnice": "TANECNICE"
        }

        if pos not in labels:
            return await respond(
                i, "Visačka není nastavena."
            )

        await respond(
            i,
            f"```/stav UNICORN {labels[pos]} {name}```"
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

    @discord.ui.button(label="MOJE AKTIVITA", emoji="🏆", custom_id="vm2:activity", row=2)
    async def activity(self, i, b):
        e = target(i)
        if not e or e['u'] != i.user.id:
            return await respond(i, 'Pouze vlastník složky.')
        await activity_show(i)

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

            if e is None:
                return await respond(i, "Zaměstnanec nebyl nalezen.")

            if total != self.previous or e["earned"] - total != self.amount:
                return await respond(i, "Výplata se změnila. Otevři nový přehled.")

            if self.amount <= 0:
                return await respond(i, "Není co vyplatit.")

            # Vyplácíme pouze již dokončené směny. Aktivní směna
            # zůstává nedotčená a připíše se až při ukončení.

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


class EmployeePicker(SafeView):
    def __init__(self, action, reviewer, members):
        super().__init__(timeout=300)
        self.action, self.reviewer, self.members = action, reviewer, members
        self.page = 0
        self.build()

    def build(self):
        self.clear_items()
        pages = (len(self.members) + 24) // 25
        options = [discord.SelectOption(label=name[:100], value=str(uid), description=pos[:100]) for uid, name, pos in self.members[self.page*25:(self.page+1)*25]]
        sel = discord.ui.Select(placeholder=f'Zaměstnanci • {self.page+1}/{pages}', options=options)
        async def choose(i):
            if not await self.allowed(i): return
            uid = int(sel.values[0])
            try:
                m = await i.guild.fetch_member(uid)
            except discord.HTTPException:
                return await respond(i, 'Člen již není dostupný.')
            if not employee(i.guild.id, uid) or owner(m) or not position(m)[1] or career_dismissed(i.guild.id, uid):
                return await respond(i, 'Zaměstnanec již není aktivní.')
            await self.selected(i, m)
        sel.callback = choose
        self.add_item(sel)
        for label, delta in [('◀ Předchozí', -1), ('Další ▶', 1)]:
            btn = discord.ui.Button(label=label, row=1, disabled=not 0 <= self.page+delta < pages)
            async def move(i, delta=delta):
                if not await self.allowed(i): return
                self.page += delta
                self.build()
                await i.response.edit_message(view=self)
            btn.callback = move
            self.add_item(btn)

    async def allowed(self, i):
        if not strikes_allowed(i) or i.user.id != self.reviewer:
            await respond(i, '❌ Bez oprávnění.')
            return False
        return True

async def open_employee_picker(i, action, view_class):
    if not strikes_allowed(i): return await respond(i, 'Pouze vedení.')
    await i.response.defer(ephemeral=True, thinking=True)
    g = i.guild
    try:
        members = {m.id: m async for m in g.fetch_members(limit=None)}
    except discord.HTTPException:
        return await respond(i, 'Nepodařilo se načíst všechny členy. Zkontroluj Server Members Intent.')
    rows = []
    for e in db.execute('SELECT u,name FROM employees WHERE g=?', (g.id,)):
        m = members.get(e['u'])
        if m and not owner(m) and position(m)[1] and not career_dismissed(g.id,m.id):
            rows.append((m.id, str(e['name'] or m.display_name), position(m)[0]))
    rows.sort(key=lambda r: (r[2].casefold(),r[1].casefold(),r[0]))
    if not rows: return await respond(i, 'Žádní aktivní evidovaní zaměstnanci.')
    await i.followup.send(f'Vyber zaměstnance • celkem {len(rows)}:', view=view_class(action,i.user.id,rows), ephemeral=True)

async def open_strikes(i, action):
    await open_employee_picker(i, action, StrikeEmployeeView)

class StrikeEmployeeView(EmployeePicker):
    async def selected(self, i, m):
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
        self.add_view(ShiftManagementView())
        
        for shift in db.execute(
            """
            SELECT id, registration_message
            FROM planned_shifts
            WHERE g=? AND status='open'
            AND registration_message IS NOT NULL
            """,
            (SERVER_ID,)
        ).fetchall():

            self.add_view(
                ShiftRegistrationView(shift["id"]),
                message_id=shift["registration_message"]
            )

        for registration in db.execute(
            """
            SELECT r.shift_id, r.u,
                   r.confirmation_message
            FROM shift_registrations AS r
            JOIN planned_shifts AS s
            ON s.id = r.shift_id
            AND s.g = r.g
            WHERE r.g=?
            AND s.status='open'
            AND r.status='registered'
            AND r.confirmation_message IS NOT NULL
            AND r.confirmation_deadline>?
            """,
            (
                SERVER_ID,
                int(time.time())
            )
        ).fetchall():

            self.add_view(
                ShiftConfirmationView(
                    registration["shift_id"],
                    registration["u"]
                ),
                message_id=registration[
                    "confirmation_message"
                ]
            )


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

    today = datetime.fromtimestamp(
        now, ZoneInfo("Europe/Prague")
    ).date()

    rows = db.execute(
        """
        SELECT * FROM planned_shifts
        WHERE g=?
        AND status='open'
        AND economy_session_id IS NULL
        ORDER BY starts_at
        """,
        (i.guild.id,)
    ).fetchall()

    shifts = [
        row for row in rows
        if datetime.fromtimestamp(
            row["starts_at"],
            ZoneInfo("Europe/Prague")
        ).date() == today
    ]

    if not shifts:

        return await economy_open_session(i)

    em = discord.Embed(
        title="🦄 VANILLA | OTEVŘENÍ PODNIKU",
        description=(
            "Vyber dnešní naplánovanou směnu "
            "nebo otevři podnik bez směny."
        ),
        color=COLOR
    )

    await i.followup.send(
        embed=em,
        view=EconomyShiftOpenView(
            i.user.id,
            shifts[:25]
        ),
        ephemeral=True
    )


async def economy_open_session(i, shift_id=None):

    if not economy_allowed(i):
        return await respond(
            i, "❌ Nemáš oprávnění."
        )

    g = i.guild.id
    now = int(time.time())

    if not economy_cash_initialized(g):
        return await respond(
            i, "❌ Firemní kasa není nastavena."
        )

    if economy_session(g):
        return await respond(
            i, "⚠️ Podnik je již otevřený."
        )

    shift = None

    if shift_id is not None:

        shift = planned_shift(g, shift_id)

        if (
            not shift
            or shift["status"] != "open"
            or shift["economy_session_id"] is not None
            or datetime.fromtimestamp(
                shift["starts_at"],
                ZoneInfo("Europe/Prague")
            ).date() != datetime.fromtimestamp(
                now,
                ZoneInfo("Europe/Prague")
            ).date()
        ):
            return await respond(
                i, "❌ Směna již není dostupná."
            )

    try:

        with db:

            session_id = db.execute(
                """
                INSERT INTO economy_sessions
                (g,opened_at,opened_by,status)
                VALUES(?,?,?,'open')
                """,
                (g, now, i.user.id)
            ).lastrowid

            if shift is not None:

                db.execute(
                    """
                    UPDATE planned_shifts
                    SET economy_session_id=?
                    WHERE g=? AND id=?
                    """,
                    (session_id, g, shift_id)
                )

                shift_add_history(
                    g,
                    shift_id,
                    "economy_linked",
                    f"Propojeno s provozem #{session_id}",
                    created_by=i.user.id
                )

    except Exception:

        logging.exception(
            "Otevreni podniku se smenou"
        )

        return await respond(
            i, "❌ Podnik se nepodařilo otevřít."
        )

    shift_name = (
        shift["title"]
        if shift is not None
        else "Bez naplánované směny"
    )

    await respond(
        i,
        f"🟢 Vanilla Unicorn byl otevřen.\n"
        f"📋 Provoz #{session_id}\n"
        f"📅 Směna: {shift_name}\n"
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

def economy_stop_all_workers(g, now):

    workers = db.execute(
        """
        SELECT * FROM employees
        WHERE g=? AND started IS NOT NULL
        """,
        (g,)
    ).fetchall()

    stopped = []

    for e in workers:

        sec = max(0, now - e["started"])
        rate = e["rate"] or 0
        amount = sec * rate // 3600

        db.execute(
            """
            INSERT INTO economy_shifts
            (g,u,name,started_at,ended_at,
            rate,seconds,amount)
            VALUES(?,?,?,?,?,?,?,?)
            """,
            (
                g,
                e["u"],
                e["name"],
                e["started"],
                now,
                rate,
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
            (sec, amount, g, e["u"])
        )

        stopped.append({
            "u": e["u"],
            "name": e["name"],
            "seconds": sec,
            "amount": amount
        })

    return stopped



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
"Všechny aktivní směny budou automaticky ukončeny "
"a mzdy zaměstnanců budou uloženy do výplat."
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

        with db:

            stopped_workers = economy_stop_all_workers(
                g.id, now
            )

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

            if result.rowcount == 1:

                linked_shift = shift_close_from_economy(
                    g.id,
                    self.session_id,
                    now,
                    i.user.id
                )


        if result.rowcount != 1:
            return await respond(
                i, "❌ Provoz již byl uzavřen."
            )

        warning = ""
        for worker in stopped_workers:

            try:
                await refresh(g, worker["u"])

                e = employee(g.id, worker["u"])
                worker_ch = g.get_channel(e["channel"] or 0)

                if worker_ch:

                    notice = discord.Embed(
                        title="🔴 VANILLA | KONEC PRACOVNÍ DOBY",
                        description=(
                            "Podnik byl uzavřen vedením.\n"
                            "Tvoje pracovní doba byla "
                            "automaticky ukončena."
                        ),
                        color=0xE74C3C
                    )

                    notice.add_field(
                        name="⏱️ Odpracováno",
                        value=duration(worker["seconds"])
                    )

                    notice.add_field(
                        name="💰 Vyděláno",
                        value=money(worker["amount"])
                    )

                    notice.set_footer(
                        text="Vanilla Unicorn | Shift Manager"
                    )

                    await worker_ch.send(embed=notice, delete_after=300)
                    
            except Exception:
                logging.exception(
                    "Automaticke ukonceni smeny"
                )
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
            f"👥 Ukončené směny: {len(stopped_workers)}\n"
            f"📋 Provoz: #{self.session_id}\n"
            f"💵 Obrat: {money(data['total_income'])}\n"
            f"💸 Výdaje: {money(data['total_expenses'])}\n"
            f"📊 Zisk / ztráta: {money(data['profit'])}"
            + warning
        )

        if linked_shift is not None:

            try:

                await shift_send_thanks(
                    g,
                    linked_shift
                )

            except Exception:

                logging.exception(
                    "Automaticke podekovani po uzaverce"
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
        title="🦄 VANILLA UNICORN | EKONOMIKA & MANAGEMENT",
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

    guild = bot.get_guild(guild_id)
    if guild:
        members = control_members(guild)
        em.add_field(name="👥 Zaměstnanci", value=str(len(members)))
        em.add_field(name="🟢 Právě pracují", value=str(sum(bool(e['started']) for e,m in members)))
        em.add_field(name="🎁 Čekající odměny", value=str(one("SELECT COUNT(*) n FROM activity_rewards WHERE g=? AND status='pending'", (guild_id,))['n']))
        try:
            recs = control_recommend(guild)
            em.add_field(name="📈 Doporučeni k povýšení", value=str(sum(r[3].startswith('Povýšení') for r in recs)))
            em.add_field(name="⚠️ Neaktivita", value=str(sum(r[3].startswith('Kontrola neaktivity') for r in recs)))
        except Exception:
            logging.exception('Přehled doporučení')
    em.set_footer(text="Vanilla Unicorn | Ekonomika & Management • aktualizace 60 s")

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



    @discord.ui.button(label="PERSONÁLNÍ MANAGEMENT", emoji="👑", style=discord.ButtonStyle.primary, custom_id="vm:economy:management", row=0)
    async def management(self, i, b):
        if not strikes_allowed(i): return await respond(i, 'Pouze vedení.')
        await i.response.send_message(embed=control_embed(i.guild), view=PersonnelManagementView(), ephemeral=True)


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



# ==========================================
# VANILLA | SHIFT MANAGER HELPERS
# ==========================================

SHIFT_ROLE_GROUPS = {
    "Security": {
        "vedení security",
        "security",
        "zk.security"
    },
    "Barman": {
        "hlavní barman",
        "hl.barman",
        "barman",
        "zk.barman"
    },
    "Tanečnice": {
        "tanečnice"
    },
    "DJ": {
        "dj"
    }
}

SHIFT_CAPACITY_COLUMNS = {
    "Security": "security_capacity",
    "Barman": "barman_capacity",
    "Tanečnice": "dancer_capacity",
    "DJ": "dj_capacity"
}

SHIFT_ROLE_EMOJIS = {
    "Security": "🛡️",
    "Barman": "🍸",
    "Tanečnice": "💃",
    "DJ": "🎧"
}

shift_locks = {}


def planned_shift_lock(g, shift_id):

    return shift_locks.setdefault(
        (g, shift_id),
        asyncio.Lock()
    )


def shift_management_allowed(i):

    return (
        i.guild is not None
        and i.guild.id == SERVER_ID
        and isinstance(i.user, discord.Member)
        and owner(i.user)
    )


def shift_employee_groups(m):

    if not isinstance(m, discord.Member):
        return []

    if not employee(m.guild.id, m.id):
        return []

    names = {
        r.name.casefold()
        for r in m.roles
    }

    if "vanilla tým" not in names:
        return []

    return [
        group
        for group, roles in SHIFT_ROLE_GROUPS.items()
        if names & roles
    ]


def planned_shift(g, shift_id):

    return one(
        "SELECT * FROM planned_shifts "
        "WHERE g=? AND id=?",
        (g, shift_id)
    )


def shift_capacity(shift, group):

    column = SHIFT_CAPACITY_COLUMNS.get(group)

    if not column:
        return 0

    return int(shift[column])


def shift_registrations(g, shift_id):

    return db.execute(
        """
        SELECT * FROM shift_registrations
        WHERE g=? AND shift_id=?
        ORDER BY registered_at ASC, id ASC
        """,
        (g, shift_id)
    ).fetchall()


def shift_employee_registration(g, shift_id, u):

    return one(
        """
        SELECT * FROM shift_registrations
        WHERE g=? AND shift_id=? AND u=?
        """,
        (g, shift_id, u)
    )


def shift_has_absence(u, timestamp):

    day = datetime.fromtimestamp(
        timestamp,
        ZoneInfo("Europe/Prague")
    ).date()

    rows = adb.execute(
        """
        SELECT date_from, date_to
        FROM omluvenky
        WHERE user_id=? AND status='approved'
        """,
        (u,)
    ).fetchall()

    for row in rows:

        try:

            start = datetime.strptime(
                row["date_from"],
                "%d.%m.%Y"
            ).date()

            end = datetime.strptime(
                row["date_to"],
                "%d.%m.%Y"
            ).date()

            if start <= day <= end:
                return True

        except (ValueError, TypeError):
            continue

    return False


def shift_add_history(
    g,
    shift_id,
    action,
    description=None,
    u=None,
    created_by=None
):

    return db.execute(
        """
        INSERT INTO shift_history
        (shift_id,g,u,action,description,
        created_by,created_at)
        VALUES(?,?,?,?,?,?,?)
        """,
        (
            shift_id,
            g,
            u,
            action,
            description,
            created_by,
            int(time.time())
        )
    )



# ==========================================
# VANILLA | SHIFT MANAGEMENT PANEL
# ==========================================

def shift_management_embed(g):

    active = one(
        """
        SELECT COUNT(*) AS n
        FROM planned_shifts
        WHERE g=? AND status='open'
        """,
        (g,)
    )["n"]

    registered = one(
        """
        SELECT COUNT(*) AS n
        FROM shift_registrations r
        JOIN planned_shifts s
        ON s.id=r.shift_id AND s.g=r.g
        WHERE r.g=?
        AND s.status='open'
        AND r.status IN ('registered', 'confirmed')
        """,
        (g,)
    )["n"]

    em = discord.Embed(
        title="📅 VANILLA UNICORN | SHIFT MANAGER",
        description=(
            "Vítej v systému plánování směn.\n\n"
            "Pomocí tlačítek níže můžeš spravovat "
            "směny a jejich zaměstnance."
        ),
        color=COLOR
    )

    em.add_field(
        name="📅 Aktivní směny",
        value=str(active),
        inline=True
    )

    em.add_field(
        name="👥 Přihlášení zaměstnanci",
        value=str(registered),
        inline=True
    )

    em.add_field(
        name="📋 Výchozí kapacita směny",
        value=(
            "🛡️ Security: **8**\n"
            "🍸 Barmani: **3**\n"
            "💃 Tanečnice: **4**\n"
            "🎧 DJ: **1**\n\n"
            "Celková kapacita: **16 zaměstnanců**"
        ),
        inline=False
    )

    em.add_field(
        name="⏰ Potvrzení účasti",
        value=(
            "60 minut před příchodem.\n"
            "15 minut na potvrzení účasti."
        ),
        inline=False
    )

    em.set_footer(
        text="Vanilla Unicorn | Shift Manager 1.0"
    )

    return em



# ==========================================
# VANILLA | SHIFT MANAGEMENT BUTTONS
# ==========================================

def shift_management_read_allowed(i):

    return (
        i.guild is not None
        and i.guild.id == SERVER_ID
        and isinstance(i.user, discord.Member)
        and (
            owner(i.user)
            or any(
                r.name.casefold() == "manažer"
                for r in i.user.roles
            )
        )
    )


class ShiftManagementView(SafeView):

    def __init__(self):
        super().__init__(timeout=None)

    async def pending_action(self, i, read_only=False):

        allowed = (
            shift_management_read_allowed(i)
            if read_only
            else shift_management_allowed(i)
        )

        if not allowed:
            return await respond(
                i,
                "❌ Nemáš oprávnění k této akci."
            )

        await respond(
            i,
            "⚙️ Tato funkce se připravuje."
        )

    @discord.ui.button(
        label="VYTVOŘIT SMĚNU",
        emoji="➕",
        style=discord.ButtonStyle.success,
        custom_id="vm:shift:management:create",
        row=0
    )
    async def create(self, i, b):

        if not shift_management_allowed(i):
            return await respond(
                i,
                "❌ Pouze majitel a spolumajitel."
            )

        await i.response.send_modal(
            ShiftCreateModal()
        )

    @discord.ui.button(
        label="PŘEHLED SMĚN",
        emoji="📋",
        style=discord.ButtonStyle.primary,
        custom_id="vm:shift:management:overview",
        row=0
    )
    async def overview(self, i, b):
        await shift_management_overview(i)

    @discord.ui.button(
        label="UPRAVIT SMĚNU",
        emoji="⚙️",
        style=discord.ButtonStyle.secondary,
        custom_id="vm:shift:management:edit",
        row=1
    )
    async def edit_shift(self, i, b):
        await shift_management_edit(i)

    @discord.ui.button(
        label="SPRÁVA ZAMĚSTNANCŮ",
        emoji="👥",
        style=discord.ButtonStyle.secondary,
        custom_id="vm:shift:management:employees",
        row=1
    )
    async def employees(self, i, b):
        await shift_management_employees(i)


    @discord.ui.button(
        label="UZAVŘÍT PŘIHLAŠOVÁNÍ",
        emoji="🔒",
        style=discord.ButtonStyle.secondary,
        custom_id="vm:shift:management:lock",
        row=2
    )
    async def close_registration(self, i, b):
        await shift_management_registration(i)

    @discord.ui.button(
        label="ZRUŠIT SMĚNU",
        emoji="❌",
        style=discord.ButtonStyle.danger,
        custom_id="vm:shift:management:cancel",
        row=2
    )
    async def cancel_shift(self, i, b):
        await shift_management_cancel(i)


    @discord.ui.button(
        label="HISTORIE SMĚN",
        emoji="📁",
        style=discord.ButtonStyle.secondary,
        custom_id="vm:shift:management:history",
        row=3
    )
    async def history(self, i, b):
        await shift_management_history(i)


    @discord.ui.button(
        label="AKTUALIZOVAT PANEL",
        emoji="🔄",
        style=discord.ButtonStyle.secondary,
        custom_id="vm:shift:management:refresh",
        row=3
    )
    async def refresh_panel(self, i, b):

        if not shift_management_allowed(i):
            return await respond(
                i, "❌ Pouze majitel a spolumajitel."
            )

        await defer(i)

        await i.message.edit(
            embed=shift_management_embed(i.guild.id),
            view=ShiftManagementView()
        )

        await respond(
            i, "✅ Panel směn byl aktualizován."
        )



# ==========================================
# VANILLA | NASTAVENI PANELU SMEN
# ==========================================

@bot.tree.command(
    name="nastavit_smeny",
    description="Vytvoří nebo aktualizuje panel směn"
)
async def nastavit_smeny(i: discord.Interaction):

    if not shift_management_allowed(i):

        return await respond(
            i,
            "❌ Pouze majitel a spolumajitel."
        )

    await defer(i)

    ch = i.guild.get_channel(
        SHIFT_MANAGEMENT_CHANNEL
    )

    if not isinstance(ch, discord.TextChannel):

        return await respond(
            i,
            "❌ Kanál správy směn nebyl nalezen."
        )

    try:

        msg = await economy_find_panel(
            ch,
            "vm:shift:management:create"
        )

        em = shift_management_embed(i.guild.id)

        if msg:

            await msg.edit(
                embed=em,
                view=ShiftManagementView()
            )

        else:

            msg = await ch.send(
                embed=em,
                view=ShiftManagementView()
            )

        await respond(
            i,
            f"✅ Panel směn byl nastaven v {ch.mention}."
        )

    except discord.HTTPException:

        logging.exception(
            "Nastaveni panelu smen"
        )

        await respond(
            i,
            "❌ Panel směn se nepodařilo nastavit. "
            "Zkontroluj oprávnění bota."
        )



# ==========================================
# VANILLA | VYTVORENI SMENY
# ==========================================

class ShiftCreateModal(
    discord.ui.Modal,
    title="Vanilla | Vytvoření směny"
):

    shift_title = discord.ui.TextInput(
        label="Název směny",
        default="Vanilla Open",
        max_length=80
    )

    shift_date = discord.ui.TextInput(
        label="Datum směny",
        placeholder="DD.MM.RRRR",
        max_length=10
    )

    arrival = discord.ui.TextInput(
        label="Čas příchodu zaměstnanců",
        placeholder="18:00",
        max_length=5
    )

    opening = discord.ui.TextInput(
        label="Čas otevření podniku",
        placeholder="19:00",
        max_length=5
    )

    notes = discord.ui.TextInput(
        label="Poznámka pro zaměstnance",
        style=discord.TextStyle.paragraph,
        required=False,
        max_length=1000
    )

    async def on_submit(self, i):

        if not shift_management_allowed(i):
            return await respond(
                i,
                "❌ Nemáš oprávnění."
            )

        tz = ZoneInfo("Europe/Prague")

        try:

            day = self.shift_date.value.strip()

            arrival = datetime.strptime(
                f"{day} {self.arrival.value.strip()}",
                "%d.%m.%Y %H:%M"
            ).replace(tzinfo=tz)

            opening = datetime.strptime(
                f"{day} {self.opening.value.strip()}",
                "%d.%m.%Y %H:%M"
            ).replace(tzinfo=tz)

        except ValueError:

            return await respond(
                i,
                "❌ Neplatné datum nebo čas. "
                "Použij DD.MM.RRRR a HH:MM."
            )

        if arrival.timestamp() <= time.time():

            return await respond(
                i,
                "❌ Směna musí být v budoucnosti."
            )

        if opening < arrival:

            return await respond(
                i,
                "❌ Otevření nesmí být před příchodem."
            )

        title = self.shift_title.value.strip()

        if not title:

            return await respond(
                i,
                "❌ Zadej název směny."
            )

        data = {
            "title": title,
            "description": self.notes.value.strip(),
            "starts_at": int(arrival.timestamp()),
            "opening_at": int(opening.timestamp())
        }

        em = discord.Embed(
            title="📅 VANILLA | NOVÁ SMĚNA",
            description=f"**{title}**",
            color=COLOR
        )

        em.add_field(
            name="📅 Datum a příchod",
            value=f"<t:{data['starts_at']}:f>",
            inline=False
        )

        em.add_field(
            name="🚪 Otevření podniku",
            value=f"<t:{data['opening_at']}:t>",
            inline=False
        )

        em.add_field(
            name="📝 Poznámka",
            value=data["description"] or "Bez poznámky",
            inline=False
        )

        await i.response.send_message(
            embed=em,
            view=ShiftCapacityStartView(
                i.user.id,
                data
            ),
            ephemeral=True
        )



# ==========================================
# VANILLA | KAPACITA SMENY
# ==========================================

class ShiftCapacityStartView(SafeView):

    def __init__(self, u, data):

        super().__init__(timeout=300)

        self.u = u
        self.data = data

    @discord.ui.button(
        label="NASTAVIT KAPACITU",
        emoji="👥",
        style=discord.ButtonStyle.primary
    )
    async def capacity(self, i, b):

        if (
            i.user.id != self.u
            or not shift_management_allowed(i)
        ):
            return await respond(
                i,
                "❌ Nemáš oprávnění."
            )

        await i.response.send_modal(
            ShiftCapacityModal(
                self.u,
                self.data
            )
        )

    @discord.ui.button(
        label="ZRUŠIT",
        emoji="❌",
        style=discord.ButtonStyle.danger
    )
    async def cancel(self, i, b):

        if (
            i.user.id != self.u
            or not shift_management_allowed(i)
        ):
            return await respond(
                i,
                "❌ Nemáš oprávnění."
            )

        await i.response.edit_message(
            content="❌ Vytváření směny zrušeno.",
            embed=None,
            view=None
        )

        self.stop()


class ShiftCapacityModal(
    discord.ui.Modal,
    title="Vanilla | Kapacita směny"
):

    security = discord.ui.TextInput(
        label="Počet Security",
        default=str(SHIFT_DEFAULT_CAPACITY["Security"]),
        max_length=2
    )

    barman = discord.ui.TextInput(
        label="Počet barmanů",
        default=str(SHIFT_DEFAULT_CAPACITY["Barman"]),
        max_length=2
    )

    dancer = discord.ui.TextInput(
        label="Počet tanečnic",
        default=str(SHIFT_DEFAULT_CAPACITY["Tanečnice"]),
        max_length=2
    )

    dj = discord.ui.TextInput(
        label="Počet DJ",
        default=str(SHIFT_DEFAULT_CAPACITY["DJ"]),
        max_length=2
    )

    def __init__(self, u, data):

        super().__init__()

        self.u = u
        self.data = data

    async def on_submit(self, i):

        if (
            i.user.id != self.u
            or not shift_management_allowed(i)
        ):
            return await respond(
                i,
                "❌ Nemáš oprávnění."
            )

        try:

            capacities = {
                "security_capacity": int(
                    self.security.value.strip()
                ),
                "barman_capacity": int(
                    self.barman.value.strip()
                ),
                "dancer_capacity": int(
                    self.dancer.value.strip()
                ),
                "dj_capacity": int(
                    self.dj.value.strip()
                )
            }

            if any(
                n < 0 or n > 50
                for n in capacities.values()
            ):
                raise ValueError()

            if sum(capacities.values()) == 0:
                raise ValueError()

        except ValueError:

            return await respond(
                i,
                "❌ Kapacita musí být číslo od 0 do 50. "
                "Alespoň jedna pozice musí být obsazena."
            )

        if self.data["starts_at"] <= time.time():

            return await respond(
                i,
                "❌ Čas příchodu již uplynul."
            )

        data = {
            **self.data,
            **capacities
        }

        em = discord.Embed(
            title="📅 VANILLA | POTVRZENÍ SMĚNY",
            description=f"**{data['title']}**",
            color=COLOR
        )

        em.add_field(
            name="📅 Datum a příchod",
            value=f"<t:{data['starts_at']}:f>",
            inline=False
        )

        em.add_field(
            name="🚪 Otevření podniku",
            value=f"<t:{data['opening_at']}:t>",
            inline=False
        )

        em.add_field(
            name="🛡️ Security",
            value=str(data["security_capacity"])
        )

        em.add_field(
            name="🍸 Barmani",
            value=str(data["barman_capacity"])
        )

        em.add_field(
            name="💃 Tanečnice",
            value=str(data["dancer_capacity"])
        )

        em.add_field(
            name="🎧 DJ",
            value=str(data["dj_capacity"])
        )

        em.add_field(
            name="👥 Celková kapacita",
            value=str(sum(capacities.values()))
        )

        em.add_field(
            name="📝 Poznámka",
            value=data["description"] or "Bez poznámky",
            inline=False
        )

        em.set_footer(
            text="Vanilla Unicorn | Shift Manager"
        )

        await i.response.send_message(
            embed=em,
            view=ShiftCreateConfirmView(
                self.u,
                data
            ),
            ephemeral=True
        )



# ==========================================
# VANILLA | POTVRZENI VYTVORENI SMENY
# ==========================================

class ShiftCreateConfirmView(SafeView):

    def __init__(self, u, data):

        super().__init__(timeout=300)

        self.u = u
        self.data = data
        self.finished = False

    @discord.ui.button(
        label="VYTVOŘIT SMĚNU",
        emoji="✅",
        style=discord.ButtonStyle.success
    )
    async def confirm(self, i, b):

        if (
            i.user.id != self.u
            or not shift_management_allowed(i)
        ):
            return await respond(
                i,
                "❌ Nemáš oprávnění."
            )

        if self.finished:

            return await respond(
                i,
                "⚠️ Tento formulář již byl vyřízen."
            )

        self.finished = True

        await defer(i)

        now = int(time.time())

        if self.data["starts_at"] <= now:

            self.stop()

            return await respond(
                i,
                "❌ Čas příchodu již uplynul."
            )

        data = self.data

        try:

            with db:

                shift_id = db.execute(
                    """
                    INSERT INTO planned_shifts
                    (
                        g,
                        title,
                        description,
                        starts_at,
                        opening_at,
                        created_by,
                        created_at,
                        status,
                        security_capacity,
                        barman_capacity,
                        dancer_capacity,
                        dj_capacity
                    )
                    VALUES(
                        ?,?,?,?,?,?,?,
                        'open',?,?,?,?
                    )
                    """,
                    (
                        i.guild.id,
                        data["title"],
                        data["description"],
                        data["starts_at"],
                        data["opening_at"],
                        i.user.id,
                        now,
                        data["security_capacity"],
                        data["barman_capacity"],
                        data["dancer_capacity"],
                        data["dj_capacity"]
                    )
                ).lastrowid

                shift_add_history(
                    i.guild.id,
                    shift_id,
                    "created",
                    "Směna byla vytvořena.",
                    created_by=i.user.id
                )

        except Exception:

            self.finished = False

            logging.exception(
                "Vytvoreni planovane smeny"
            )

            return await respond(
                i,
                "❌ Směnu se nepodařilo uložit."
            )

        self.stop()

        em = discord.Embed(
            title="✅ VANILLA | SMĚNA VYTVOŘENA",
            description=(
                f"**{data['title']}**\n\n"
                "Směna byla úspěšně uložena "
                "do databáze."
            ),
            color=0x2ECC71
        )

        em.add_field(
            name="🆔 ID směny",
            value=f"#{shift_id}"
        )

        em.add_field(
            name="📅 Příchod zaměstnanců",
            value=f"<t:{data['starts_at']}:f>",
            inline=False
        )

        em.add_field(
            name="🚪 Otevření podniku",
            value=f"<t:{data['opening_at']}:t>",
            inline=False
        )

        em.add_field(
            name="👑 Vytvořil",
            value=i.user.mention
        )

        em.set_footer(
            text="Vanilla Unicorn | Shift Manager"
        )

        try:

            await i.message.edit(
                embed=em,
                view=None
            )

        except discord.HTTPException:

            logging.exception(
                "Aktualizace potvrzeni smeny"
            )


        try:

            published = await shift_publish(
                i.guild,
                shift_id
            )

        except Exception:

            published = False

            logging.exception(
                "Automaticke zverejneni smeny"
            )

        if published:

            await respond(
                i,
                f"✅ Směna #{shift_id} byla vytvořena "
                "a úspěšně zveřejněna ve všech kanálech."
            )

        else:

            await respond(
                i,
                f"⚠️ Směna #{shift_id} byla uložena, "
                "ale některé panely se nepodařilo zveřejnit. "
                "Zkontroluj Railway logy."
            )


    @discord.ui.button(
        label="ZRUŠIT",
        emoji="❌",
        style=discord.ButtonStyle.danger
    )
    async def cancel(self, i, b):

        if (
            i.user.id != self.u
            or not shift_management_allowed(i)
        ):
            return await respond(
                i,
                "❌ Nemáš oprávnění."
            )

        if self.finished:

            return await respond(
                i,
                "⚠️ Formulář již byl vyřízen."
            )

        self.finished = True
        self.stop()

        await i.response.edit_message(
            content="❌ Vytváření směny zrušeno.",
            embed=None,
            view=None
        )



# ==========================================
# VANILLA | REGISTRACE NA SMENY
# ==========================================

async def shift_register(i, shift_id, group):

    await defer(i)

    if (
        i.guild is None
        or i.guild.id != SERVER_ID
        or not isinstance(i.user, discord.Member)
    ):
        return await respond(
            i,
            "❌ Nemáš oprávnění."
        )

    g = i.guild.id
    u = i.user.id

    async with planned_shift_lock(g, shift_id):

        shift = planned_shift(g, shift_id)

        if not shift or shift["status"] != "open":

            return await respond(
                i,
                "❌ Tato směna již není dostupná."
            )

        if shift["registration_closed"]:

            return await respond(
                i,
                "🔒 Přihlašování bylo uzavřeno."
            )

        now = int(time.time())

        if now >= shift["starts_at"]:

            return await respond(
                i,
                "❌ Čas příchodu již nastal."
            )

        if group not in shift_employee_groups(i.user):

            return await respond(
                i,
                "❌ Nemáš odpovídající pracovní roli."
            )

        if shift_has_absence(u, shift["starts_at"]):

            return await respond(
                i,
                "❌ Na tento den máš schválenou omluvenku."
            )

        existing = shift_employee_registration(
            g,
            shift_id,
            u
        )

        if existing and existing["status"] in (
            "registered",
            "confirmed",
            "reserve"
        ):

            return await respond(
                i,
                "⚠️ Na tuto směnu již jsi přihlášen."
            )

        capacity = shift_capacity(shift, group)

        if capacity <= 0:

            return await respond(
                i,
                "❌ Tato pozice není pro směnu otevřena."
            )

        occupied = one(
            """
            SELECT COUNT(*) AS n
            FROM shift_registrations
            WHERE g=? AND shift_id=?
            AND position=?
            AND status IN ('registered','confirmed')
            """,
            (g, shift_id, group)
        )["n"]

        status = (
            "registered"
            if occupied < capacity
            else "reserve"
        )

        e = employee(g, u)

        if not e:

            return await respond(
                i,
                "❌ Nemáš zaměstnaneckou složku."
            )

        try:

            with db:

                db.execute(
                    """
                    INSERT INTO shift_registrations
                    (
                        shift_id,g,u,name,
                        position,status,registered_at
                    )
                    VALUES(?,?,?,?,?,?,?)
                    ON CONFLICT(shift_id,u)
                    DO UPDATE SET
                        name=excluded.name,
                        position=excluded.position,
                        status=excluded.status,
                        registered_at=excluded.registered_at,
                        confirmed_at=NULL,
                        confirmation_deadline=NULL,
                        confirmation_message=NULL,
                        confirmation_channel=NULL,
                        confirmation_result=NULL,
                        cancelled_at=NULL,
                        promoted_at=NULL,
                        promotion_message=NULL,
                        promotion_channel=NULL,

                        attendance_status=NULL,
                        attendance_seconds=0
                    """,
                    (
                        shift_id,
                        g,
                        u,
                        e["name"],
                        group,
                        status,
                        now
                    )
                )

                shift_add_history(
                    g,
                    shift_id,
                    status,
                    f"Registrace na pozici {group}",
                    u=u,
                    created_by=u
                )

        except Exception:

            logging.exception(
                "Registrace na planovanou smenu"
            )

            return await respond(
                i,
                "❌ Registraci se nepodařilo uložit."
            )

        if status == "reserve":

            reserves = [
                r for r in shift_registrations(g, shift_id)
                if r["position"] == group
                and r["status"] == "reserve"
            ]

            number = next(
                n for n, r in enumerate(reserves, 1)
                if r["u"] == u
            )

            message = (
                "🟠 **PŘIHLÁŠEN JAKO NÁHRADNÍK**\n\n"
                f"📅 Směna: {shift['title']}\n"
                f"💼 Pozice: {group}\n"
                f"📋 Pořadí náhradníka: #{number}\n"
                f"🕒 Příchod: <t:{shift['starts_at']}:f>"
            )

        else:

            message = (
                "✅ **ÚSPĚŠNĚ PŘIHLÁŠEN NA SMĚNU**\n\n"
                f"📅 Směna: {shift['title']}\n"
                f"💼 Pozice: {group}\n"
                f"🕒 Příchod: <t:{shift['starts_at']}:f>\n"
                f"🚪 Otevření: <t:{shift['opening_at']}:t>"
            )

    await respond(i, message)

    try:
        await shift_publish(i.guild, shift_id)

    except Exception:
        logging.exception(
            "Aktualizace rozpisu po prihlaseni"
        )



# ==========================================
# VANILLA | ODHLASENI ZE SMENY
# ==========================================

async def shift_unregister(i, shift_id):

    await defer(i)

    if (
        i.guild is None
        or i.guild.id != SERVER_ID
        or not isinstance(i.user, discord.Member)
    ):
        return await respond(
            i,
            "❌ Nemáš oprávnění."
        )

    g = i.guild.id
    u = i.user.id

    async with planned_shift_lock(g, shift_id):

        shift = planned_shift(g, shift_id)

        if not shift or shift["status"] != "open":

            return await respond(
                i,
                "❌ Tato směna již není dostupná."
            )

        now = int(time.time())

        if now >= shift["starts_at"]:

            return await respond(
                i,
                "❌ Směna již začala. Kontaktuj vedení."
            )

        registration = shift_employee_registration(
            g,
            shift_id,
            u
        )

        if not registration or registration["status"] not in (
            "registered",
            "confirmed",
            "reserve"
        ):

            return await respond(
                i,
                "⚠️ Na tuto směnu nejsi přihlášen."
            )

        previous_status = registration["status"]
        group = registration["position"]

        try:

            with db:

                db.execute(
                    """
                    UPDATE shift_registrations
                    SET status='cancelled',
                        cancelled_at=?,
                        confirmation_deadline=NULL,
                        confirmation_result='withdrawn'
                    WHERE g=? AND shift_id=? AND u=?
                    """,
                    (
                        now,
                        g,
                        shift_id,
                        u
                    )
                )

                shift_add_history(
                    g,
                    shift_id,
                    "cancelled",
                    (
                        f"Odhlášení z pozice {group}. "
                        f"Původní stav: {previous_status}"
                    ),
                    u=u,
                    created_by=u
                )

                promoted = shift_promote_reserves(
                    i.guild,
                    shift_id,
                    group
                )


        except Exception:

            logging.exception(
                "Odhlaseni z planovane smeny"
            )

            return await respond(
                i,
                "❌ Odhlášení se nepodařilo uložit."
            )

        message = (
            "✅ **ÚSPĚŠNĚ ODHLÁŠENO ZE SMĚNY**\n\n"
            f"📅 Směna: {shift['title']}\n"
            f"💼 Pozice: {group}\n"
            f"🕒 Příchod: <t:{shift['starts_at']}:f>\n\n"
            "Tvoje registrace byla zrušena."
        )


    await respond(i, message)

    if promoted:
        await shift_notify_promoted(
            i.guild,
            shift_id,
            promoted
        )

    try:
        await shift_publish(i.guild, shift_id)

    except Exception:
        logging.exception(
            "Aktualizace rozpisu po odhlaseni"
        )




# ==========================================
# VANILLA | MOJE REGISTRACE NA SMENU
# ==========================================

async def shift_my_registration(i, shift_id):

    await defer(i)

    if (
        i.guild is None
        or i.guild.id != SERVER_ID
        or not isinstance(i.user, discord.Member)
    ):
        return await respond(
            i,
            "❌ Nemáš oprávnění."
        )

    g = i.guild.id
    u = i.user.id

    shift = planned_shift(g, shift_id)

    if not shift:
        return await respond(
            i,
            "❌ Směna nebyla nalezena."
        )

    registration = shift_employee_registration(
        g,
        shift_id,
        u
    )

    if not registration:
        return await respond(
            i,
            "⚠️ Na tuto směnu nejsi přihlášen."
        )

    status = registration["status"]

    labels = {
        "registered": "🟢 Přihlášen",
        "confirmed": "✅ Účast potvrzena",
        "reserve": "🟠 Náhradník",
        "cancelled": "🔴 Odhlášen",
        "declined": "❌ Účast odmítnuta",
        "expired": "⏰ Účast nepotvrzena"
    }

    em = discord.Embed(
        title="📋 VANILLA | MOJE REGISTRACE",
        color=COLOR
    )

    em.add_field(
        name="👤 Zaměstnanec",
        value=registration["name"],
        inline=False
    )

    em.add_field(
        name="📅 Směna",
        value=shift["title"],
        inline=False
    )

    em.add_field(
        name="💼 Pozice",
        value=registration["position"]
    )

    em.add_field(
        name="📌 Stav registrace",
        value=labels.get(status, status)
    )

    em.add_field(
        name="🕒 Plánovaný příchod",
        value=f"<t:{shift['starts_at']}:f>",
        inline=False
    )

    if shift["opening_at"]:

        em.add_field(
            name="🚪 Otevření podniku",
            value=f"<t:{shift['opening_at']}:f>",
            inline=False
        )

    if status == "reserve":

        reserves = [
            r for r in shift_registrations(g, shift_id)
            if r["position"] == registration["position"]
            and r["status"] == "reserve"
        ]

        number = next(
            (
                n for n, r in enumerate(reserves, 1)
                if r["u"] == u
            ),
            None
        )

        if number is not None:

            em.add_field(
                name="📋 Pořadí náhradníka",
                value=f"#{number}",
                inline=False
            )

    if registration["confirmed_at"]:

        em.add_field(
            name="✅ Potvrzeno",
            value=(
                f"<t:{registration['confirmed_at']}:f>"
            ),
            inline=False
        )

    if (
        status == "registered"
        and registration["confirmation_deadline"]
    ):

        em.add_field(
            name="⏰ Potvrď účast do",
            value=(
                f"<t:{registration['confirmation_deadline']}:R>"
            ),
            inline=False
        )

    if shift["status"] != "open":

        em.add_field(
            name="🔒 Stav směny",
            value="Směna již není aktivní.",
            inline=False
        )

    em.set_footer(
        text=f"Vanilla Unicorn | Směna #{shift_id}"
    )

    await i.followup.send(
        embed=em,
        ephemeral=True
    )



# ==========================================
# VANILLA | SHIFT REGISTRATION VIEW
# ==========================================


class ShiftRegistrationView(SafeView):

    def __init__(self, shift_id):

        super().__init__(timeout=None)

        self.shift_id = int(shift_id)

        positions = [
            ("SECURITY", "Security", "🛡️"),
            ("BARMAN", "Barman", "🍸"),
            ("TANEČNICE", "Tanečnice", "💃"),
            ("DJ", "DJ", "🎧")
        ]

        for index, (label, group, emoji) in enumerate(positions):

            button = discord.ui.Button(
                label=label,
                emoji=emoji,
                style=discord.ButtonStyle.success,
                custom_id=(
                    f"vm:shift:{self.shift_id}:join:{group}"
                ),
                row=index // 2
            )

            async def join_callback(i, group=group):

                await shift_register(
                    i,
                    self.shift_id,
                    group
                )

            button.callback = join_callback

            self.add_item(button)

        leave_button = discord.ui.Button(
            label="ODHLÁSIT SE ZE SMĚNY",
            emoji="❌",
            style=discord.ButtonStyle.danger,
            custom_id=f"vm:shift:{self.shift_id}:leave",
            row=2
        )

        leave_button.callback = self.leave

        self.add_item(leave_button)

        info_button = discord.ui.Button(
            label="MOJE REGISTRACE",
            emoji="📋",
            style=discord.ButtonStyle.secondary,
            custom_id=f"vm:shift:{self.shift_id}:info",
            row=3
        )

        info_button.callback = self.info

        self.add_item(info_button)

        roster_button = discord.ui.Button(
            label="KDO BUDE NA SMĚNĚ",
            emoji="👥",
            style=discord.ButtonStyle.primary,
            custom_id=f"vm:shift:{self.shift_id}:roster",
            row=4
        )

        roster_button.callback = self.roster

        self.add_item(roster_button)

    async def leave(self, i):

        await shift_unregister(
            i,
            self.shift_id
        )

    async def info(self, i):

        await shift_my_registration(
            i,
            self.shift_id
        )

    async def roster(self, i):

        await defer(i)

        if (
            not i.guild
            or i.guild.id != SERVER_ID
            or not isinstance(i.user, discord.Member)
        ):
            return await respond(
                i, "❌ Bez oprávnění."
            )

        if not (
            owner(i.user)
            or (
                employee(i.guild.id, i.user.id)
                and absence_employee(i.user)
            )
        ):
            return await respond(
                i, "❌ Pouze zaměstnanci Vanilla."
            )

        em = shift_roster_embed(
            i.guild.id,
            self.shift_id
        )

        if not em:
            return await respond(
                i, "❌ Směna nebyla nalezena."
            )

        em.title = "👥 VANILLA | TVOJI KOLEGOVÉ"

        await i.followup.send(
            embed=em,
            ephemeral=True,
            allowed_mentions=discord.AllowedMentions.none()
        )






# ==========================================
# VANILLA | SHIFT CAPACITY
# ==========================================

def shift_occupancy(g, shift_id):

    shift = planned_shift(g, shift_id)

    if not shift:
        return None

    registrations = shift_registrations(
        g,
        shift_id
    )

    result = {}

    for group in SHIFT_CAPACITY_COLUMNS:

        capacity = shift_capacity(
            shift,
            group
        )

        occupied = sum(
            1 for r in registrations
            if r["position"] == group
            and r["status"] in (
                "registered",
                "confirmed"
            )
        )

        confirmed = sum(
            1 for r in registrations
            if r["position"] == group
            and r["status"] == "confirmed"
        )

        reserves = sum(
            1 for r in registrations
            if r["position"] == group
            and r["status"] == "reserve"
        )

        result[group] = {
            "capacity": capacity,
            "occupied": occupied,
            "confirmed": confirmed,
            "reserves": reserves,
            "available": max(
                0,
                capacity - occupied
            ),
            "full": occupied >= capacity
        }

    return result


def shift_capacity_bar(occupied, capacity):

    if capacity <= 0:
        return "⬛" * 10

    filled = min(
        10,
        max(0, occupied * 10 // capacity)
    )

    return (
        "🟩" * filled
        + "⬛" * (10 - filled)
    )



# ==========================================
# VANILLA | SHIFT CAPACITY DISPLAY
# ==========================================

def shift_capacity_display(g, shift_id):

    occupancy = shift_occupancy(g, shift_id)

    if occupancy is None:
        return "Směna nebyla nalezena."

    lines = []
    total_occupied = 0
    total_capacity = 0
    total_reserves = 0

    for group, data in occupancy.items():

        emoji = SHIFT_ROLE_EMOJIS[group]

        occupied = data["occupied"]
        capacity = data["capacity"]
        reserves = data["reserves"]

        total_occupied += occupied
        total_capacity += capacity
        total_reserves += reserves

        bar = shift_capacity_bar(
            occupied,
            capacity
        )

        status = (
            "🔴 PLNĚ OBSAZENO"
            if data["full"]
            else f"🟢 Volná místa: {data['available']}"
        )

        lines.append(
            f"**{emoji} {group} — {occupied}/{capacity}**\n"
            f"{bar}\n"
            f"{status}\n"
            f"⏳ Náhradníci: {reserves}\n"
            f"✅ Potvrzeno: {data['confirmed']}"
        )

    percent = (
        total_occupied * 100 // total_capacity
        if total_capacity > 0
        else 0
    )

    lines.append(
        "**📊 CELKOVÁ OBSAZENOST**\n"
        f"👥 Zaměstnanci: {total_occupied}/{total_capacity}\n"
        f"📈 Obsazenost: {percent} %\n"
        f"⏳ Náhradníci: {total_reserves}"
    )

    return "\n\n".join(lines)



# ==========================================
# VANILLA | AUTOMATIC RESERVE PROMOTION
# ==========================================

def shift_promote_reserves(guild, shift_id, group):

    g = guild.id
    shift = planned_shift(g, shift_id)
    now = int(time.time())

    if (
        not shift
        or shift["status"] != "open"
        or now >= shift["starts_at"]
        or group not in SHIFT_CAPACITY_COLUMNS
    ):
        return []

    occupancy = shift_occupancy(g, shift_id)
    available = occupancy[group]["available"]

    if available <= 0:
        return []

    reserves = db.execute(
        """
        SELECT * FROM shift_registrations
        WHERE g=? AND shift_id=?
        AND position=? AND status='reserve'
        ORDER BY registered_at ASC, id ASC
        """,
        (g, shift_id, group)
    ).fetchall()

    promoted = []

    for registration in reserves:

        if available <= 0:
            break

        u = registration["u"]
        member = guild.get_member(u)

        if not member:
            continue

        if group not in shift_employee_groups(member):
            continue

        if shift_has_absence(u, shift["starts_at"]):
            continue

        result = db.execute(
            """
            UPDATE shift_registrations
            SET status='registered',
                promoted_at=?,
                confirmed_at=NULL,
                confirmation_deadline=NULL,
                confirmation_result=NULL,
                cancelled_at=NULL
            WHERE id=? AND status='reserve'
            """,
            (now, registration["id"])
        )

        if result.rowcount != 1:
            continue

        shift_add_history(
            g,
            shift_id,
            "promoted",
            f"Automatické povolání náhradníka: {group}",
            u=u
        )

        promoted.append(u)
        available -= 1

    return promoted



# ==========================================
# VANILLA | UPOZORNENI NAHRADNIKA
# ==========================================

async def shift_notify_promoted(guild, shift_id, promoted):

    g = guild.id

    for u in promoted:

        async with planned_shift_lock(g, shift_id):

            shift = planned_shift(g, shift_id)
            registration = shift_employee_registration(
                g, shift_id, u
            )

            if (
                not shift
                or shift["status"] != "open"
                or not registration
                or registration["status"] != "registered"
                or registration["promotion_message"]

            ):
                continue

            e = employee(g, u)

            if not e:
                continue

            ch = guild.get_channel(e["channel"] or 0)

            if not ch:
                continue

            em = discord.Embed(
                title="🎉 VANILLA | POVOLÁNÍ NA SMĚNU",
                description=(
                    "Uvolnilo se místo a byl/a jsi "
                    "automaticky přesunut/a mezi "
                    "hlavní účastníky směny."
                ),
                color=0x9B59B6
            )

            em.add_field(
                name="📅 Směna",
                value=shift["title"],
                inline=False
            )

            em.add_field(
                name="💼 Pozice",
                value=registration["position"]
            )

            em.add_field(
                name="🕒 Příchod",
                value=f"<t:{shift['starts_at']}:f>"
            )

            em.add_field(
                name="📌 Stav",
                value="🟢 Přihlášen/a",
                inline=False
            )

            em.set_footer(
                text="Vanilla Unicorn | Shift Manager"
            )

            try:

                msg = await ch.send(
                    content=f"<@{u}>",
                    embed=em,
                    allowed_mentions=discord.AllowedMentions(
                        users=[discord.Object(id=u)],
                        roles=False,
                        everyone=False
                    )
                )

                with db:
                    db.execute(
                        """
                        UPDATE shift_registrations

                        SET promotion_message=?,
                            promotion_channel=?

                        WHERE g=? AND shift_id=? AND u=?
                        """,
                        (msg.id, ch.id, g, shift_id, u)
                    )

                    db.execute(
                        """
                        INSERT OR IGNORE INTO shift_temporary_messages
                        (g, shift_id, u, channel_id, message_id, kind, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            g,
                            shift_id,
                            u,
                            ch.id,
                            msg.id,
                            "promotion",
                            int(time.time())
                        )
                    )


            except Exception:

                logging.exception(
                    "Upozorneni povolaneho nahradnika"
                )



# ==========================================
# VANILLA | KOMPAKTNI ROZPIS SMENY
# ==========================================

def shift_roster_embed(g, shift_id):

    shift = planned_shift(g, shift_id)

    if not shift:
        return None

    registrations = shift_registrations(
        g, shift_id
    )

    occupancy = shift_occupancy(
        g, shift_id
    )

    opening = (
        shift["opening_at"]
        or shift["starts_at"]
    )

    closed = (
        shift["registration_closed"]
        or shift["status"] != "open"
        or int(time.time()) >= shift["starts_at"]
    )

    state = (
        "🔴 Registrace uzavřena"
        if closed
        else "🟢 Registrace otevřena"
    )

    em = discord.Embed(
        title="🦄 VANILLA | ROZPIS SMĚNY",
        description=(
            f"**🎉 {shift['title']}**\n"
            f"📅 <t:{shift['starts_at']}:D>\n"
            f"🕒 Příchod: <t:{shift['starts_at']}:t>"
            f" | Otevření: <t:{opening}:t>\n"
            f"{state}"
        ),
        color=COLOR
    )

    total_occupied = 0
    total_capacity = 0
    total_confirmed = 0
    total_reserves = 0

    def member_list(rows):

        names = ", ".join(
            f"<@{r['u']}>"
            for r in rows[:10]
        )

        if len(rows) > 10:
            names += f" + dalších {len(rows) - 10}"

        return names

    for group, data in occupancy.items():

        occupied = data["occupied"]
        capacity = data["capacity"]

        total_occupied += occupied
        total_capacity += capacity
        total_confirmed += data["confirmed"]
        total_reserves += data["reserves"]

        confirmed = [
            r for r in registrations
            if r["position"] == group
            and r["status"] == "confirmed"
        ]

        registered = [
            r for r in registrations
            if r["position"] == group
            and r["status"] == "registered"
        ]

        reserves = [
            r for r in registrations
            if r["position"] == group
            and r["status"] == "reserve"
        ]

        lines = [
            shift_capacity_bar(
                occupied, capacity
            )
        ]

        if confirmed:
            lines.append(
                "✅ " + member_list(confirmed)
            )

        if registered:
            lines.append(
                "🟡 " + member_list(registered)
            )

        if not confirmed and not registered:
            lines.append("Nikdo přihlášen")

        if capacity == 0:
            lines.append("⚫ Pozice není otevřena")

        elif data["full"]:
            lines.append("🔴 Plně obsazeno")

        else:
            lines.append(
                f"🟢 Volná místa: {data['available']}"
            )

        if reserves:
            lines.append(
                "⏳ Náhradníci: "
                + member_list(reserves)
            )

        em.add_field(
            name=(
                f"{SHIFT_ROLE_EMOJIS[group]} "
                f"{group.upper()} [{occupied}/{capacity}]"
            ),
            value="\n".join(lines),
            inline=False
        )

    percent = (
        total_occupied * 100 // total_capacity
        if total_capacity > 0
        else 0
    )

    em.add_field(
        name="📊 CELKOVÁ OBSAZENOST",
        value=(
            f"👥 Přihlášeno: {total_occupied}/{total_capacity}\n"
            f"✅ Potvrzeno: {total_confirmed}\n"
            f"⏳ Náhradníci: {total_reserves}\n"
            f"{shift_capacity_bar(total_occupied, total_capacity)}\n"
            f"**{percent} % obsazeno**"
        ),
        inline=False
    )

    em.set_footer(
        text=(
            f"Vanilla Unicorn | Směna #{shift_id}"
            " | Automatický rozpis"
        )
    )

    return em



# ==========================================
# VANILLA | SHIFT PUBLIC PANELS
# ==========================================

async def shift_publish(guild, shift_id):

    async with planned_shift_lock(guild.id, shift_id):

        shift = planned_shift(guild.id, shift_id)

        if not shift or shift["status"] != "open":
            return False

        opening = (
            shift["opening_at"]
            or shift["starts_at"]
        )

        announcement = discord.Embed(
            title="📢 VANILLA | NOVÁ SMĚNA",
            description=(
                f"**🎉 {shift['title']}**\n\n"
                f"📅 Datum: <t:{shift['starts_at']}:D>\n"
                f"🕒 Příchod: <t:{shift['starts_at']}:t>\n"
                f"🚪 Otevření: <t:{opening}:t>\n\n"
                f"Registrace: <#{SHIFT_REGISTRATION_CHANNEL}>\n"
                f"Rozpis: <#{SHIFT_ROSTER_CHANNEL}>"
            ),
            color=COLOR
        )

        announcement.add_field(
            name="📝 Informace",
            value=(shift["description"] or "Bez poznámky")[:1024],
            inline=False
        )

        announcement.set_footer(
            text=f"Vanilla Unicorn | Směna #{shift_id}"
        )

        registration = shift_roster_embed(
            guild.id, shift_id
        )

        registration.title = (
            "🦄 VANILLA | PŘIHLÁŠENÍ NA SMĚNU"
        )

        roster = shift_roster_embed(
            guild.id, shift_id
        )

        team = role(guild, "Vanilla Tým")

        panels = [
            (
                SHIFT_ANNOUNCEMENT_CHANNEL,
                "announcement_message",
                announcement,
                None,
                team.mention if team else None
            ),
            (
                SHIFT_REGISTRATION_CHANNEL,
                "registration_message",
                registration,
                ShiftRegistrationView(shift_id),
                None
            ),
            (
                SHIFT_ROSTER_CHANNEL,
                "roster_message",
                roster,
                None,
                None
            )
        ]

        success = True

        for channel_id, column, em, view, content in panels:

            try:

                ch = guild.get_channel(channel_id)

                if ch is None:
                    ch = await guild.fetch_channel(channel_id)

                if not isinstance(ch, discord.TextChannel):
                    success = False
                    continue

                msg = None

                if shift[column]:

                    try:

                        msg = await ch.fetch_message(
                            shift[column]
                        )

                    except discord.NotFound:
                        msg = None

                if msg is not None:

                    if msg.author.id != guild.me.id:
                        success = False
                        continue


                    current_embed = (
                        msg.embeds[0].to_dict()
                        if msg.embeds else None
                    )

                    expected_embed = em.to_dict()

                    current_buttons = [
                        (
                            item.custom_id,
                            item.label,
                            item.style,
                            item.disabled
                        )
                        for row in msg.components
                        for item in row.children
                    ]

                    expected_buttons = [
                        (
                            item.custom_id,
                            item.label,
                            item.style,
                            item.disabled
                        )
                        for item in view.children
                    ] if view else []

                    if (
                        current_embed != expected_embed
                        or current_buttons != expected_buttons
                    ):

                        await msg.edit(
                            embed=em,
                            view=view,
                            allowed_mentions=(
                                discord.AllowedMentions.none()
                            )
                        )


                else:

                    msg = await ch.send(
                        content=content,
                        embed=em,
                        view=view,
                        allowed_mentions=discord.AllowedMentions(
                            roles=[team] if content and team else False,
                            users=False,
                            everyone=False,
                            replied_user=False
                        )
                    )

                    write(
                        f"UPDATE planned_shifts SET {column}=? "
                        "WHERE g=? AND id=?",
                        (msg.id, guild.id, shift_id)
                    )

            except Exception:

                success = False

                logging.exception(
                    "Zverejneni smeny %s v kanalu %s",
                    shift_id,
                    channel_id
                )

        return success



# ==========================================
# VANILLA | AUTOMATICKA AKTUALIZACE SMEN
# ==========================================

@tasks.loop(seconds=60)
async def kontrola_planovanych_smen():

    guild = bot.get_guild(SERVER_ID)

    if guild is None:
        return

    shifts = db.execute(
        """
        SELECT id FROM planned_shifts
        WHERE g=? AND status='open'
        ORDER BY starts_at
        """,
        (guild.id,)
    ).fetchall()

    for shift in shifts:

        try:



            await shift_check_absences(
                guild,
                shift["id"]
            )


            await shift_expire_confirmations(
                guild,
                shift["id"]
            )

            await shift_send_confirmations(
                guild,
                shift["id"]
            )

            await shift_publish(
                guild,
                shift["id"]
            )



        except Exception:


            logging.exception(
                "Automaticka aktualizace smeny %s",
                shift["id"]
            )


    try:

        await shift_cleanup_temporary_messages(guild)

    except Exception:

        logging.exception(
            "Automaticky uklid docasnych zprav smen"
        )




    try:

        await shift_process_archives(guild)

    except Exception:

        logging.exception(
            "Automaticka archivace smen"
        )




@kontrola_planovanych_smen.before_loop
async def pred_kontrolou_planovanych_smen():

    await bot.wait_until_ready()


@bot.listen("on_ready")
async def spustit_planovane_smeny():

    if not kontrola_planovanych_smen.is_running():

        kontrola_planovanych_smen.start()

        logging.info(
            "Vanilla Shift Manager | Automaticka aktualizace aktivni."
        )



# ==========================================
# VANILLA | POTVRZENI UCASTI
# ==========================================

def shift_confirmation_embed(shift, registration, deadline):

    opening = shift["opening_at"] or shift["starts_at"]

    em = discord.Embed(
        title="🦄 VANILLA | POTVRZENÍ ÚČASTI",
        description=(
            "**Počítáš s dnešní směnou?**\n\n"
            "Potvrď prosím svoji účast pomocí "
            "tlačítek níže."
        ),
        color=COLOR
    )

    em.add_field(
        name="🎉 Směna",
        value=shift["title"],
        inline=False
    )

    em.add_field(
        name="💼 Pozice",
        value=registration["position"],
        inline=True
    )

    em.add_field(
        name="📅 Datum",
        value=f"<t:{shift['starts_at']}:D>",
        inline=True
    )

    em.add_field(
        name="🕒 Příchod",
        value=f"<t:{shift['starts_at']}:t>",
        inline=True
    )

    em.add_field(
        name="🚪 Otevření",
        value=f"<t:{opening}:t>",
        inline=True
    )

    em.add_field(
        name="⏳ Čas na potvrzení",
        value=(
            f"Do <t:{deadline}:t>\n"
            f"Zbývá: <t:{deadline}:R>"
        ),
        inline=False
    )

    em.add_field(
        name="⚠️ DŮLEŽITÉ",
        value=(
            "Pokud účast nepotvrdíš včas, "
            "tvoje místo bude uvolněno "
            "pro náhradníka."
        ),
        inline=False
    )

    em.set_footer(
        text="Vanilla Unicorn | Shift Manager"
    )

    return em


class ShiftConfirmationView(SafeView):

    def __init__(self, shift_id, user_id):

        super().__init__(timeout=None)

        self.shift_id = int(shift_id)
        self.user_id = int(user_id)

        yes = discord.ui.Button(
            label="ANO, DORAZÍM",
            emoji="✅",
            style=discord.ButtonStyle.success,
            custom_id=(
                f"vm:shift:{self.shift_id}:"
                f"confirm:{self.user_id}:yes"
            )
        )

        no = discord.ui.Button(
            label="NE, NEDORAZÍM",
            emoji="❌",
            style=discord.ButtonStyle.danger,
            custom_id=(
                f"vm:shift:{self.shift_id}:"
                f"confirm:{self.user_id}:no"
            )
        )

        async def yes_callback(i):

            await shift_confirmation_answer(
                i,
                self.shift_id,
                self.user_id,
                True
            )

        async def no_callback(i):

            await shift_confirmation_answer(
                i,
                self.shift_id,
                self.user_id,
                False
            )

        yes.callback = yes_callback
        no.callback = no_callback

        self.add_item(yes)
        self.add_item(no)



# ==========================================
# VANILLA | ZPRACOVANI POTVRZENI UCASTI
# ==========================================

async def shift_confirmation_answer(
    i, shift_id, user_id, accepted
):

    await defer(i)

    if (
        i.guild is None
        or i.guild.id != SERVER_ID
        or i.user.id != user_id
    ):
        return await respond(
            i,
            "❌ Toto není tvoje potvrzení účasti."
        )

    g = i.guild.id
    promoted = []

    async with planned_shift_lock(g, shift_id):

        shift = planned_shift(g, shift_id)

        registration = shift_employee_registration(
            g, shift_id, user_id
        )

        now = int(time.time())

        if not shift or shift["status"] != "open":

            return await respond(
                i,
                "❌ Tato směna již není aktivní."
            )

        if (
            not registration
            or registration["status"] != "registered"
        ):
            return await respond(
                i,
                "⚠️ Tvoje registrace již byla vyřízena."
            )

        if (
            i.message is None
            or registration["confirmation_message"]
            != i.message.id
            or registration["confirmation_channel"]
            != i.channel_id
        ):
            return await respond(
                i,
                "❌ Toto potvrzení již není platné."
            )

        deadline = registration["confirmation_deadline"]

        if (
            not deadline
            or now >= deadline
            or now >= shift["starts_at"]
        ):
            return await respond(
                i,
                "⏳ Čas na potvrzení účasti vypršel."
            )

        if accepted:

            if (
                registration["position"]
                not in shift_employee_groups(i.user)
                or shift_has_absence(
                    user_id, shift["starts_at"]
                )
            ):
                return await respond(
                    i,
                    "❌ Již nesplňuješ podmínky účasti."
                )

        try:

            with db:

                if accepted:

                    db.execute(
                        """
                        UPDATE shift_registrations
                        SET status='confirmed',
                            confirmed_at=?,
                            confirmation_deadline=NULL,
                            confirmation_result='accepted'
                        WHERE id=?
                        """,
                        (now, registration["id"])
                    )

                    shift_add_history(
                        g,
                        shift_id,
                        "confirmed",
                        "Zaměstnanec potvrdil účast.",
                        u=user_id,
                        created_by=user_id
                    )

                    message = (
                        "✅ Účast byla úspěšně potvrzena.\n"
                        "Těšíme se na tebe!"
                    )

                else:

                    db.execute(
                        """
                        UPDATE shift_registrations
                        SET status='declined',
                            cancelled_at=?,
                            confirmation_deadline=NULL,
                            confirmation_result='declined'
                        WHERE id=?
                        """,
                        (now, registration["id"])
                    )

                    shift_add_history(
                        g,
                        shift_id,
                        "declined",
                        "Zaměstnanec odmítl účast.",
                        u=user_id,
                        created_by=user_id
                    )

                    promoted = shift_promote_reserves(
                        i.guild,
                        shift_id,
                        registration["position"]
                    )

                    message = (
                        "❌ Účast byla odmítnuta.\n"
                        "Tvoje místo bylo uvolněno."
                    )

        except Exception:

            logging.exception(
                "Zpracovani potvrzeni smeny %s",
                shift_id
            )

            return await respond(
                i,
                "❌ Potvrzení se nepodařilo uložit."
            )

    await respond(i, message)

    if promoted:

        try:

            await shift_notify_promoted(
                i.guild,
                shift_id,
                promoted
            )

        except Exception:

            logging.exception(
                "Oznameni povolanym nahradnikum"
            )

    try:

        await shift_publish(
            i.guild,
            shift_id
        )

    except Exception:

        logging.exception(
            "Aktualizace rozpisu po potvrzeni"
        )



# ==========================================
# VANILLA | ODESILANI POTVRZENI UCASTI
# ==========================================

async def shift_send_confirmations(guild, shift_id):

    async with planned_shift_lock(guild.id, shift_id):

        shift = planned_shift(guild.id, shift_id)

        now = int(time.time())

        if not shift or shift["status"] != "open":
            return

        if now < shift["starts_at"] - SHIFT_CONFIRM_BEFORE:
            return

        if now >= shift["starts_at"]:
            return

        registrations = shift_registrations(
            guild.id,
            shift_id
        )

        for registration in registrations:

            if registration["status"] != "registered":
                continue

            if registration["confirmation_message"]:
                continue

            if registration["confirmation_deadline"]:
                continue

            user_id = registration["u"]

            member = guild.get_member(user_id)

            if member is None:
                continue

            if (
                registration["position"]
                not in shift_employee_groups(member)
            ):
                continue

            if shift_has_absence(
                user_id,
                shift["starts_at"]
            ):
                continue

            e = employee(guild.id, user_id)

            if not e or not e["channel"]:
                continue

            try:

                ch = guild.get_channel(e["channel"])

                if ch is None:

                    ch = await guild.fetch_channel(
                        e["channel"]
                    )

                if not isinstance(
                    ch, discord.TextChannel
                ):
                    continue

                now = int(time.time())

                if now >= shift["starts_at"]:
                    break

                deadline = min(
                    now + SHIFT_CONFIRM_TIMEOUT,
                    shift["starts_at"]
                )

                em = shift_confirmation_embed(
                    shift,
                    registration,
                    deadline
                )

                msg = await ch.send(
                    content=member.mention,
                    embed=em,
                    view=ShiftConfirmationView(
                        shift_id,
                        user_id
                    ),
                    allowed_mentions=discord.AllowedMentions(
                        users=[member],
                        roles=False,
                        everyone=False,
                        replied_user=False
                    )
                )

                with db:

                    db.execute(
                        """
                        UPDATE shift_registrations
                        SET confirmation_deadline=?,
                            confirmation_message=?,
                            confirmation_channel=?
                        WHERE id=?
                        """,
                        (
                            deadline,
                            msg.id,
                            ch.id,
                            registration["id"]
                        )
                    )

                    db.execute(
                        """
                        INSERT OR IGNORE INTO shift_temporary_messages
                        (g, shift_id, u, channel_id, message_id, kind, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            guild.id,
                            shift_id,
                            user_id,
                            ch.id,
                            msg.id,
                            "confirmation",
                            int(time.time())
                        )
                    )


                    shift_add_history(
                        guild.id,
                        shift_id,
                        "confirmation_sent",
                        "Odeslána žádost o potvrzení účasti.",
                        u=user_id
                    )

                logging.info(
                    "Potvrzeni smeny %s odeslano uzivateli %s",
                    shift_id,
                    user_id
                )

            except Exception:

                logging.exception(
                    "Odesilani potvrzeni smeny %s uzivateli %s",
                    shift_id,
                    user_id
                )


# ==========================================
# VANILLA | VYPRSENI POTVRZENI UCASTI
# ==========================================

async def shift_expire_confirmations(guild, shift_id):

    promoted = []

    async with planned_shift_lock(guild.id, shift_id):

        shift = planned_shift(guild.id, shift_id)

        if not shift or shift["status"] != "open":
            return

        now = int(time.time())

        expired = db.execute(
            """
            SELECT * FROM shift_registrations
            WHERE g=?
            AND shift_id=?
            AND status='registered'
            AND confirmation_deadline IS NOT NULL
            AND confirmation_deadline<=?
            """,
            (
                guild.id,
                shift_id,
                now
            )
        ).fetchall()

        if not expired:
            return

        groups = set()

        with db:

            for registration in expired:

                db.execute(
                    """
                    UPDATE shift_registrations
                    SET status='expired',
                        cancelled_at=?,
                        confirmation_deadline=NULL,
                        confirmation_result='timeout'
                    WHERE id=?
                    """,
                    (
                        now,
                        registration["id"]
                    )
                )

                shift_add_history(
                    guild.id,
                    shift_id,
                    "expired",
                    "Zaměstnanec nepotvrdil účast v časovém limitu.",
                    u=registration["u"]
                )

                groups.add(
                    registration["position"]
                )

            if now < shift["starts_at"]:

                for group in groups:

                    promoted.extend(
                        shift_promote_reserves(
                            guild,
                            shift_id,
                            group
                        )
                    )

        logging.info(
            "Smena %s: vyprselo %s potvrzeni",
            shift_id,
            len(expired)
        )

    if promoted:

        try:

            await shift_notify_promoted(
                guild,
                shift_id,
                promoted
            )

        except Exception:

            logging.exception(
                "Oznameni nahradnikum po vyprseni potvrzeni"
            )


# ==========================================
# VANILLA | BEZPECNE MAZANI DOCASNYCH ZPRAV
# ==========================================

async def shift_delete_temporary_message(guild, message_id):

    row = one(
        """
        SELECT * FROM shift_temporary_messages
        WHERE g=? AND message_id=?
        """,
        (guild.id, message_id)
    )

    if not row:
        return False

    if row["kind"] not in ("confirmation", "promotion"):
        return False

    try:

        ch = guild.get_channel(row["channel_id"])

        if ch is None:
            ch = await guild.fetch_channel(row["channel_id"])

        if not isinstance(ch, discord.TextChannel):
            return False

        if ch.guild.id != guild.id:
            return False

        msg = await ch.fetch_message(row["message_id"])

        if bot.user is None or msg.author.id != bot.user.id:
            return False

        await msg.delete()

    except discord.NotFound:
        pass

    except Exception:

        logging.exception(
            "Mazani docasne zpravy smeny %s",
            message_id
        )

        return False

    with db:

        db.execute(
            """
            DELETE FROM shift_temporary_messages
            WHERE g=? AND message_id=?
            """,
            (guild.id, message_id)
        )

        db.execute(
            """
            UPDATE shift_registrations
            SET confirmation_message=NULL,
                confirmation_channel=NULL
            WHERE g=? AND confirmation_message=?
            """,
            (guild.id, message_id)
        )

        db.execute(
            """
            UPDATE shift_registrations
            SET promotion_message=NULL,
                promotion_channel=NULL
            WHERE g=? AND promotion_message=?
            """,
            (guild.id, message_id)
        )

    return True



# ==========================================
# VANILLA | AUTOMATICKY UKLID ZPRAV SMEN
# ==========================================

async def shift_cleanup_temporary_messages(guild):

    rows = db.execute(
        """
        SELECT t.message_id
        FROM shift_temporary_messages AS t

        LEFT JOIN planned_shifts AS s
        ON s.id=t.shift_id AND s.g=t.g

        LEFT JOIN shift_registrations AS r
        ON r.shift_id=t.shift_id
        AND r.g=t.g AND r.u=t.u

        WHERE t.g=? AND (

            s.id IS NULL

            OR s.status != 'open'

            OR r.id IS NULL

            OR r.status != 'registered'

            OR (
                t.kind='confirmation'
                AND (
                    r.confirmation_message IS NULL
                    OR r.confirmation_message != t.message_id
                )
            )

            OR (
                t.kind='promotion'
                AND (
                    r.promotion_message IS NULL
                    OR r.promotion_message != t.message_id
                    OR r.confirmation_message IS NOT NULL
                )
            )
        )

        ORDER BY t.created_at
        """,
        (guild.id,)
    ).fetchall()

    for row in rows:

        try:

            await shift_delete_temporary_message(
                guild,
                row["message_id"]
            )

        except Exception:

            logging.exception(
                "Automaticky uklid zpravy %s",
                row["message_id"]
            )



# ==========================================
# VANILLA | KONTROLA OMLUVENEK SMEN
# ==========================================

async def shift_check_absences(guild, shift_id):

    g = guild.id
    promoted = []

    async with planned_shift_lock(g, shift_id):

        shift = planned_shift(g, shift_id)

        if (
            not shift
            or shift["status"] != "open"
            or int(time.time()) >= shift["starts_at"]
        ):
            return

        registrations = shift_registrations(
            g, shift_id
        )

        with db:

            for registration in registrations:

                if registration["status"] not in (
                    "registered",
                    "confirmed",
                    "reserve"
                ):
                    continue

                u = registration["u"]

                if not shift_has_absence(
                    u, shift["starts_at"]
                ):
                    continue

                db.execute(
                    """
                    UPDATE shift_registrations
                    SET status='cancelled',
                        cancelled_at=?,
                        confirmation_deadline=NULL,
                        confirmation_result='excused',
                        attendance_status='excused'
                    WHERE id=?
                    """,
                    (
                        int(time.time()),
                        registration["id"]
                    )
                )

                shift_add_history(
                    g,
                    shift_id,
                    "excused",
                    "Odhlaseni ze smeny: schvalena omluvenka",
                    u=u
                )

            for group in SHIFT_CAPACITY_COLUMNS:

                promoted.extend(
                    shift_promote_reserves(
                        guild,
                        shift_id,
                        group
                    )
                )

    if promoted:

        await shift_notify_promoted(
            guild,
            shift_id,
            promoted
        )



# ==========================================
# VANILLA | SKUTECNE ODPRACOVANY CAS
# ==========================================

def shift_worked_seconds(g, u, start, end):

    if end <= start:
        return 0

    rows = db.execute(
        """
        SELECT started_at, ended_at
        FROM economy_shifts
        WHERE g=? AND u=?
        AND started_at < ?
        AND ended_at > ?
        ORDER BY started_at
        """,
        (g, u, end, start)
    ).fetchall()

    intervals = []

    for row in rows:

        overlap_start = max(
            start,
            row["started_at"]
        )

        overlap_end = min(
            end,
            row["ended_at"]
        )

        if overlap_end > overlap_start:

            intervals.append(
                (overlap_start, overlap_end)
            )

    e = employee(g, u)

    if e and e["started"]:

        overlap_start = max(
            start,
            e["started"]
        )

        if end > overlap_start:

            intervals.append(
                (overlap_start, end)
            )

    if not intervals:
        return 0

    intervals.sort()

    total = 0

    current_start, current_end = intervals[0]

    for next_start, next_end in intervals[1:]:

        if next_start <= current_end:

            current_end = max(
                current_end,
                next_end
            )

        else:

            total += current_end - current_start

            current_start = next_start
            current_end = next_end

    total += current_end - current_start

    return total



# ==========================================
# VANILLA | VYHODNOCENI DOCHAZKY
# ==========================================

def shift_evaluate_attendance(g, shift_id, closed_at):

    shift = planned_shift(g, shift_id)

    if not shift:
        raise ValueError("Smena nebyla nalezena")

    if closed_at < shift["starts_at"]:
        raise ValueError("Smena jeste nezacala")

    registrations = shift_registrations(
        g, shift_id
    )

    results = {
        "attended": 0,
        "absent": 0,
        "excused": 0,
        "reserve": 0,
        "cancelled": 0,
        "declined": 0,
        "expired": 0,
        "total_seconds": 0
    }

    for registration in registrations:

        u = registration["u"]
        status = registration["status"]

        seconds = shift_worked_seconds(
            g,
            u,
            shift["starts_at"],
            closed_at
        )

        if seconds > 0:

            attendance = "attended"

        elif (
            registration["confirmation_result"] == "excused"
            or shift_has_absence(
                u, shift["starts_at"]
            )
        ):

            attendance = "excused"

        elif status == "reserve":

            attendance = "reserve"

        elif status == "cancelled":

            attendance = "cancelled"

        elif status == "declined":

            attendance = "declined"

        elif status == "expired":

            attendance = "expired"

        else:

            attendance = "absent"

        db.execute(
            """
            UPDATE shift_registrations
            SET attendance_status=?,
                attendance_seconds=?
            WHERE g=? AND shift_id=? AND u=?
            """,
            (
                attendance,
                seconds,
                g,
                shift_id,
                u
            )
        )

        results[attendance] += 1
        results["total_seconds"] += seconds

    activity_score_shift(g, shift_id, closed_at)
    return results




# ==========================================
# VANILLA | PROPOJENI SMEN S EKONOMIKOU
# ==========================================

def shift_link_economy(g, shift_id, session_id):

    shift = planned_shift(g, shift_id)

    if not shift:
        raise ValueError("Smena nebyla nalezena")

    if shift["status"] != "open":
        raise ValueError("Smena neni aktivni")

    session = one(
        """
        SELECT * FROM economy_sessions
        WHERE g=? AND id=? AND status='open'
        """,
        (g, session_id)
    )

    if not session:
        raise ValueError("Podnik neni otevreny")

    if shift["economy_session_id"] == session_id:
        return True

    if shift["economy_session_id"] is not None:
        raise ValueError(
            "Smena je jiz propojena s jinym provozem"
        )

    existing = one(
        """
        SELECT id FROM planned_shifts
        WHERE g=? AND economy_session_id=?
        """,
        (g, session_id)
    )

    if existing:
        raise ValueError(
            "Provoz je jiz propojen s jinou smenou"
        )

    with db:

        db.execute(
            """
            UPDATE planned_shifts
            SET economy_session_id=?
            WHERE g=? AND id=?
            """,
            (session_id, g, shift_id)
        )

        shift_add_history(
            g,
            shift_id,
            "economy_linked",
            f"Propojeno s provozem #{session_id}"
        )

    return True




# ==========================================
# VANILLA | VYBER SMENY PRI OTEVRENI
# ==========================================

class EconomyShiftOpenView(SafeView):

    def __init__(self, u, shifts):

        super().__init__(timeout=180)

        self.u = u
        self.selected_shift = None
        self.used = False

        self.shift_ids = {
            shift["id"] for shift in shifts
        }

        options = []

        for shift in shifts:

            opening = datetime.fromtimestamp(
                shift["opening_at"] or shift["starts_at"],
                ZoneInfo("Europe/Prague")
            ).strftime("%H:%M")

            options.append(
                discord.SelectOption(
                    label=shift["title"][:100],
                    value=str(shift["id"]),
                    description=f"Otevreni: {opening}",
                    emoji="📅"
                )
            )

        self.selector = discord.ui.Select(
            placeholder="Vyber naplánovanou směnu",
            options=options,
            min_values=1,
            max_values=1,
            row=0
        )

        self.selector.callback = self.select_shift

        self.add_item(self.selector)

    async def interaction_check(self, i):

        if (
            i.user.id != self.u
            or not economy_allowed(i)
        ):

            await respond(
                i,
                "❌ Nemáš oprávnění."
            )

            return False

        return True

    async def select_shift(self, i):

        if self.used:
            return await respond(
                i, "⚠️ Tento výběr již byl použit."
            )

        shift_id = int(
            self.selector.values[0]
        )

        if shift_id not in self.shift_ids:

            return await respond(
                i, "❌ Neplatná směna."
            )

        shift = planned_shift(
            i.guild.id,
            shift_id
        )

        if (
            not shift
            or shift["status"] != "open"
            or shift["economy_session_id"] is not None
        ):

            self.selected_shift = None

            return await respond(
                i, "❌ Směna již není dostupná."
            )

        self.selected_shift = shift_id

        await respond(
            i,
            f"✅ Vybraná směna: **{shift['title']}**\n"
            "Nyní potvrď otevření podniku."
        )

    @discord.ui.button(
        label="OTEVŘÍT SE SMĚNOU",
        emoji="✅",
        style=discord.ButtonStyle.success,
        row=1
    )
    async def open_with_shift(self, i, b):

        if self.used:
            return await respond(
                i, "⚠️ Tento výběr již byl použit."
            )

        if self.selected_shift is None:

            return await respond(
                i, "❌ Nejdříve vyber směnu."
            )

        self.used = True

        await defer(i)

        await economy_open_session(
            i,
            self.selected_shift
        )

        self.stop()

        try:

            await i.message.edit(view=None)

        except discord.HTTPException:

            logging.exception(
                "Odstraneni vyberu smeny"
            )

    @discord.ui.button(
        label="OTEVŘÍT BEZ SMĚNY",
        style=discord.ButtonStyle.secondary,
        row=2
    )
    async def open_without_shift(self, i, b):

        if self.used:
            return await respond(
                i, "⚠️ Tento výběr již byl použit."
            )

        self.used = True

        await defer(i)

        await economy_open_session(i)

        self.stop()

        try:

            await i.message.edit(view=None)

        except discord.HTTPException:

            logging.exception(
                "Odstraneni vyberu smeny"
            )



# ==========================================
# VANILLA | AUTOMATICKE UZAVRENI SMENY
# ==========================================

def shift_close_from_economy(
    g, session_id, closed_at, closed_by
):

    shift = one(
        """
        SELECT * FROM planned_shifts
        WHERE g=? AND economy_session_id=?
        AND status='open'
        """,
        (g, session_id)
    )

    if not shift:
        return None

    shift_id = shift["id"]

    if closed_at < shift["starts_at"]:
        raise ValueError(
            "Naplanovana smena jeste nezacala"
        )

    results = shift_evaluate_attendance(
        g,
        shift_id,
        closed_at
    )

    db.execute(
        """
        UPDATE planned_shifts
        SET status='closed',
            registration_closed=1,
            ends_at=?,
            closed_at=?,
            closed_by=?
        WHERE g=? AND id=?
        AND status='open'
        """,
        (
            closed_at,
            closed_at,
            closed_by,
            g,
            shift_id
        )
    )

    shift_add_history(
        g,
        shift_id,
        "closed",
        (
            f"Automaticke uzavreni provozu "
            f"#{session_id} | "
            f"Pritomni: {results['attended']} | "
            f"Nepritomni: {results['absent']} | "
            f"Omluveni: {results['excused']}"
        ),
        created_by=closed_by
    )

    return shift_id



# ==========================================
# VANILLA | PODEKOVANI ZA SMENU
# ==========================================

def shift_thanks_embed(g, shift_id):

    shift = planned_shift(g, shift_id)

    if not shift or shift["status"] != "closed":
        return None

    attendees = [
        r for r in shift_registrations(g, shift_id)
        if r["attendance_status"] == "attended"
    ]

    capacity = sum(
        shift_capacity(shift, group)
        for group in SHIFT_CAPACITY_COLUMNS
    )

    em = discord.Embed(
        title="🦄 VANILLA UNICORN | PODĚKOVÁNÍ ZA SMĚNU",
        description=(
            f"**{shift['title']}**\n\n"
            "Děkujeme všem zaměstnancům, kteří se "
            "zúčastnili dnešní směny a přispěli "
            "k úspěšnému průběhu večera."
        ),
        color=0x9B59B6
    )

    em.add_field(
        name="📅 Datum",
        value=f"<t:{shift['starts_at']}:D>",
        inline=True
    )

    em.add_field(
        name="📌 Stav",
        value="🟢 UKONČENO",
        inline=True
    )

    em.add_field(
        name="👥 Celková účast",
        value=(
            f"**{len(attendees)}/{capacity}**\n"
            f"{shift_capacity_bar(len(attendees), capacity)}"
        ),
        inline=False
    )

    for group in SHIFT_CAPACITY_COLUMNS:

        members = [
            r for r in attendees
            if r["position"] == group
        ]

        limit = shift_capacity(shift, group)

        names = " ".join(
            f"<@{r['u']}>"
            for r in members[:35]
        )

        if len(members) > 35:
            names += f"\n+ dalších {len(members) - 35}"

        em.add_field(
            name=(
                f"{SHIFT_ROLE_EMOJIS[group]} "
                f"{group} — {len(members)}/{limit}"
            ),
            value=names or "—",
            inline=False
        )

    em.add_field(
        name="💜 Poděkování vedení",
        value=(
            "Vážíme si vaší práce, nasazení a času, "
            "který věnujete našemu podniku.\n\n"
            f"👑 **{SHIFT_OWNER_NAME} — Majitel**\n"
            f"👑 **{SHIFT_COOWNER_NAME} — Spolumajitelka**"
        ),
        inline=False
    )

    em.set_footer(
        text=f"Vanilla Unicorn | Poděkování #{shift_id}"
    )

    return em



# ==========================================
# VANILLA | AUTOMATICKE ODESLANI PODEKOVANI
# ==========================================

async def shift_send_thanks(guild, shift_id):

    async with planned_shift_lock(guild.id, shift_id):

        shift = planned_shift(guild.id, shift_id)

        if not shift or shift["status"] != "closed":
            return False

        if shift["thanks_message"]:
            return True

        ch = guild.get_channel(
            SHIFT_ANNOUNCEMENT_CHANNEL
        )

        if not ch:
            logging.warning(
                "Chybi kanal oznameni smen"
            )
            return False

        em = shift_thanks_embed(
            guild.id,
            shift_id
        )

        if em is None:
            return False

        attendees = [
            r for r in shift_registrations(
                guild.id, shift_id
            )
            if r["attendance_status"] == "attended"
        ]

        users = [
            discord.Object(id=u)
            for u in dict.fromkeys(
                r["u"] for r in attendees
            )
        ]

        mentions = " ".join(
            f"<@{u.id}>" for u in users
        )

        try:

            async for msg in ch.history(
                limit=None,
                after=datetime.fromtimestamp(
                    shift["closed_at"] - 60,
                    tz=ZoneInfo("UTC")
                )
            ):

                if msg.author.id != guild.me.id:
                    continue

                if any(
                    e.footer.text == em.footer.text
                    for e in msg.embeds
                ):

                    write(
                        """
                        UPDATE planned_shifts
                        SET thanks_message=?
                        WHERE g=? AND id=?
                        """,
                        (msg.id, guild.id, shift_id)
                    )

                    return True

            if len(mentions) > 2000 or len(users) > 100:
                logging.warning(
                    "Prilis mnoho oznaceni u smeny %s",
                    shift_id
                )
                mentions = ""
                users = []

            msg = await ch.send(
                content=mentions or None,
                embed=em,
                allowed_mentions=discord.AllowedMentions(
                    users=users,
                    roles=False,
                    everyone=False,
                    replied_user=False
                )
            )

            with db:

                db.execute(
                    """
                    UPDATE planned_shifts
                    SET thanks_message=?
                    WHERE g=? AND id=?
                    """,
                    (
                        msg.id,
                        guild.id,
                        shift_id
                    )
                )

                shift_add_history(
                    guild.id,
                    shift_id,
                    "thanks_sent",
                    "Odeslano podekovani zamestnancum"
                )

            return True

        except Exception:

            logging.exception(
                "Odeslani podekovani za smenu %s",
                shift_id
            )

            return False



# ==========================================
# VANILLA | HISTORIE SMENY
# ==========================================

def shift_archive_embeds(g, shift_id):

    shift = planned_shift(g, shift_id)


    if not shift or shift["status"] not in ("closed", "cancelled"):

        return []

    if shift["status"] == "cancelled":
        return shift_cancel_archive(g, shift_id)


    registrations = shift_registrations(
        g, shift_id
    )

    statuses = {
        "attended": "🟢 Dorazili",
        "absent": "🔴 Nedorazili",
        "excused": "🟡 Omluveni",
        "reserve": "⚪ Nepovolaní náhradníci",
        "cancelled": "⚪ Odhlášení",
        "declined": "❌ Odmítli účast",
        "expired": "⏳ Nepotvrdili účast"
    }

    em = discord.Embed(
        title=f"📁 VANILLA | HISTORIE SMĚNY #{shift_id}",
        description=f"**{shift['title']}**",
        color=COLOR
    )

    em.add_field(
        name="📅 Datum",
        value=f"<t:{shift['starts_at']}:D>"
    )

    em.add_field(
        name="📌 Stav",
        value="🟢 UZAVŘENO"
    )

    em.add_field(
        name="🕒 Nástup",
        value=f"<t:{shift['starts_at']}:t>"
    )

    em.add_field(
        name="🚪 Otevření",
        value=(
            f"<t:{shift['opening_at']}:t>"
            if shift["opening_at"]
            else "Neuvedeno"
        )
    )

    em.add_field(
        name="🔒 Ukončení",
        value=f"<t:{shift['closed_at']}:f>"
    )

    em.add_field(
        name="👑 Uzavřel",
        value=f"<@{shift['closed_by']}>"
    )

    summary = []

    for status, label in statuses.items():

        count = sum(
            1 for r in registrations
            if r["attendance_status"] == status
        )

        summary.append(
            f"{label}: **{count}**"
        )

    em.add_field(
        name="📊 Docházka",
        value="\n".join(summary),
        inline=False
    )

    for group in SHIFT_CAPACITY_COLUMNS:

        capacity = shift_capacity(
            shift, group
        )

        attended = sum(
            1 for r in registrations
            if r["position"] == group
            and r["attendance_status"] == "attended"
        )

        em.add_field(
            name=f"{SHIFT_ROLE_EMOJIS[group]} {group}",
            value=(
                f"**{attended}/{capacity}**\n"
                f"{shift_capacity_bar(attended, capacity)}"
            ),
            inline=False
        )

    em.set_footer(
        text=f"Vanilla Unicorn | Archiv #{shift_id}"
    )

    embeds = [em]

    for status, label in statuses.items():

        members = [
            r for r in registrations
            if r["attendance_status"] == status
        ]

        if not members:
            continue

        for start in range(0, len(members), 10):

            page = discord.Embed(
                title=f"{label} | Směna #{shift_id}",
                color=COLOR
            )

            for r in members[start:start + 10]:

                page.add_field(
                    name=r["name"][:100],
                    value=(
                        f"👤 <@{r['u']}>\n"
                        f"💼 Pozice: {r['position']}\n"
                        f"⏱️ Odpracováno: "
                        f"{duration(r['attendance_seconds'] or 0)}"
                    ),
                    inline=False
                )

            page.set_footer(
                text=(
                    f"Vanilla Unicorn | Archiv #{shift_id}"
                    f" | {status} | {start // 10 + 1}"
                )
            )

            embeds.append(page)

    return embeds



# ==========================================
# VANILLA | UKLID UKONCENE SMENY
# ==========================================

async def shift_cleanup_closed(guild, shift_id):

    async with planned_shift_lock(guild.id, shift_id):

        shift = planned_shift(
            guild.id,
            shift_id
        )


        if not shift or shift["status"] not in ("closed", "cancelled"):

            return False

        if not shift["history_message"]:
            return False

        if not shift["thanks_message"]:
            return False

        success = True

        panels = (
            (
                "announcement_message",
                SHIFT_ANNOUNCEMENT_CHANNEL
            ),
            (
                "registration_message",
                SHIFT_REGISTRATION_CHANNEL
            ),
            (
                "roster_message",
                SHIFT_ROSTER_CHANNEL
            )
        )

        for column, channel_id in panels:

            message_id = shift[column]

            if not message_id:
                continue

            if message_id in (
                shift["thanks_message"],
                shift["history_message"]
            ):

                success = False
                continue

            try:

                ch = guild.get_channel(channel_id)

                if ch is None:
                    ch = await guild.fetch_channel(
                        channel_id
                    )

                if not isinstance(
                    ch, discord.TextChannel
                ):

                    success = False
                    continue

                if ch.guild.id != guild.id:

                    success = False
                    continue

                msg = await ch.fetch_message(
                    message_id
                )

                if (
                    bot.user is None
                    or msg.author.id != bot.user.id
                ):

                    success = False
                    continue

                await msg.delete()

            except discord.NotFound:
                pass

            except Exception:

                success = False

                logging.exception(
                    "Mazani panelu smeny %s",
                    shift_id
                )

                continue

            write(
                f"""
                UPDATE planned_shifts
                SET {column}=NULL
                WHERE g=? AND id=?
                AND {column}=?
                """,
                (
                    guild.id,
                    shift_id,
                    message_id
                )
            )

        temporary = db.execute(
            """
            SELECT message_id
            FROM shift_temporary_messages
            WHERE g=? AND shift_id=?
            """,
            (guild.id, shift_id)
        ).fetchall()

        for row in temporary:

            try:

                deleted = await shift_delete_temporary_message(
                    guild,
                    row["message_id"]
                )

                if not deleted:
                    success = False

            except Exception:

                success = False

                logging.exception(
                    "Uklid osobni slozky smeny %s",
                    shift_id
                )

        return success



# ==========================================
# VANILLA | AUTOMATICKA ARCHIVACE SMEN
# ==========================================

async def shift_send_archive(guild, shift_id):

    async with planned_shift_lock(guild.id, shift_id):

        shift = planned_shift(guild.id, shift_id)


        if not shift or shift["status"] not in ("closed", "cancelled"):

            return False

        if shift["history_message"]:
            return True

        ch = guild.get_channel(SHIFT_HISTORY_CHANNEL)

        if not isinstance(ch, discord.TextChannel):
            return False

        embeds = shift_archive_embeds(
            guild.id,
            shift_id
        )

        if not embeds:
            return False

        existing = {}

        async for msg in ch.history(
            limit=None,
            after=datetime.fromtimestamp(
                shift["closed_at"] - 60,
                tz=ZoneInfo("UTC")
            )
        ):

            if msg.author.id != bot.user.id:
                continue

            for em in msg.embeds:

                if em.footer.text:
                    existing[em.footer.text] = msg.id

        first_message = None

        for em in embeds:

            marker = em.footer.text

            if marker in existing:

                message_id = existing[marker]

            else:

                msg = await ch.send(
                    embed=em,
                    allowed_mentions=discord.AllowedMentions.none()
                )

                message_id = msg.id

            if first_message is None:
                first_message = message_id

        write(
            """
            UPDATE planned_shifts
            SET history_message=?
            WHERE g=? AND id=?
            """,
            (first_message, guild.id, shift_id)
        )

        return True


async def shift_finalize_closed(guild, shift_id):

    shift = planned_shift(guild.id, shift_id)


    if not shift or shift["status"] not in ("closed", "cancelled"):

        return False

    if shift["archived_at"]:
        return True


    if shift["status"] == "closed":

        if not await shift_send_thanks(guild, shift_id):
            return False

    else:

        if not await shift_send_cancel_notice(guild, shift_id):
            return False


    if not await shift_send_archive(guild, shift_id):
        return False

    if not await shift_cleanup_closed(guild, shift_id):
        return False

    with db:

        result = db.execute(
            """
            UPDATE planned_shifts
            SET archived_at=?
            WHERE g=? AND id=?
            AND status IN ('closed', 'cancelled')
            AND archived_at IS NULL
            """,
            (
                int(time.time()),
                guild.id,
                shift_id
            )
        )

        if result.rowcount == 1:

            shift_add_history(
                guild.id,
                shift_id,
                "archived",
                "Smena uspesne archivovana"
            )

    return True


async def shift_process_archives(guild):

    rows = db.execute(
        """
        SELECT id FROM planned_shifts
        WHERE g=?
        AND (
            (status='closed' AND economy_session_id IS NOT NULL)
            OR status='cancelled'
        )
        
        AND archived_at IS NULL
        ORDER BY closed_at
        """,
        (guild.id,)
    ).fetchall()

    for row in rows:

        try:

            await shift_finalize_closed(
                guild,
                row["id"]
            )

        except Exception:

            logging.exception(
                "Automaticka archivace smeny %s",
                row["id"]
            )



# ==========================================
# VANILLA | PREHLED PLANOVANYCH SMEN
# ==========================================

async def shift_management_overview(i):

    await defer(i)

    if not shift_management_read_allowed(i):

        return await respond(
            i,
            "❌ Nemáš oprávnění."
        )

    g = i.guild.id

    shifts = db.execute(
        """
        SELECT * FROM planned_shifts
        WHERE g=? AND status='open'
        ORDER BY starts_at
        """,
        (g,)
    ).fetchall()

    if not shifts:

        em = discord.Embed(
            title="📋 VANILLA | PŘEHLED SMĚN",
            description=(
                "Momentálně není naplánována "
                "žádná směna."
            ),
            color=COLOR
        )

        return await i.followup.send(
            embed=em,
            ephemeral=True
        )

    for start in range(0, len(shifts), 5):

        em = discord.Embed(
            title="📋 VANILLA | PŘEHLED SMĚN",
            description=(
                f"Celkem aktivních směn: **{len(shifts)}**"
            ),
            color=COLOR
        )

        for shift in shifts[start:start + 5]:

            occupancy = shift_occupancy(
                g,
                shift["id"]
            )

            occupied = sum(
                x["occupied"]
                for x in occupancy.values()
            )

            capacity = sum(
                x["capacity"]
                for x in occupancy.values()
            )

            confirmed = sum(
                x["confirmed"]
                for x in occupancy.values()
            )

            reserves = sum(
                x["reserves"]
                for x in occupancy.values()
            )

            registration = (
                "🔴 UZAVŘENO"
                if shift["registration_closed"]
                or int(time.time()) >= shift["starts_at"]
                else "🟢 OTEVŘENO"
            )

            opening = (
                f"<t:{shift['opening_at']}:t>"
                if shift["opening_at"]
                else "Neuvedeno"
            )

            em.add_field(
                name=f"#{shift['id']} | {shift['title']}",
                value=(
                    f"📅 Datum: <t:{shift['starts_at']}:D>\n"
                    f"🕒 Sraz: <t:{shift['starts_at']}:t>\n"
                    f"🚪 Otevření: {opening}\n"
                    f"👥 Obsazeno: **{occupied}/{capacity}**\n"
                    f"{shift_capacity_bar(occupied, capacity)}\n"
                    f"✅ Potvrzeno: **{confirmed}**\n"
                    f"🔄 Náhradníci: **{reserves}**\n"
                    f"📋 Přihlašování: {registration}"
                ),
                inline=False
            )

        em.set_footer(
            text=(
                "Vanilla Unicorn | Správa směn"
                f" | Strana {start // 5 + 1}"
            )
        )

        await i.followup.send(
            embed=em,
            ephemeral=True,
            allowed_mentions=discord.AllowedMentions.none()
        )



# ==========================================
# VANILLA | UPRAVA SMENY
# ==========================================

class ShiftEditModal(discord.ui.Modal):

    def __init__(self, shift):

        super().__init__(title="Vanilla | Úprava směny")

        self.shift_id = shift["id"]
        self.original = dict(shift)

        tz = ZoneInfo("Europe/Prague")

        arrival = datetime.fromtimestamp(
            shift["starts_at"], tz
        )

        opening = datetime.fromtimestamp(
            shift["opening_at"] or shift["starts_at"], tz
        )

        self.shift_title = discord.ui.TextInput(
            label="Název směny",
            default=shift["title"],
            max_length=80
        )

        self.shift_date = discord.ui.TextInput(
            label="Datum směny",
            default=arrival.strftime("%d.%m.%Y"),
            max_length=10
        )

        self.arrival = discord.ui.TextInput(
            label="Čas příchodu",
            default=arrival.strftime("%H:%M"),
            max_length=5
        )

        self.opening = discord.ui.TextInput(
            label="Čas otevření",
            default=opening.strftime("%H:%M"),
            max_length=5
        )

        self.notes = discord.ui.TextInput(
            label="Poznámka",
            default=shift["description"] or "",
            required=False,
            style=discord.TextStyle.paragraph,
            max_length=1000
        )

        for item in (
            self.shift_title,
            self.shift_date,
            self.arrival,
            self.opening,
            self.notes
        ):
            self.add_item(item)

    async def on_submit(self, i):

        await defer(i)

        if not shift_management_allowed(i):
            return await respond(i, "❌ Nemáš oprávnění.")

        tz = ZoneInfo("Europe/Prague")

        try:

            day = self.shift_date.value.strip()

            arrival = datetime.strptime(
                f"{day} {self.arrival.value.strip()}",
                "%d.%m.%Y %H:%M"
            ).replace(tzinfo=tz)

            opening = datetime.strptime(
                f"{day} {self.opening.value.strip()}",
                "%d.%m.%Y %H:%M"
            ).replace(tzinfo=tz)

            for dt in (arrival, opening):

                if (
                    datetime.fromtimestamp(
                        dt.timestamp(), tz
                    ).replace(tzinfo=None)
                    != dt.replace(tzinfo=None)
                    or dt.replace(fold=0).utcoffset()
                    != dt.replace(fold=1).utcoffset()
                ):
                    raise ValueError()

            starts_at = int(arrival.timestamp())
            opening_at = int(opening.timestamp())

            if starts_at <= time.time():
                raise ValueError()

            if opening_at < starts_at:
                raise ValueError()

        except ValueError:

            return await respond(
                i,
                "❌ Neplatné datum nebo čas směny."
            )

        title = self.shift_title.value.strip()

        if not title:
            return await respond(i, "❌ Zadej název.")

        g = i.guild.id

        async with planned_shift_lock(g, self.shift_id):

            shift = planned_shift(g, self.shift_id)

            if (
                not shift
                or shift["status"] != "open"
                or shift["economy_session_id"] is not None
                or shift["starts_at"] <= time.time()
            ):

                return await respond(
                    i,
                    "❌ Tuto směnu už nelze upravit."
                )

            if any(
                shift[key] != self.original[key]
                for key in (
                    "title", "description",
                    "starts_at", "opening_at"
                )
            ):

                return await respond(
                    i,
                    "❌ Směna byla mezitím upravena. "
                    "Otevři formulář znovu."
                )

            registrations = shift_registrations(
                g, self.shift_id
            )

            time_changed = (
                starts_at != shift["starts_at"]
                or opening_at != shift["opening_at"]
            )

            if time_changed and registrations:

                return await respond(
                    i,
                    "❌ Směna už má registrace. "
                    "Termín nelze bezpečně změnit."
                )

            with db:

                db.execute(
                    """
                    UPDATE planned_shifts
                    SET title=?,description=?,
                    starts_at=?,opening_at=?
                    WHERE g=? AND id=?
                    """,
                    (
                        title,
                        self.notes.value.strip(),
                        starts_at,
                        opening_at,
                        g,
                        self.shift_id
                    )
                )

                shift_add_history(
                    g,
                    self.shift_id,
                    "edited",
                    "Vedení upravilo směnu",
                    created_by=i.user.id
                )

        await respond(
            i,
            "✅ Úprava směny byla uložena."
        )

        await shift_publish(
            i.guild,
            self.shift_id
        )


class ShiftEditSelectView(SafeView):

    def __init__(self, user_id, shifts):

        super().__init__(timeout=180)

        self.user_id = user_id

        select = discord.ui.Select(
            placeholder="Vyber směnu k úpravě",
            options=[
                discord.SelectOption(
                    label=f"#{s['id']} | {s['title']}"[:100],
                    value=str(s["id"]),
                    description=datetime.fromtimestamp(
                        s["starts_at"],
                        ZoneInfo("Europe/Prague")
                    ).strftime("%d.%m.%Y %H:%M")
                )
                for s in shifts
            ]
        )

        select.callback = self.selected

        self.add_item(select)

    async def selected(self, i):

        if (
            i.user.id != self.user_id
            or not shift_management_allowed(i)
        ):

            return await respond(
                i, "❌ Nemáš oprávnění."
            )

        shift_id = int(self.children[0].values[0])

        shift = planned_shift(
            i.guild.id,
            shift_id
        )

        if (
            not shift
            or shift["status"] != "open"
            or shift["economy_session_id"] is not None
            or shift["starts_at"] <= time.time()
        ):

            return await respond(
                i, "❌ Směnu už nelze upravit."
            )


        await i.response.send_message(
            "⚙️ Vyber, co chceš upravit:",
            view=ShiftEditOptionsView(
                i.user.id, shift_id
            ),
            ephemeral=True
        )



async def shift_management_edit(i):

    await defer(i)

    if not shift_management_allowed(i):

        return await respond(
            i, "❌ Pouze vedení."
        )

    shifts = db.execute(
        """
        SELECT * FROM planned_shifts
        WHERE g=? AND status='open'
        AND starts_at>?
        AND economy_session_id IS NULL
        ORDER BY starts_at
        LIMIT 25
        """,
        (i.guild.id, int(time.time()))
    ).fetchall()

    if not shifts:

        return await respond(
            i, "Žádná směna není dostupná k úpravě."
        )

    await i.followup.send(
        "⚙️ Vyber směnu, kterou chceš upravit:",
        view=ShiftEditSelectView(
            i.user.id,
            shifts
        ),
        ephemeral=True
    )



# ==========================================
# VANILLA | RUCNI SPRAVA ZAMESTNANCU SMENY
# ==========================================

class ShiftEmployeeModal(discord.ui.Modal):

    def __init__(self, shift_id, action):

        super().__init__(
            title="Vanilla | Správa zaměstnanců"
        )

        self.shift_id = shift_id
        self.action = action

        self.member_id = discord.ui.TextInput(
            label="Discord ID zaměstnance",
            max_length=20
        )

        self.add_item(self.member_id)

        if action == "add":

            self.group = discord.ui.TextInput(
                label="Pracovní pozice",
                placeholder="Security / Barman / Tanečnice / DJ",
                max_length=30
            )

            self.add_item(self.group)

        self.reason = discord.ui.TextInput(
            label="Důvod změny",
            style=discord.TextStyle.paragraph,
            max_length=300
        )

        self.add_item(self.reason)

    async def on_submit(self, i):

        await defer(i)

        if not shift_management_allowed(i):
            return await respond(i, "❌ Pouze vedení.")

        try:

            u = int(self.member_id.value.strip())

            if not 0 < u < 2**63:
                raise ValueError()

        except ValueError:

            return await respond(
                i, "❌ Neplatné Discord ID."
            )

        guild = i.guild
        g = guild.id
        promoted = []

        reason = self.reason.value.strip()

        if not reason:
            return await respond(i, "❌ Zadej důvod.")

        async with planned_shift_lock(g, self.shift_id):

            now = int(time.time())

            shift = planned_shift(g, self.shift_id)

            if (
                not shift
                or shift["status"] != "open"
                or now >= shift["starts_at"]
                or shift["economy_session_id"] is not None
            ):

                return await respond(
                    i, "❌ Směnu už nelze upravovat."
                )

            registration = shift_employee_registration(
                g, self.shift_id, u
            )

            active = (
                registration
                and registration["status"] in (
                    "registered",
                    "confirmed",
                    "reserve"
                )
            )

            if self.action == "add":

                if active:

                    return await respond(
                        i,
                        "❌ Zaměstnanec už je přihlášen."
                    )

                member = guild.get_member(u)
                e = employee(g, u)

                if not member or not e:

                    return await respond(
                        i,
                        "❌ Zaměstnanec nebyl nalezen."
                    )

                group = next(
                    (
                        key for key in SHIFT_CAPACITY_COLUMNS
                        if key.casefold()
                        == self.group.value.strip().casefold()
                    ),
                    None
                )

                if group not in shift_employee_groups(member):

                    return await respond(
                        i,
                        "❌ Zaměstnanec nemá odpovídající roli."
                    )

                if shift_has_absence(u, shift["starts_at"]):

                    return await respond(
                        i,
                        "❌ Zaměstnanec má schválenou omluvenku."
                    )

                capacity = shift_capacity(shift, group)

                if capacity <= 0:

                    return await respond(
                        i,
                        "❌ Tato pozice není otevřena."
                    )

                with db:

                    promoted = shift_promote_reserves(
                        guild,
                        self.shift_id,
                        group
                    )

                    occupancy = shift_occupancy(
                        g, self.shift_id
                    )

                    status = (
                        "registered"
                        if occupancy[group]["available"] > 0
                        else "reserve"
                    )

                    db.execute(
                        """
                        INSERT INTO shift_registrations
                        (
                            shift_id,g,u,name,
                            position,status,registered_at
                        )
                        VALUES(?,?,?,?,?,?,?)
                        ON CONFLICT(shift_id,u)
                        DO UPDATE SET
                            name=excluded.name,
                            position=excluded.position,
                            status=excluded.status,
                            registered_at=excluded.registered_at,
                            confirmed_at=NULL,
                            confirmation_deadline=NULL,
                            confirmation_message=NULL,
                            confirmation_channel=NULL,
                            confirmation_result=NULL,
                            promotion_message=NULL,
                            promotion_channel=NULL,
                            cancelled_at=NULL,
                            promoted_at=NULL,
                            attendance_status=NULL,
                            attendance_seconds=0
                        """,
                        (
                            self.shift_id,
                            g,
                            u,
                            e["name"],
                            group,
                            status,
                            now
                        )
                    )

                    shift_add_history(
                        g,
                        self.shift_id,
                        "manual_add",
                        f"{group} | {status} | {reason}",
                        u=u,
                        created_by=i.user.id
                    )

                message = (
                    "🟢 Zaměstnanec byl přidán."
                    if status == "registered"
                    else "🟠 Zaměstnanec byl přidán jako náhradník."
                )

            else:

                if not active:

                    return await respond(
                        i,
                        "❌ Zaměstnanec není přihlášen."
                    )

                group = registration["position"]

                with db:

                    db.execute(
                        """
                        UPDATE shift_registrations
                        SET status='cancelled',
                            cancelled_at=?,
                            confirmation_deadline=NULL,
                            confirmation_result='withdrawn'
                        WHERE g=? AND shift_id=? AND u=?
                        """,
                        (now, g, self.shift_id, u)
                    )

                    shift_add_history(
                        g,
                        self.shift_id,
                        "manual_remove",
                        reason,
                        u=u,
                        created_by=i.user.id
                    )

                    promoted = shift_promote_reserves(
                        guild,
                        self.shift_id,
                        group
                    )

                message = "🔴 Zaměstnanec byl odebrán."

        await respond(i, message)

        if promoted:

            await shift_notify_promoted(
                guild,
                self.shift_id,
                promoted
            )

        await shift_publish(
            guild,
            self.shift_id
        )


class ShiftEmployeeActionView(SafeView):

    def __init__(self, user_id, shift_id):

        super().__init__(timeout=180)

        self.user_id = user_id
        self.shift_id = shift_id

    async def open_modal(self, i, action):

        if (
            i.user.id != self.user_id
            or not shift_management_allowed(i)
        ):

            return await respond(
                i, "❌ Nemáš oprávnění."
            )

        await i.response.send_modal(
            ShiftEmployeeModal(
                self.shift_id,
                action
            )
        )

    @discord.ui.button(
        label="PŘIDAT ZAMĚSTNANCE",
        emoji="➕",
        style=discord.ButtonStyle.success
    )
    async def add(self, i, b):

        await self.open_modal(i, "add")

    @discord.ui.button(
        label="ODEBRAT ZAMĚSTNANCE",
        emoji="➖",
        style=discord.ButtonStyle.danger
    )
    async def remove(self, i, b):

        await self.open_modal(i, "remove")


class ShiftEmployeeSelectView(SafeView):

    def __init__(self, user_id, shifts):

        super().__init__(timeout=180)

        self.user_id = user_id

        select = discord.ui.Select(
            placeholder="Vyber směnu",
            options=[
                discord.SelectOption(
                    label=f"#{s['id']} | {s['title']}"[:100],
                    value=str(s["id"]),
                    description=datetime.fromtimestamp(
                        s["starts_at"],
                        ZoneInfo("Europe/Prague")
                    ).strftime("%d.%m.%Y %H:%M")
                )
                for s in shifts
            ]
        )

        select.callback = self.selected

        self.add_item(select)

    async def selected(self, i):

        if (
            i.user.id != self.user_id
            or not shift_management_allowed(i)
        ):

            return await respond(
                i, "❌ Nemáš oprávnění."
            )

        shift_id = int(self.children[0].values[0])

        shift = planned_shift(i.guild.id, shift_id)

        if (
            not shift
            or shift["status"] != "open"
            or shift["starts_at"] <= time.time()
            or shift["economy_session_id"] is not None
        ):

            return await respond(
                i, "❌ Směna již není dostupná."
            )

        em = shift_roster_embed(
            i.guild.id,
            shift_id
        )

        em.title = "👥 VANILLA | SPRÁVA ZAMĚSTNANCŮ"

        await i.response.send_message(
            embed=em,
            view=ShiftEmployeeActionView(
                i.user.id,
                shift_id
            ),
            ephemeral=True,
            allowed_mentions=discord.AllowedMentions.none()
        )


async def shift_management_employees(i):

    await defer(i)

    if not shift_management_allowed(i):

        return await respond(
            i, "❌ Pouze vedení."
        )

    shifts = db.execute(
        """
        SELECT * FROM planned_shifts
        WHERE g=? AND status='open'
        AND starts_at>?
        AND economy_session_id IS NULL
        ORDER BY starts_at
        LIMIT 25
        """,
        (i.guild.id, int(time.time()))
    ).fetchall()

    if not shifts:

        return await respond(
            i,
            "❌ Žádná dostupná směna."
        )

    await i.followup.send(
        "👥 Vyber směnu pro správu zaměstnanců:",
        view=ShiftEmployeeSelectView(
            i.user.id,
            shifts
        ),
        ephemeral=True
    )



# ==========================================
# VANILLA | UZAVRENI PRIHLASOVANI
# ==========================================

class ShiftRegistrationControlView(SafeView):

    def __init__(self, user_id, shift_id):

        super().__init__(timeout=180)

        self.user_id = user_id
        self.shift_id = shift_id

    async def change_status(self, i, closed):

        await defer(i)

        if (
            i.user.id != self.user_id
            or not shift_management_allowed(i)
        ):

            return await respond(
                i, "❌ Nemáš oprávnění."
            )

        guild = i.guild
        g = guild.id

        async with planned_shift_lock(g, self.shift_id):

            shift = planned_shift(g, self.shift_id)

            if (
                not shift
                or shift["status"] != "open"
                or time.time() >= shift["starts_at"]
            ):

                return await respond(
                    i,
                    "❌ Přihlašování již nelze upravovat."
                )

            if bool(shift["registration_closed"]) == closed:

                return await respond(
                    i,
                    "⚠️ Přihlašování již má tento stav."
                )

            with db:

                db.execute(
                    """
                    UPDATE planned_shifts
                    SET registration_closed=?
                    WHERE g=? AND id=?
                    """,
                    (
                        int(closed),
                        g,
                        self.shift_id
                    )
                )

                shift_add_history(
                    g,
                    self.shift_id,
                    (
                        "registration_closed"
                        if closed
                        else "registration_reopened"
                    ),
                    (
                        "Vedení uzavřelo přihlašování."
                        if closed
                        else "Vedení otevřelo přihlašování."
                    ),
                    created_by=i.user.id
                )

        self.stop()

        message = (
            "🔒 Přihlašování bylo uzavřeno."
            if closed
            else "🔓 Přihlašování bylo znovu otevřeno."
        )

        await respond(i, message)

        try:

            await i.message.edit(
                content=message,
                embed=None,
                view=None
            )

        except discord.HTTPException:

            logging.exception(
                "Aktualizace spravy prihlasovani"
            )

        await shift_publish(
            guild,
            self.shift_id
        )

    @discord.ui.button(
        label="UZAVŘÍT PŘIHLAŠOVÁNÍ",
        emoji="🔒",
        style=discord.ButtonStyle.danger
    )
    async def close_registration(self, i, b):

        await self.change_status(i, True)

    @discord.ui.button(
        label="OTEVŘÍT PŘIHLAŠOVÁNÍ",
        emoji="🔓",
        style=discord.ButtonStyle.success
    )
    async def open_registration(self, i, b):

        await self.change_status(i, False)


class ShiftRegistrationControlSelect(SafeView):

    def __init__(self, user_id, shifts):

        super().__init__(timeout=180)

        self.user_id = user_id

        select = discord.ui.Select(
            placeholder="Vyber směnu",
            options=[
                discord.SelectOption(
                    label=f"#{s['id']} | {s['title']}"[:100],
                    value=str(s["id"]),
                    description=(
                        "Přihlašování uzavřeno"
                        if s["registration_closed"]
                        else "Přihlašování otevřeno"
                    ),
                    emoji=(
                        "🔒"
                        if s["registration_closed"]
                        else "🔓"
                    )
                )
                for s in shifts
            ]
        )

        select.callback = self.selected

        self.add_item(select)

    async def selected(self, i):

        if (
            i.user.id != self.user_id
            or not shift_management_allowed(i)
        ):

            return await respond(
                i, "❌ Nemáš oprávnění."
            )

        shift_id = int(
            self.children[0].values[0]
        )

        shift = planned_shift(
            i.guild.id,
            shift_id
        )

        if (
            not shift
            or shift["status"] != "open"
            or time.time() >= shift["starts_at"]
        ):

            return await respond(
                i,
                "❌ Směna již není dostupná."
            )

        closed = bool(
            shift["registration_closed"]
        )

        em = discord.Embed(
            title="🔒 VANILLA | SPRÁVA PŘIHLAŠOVÁNÍ",
            description=f"**{shift['title']}**",
            color=0xE74C3C if closed else 0x2ECC71
        )

        em.add_field(
            name="📅 Příchod na směnu",
            value=f"<t:{shift['starts_at']}:f>",
            inline=False
        )

        em.add_field(
            name="📌 Stav přihlašování",
            value=(
                "🔴 UZAVŘENO"
                if closed
                else "🟢 OTEVŘENO"
            ),
            inline=False
        )

        em.add_field(
            name="ℹ️ Informace",
            value=(
                "Stávající registrace a náhradníci "
                "zůstávají zachováni."
            ),
            inline=False
        )

        em.set_footer(
            text="Vanilla Unicorn | Shift Manager"
        )

        view = ShiftRegistrationControlView(
            i.user.id,
            shift_id
        )

        view.close_registration.disabled = closed
        view.open_registration.disabled = not closed

        await i.response.send_message(
            embed=em,
            view=view,
            ephemeral=True,
            allowed_mentions=discord.AllowedMentions.none()
        )


async def shift_management_registration(i):

    await defer(i)

    if not shift_management_allowed(i):

        return await respond(
            i, "❌ Pouze vedení."
        )

    shifts = db.execute(
        """
        SELECT * FROM planned_shifts
        WHERE g=? AND status='open'
        AND starts_at>?
        ORDER BY starts_at
        LIMIT 25
        """,
        (
            i.guild.id,
            int(time.time())
        )
    ).fetchall()

    if not shifts:

        return await respond(
            i,
            "❌ Žádná dostupná směna."
        )

    await i.followup.send(
        "🔒 Vyber směnu pro správu přihlašování:",
        view=ShiftRegistrationControlSelect(
            i.user.id,
            shifts
        ),
        ephemeral=True
    )



# ==========================================
# VANILLA | ZRUSENI SMENY
# ==========================================

def shift_cancel_reason(g, shift_id):

    row = one(
        """
        SELECT description FROM shift_history
        WHERE g=? AND shift_id=?
        AND action='shift_cancelled'
        ORDER BY id DESC LIMIT 1
        """,
        (g, shift_id)
    )

    return row["description"] if row else "Neuvedeno"


async def shift_send_cancel_notice(guild, shift_id):

    async with planned_shift_lock(guild.id, shift_id):

        shift = planned_shift(guild.id, shift_id)

        if not shift or shift["status"] != "cancelled":
            return False

        if shift["thanks_message"]:
            return True

        ch = guild.get_channel(
            SHIFT_ANNOUNCEMENT_CHANNEL
        )

        if not isinstance(ch, discord.TextChannel):
            return False

        marker = f"Vanilla Unicorn | Zruseni #{shift_id}"

        async for msg in ch.history(
            limit=None,
            after=datetime.fromtimestamp(
                shift["closed_at"] - 60,
                tz=ZoneInfo("UTC")
            )
        ):

            if msg.author.id != bot.user.id:
                continue

            if any(
                em.footer.text == marker
                for em in msg.embeds
            ):

                write(
                    """
                    UPDATE planned_shifts
                    SET thanks_message=?
                    WHERE g=? AND id=?
                    """,
                    (msg.id, guild.id, shift_id)
                )

                return True

        em = discord.Embed(
            title="❌ VANILLA | SMĚNA ZRUŠENA",
            description=f"**{shift['title']}**",
            color=0xE74C3C
        )

        em.add_field(
            name="📅 Původní termín",
            value=f"<t:{shift['starts_at']}:f>",
            inline=False
        )

        em.add_field(
            name="📌 Stav",
            value="🔴 ZRUŠENO",
            inline=False
        )

        em.add_field(
            name="ℹ️ Informace",
            value=(
                "Dnešní plánovaná směna byla zrušena."
                if datetime.fromtimestamp(
                    shift["starts_at"],
                    ZoneInfo("Europe/Prague")
                ).date() == datetime.now(
                    ZoneInfo("Europe/Prague")
                ).date()
                else "Plánovaná směna byla zrušena."
            ),
            inline=False
        )

        em.add_field(
            name="👑 Vedení podniku",
            value=(
                f"Majitel: {SHIFT_OWNER_NAME}\n"
                f"Spolumajitelka: {SHIFT_COOWNER_NAME}"
            ),
            inline=False
        )

        em.set_footer(text=marker)

        users = [
            discord.Object(id=r["u"])
            for r in shift_registrations(
                guild.id, shift_id
            )
            if r["status"] in (
                "registered",
                "confirmed",
                "reserve"
            )
        ]

        content = " ".join(
            u.mention for u in users
        )

        if len(content) > 2000 or len(users) > 100:

            team = role(guild, "Vanilla Tým")

            content = team.mention if team else None

            mentions = discord.AllowedMentions(
                everyone=False,
                users=False,
                roles=[team] if team else False,
                replied_user=False
            )

        else:

            mentions = discord.AllowedMentions(
                everyone=False,
                roles=False,
                users=users,
                replied_user=False
            )

        msg = await ch.send(
            content=content or None,
            embed=em,
            allowed_mentions=mentions
        )

        write(
            """
            UPDATE planned_shifts
            SET thanks_message=?
            WHERE g=? AND id=?
            """,
            (msg.id, guild.id, shift_id)
        )

        return True


def shift_cancel_archive(g, shift_id):

    shift = planned_shift(g, shift_id)

    registrations = shift_registrations(
        g, shift_id
    )

    em = discord.Embed(
        title=f"📁 VANILLA | ZRUŠENÁ SMĚNA #{shift_id}",
        description=f"**{shift['title']}**",
        color=0xE74C3C
    )

    fields = [
        (
            "📌 Stav",
            "🔴 ZRUŠENO"
        ),
        (
            "📅 Původní termín",
            f"<t:{shift['starts_at']}:f>"
        ),
        (
            "🕒 Zrušeno",
            f"<t:{shift['closed_at']}:f>"
        ),
        (
            "👑 Zrušil",
            f"<@{shift['closed_by']}>"
        ),
        (
            "📝 Důvod",
            shift_cancel_reason(g, shift_id)[:1000]
        ),
        (
            "👥 Evidované registrace",
            str(len(registrations))
        ),
        (
            "📊 Docházka",
            "Nevyhodnocuje se – směna byla zrušena."
        )
    ]

    for name, value in fields:

        em.add_field(
            name=name,
            value=value,
            inline=False
        )

    em.set_footer(
        text=f"Vanilla Unicorn | Archiv #{shift_id}"
    )

    embeds = [em]

    labels = {
        "registered": "Přihlášen",
        "confirmed": "Potvrzen",
        "reserve": "Náhradník",
        "cancelled": "Odhlášen",
        "declined": "Odmítl účast",
        "expired": "Nepotvrdil účast"
    }

    for start in range(0, len(registrations), 10):

        page = discord.Embed(
            title=f"👥 Registrace | Směna #{shift_id}",
            color=COLOR
        )

        for r in registrations[start:start + 10]:

            page.add_field(
                name=r["name"][:100],
                value=(
                    f"<@{r['u']}>\n"
                    f"Pozice: {r['position']}\n"
                    f"Stav: {labels.get(r['status'], r['status'])}"
                ),
                inline=False
            )

        page.set_footer(
            text=(
                f"Vanilla Unicorn | Archiv #{shift_id}"
                f" | Registrace {start // 10 + 1}"
            )
        )

        embeds.append(page)

    return embeds


class ShiftCancelModal(discord.ui.Modal):

    def __init__(self, shift_id):

        super().__init__(
            title="Vanilla | Potvrzení zrušení"
        )

        self.shift_id = shift_id

        self.reason = discord.ui.TextInput(
            label="Důvod zrušení směny",
            style=discord.TextStyle.paragraph,
            max_length=500
        )

        self.confirmation = discord.ui.TextInput(
            label="Pro potvrzení napiš ZRUŠIT",
            max_length=10
        )

        self.add_item(self.reason)
        self.add_item(self.confirmation)

    async def on_submit(self, i):

        await defer(i)

        if not shift_management_allowed(i):

            return await respond(
                i, "❌ Pouze vedení."
            )

        if self.confirmation.value.strip().upper() != "ZRUŠIT":

            return await respond(
                i, "❌ Zrušení nebylo potvrzeno."
            )

        reason = self.reason.value.strip()

        if not reason:

            return await respond(
                i, "❌ Zadej důvod zrušení."
            )

        g = i.guild.id

        async with planned_shift_lock(g, self.shift_id):

            shift = planned_shift(g, self.shift_id)

            if (
                not shift
                or shift["status"] != "open"
                or shift["economy_session_id"] is not None
                or shift["starts_at"] <= time.time()
            ):

                return await respond(
                    i,
                    "❌ Tuto směnu již nelze zrušit."
                )

            now = int(time.time())

            with db:

                db.execute(
                    """
                    UPDATE planned_shifts
                    SET status='cancelled',
                        registration_closed=1,
                        closed_at=?,
                        closed_by=?
                    WHERE g=? AND id=?
                    """,
                    (
                        now,
                        i.user.id,
                        g,
                        self.shift_id
                    )
                )

                shift_add_history(
                    g,
                    self.shift_id,
                    "shift_cancelled",
                    reason,
                    created_by=i.user.id
                )

        await respond(
            i,
            "✅ Směna byla zrušena. "
            "Probíhá automatická archivace a úklid."
        )

        try:

            await shift_finalize_closed(
                i.guild,
                self.shift_id
            )

        except Exception:

            logging.exception(
                "Archivace zrusene smeny %s",
                self.shift_id
            )


class ShiftCancelConfirmView(SafeView):

    def __init__(self, user_id, shift_id):

        super().__init__(timeout=180)

        self.user_id = user_id
        self.shift_id = shift_id

    @discord.ui.button(
        label="POTVRDIT ZRUŠENÍ",
        emoji="❌",
        style=discord.ButtonStyle.danger
    )
    async def confirm(self, i, b):

        if (
            i.user.id != self.user_id
            or not shift_management_allowed(i)
        ):

            return await respond(
                i, "❌ Nemáš oprávnění."
            )

        await i.response.send_modal(
            ShiftCancelModal(self.shift_id)
        )

    @discord.ui.button(
        label="ZPĚT",
        emoji="↩️",
        style=discord.ButtonStyle.secondary
    )
    async def back(self, i, b):

        if i.user.id != self.user_id:

            return await respond(
                i, "❌ Nemáš oprávnění."
            )

        self.stop()

        await i.response.edit_message(
            content="Zrušení směny nebylo provedeno.",
            embed=None,
            view=None
        )


class ShiftCancelSelectView(SafeView):

    def __init__(self, user_id, shifts):

        super().__init__(timeout=180)

        self.user_id = user_id

        select = discord.ui.Select(
            placeholder="Vyber směnu ke zrušení",
            options=[
                discord.SelectOption(
                    label=f"#{s['id']} | {s['title']}"[:100],
                    value=str(s["id"]),
                    description=datetime.fromtimestamp(
                        s["starts_at"],
                        ZoneInfo("Europe/Prague")
                    ).strftime("%d.%m.%Y %H:%M")
                )
                for s in shifts
            ]
        )

        select.callback = self.selected

        self.add_item(select)

    async def selected(self, i):

        if (
            i.user.id != self.user_id
            or not shift_management_allowed(i)
        ):

            return await respond(
                i, "❌ Nemáš oprávnění."
            )

        shift_id = int(
            self.children[0].values[0]
        )

        shift = planned_shift(
            i.guild.id, shift_id
        )

        if (
            not shift
            or shift["status"] != "open"
            or shift["economy_session_id"] is not None
            or shift["starts_at"] <= time.time()
        ):

            return await respond(
                i, "❌ Směnu nelze zrušit."
            )

        em = discord.Embed(
            title="❌ VANILLA | ZRUŠENÍ SMĚNY",
            description=(
                f"**{shift['title']}**\n\n"
                f"📅 <t:{shift['starts_at']}:f>\n\n"
                "⚠️ Opravdu chceš zrušit tuto směnu?\n\n"
                "Zaměstnanci budou informováni "
                "a směna bude archivována."
            ),
            color=0xE74C3C
        )

        await i.response.send_message(
            embed=em,
            view=ShiftCancelConfirmView(
                i.user.id,
                shift_id
            ),
            ephemeral=True
        )


async def shift_management_cancel(i):

    await defer(i)

    if not shift_management_allowed(i):

        return await respond(
            i, "❌ Pouze vedení."
        )

    shifts = db.execute(
        """
        SELECT * FROM planned_shifts
        WHERE g=? AND status='open'
        AND economy_session_id IS NULL
        AND starts_at>?
        ORDER BY starts_at
        LIMIT 25
        """,
        (
            i.guild.id,
            int(time.time())
        )
    ).fetchall()

    if not shifts:

        return await respond(
            i, "❌ Žádná směna dostupná ke zrušení."
        )

    await i.followup.send(
        "❌ Vyber směnu, kterou chceš zrušit:",
        view=ShiftCancelSelectView(
            i.user.id,
            shifts
        ),
        ephemeral=True
    )



# ==========================================
# VANILLA | HISTORIE SMEN
# ==========================================

class ShiftHistorySelectView(SafeView):

    def __init__(self, user_id, shifts):

        super().__init__(timeout=180)

        self.user_id = user_id

        select = discord.ui.Select(
            placeholder="Vyber směnu z historie",
            options=[
                discord.SelectOption(
                    label=f"#{s['id']} | {s['title']}"[:100],
                    value=str(s["id"]),
                    emoji=(
                        "🟢"
                        if s["status"] == "closed"
                        else "🔴"
                    ),
                    description=(
                        datetime.fromtimestamp(
                            s["starts_at"],
                            ZoneInfo("Europe/Prague")
                        ).strftime("%d.%m.%Y %H:%M")
                        + (
                            " | Dokončena"
                            if s["status"] == "closed"
                            else " | Zrušena"
                        )
                    )
                )
                for s in shifts
            ]
        )

        select.callback = self.selected

        self.add_item(select)

    async def selected(self, i):

        await defer(i)

        if (
            i.user.id != self.user_id
            or not shift_management_read_allowed(i)
        ):

            return await respond(
                i, "❌ Nemáš oprávnění."
            )

        shift_id = int(
            self.children[0].values[0]
        )

        shift = planned_shift(
            i.guild.id, shift_id
        )

        if (
            not shift
            or shift["status"] not in (
                "closed", "cancelled"
            )
        ):

            return await respond(
                i, "❌ Směna nebyla nalezena."
            )

        embeds = shift_archive_embeds(
            i.guild.id,
            shift_id
        )

        if not embeds:

            return await respond(
                i, "❌ Historie není dostupná."
            )

        for em in embeds:

            await i.followup.send(
                embed=em,
                ephemeral=True,
                allowed_mentions=discord.AllowedMentions.none()
            )

        if shift["history_message"]:

            url = (
                f"https://discord.com/channels/"
                f"{i.guild.id}/"
                f"{SHIFT_HISTORY_CHANNEL}/"
                f"{shift['history_message']}"
            )

            await respond(
                i,
                f"📁 [Otevřít původní archiv směny]({url})"
            )


async def shift_management_history(i):

    await defer(i)

    if not shift_management_read_allowed(i):

        return await respond(
            i, "❌ Nemáš oprávnění."
        )

    shifts = db.execute(
        """
        SELECT * FROM planned_shifts
        WHERE g=?
        AND status IN ('closed', 'cancelled')
        ORDER BY closed_at DESC, id DESC
        LIMIT 25
        """,
        (i.guild.id,)
    ).fetchall()

    if not shifts:

        return await respond(
            i,
            "📁 Zatím není evidována žádná "
            "dokončená ani zrušená směna."
        )

    counts = one(
        """
        SELECT
            COUNT(*) AS total,
            SUM(
                CASE WHEN status='closed'
                THEN 1 ELSE 0 END
            ) AS completed,
            SUM(
                CASE WHEN status='cancelled'
                THEN 1 ELSE 0 END
            ) AS cancelled
        FROM planned_shifts
        WHERE g=?
        AND status IN ('closed', 'cancelled')
        """,
        (i.guild.id,)
    )

    em = discord.Embed(
        title="📁 VANILLA | HISTORIE SMĚN",
        description=(
            "Vyber směnu, jejíž historii "
            "chceš zobrazit."
        ),
        color=COLOR
    )

    em.add_field(
        name="📊 Celkem směn",
        value=str(counts["total"])
    )

    em.add_field(
        name="🟢 Dokončené",
        value=str(counts["completed"] or 0)
    )

    em.add_field(
        name="🔴 Zrušené",
        value=str(counts["cancelled"] or 0)
    )

    em.add_field(
        name="📋 Dostupné směny",
        value=(
            f"Zobrazeno {len(shifts)} "
            "nejnovějších směn."
        ),
        inline=False
    )

    em.set_footer(
        text="Vanilla Unicorn | Historie směn"
    )

    await i.followup.send(
        embed=em,
        view=ShiftHistorySelectView(
            i.user.id,
            shifts
        ),
        ephemeral=True
    )



# ==========================================
# VANILLA | UPRAVA KAPACITY EXISTUJICI SMENY
# ==========================================

class ShiftEditOptionsView(SafeView):

    def __init__(self, user_id, shift_id):

        super().__init__(timeout=180)

        self.user_id = user_id
        self.shift_id = shift_id

    async def open_editor(self, i, capacity):

        if (
            i.user.id != self.user_id
            or not shift_management_allowed(i)
        ):
            return await respond(
                i, "❌ Nemáš oprávnění."
            )

        shift = planned_shift(
            i.guild.id, self.shift_id
        )

        if (
            not shift
            or shift["status"] != "open"
            or shift["economy_session_id"] is not None
            or shift["starts_at"] <= time.time()
        ):
            return await respond(
                i, "❌ Směnu už nelze upravit."
            )

        if capacity:
            await i.response.send_modal(
                ShiftEditCapacityModal(shift)
            )
        else:
            await i.response.send_modal(
                ShiftEditModal(shift)
            )

    @discord.ui.button(
        label="UPRAVIT INFORMACE",
        emoji="📝",
        style=discord.ButtonStyle.primary
    )
    async def details(self, i, b):

        await self.open_editor(i, False)

    @discord.ui.button(
        label="UPRAVIT KAPACITU",
        emoji="👥",
        style=discord.ButtonStyle.success
    )
    async def capacity(self, i, b):

        await self.open_editor(i, True)


class ShiftEditCapacityModal(discord.ui.Modal):

    def __init__(self, shift):

        super().__init__(
            title="Vanilla | Úprava kapacity"
        )

        self.original = dict(shift)
        self.shift_id = shift["id"]
        self.inputs = {}

        for group, column in SHIFT_CAPACITY_COLUMNS.items():

            item = discord.ui.TextInput(
                label=f"Počet: {group}",
                default=str(shift[column]),
                max_length=2,
                required=True
            )

            self.inputs[group] = item
            self.add_item(item)

    async def on_submit(self, i):

        await defer(i)

        if not shift_management_allowed(i):

            return await respond(
                i, "❌ Pouze vedení."
            )

        try:

            capacities = {
                group: int(item.value.strip())
                for group, item in self.inputs.items()
            }

            if any(
                n < 0 or n > 50
                for n in capacities.values()
            ):
                raise ValueError()

            if sum(capacities.values()) == 0:
                raise ValueError()

        except ValueError:

            return await respond(
                i,
                "❌ Zadej čísla od 0 do 50. "
                "Celková kapacita musí být větší než 0."
            )

        g = i.guild.id
        promoted = []

        async with planned_shift_lock(g, self.shift_id):

            shift = planned_shift(g, self.shift_id)

            if (
                not shift
                or shift["status"] != "open"
                or shift["economy_session_id"] is not None
                or shift["starts_at"] <= time.time()
            ):
                return await respond(
                    i, "❌ Směnu už nelze upravit."
                )

            if any(
                shift[column] != self.original[column]
                for column in SHIFT_CAPACITY_COLUMNS.values()
            ):
                return await respond(
                    i,
                    "⚠️ Kapacita se mezitím změnila. "
                    "Otevři nový formulář."
                )

            occupancy = shift_occupancy(
                g, self.shift_id
            )

            for group, amount in capacities.items():

                occupied = occupancy[group]["occupied"]

                if amount < occupied:

                    return await respond(
                        i,
                        f"❌ {group}: již je přihlášeno "
                        f"{occupied} zaměstnanců. "
                        "Nejdříve uprav registrace."
                    )

            changes = [
                f"{group}: {shift[column]} → {capacities[group]}"
                for group, column in SHIFT_CAPACITY_COLUMNS.items()
                if shift[column] != capacities[group]
            ]

            if not changes:

                return await respond(
                    i, "ℹ️ Kapacita zůstala stejná."
                )

            try:

                with db:

                    db.execute(
                        """
                        UPDATE planned_shifts
                        SET security_capacity=?,
                            barman_capacity=?,
                            dancer_capacity=?,
                            dj_capacity=?
                        WHERE g=? AND id=?
                        """,
                        (
                            capacities["Security"],
                            capacities["Barman"],
                            capacities["Tanečnice"],
                            capacities["DJ"],
                            g,
                            self.shift_id
                        )
                    )

                    shift_add_history(
                        g,
                        self.shift_id,
                        "edited",
                        "Úprava kapacity: " + ", ".join(changes),
                        created_by=i.user.id
                    )

                    for group in capacities:

                        if capacities[group] > occupancy[group]["capacity"]:

                            promoted.extend(
                                shift_promote_reserves(
                                    i.guild,
                                    self.shift_id,
                                    group
                                )
                            )

            except Exception:

                logging.exception(
                    "Uprava kapacity smeny"
                )

                return await respond(
                    i,
                    "❌ Kapacitu se nepodařilo uložit."
                )

        await respond(
            i,
            "✅ Kapacita směny byla upravena.\n\n"
            + "\n".join(changes)
            + f"\n\n👥 Povolaní náhradníci: {len(promoted)}"
        )

        if promoted:

            await shift_notify_promoted(
                i.guild,
                self.shift_id,
                promoted
            )

        await shift_publish(
            i.guild,
            self.shift_id
        )

    async def on_error(self, i, error):

        logging.error(
            "Uprava kapacity smeny",
            exc_info=(
                type(error),
                error,
                error.__traceback__
            )
        )

        await respond(
            i, "❌ Chyba. Zkontroluj Railway logy."
        )



# VANILLA | NEAKTIVITA A ZMENA POZICE
WEEK_CHANNEL=1580731372547604480
RANK_CHANNEL=1580730359270613143
REWARD_CHANNEL=1580730406515376259
INACTIVE_CHANNEL=1580730447158186064
CAREER_CHANNEL=1580730489638223952
ACTIVITY_HISTORY_CHANNEL=1580730517261914182
from datetime import time as clock_time

with db:
    db.execute('''CREATE TABLE IF NOT EXISTS inactivity_state (
        g INTEGER, u INTEGER, first_seen INTEGER NOT NULL,
        last_activity INTEGER NOT NULL DEFAULT 0,
        level INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(g,u))''')

@tasks.loop(time=clock_time(18, 0, tzinfo=ZoneInfo('Europe/Prague')))
async def vanilla_inactivity():
    g = bot.get_guild(SERVER_ID)
    if not g:
        return
    now = int(time.time())
    for e in db.execute('SELECT * FROM employees WHERE g=?', (g.id,)).fetchall():
        try:
            m = g.get_member(e['u'])
            if not m or owner(m) or not position(m)[1]:
                continue
            last = one('SELECT MAX(ended_at) AS n FROM economy_shifts WHERE g=? AND u=?', (g.id,m.id))['n'] or 0
            with db:
                db.execute('INSERT OR IGNORE INTO inactivity_state(g,u,first_seen) VALUES(?,?,?)', (g.id,m.id,now))
            state = one('SELECT * FROM inactivity_state WHERE g=? AND u=?', (g.id,m.id))
            activity = max(last, e['started'] or 0)
            if activity > state['last_activity']:
                write('UPDATE inactivity_state SET last_activity=?,level=0 WHERE g=? AND u=?', (activity,g.id,m.id))
                level = 0
            else:
                level = state['level']
            if e['started'] or shift_has_absence(m.id,now):
                continue
            days = (now - (activity or state['first_seen'])) // 86400
            target_level = 14 if days >= 14 else 7 if days >= 7 else 3 if days >= 3 else 0
            if target_level <= level:
                continue
            em = discord.Embed(title='⚠️ VANILLA | NEAKTIVITA', description=f'{m.mention} • {e["name"]}\nPozice: {position(m)[0]}\nNeaktivita: {days} dní\nPlatná omluvenka: Ne', color=0xF0B232)
            if target_level == 3:
                await m.send(embed=em)
            else:
                ch = g.get_channel(INACTIVE_CHANNEL)
                if not ch:
                    continue
                if target_level == 14:
                    em.add_field(name='Doporučení', value='Vedení by mělo zvážit další působení zaměstnance.')
                await ch.send(embed=em)
            write('UPDATE inactivity_state SET level=? WHERE g=? AND u=?', (target_level,g.id,m.id))
        except Exception:
            logging.exception('Kontrola neaktivity zaměstnance')

@vanilla_inactivity.before_loop
async def vanilla_inactivity_ready():
    await bot.wait_until_ready()

@bot.listen('on_ready')
async def vanilla_start_inactivity():
    if not vanilla_inactivity.is_running():
        vanilla_inactivity.start()

@bot.tree.command(name='zmenit_pozici', description='Povýší nebo degraduje zaměstnance.')
@discord.app_commands.choices(pozice=[discord.app_commands.Choice(name=n,value=n) for n in RATES])
async def vanilla_change_position(i: discord.Interaction, clen: discord.Member, pozice: str):
    await career_change(i, clen, pozice)

async def career_change(i, clen, pozice):
    if not i.response.is_done(): await defer(i)
    if not i.guild or i.guild.id != SERVER_ID or not owner(i.user):
        return await respond(i,'Pouze vedení.')
    g = i.guild
    async with lock(g.id,clen.id):
        e = employee(g.id,clen.id)
        if not e or owner(clen) or clen.bot or career_dismissed(g.id,clen.id):
            return await respond(i,'Nelze změnit pozici tohoto člena.')
        if e['started']:
            return await respond(i,'Nejdříve ukonči pracovní dobu zaměstnance.')
        old = position(clen)[0]
        aliases = {'Hlavní barman': ('Hlavní barman','Hl.barman')}
        new_role = next((role(g,n) for n in aliases.get(pozice,(pozice,)) if role(g,n)),None)
        group_names = ['Vanilla Tým']
        if 'security' in pozice.casefold(): group_names.append('Sekuriťáci')
        if 'barman' in pozice.casefold(): group_names.append('Barman/ky')
        if pozice == 'Tanečnice': group_names.append('Tanečnice.')
        groups = [role(g,n) for n in group_names]
        if not new_role or not all(groups):
            return await respond(i,'Chybí potřebná role na serveru.')
        managed = {n.casefold() for n in RATES} | {'hl.barman','sekuriťáci','barman/ky','tanečnice.','vanilla tým'}
        desired = set(groups+[new_role])
        remove = [r for r in clen.roles if r.name.casefold() in managed and r not in desired]
        add = [r for r in desired if r not in clen.roles]
        if any(r.managed or r >= g.me.top_role for r in remove+add):
            return await respond(i,'Bot nemá dostatečně vysokou roli.')
        try:
            if add: await clen.add_roles(*add,reason=f'Změna pozice: {i.user}')
            if remove: await clen.remove_roles(*remove,reason=f'Změna pozice: {i.user}')
            clen = await g.fetch_member(clen.id)
            await folder(g,clen,e['name'])
        except discord.HTTPException:
            logging.exception('Změna pracovní pozice')
            return await respond(i,'Změna nebyla dokončena. Zkontroluj role a oprávnění; část změn již mohla proběhnout.')
        write('INSERT INTO career_history(g,u,actor,detail,stamp) VALUES(?,?,?,?,?)',(g.id,clen.id,i.user.id,f'{old} → {pozice}',int(time.time())))
        em = discord.Embed(title='🦄 VANILLA | ZMĚNA POZICE',description=f'{clen.mention}\n{old} → {pozice}\nNová sazba: {money(RATES[pozice])}/h\nZměnil: {i.user.mention}',color=COLOR)
        for ch in (g.get_channel(employee(g.id,clen.id)['channel']),g.get_channel(ACTIVITY_HISTORY_CHANNEL)):
            if ch:
                try: await ch.send(embed=em)
                except discord.HTTPException: logging.exception('Oznámení změny pozice')
        await respond(i,f'✅ {old} → {pozice}. Výplaty zůstaly zachované.')


# VANILLA | BODY AKTIVITY A ODMENY
ACTIVITY_REWARDS = {50: 25000, 100: 60000, 200: 150000}
with db:
    db.execute("""CREATE TABLE IF NOT EXISTS activity_events (
        g INTEGER,u INTEGER,shift_id INTEGER,points INTEGER,kind TEXT,stamp INTEGER,
        PRIMARY KEY(g,u,shift_id))""")
    db.execute("""CREATE TABLE IF NOT EXISTS activity_rewards (
        id INTEGER PRIMARY KEY,g INTEGER,u INTEGER,points INTEGER,amount INTEGER,
        status TEXT DEFAULT 'pending',stamp INTEGER,reviewer INTEGER)""")
    db.execute("""CREATE TABLE IF NOT EXISTS activity_reminders (
        g INTEGER,shift_id INTEGER,u INTEGER,stage INTEGER,PRIMARY KEY(g,shift_id,u,stage))""")
    db.execute("""CREATE TABLE IF NOT EXISTS activity_config (key TEXT PRIMARY KEY,value INTEGER)""")
    db.execute("INSERT OR IGNORE INTO activity_config VALUES('start',?)",(int(time.time()),))

def activity_balance(g,u):
    total = 0
    for r in db.execute('SELECT points FROM activity_events WHERE g=? AND u=? ORDER BY stamp,shift_id',(g,u)):
        total = max(0,total+r['points'])
    spent = one("SELECT COALESCE(SUM(points),0) n FROM activity_rewards WHERE g=? AND u=? AND status IN ('pending','paid')",(g,u))['n']
    return max(0,total-spent)

def activity_score_shift(g,shift_id,stamp):
    shift = planned_shift(g,shift_id)
    if shift['starts_at'] < one("SELECT value FROM activity_config WHERE key='start'")['value']:
        return
    for r in shift_registrations(g,shift_id):
        a, c = r['attendance_status'],r['confirmation_result']
        if a == 'excused' or shift_has_absence(r['u'],shift['starts_at']): pts=0
        elif a == 'attended' and c == 'accepted': pts=10
        elif c == 'declined': pts=2
        elif c == 'timeout': pts=-5
        elif c == 'accepted' and a == 'absent': pts=-15
        else: pts=0
        db.execute('INSERT OR IGNORE INTO activity_events VALUES(?,?,?,?,?,?)',(g,r['u'],shift_id,pts,a or 'unknown',stamp))

class ActivityRewardView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=120)
    @discord.ui.select(placeholder='Vyber odměnu',options=[discord.SelectOption(label=f'{p} bodů — {money(a)}',value=str(p)) for p,a in ACTIVITY_REWARDS.items()])
    async def reward(self,i,select):
        await defer(i)
        if not i.guild or not employee(i.guild.id,i.user.id) or career_dismissed(i.guild.id,i.user.id): return await respond(i,'Pouze zaměstnanci.')
        p=int(select.values[0]); g=i.guild.id; u=i.user.id
        with db:
            if activity_balance(g,u)<p: return await respond(i,'Nemáš dostatek bodů.')
            rid=db.execute('INSERT INTO activity_rewards(g,u,points,amount,stamp) VALUES(?,?,?,?,?)',(g,u,p,ACTIVITY_REWARDS[p],int(time.time()))).lastrowid
        ch=i.guild.get_channel(REWARD_CHANNEL)
        if ch:
            try: await ch.send(f'🎁 Žádost #{rid}: {i.user.mention} — {money(ACTIVITY_REWARDS[p])}. Vedení: /aktivita_odmena')
            except discord.HTTPException: logging.exception('Oznámení odměny')
        await respond(i,f'Žádost #{rid} čeká na schválení.')

@bot.tree.command(name='moje_aktivita',description='Body a odměny zaměstnance')
async def activity_me(i:discord.Interaction):
    await activity_show(i)

async def activity_show(i):
    if not i.guild or not employee(i.guild.id,i.user.id) or career_dismissed(i.guild.id,i.user.id): return await respond(i,'Pouze zaměstnanci.')
    await i.response.send_message(f'🦄 VANILLA | MOJE AKTIVITA\nBody: {activity_balance(i.guild.id,i.user.id)}',view=ActivityRewardView(),ephemeral=True)

@bot.tree.command(name='aktivita_odmena',description='Schválí nebo zamítne žádost o odměnu')
async def activity_review(i:discord.Interaction, zadost:int, schvalit:bool):
    await defer(i)
    if not i.guild or not owner(i.user): return await respond(i,'Pouze vedení.')
    g=i.guild.id; now=int(time.time())
    with db:
        r=one("SELECT * FROM activity_rewards WHERE id=? AND g=? AND status='pending'",(zadost,g))
        if not r: return await respond(i,'Žádost nenalezena nebo již vyřízena.')
        if schvalit:
            if not economy_cash_initialized(g): return await respond(i,'Nejdříve nastav kasu.')
            before=economy_cash_balance(g); after=before-r['amount']
            if after<0: return await respond(i,'Nedostatek peněz v kase.')
            db.execute('UPDATE economy_cash SET balance=?,updated_at=?,updated_by=? WHERE g=?',(after,now,i.user.id,g))
            db.execute('INSERT INTO economy_cash_history(g,type,amount,balance_before,balance_after,description,created_by,created_at,source_key) VALUES(?,?,?,?,?,?,?,?,?)',(g,'activity_reward',r['amount'],before,after,'Odměna aktivity',i.user.id,now,f'activity:{zadost}'))
        db.execute('UPDATE activity_rewards SET status=?,reviewer=? WHERE id=?',('paid' if schvalit else 'rejected',i.user.id,zadost))
    ch=i.guild.get_channel(ACTIVITY_HISTORY_CHANNEL)
    if ch:
        try: await ch.send(f"Odměna #{zadost}: {'schválena' if schvalit else 'zamítnuta'} • {i.user.mention}")
        except discord.HTTPException: logging.exception('Historie odměny')
    await respond(i,'Odměna zaevidována v kase; peníze předej ve hře.' if schvalit else 'Zamítnuto, body uvolněny.')

@tasks.loop(seconds=60)
async def activity_reminder_loop():
    g=bot.get_guild(SERVER_ID)
    if not g:return
    now=int(time.time())
    for r in db.execute("SELECT r.*,s.starts_at FROM shift_registrations r JOIN planned_shifts s ON s.id=r.shift_id AND s.g=r.g WHERE r.g=? AND s.status='open' AND r.status='registered' AND r.confirmation_deadline>? AND r.confirmation_message IS NOT NULL",(g.id,now)).fetchall():
        if shift_has_absence(r['u'],r['starts_at']):continue
        left=r['confirmation_deadline']-now
        stage=2 if left<=180 else 1 if left<=600 else 0
        if not stage:continue
        if one('SELECT 1 FROM activity_reminders WHERE g=? AND shift_id=? AND u=? AND stage=?',(g.id,r['shift_id'],r['u'],stage)):continue
        ch=g.get_channel(r['confirmation_channel'] or 0)
        if not ch:continue
        try:
            await ch.send(f"<@{r['u']}> ⚠️ Potvrď účast: https://discord.com/channels/{g.id}/{ch.id}/{r['confirmation_message']} — do <t:{r['confirmation_deadline']}:R>.",delete_after=max(1,left),allowed_mentions=discord.AllowedMentions(users=True,roles=False,everyone=False))
            write('INSERT OR IGNORE INTO activity_reminders VALUES(?,?,?,?)',(g.id,r['shift_id'],r['u'],stage))
        except discord.HTTPException:logging.exception('Připomínka účasti')

@bot.listen('on_ready')
async def activity_ready():
    if not activity_reminder_loop.is_running():activity_reminder_loop.start()


# VANILLA | PERSONALNI PANEL A TYDENNI PREHLED
CAREER_LADDERS = [('Zk.security','Security','Vedení Security'), ('Zk.barman','Barman','Hlavní barman')]

class CareerPositionView(discord.ui.View):
    def __init__(self, member):
        super().__init__(timeout=120)
        self.member=member
        sel=discord.ui.Select(placeholder='Nová pracovní pozice', options=[discord.SelectOption(label=n) for n in RATES])
        sel.callback=self.choose
        self.add_item(sel)
    async def choose(self,i):
        await career_change(i,self.member,self.children[0].values[0])

class CareerMemberView(EmployeePicker):
    async def selected(self,i,m):
        pos=position(m)[0]
        if self.action=='change':
            return await i.response.send_message('Vyber novou pozici:',view=CareerPositionView(m),ephemeral=True)
        if self.action=='history':
            return await career_history(i,m)
        if self.action=='fire':
            return await i.response.send_message(f'Opravdu propustit {m.mention}? Nejprve musí být vyplacena mzda.',view=CareerFireView(m.id,i.user.id),ephemeral=True)
        if self.action=='stats':
            rows=db.execute('SELECT kind,points FROM activity_events WHERE g=? AND u=?',(i.guild.id,m.id)).fetchall()
            return await respond(i,f'{m.mention} | {pos} | Body: {activity_balance(i.guild.id,m.id)} | Evidované směny: {len(rows)} | Striky: '+str(one('SELECT COUNT(*) n FROM strikes WHERE g=? AND u=? AND active=1',(i.guild.id,m.id))['n']))
        for ladder in CAREER_LADDERS:
            if pos in ladder:
                n=ladder.index(pos)+(1 if self.action=='up' else -1)
                if 0<=n<len(ladder): return await career_change(i,m,ladder[n])
        await respond(i,'Zaměstnanec již dosáhl nejvyšší možné pozice ve svém oddělení.' if self.action=='up' else 'Zaměstnanec již nemá nižší stupeň ve svém oddělení.')

class CareerPanel(discord.ui.View):
    def __init__(self): super().__init__(timeout=None)
    @discord.ui.button(label='POVÝŠIT',style=discord.ButtonStyle.success,custom_id='career:up')
    async def up(self,i,b): await self.pick(i,'up')
    @discord.ui.button(label='DEGRADOVAT',style=discord.ButtonStyle.danger,custom_id='career:down')
    async def down(self,i,b): await self.pick(i,'down')
    @discord.ui.button(label='ZMĚNIT POZICI',custom_id='career:change')
    async def change(self,i,b): await self.pick(i,'change')
    @discord.ui.button(label='STATISTIKY',custom_id='career:stats')
    async def stats(self,i,b): await self.pick(i,'stats')
    @discord.ui.button(label='HISTORIE',custom_id='career:history',row=1)
    async def history(self,i,b): await self.pick(i,'history')
    @discord.ui.button(label='PROPUSTIT',style=discord.ButtonStyle.danger,custom_id='career:fire',row=1)
    async def fire(self,i,b): await self.pick(i,'fire')
    @discord.ui.button(label='DOPORUČENÍ',custom_id='career:recommend',row=1)
    async def recommend(self,i,b):
        if not owner(i.user): return await respond(i,'Pouze vedení.')
        await i.response.send_message(embed=control_rec_embed(i.guild),ephemeral=True)
    async def pick(self,i,action):
        if not owner(i.user): return await respond(i,'Pouze vedení.')
        await open_employee_picker(i, action, CareerMemberView)

@bot.tree.command(name='nastavit_karieru',description='Vytvoří personální panel')
async def career_setup(i:discord.Interaction):
    await defer(i)
    if not i.guild or not owner(i.user): return await respond(i,'Pouze vedení.')
    ch=i.guild.get_channel(CAREER_CHANNEL)
    if not ch: return await respond(i,'Kanál nenalezen.')
    await ch.send(embed=discord.Embed(title='🦄 VANILLA | PERSONÁLNÍ MANAGEMENT',description='Vyber akci pro správu zaměstnanců.',color=COLOR),view=CareerPanel())
    await respond(i,'Panel vytvořen.')

with db:
    db.execute('CREATE TABLE IF NOT EXISTS activity_publications (g INTEGER,kind TEXT,period TEXT,message INTEGER,PRIMARY KEY(g,kind,period))')

@tasks.loop(minutes=10)
async def activity_public_loop():
    async with activity_panel_lock:
        await activity_public_update()

async def activity_public_update():
    g=bot.get_guild(SERVER_ID)
    if not g:return
    now=datetime.now(ZoneInfo('Europe/Prague'))
    rows=[(e['u'],activity_balance(g.id,e['u'])) for e in db.execute('SELECT u FROM employees WHERE g=?',(g.id,)) if g.get_member(e['u']) and not owner(g.get_member(e['u'])) and not career_dismissed(g.id,e['u'])]
    rows.sort(key=lambda x:(-x[1],x[0]))
    ch=g.get_channel(RANK_CHANNEL)
    if ch:
        em=discord.Embed(title='🏆 VANILLA | ŽEBŘÍČEK AKTIVITY',description='\n'.join(f'{j}. <@{u}> — {p} bodů' for j,(u,p) in enumerate(rows[:20],1)) or 'Zatím bez zaměstnanců.',color=COLOR)
        old=one("SELECT message FROM activity_publications WHERE g=? AND kind='rank' AND period='current'",(g.id,))
        try:
            msg=await ch.fetch_message(old['message']) if old else None
            if msg: await msg.edit(embed=em)
        except discord.NotFound: msg=None
        if not msg:
            msg=await ch.send(embed=em,allowed_mentions=discord.AllowedMentions.none())
            write("INSERT OR REPLACE INTO activity_publications VALUES(?,'rank','current',?)",(g.id,msg.id))
    if now.weekday()!=6 or now.hour<20:return
    period=now.strftime('%G-%V')
    if one("SELECT 1 FROM activity_publications WHERE g=? AND kind='week' AND period=?",(g.id,period)):return
    start=int(now.replace(hour=0,minute=0,second=0,microsecond=0).timestamp())-6*86400
    scores=db.execute('SELECT u,SUM(points) n FROM activity_events WHERE g=? AND stamp>=? GROUP BY u ORDER BY n DESC,u',(g.id,start)).fetchall()
    winner=next((r for r in scores if r['n']>0 and any(u==r['u'] for u,p in rows)),None)
    ch=g.get_channel(WEEK_CHANNEL)
    if not ch:return
    if winner:
        msg=await ch.send(f"🏆 Zaměstnanec týdne: <@{winner['u']}> • {winner['n']} bodů. Odměna $75 000 čeká na schválení vedením.")
        with db:
            db.execute('INSERT INTO activity_rewards(g,u,points,amount,stamp) VALUES(?,?,0,75000,?)',(g.id,winner['u'],int(time.time())))
            rid=db.execute('SELECT last_insert_rowid()').fetchone()[0]
            db.execute("INSERT INTO activity_publications VALUES(?,'week',?,?)",(g.id,period,msg.id))
        rc=g.get_channel(REWARD_CHANNEL)
        if rc: await rc.send(f'🏆 Odměna zaměstnance týdne #{rid}: /aktivita_odmena')
    else:
        msg=await ch.send('Tento týden nebyl vybrán zaměstnanec týdne.')
        write("INSERT INTO activity_publications VALUES(?,'week',?,?)",(g.id,period,msg.id))

@bot.listen('on_ready')
async def career_ready():
    if not getattr(bot,'career_registered',False):
        bot.add_view(CareerPanel())
        bot.career_registered=True
    if not activity_public_loop.is_running():activity_public_loop.start()


with db:
    db.execute("CREATE TABLE IF NOT EXISTS career_history (id INTEGER PRIMARY KEY, g INTEGER,u INTEGER,actor INTEGER,detail TEXT,stamp INTEGER)")
    db.execute("CREATE TABLE IF NOT EXISTS career_dismissed (g INTEGER,u INTEGER,stamp INTEGER,PRIMARY KEY(g,u))")

def career_dismissed(g,u):
    return bool(one('SELECT 1 FROM career_dismissed WHERE g=? AND u=?',(g,u)))

async def career_history(i,m):
    rows=db.execute('SELECT * FROM career_history WHERE g=? AND u=? ORDER BY id DESC LIMIT 10',(i.guild.id,m.id)).fetchall()
    events=db.execute('SELECT * FROM activity_events WHERE g=? AND u=? ORDER BY stamp DESC LIMIT 10',(i.guild.id,m.id)).fetchall()
    em=discord.Embed(title='📋 VANILLA | HISTORIE',description=m.mention,color=COLOR)
    em.add_field(name='Personální změny',value='\n'.join(f"<t:{r['stamp']}:d> • {r['detail']} • <@{r['actor']}>" for r in rows)[:1024] or 'Bez záznamů',inline=False)
    em.add_field(name='Aktivita',value='\n'.join(f"<t:{r['stamp']}:d> • {r['kind']} • {r['points']:+d} bodů" for r in events)[:1024] or 'Bez záznamů',inline=False)
    await i.response.send_message(embed=em,ephemeral=True)

class CareerFireView(discord.ui.View):
    def __init__(self,u,actor):
        super().__init__(timeout=120)
        self.u,self.actor=u,actor
    @discord.ui.button(label='POTVRDIT PROPUŠTĚNÍ',style=discord.ButtonStyle.danger)
    async def confirm(self,i,b):
        await defer(i)
        if not i.guild or i.user.id!=self.actor or not owner(i.user): return await respond(i,'Bez oprávnění.')
        g=i.guild
        async with lock(g.id,self.u):
            m=await g.fetch_member(self.u)
            e=employee(g.id,self.u)
            if not e or owner(m) or career_dismissed(g.id,m.id): return await respond(i,'Nelze propustit.')
            if e['started'] or e['earned']>paid(g.id,m.id): return await respond(i,'Nejdříve ukonči směnu a vyplať mzdu.')
            if one("SELECT 1 FROM activity_rewards WHERE g=? AND u=? AND status='pending'",(g.id,m.id)): return await respond(i,'Nejdříve vyřiď čekající odměny.')
            if one("SELECT 1 FROM shift_registrations r JOIN planned_shifts s ON s.id=r.shift_id AND s.g=r.g WHERE r.g=? AND r.u=? AND s.status='open' AND r.status IN ('registered','confirmed','reserve')",(g.id,m.id)): return await respond(i,'Nejdříve odeber zaměstnance z otevřené plánované směny.')
            names={n.casefold() for n in RATES}|{'hl.barman','sekuriťáci','barman/ky','tanečnice.','vanilla tým'}
            roles=[r for r in m.roles if r.name.casefold() in names]
            if any(r.managed or r>=g.me.top_role for r in roles): return await respond(i,'Bot nemá oprávnění odebrat role.')
            ch=g.get_channel(e['channel'] or 0)
            try:
                if roles: await m.remove_roles(*roles,reason='Propuštění Vanilla')
                if ch:
                    ow=ch.overwrites_for(m)
                    ow.update(view_channel=False,send_messages=False,create_public_threads=False,create_private_threads=False,send_messages_in_threads=False)
                    await ch.set_permissions(m,overwrite=ow)
            except discord.HTTPException:
                logging.exception('Propuštění')
                return await respond(i,'Propuštění nedokončeno, zkontroluj role a oprávnění.')
            with db:
                db.execute('INSERT INTO career_dismissed VALUES(?,?,?)',(g.id,m.id,int(time.time())))
                db.execute('INSERT INTO career_history(g,u,actor,detail,stamp) VALUES(?,?,?,?,?)',(g.id,m.id,i.user.id,'Propuštění',int(time.time())))
            try: await m.send('Tvé zaměstnání ve Vanilla Unicorn bylo ukončeno vedením.')
            except discord.HTTPException: pass
            log=g.get_channel(ACTIVITY_HISTORY_CHANNEL)
            if log:
                try: await log.send(f'Propuštění: {m.mention} • {i.user.mention}')
                except discord.HTTPException: logging.exception('Historie propuštění')
            self.stop()
            await respond(i,'Zaměstnanec propuštěn. Historie a složka zachovány pro vedení.')
    @discord.ui.button(label='ZRUŠIT',style=discord.ButtonStyle.secondary)
    async def cancel(self,i,b):
        if i.user.id!=self.actor: return await respond(i,'Bez oprávnění.')
        self.stop()
        await i.response.edit_message(content='Propuštění zrušeno.',view=None)



@bot.tree.command(name='obnovit_zamestnance',description='Obnoví propuštěného zaměstnance po ručním přidělení role')
async def career_rehire(i:discord.Interaction,clen:discord.Member):
    await defer(i)
    if not i.guild or not owner(i.user): return await respond(i,'Pouze vedení.')
    if not career_dismissed(i.guild.id,clen.id) or not position(clen)[1] or not absence_employee(clen): return await respond(i,'Nejdříve přiděl pracovní roli a Vanilla Tým.')
    e=employee(i.guild.id,clen.id)
    write('DELETE FROM career_dismissed WHERE g=? AND u=?',(i.guild.id,clen.id))
    await folder(i.guild,clen,e['name'])
    write('INSERT INTO career_history(g,u,actor,detail,stamp) VALUES(?,?,?,?,?)',(i.guild.id,clen.id,i.user.id,'Obnovení zaměstnance',int(time.time())))
    await respond(i,'Zaměstnanec obnoven.')

# VANILLA | CONTROL CENTER
CONTROL_CHANNEL=1580739008626167858
RATING_CHANNEL=1580739050938306661
RECOMMEND_CHANNEL=1580739087688798310
REPORT_CHANNEL=1580739125575811262
BACKUP_CHANNEL=1580739342572331160
with db:
    db.execute('CREATE TABLE IF NOT EXISTS control_ratings(id INTEGER PRIMARY KEY,g INTEGER,u INTEGER,actor INTEGER,stars INTEGER,note TEXT,stamp INTEGER)')
    db.execute('CREATE TABLE IF NOT EXISTS control_posts(g INTEGER,kind TEXT,period TEXT,message INTEGER,PRIMARY KEY(g,kind,period))')

def control_members(g):
    return [(e,m) for e in db.execute('SELECT * FROM employees WHERE g=?',(g.id,)).fetchall() if (m:=g.get_member(e['u'])) and not owner(m) and position(m)[1] and not career_dismissed(g.id,m.id)]

def control_scores(g,u):
    now=int(time.time()); start=now-28*86400
    rows=db.execute("SELECT r.* FROM shift_registrations r JOIN planned_shifts s ON s.id=r.shift_id AND s.g=r.g WHERE r.g=? AND r.u=? AND s.status='closed' AND s.starts_at>=?",(g,u,start)).fetchall()
    rows=[r for r in rows if r['attendance_status'] in ('attended','absent') and r['confirmation_result']!='declined']
    confirmed=[r for r in rows if r['confirmation_result'] in ('accepted','timeout')]
    hours=(one('SELECT COALESCE(SUM(seconds),0) n FROM economy_shifts WHERE g=? AND u=? AND ended_at>=?',(g,u,start))['n'])/3600
    rating=one('SELECT stars FROM control_ratings WHERE g=? AND u=? ORDER BY id DESC LIMIT 1',(g,u))
    strikes=one('SELECT COUNT(*) n FROM strikes WHERE g=? AND u=? AND active=1',(g,u))['n']
    score=round((30*sum(r['attendance_status']=='attended' for r in rows)/len(rows) if rows else 0)+min(25,hours/20*25)+(20*sum(r['confirmation_result']=='accepted' for r in confirmed)/len(confirmed) if confirmed else 0)+(rating['stars']*3 if rating else 0)+max(0,10-5*strikes))
    return score,hours,len(rows),strikes,rating['stars'] if rating else None

def control_recommend(g):
    out=[]
    for e,m in control_members(g):
        score,hours,n,strikes,stars=control_scores(g.id,m.id)
        pos=position(m)[0]; nextpos=next((l[l.index(pos)+1] for l in CAREER_LADDERS if pos in l[:-1]),None)
        state=one('SELECT * FROM inactivity_state WHERE g=? AND u=?',(g.id,m.id))
        last=one('SELECT MAX(ended_at) n FROM economy_shifts WHERE g=? AND u=?',(g.id,m.id))['n'] or (state['first_seen'] if state else int(time.time()))
        days=(int(time.time())-last)//86400
        if not e['started'] and days>=7 and not shift_has_absence(m.id,int(time.time())): action=f'Kontrola neaktivity ({days} dní)'
        elif strikes>=3: action='Personální kontrola (striky)'
        elif n>=3 and score>=85 and not strikes and nextpos: action=f'Povýšení → {nextpos}'
        elif n>=3 and score>=80 and not strikes: action='Prémie'
        elif n>=3 and score<40: action='Prověřit výkon / degradaci'
        else: action='Bez doporučení / málo dat'
        out.append((score,e,m,action,hours,n,strikes,stars))
    return sorted(out,key=lambda r:-r[0])

def control_embed(g):
    members=control_members(g); active=[e for e,m in members if e['started']]
    em=discord.Embed(title='🦄 VANILLA | CONTROL CENTER',description='🟢 OPEN' if economy_session(g.id) else '🔴 CLOSED',color=COLOR)
    for name,value in [('Zaměstnanci',len(members)),('Právě pracují',len(active)),('Kasa',money(economy_cash_balance(g.id))),('Nevyplacené mzdy',money(economy_unpaid_wages(g.id)['total'])),('Čekající odměny',one("SELECT COUNT(*) n FROM activity_rewards WHERE g=? AND status='pending'",(g.id,))['n'])]: em.add_field(name=name,value=str(value))
    em.add_field(name='Aktivní pracovní doba',value='\n'.join(f"{e['name']} • {duration(max(0,int(time.time())-e['started']))} • {money(max(0,int(time.time())-e['started'])*(e['rate'] or 0)//3600)}" for e in active)[:1024] or 'Nikdo',inline=False)
    return em

def control_rec_embed(g):
    rows=control_recommend(g)
    em=discord.Embed(title='📈 VANILLA | DOPORUČENÍ VEDENÍ',description='Posledních 28 dní • pouze doporučení, rozhoduje vedení. Hodiny: plný počet při 20 h. Bez hodnocení či docházky nejsou přiděleny body za chybějící údaje.',color=COLOR)
    for score,e,m,action,hours,n,strikes,stars in rows[:20]: em.add_field(name=f"{e['name']} • {score}/100"[:256],value=f'{action}\n{hours:.1f} h | {n} směn | {strikes} striků | hodnocení {stars or "—"}',inline=False)
    if len(rows)>20: em.set_footer(text='Prvních 20 podle skóre; individuální statistiky jsou v personálním panelu.')
    return em

class ControlRatingModal(discord.ui.Modal,title='Hodnocení zaměstnance'):
    stars=discord.ui.TextInput(label='Hvězdičky 1–5',max_length=1)
    note=discord.ui.TextInput(label='Soukromá poznámka',style=discord.TextStyle.paragraph,max_length=500,required=False)
    def __init__(self,u,actor):
        super().__init__(); self.u=u; self.actor=actor
    async def on_submit(self,i):
        if not i.guild or not owner(i.user) or i.user.id!=self.actor: return await respond(i,'Bez oprávnění.')
        if str(self.stars) not in ('1','2','3','4','5'): return await respond(i,'Zadej číslo 1–5.')
        write('INSERT INTO control_ratings(g,u,actor,stars,note,stamp) VALUES(?,?,?,?,?,?)',(i.guild.id,self.u,i.user.id,int(str(self.stars)),str(self.note),int(time.time())))
        ch=i.guild.get_channel(RATING_CHANNEL)
        if ch: await ch.send(embed=discord.Embed(title='⭐ Hodnocení',description=f'<@{self.u}> • {self.stars}/5\n{self.note}\nHodnotil: {i.user.mention}',color=COLOR),allowed_mentions=discord.AllowedMentions.none())
        await respond(i,'Hodnocení uloženo.')

class ControlRatingPicker(EmployeePicker):
    async def selected(self,i,m): await i.response.send_modal(ControlRatingModal(m.id,i.user.id))

class ControlPanel(discord.ui.View):
    def __init__(self): super().__init__(timeout=None)
    async def interaction_check(self,i):
        if i.guild and i.guild.id==SERVER_ID and owner(i.user): return True
        await respond(i,'Pouze vedení.'); return False
    @discord.ui.button(label='OTEVŘÍT',style=discord.ButtonStyle.success,custom_id='control:open')
    async def opening(self,i,b): await economy_open(i)
    @discord.ui.button(label='UZAVŘÍT',style=discord.ButtonStyle.danger,custom_id='control:close')
    async def closing(self,i,b): await economy_close(i)
    @discord.ui.button(label='HODNOTIT',custom_id='control:rating')
    async def rating(self,i,b): await open_employee_picker(i,'rating',ControlRatingPicker)
    @discord.ui.button(label='DOPORUČENÍ',custom_id='control:recommend')
    async def recommend(self,i,b): await i.response.send_message(embed=control_rec_embed(i.guild),ephemeral=True)
    @discord.ui.button(label='PERSONÁLNÍ PANEL',custom_id='control:career')
    async def career(self,i,b): await i.response.send_message('Personální management',view=CareerPanel(),ephemeral=True)
    @discord.ui.button(label='STRIKY',custom_id='control:strikes',row=1)
    async def strikes(self,i,b): await open_strikes(i,'add')
    @discord.ui.button(label='EKONOMIKA',custom_id='control:economy',row=1)
    async def economy(self,i,b): await economy_status(i)
    @discord.ui.button(label='REPORT',custom_id='control:report',row=1)
    async def report(self,i,b): await i.response.send_message(embed=economy_weekly_embed(i.guild.id),ephemeral=True)
    @discord.ui.button(label='ODMĚNY',custom_id='control:rewards',row=1)
    async def rewards(self,i,b): await respond(i,f'Žádosti: <#{REWARD_CHANNEL}> • schválení /aktivita_odmena')
    @discord.ui.button(label='SMĚNY',custom_id='control:shifts',row=1)
    async def shifts(self,i,b): await respond(i,f'Správa směn: <#{SHIFT_MANAGEMENT_CHANNEL}>')

class PersonnelManagementView(SafeView):
    def __init__(self): super().__init__(timeout=300)
    async def interaction_check(self,i):
        if strikes_allowed(i): return True
        await respond(i,'Pouze vedení.'); return False
    @discord.ui.button(label='DOPORUČENÍ',emoji='📈',row=0)
    async def recommendations(self,i,b): await i.response.send_message(embed=control_rec_embed(i.guild),ephemeral=True)
    @discord.ui.button(label='ZAMĚSTNANCI / HISTORIE',emoji='👥',row=0)
    async def career(self,i,b): await i.response.send_message('Personální management',view=CareerPanel(),ephemeral=True)
    @discord.ui.button(label='HODNOCENÍ',emoji='⭐',row=1)
    async def rating(self,i,b): await open_employee_picker(i,'rating',ControlRatingPicker)
    @discord.ui.button(label='STRIKY',emoji='⚠️',row=1)
    async def strikes(self,i,b): await i.response.send_message(f'Správa striků: <#{STRIKES_CHANNEL}>',ephemeral=True)
    @discord.ui.button(label='ODMĚNY',emoji='🎁',row=2)
    async def rewards(self,i,b): await respond(i,f'Žádosti: <#{REWARD_CHANNEL}> • /aktivita_odmena')
    @discord.ui.button(label='AKTIVITA',emoji='🏆',row=2)
    async def activity(self,i,b): await respond(i,f'Žebříček: <#{RANK_CHANNEL}> • Neaktivita: <#{INACTIVE_CHANNEL}>')
    @discord.ui.button(label='KDO PRACUJE',emoji='🟢',row=3)
    async def workers(self,i,b): await i.response.send_message(embed=control_embed(i.guild),ephemeral=True)
    @discord.ui.button(label='TÝDENNÍ REPORT',emoji='📊',row=3)
    async def report(self,i,b): await i.response.send_message(embed=economy_weekly_embed(i.guild.id),ephemeral=True)


async def control_publish(g,channel,kind,period,embed,view=None,once=False):
    ch=g.get_channel(channel)
    if not ch: return
    old=one('SELECT message FROM control_posts WHERE g=? AND kind=? AND period=?',(g.id,kind,period))
    if old:
        if once:return
        try:
            msg=await ch.fetch_message(old['message']); await msg.edit(embed=embed,view=view); return
        except discord.NotFound: pass
    msg=await ch.send(embed=embed,view=view,allowed_mentions=discord.AllowedMentions.none())
    write('INSERT OR REPLACE INTO control_posts VALUES(?,?,?,?)',(g.id,kind,period,msg.id))

@bot.tree.command(name='nastavit_control_center',description='Vytvoří nebo aktualizuje hlavní panel')
async def control_setup(i:discord.Interaction):
    if not i.guild or i.guild.id!=SERVER_ID or not owner(i.user):return await respond(i,'Pouze vedení.')
    await nastavit_ekonomiku.callback(i)

@tasks.loop(minutes=1)
async def control_loop():
    g=bot.get_guild(SERVER_ID)
    if not g:return
    now=datetime.now(ZoneInfo('Europe/Prague'))
    if now.minute%10==0:
        try: await control_publish(g,RECOMMEND_CHANNEL,'recommend','current',control_rec_embed(g))
        except Exception: logging.exception('Doporučení')
    if now.weekday()==0:
        try: await control_publish(g,REPORT_CHANNEL,'report',(now-timedelta(days=7)).strftime('%G-%V'),economy_weekly_embed(g.id,1),once=True)
        except Exception: logging.exception('Týdenní report')
    # SQLite online backup, never post sensitive database contents to Discord.
    day=now.strftime('%Y-%m-%d'); dest=DATA/'backups'
    try:
        if not one("SELECT 1 FROM control_posts WHERE g=? AND kind='backup' AND period=?",(g.id,day)):
            dest.mkdir(exist_ok=True)
            for source,name in ((db,'vanilla'),(adb,'omluvenky')):
                target=dest/f'{name}-{day}.db'; tmp=target.with_suffix('.tmp')
                with sqlite3.connect(tmp) as copy: source.backup(copy)
                os.replace(tmp,target)
            write("INSERT OR REPLACE INTO control_posts VALUES(?,'backup',?,0)",(g.id,day))
            for path in dest.glob('*.db'):
                if path.stat().st_mtime<time.time()-14*86400:path.unlink()
            ch=g.get_channel(BACKUP_CHANNEL)
            if ch: await ch.send(f'💾 Záloha {day} uložena do /data/backups. Uchování 14 dní. Databáze se neposílá do Discordu.')
    except Exception: logging.exception('Záloha databáze')

@bot.listen('on_ready')
async def control_ready():
    if not getattr(bot,'control_registered',False):
        bot.control_registered=True
    if not control_loop.is_running():control_loop.start()


# VANILLA | STALE PANELY AKTIVITY
activity_panel_lock = asyncio.Lock()

def panel_employees(g):
    return [e for e in db.execute('SELECT * FROM employees WHERE g=?',(g.id,)) if (m:=g.get_member(e['u'])) and not owner(m) and position(m)[1] and not career_dismissed(g.id,m.id)]

def panel_inactive(g):
    now=int(time.time()); result=[]
    for e in panel_employees(g):
        if e['started'] or shift_has_absence(e['u'],now): continue
        last=one('SELECT MAX(ended_at) n FROM economy_shifts WHERE g=? AND u=?',(g.id,e['u']))['n']
        state=one('SELECT first_seen FROM inactivity_state WHERE g=? AND u=?',(g.id,e['u']))
        days=(now-(last or (state['first_seen'] if state else now)))//86400
        if days>=3: result.append((e['u'],days))
    return sorted(result,key=lambda x:-x[1])

def panel_lines(rows):
    return '\n'.join(rows)[:3900] or 'Zatím žádné záznamy.'

def panel_embed(title,description):
    em=discord.Embed(title=title,description=description,color=COLOR,timestamp=datetime.now(ZoneInfo('Europe/Prague')))
    em.set_footer(text='Vanilla Unicorn | Aktualizace každých 10 minut')
    return em

class ActivityPanelView(SafeView):
    def __init__(self,kind):
        super().__init__(timeout=None)
        actions={'reward':[('SCHVÁLIT ODMĚNU','approve'),('ZAMÍTNOUT','reject'),('HISTORIE ODMĚN','rewards')], 'inactive':[('ZOBRAZIT NEAKTIVNÍ','inactive'),('OMLUVENKY','absence')], 'history':[('VYBRAT ZAMĚSTNANCE','person'),('CELKOVÁ HISTORIE','history')], 'career':[('DOPORUČENÍ','recommend')]}
        for label,action in actions.get(kind,[]):
            b=discord.ui.Button(label=label,custom_id='activitypanel:'+action,style=discord.ButtonStyle.success if action=='approve' else discord.ButtonStyle.danger if action=='reject' else discord.ButtonStyle.secondary)
            async def cb(i,action=action):
                if not i.guild or not owner(i.user): return await respond(i,'Pouze vedení.')
                g=i.guild
                if action in ('approve','reject'):
                    rows=db.execute("SELECT * FROM activity_rewards WHERE g=? AND status='pending' ORDER BY id LIMIT 25",(g.id,)).fetchall()
                    if not rows:return await respond(i,'Žádné čekající žádosti.')
                    v=discord.ui.View(timeout=120)
                    s=discord.ui.Select(placeholder='Vyber žádost',options=[discord.SelectOption(label=f"#{r['id']} | {money(r['amount'])}",description=str(r['u']),value=str(r['id'])) for r in rows])
                    async def choose(j):
                        if j.user.id!=i.user.id or not owner(j.user):return await respond(j,'Bez oprávnění.')
                        await activity_review.callback(j,int(s.values[0]),action=='approve')
                    s.callback=choose;v.add_item(s)
                    return await i.response.send_message('Vyber žádost k vyřízení:',view=v,ephemeral=True)
                if action=='person':return await open_employee_picker(i,'history',CareerMemberView)
                if action=='recommend':return await i.response.send_message(embed=control_rec_embed(g),ephemeral=True)
                if action=='absence':
                    rows=adb.execute("SELECT * FROM omluvenky WHERE status='approved' ORDER BY id DESC LIMIT 20").fetchall()
                    lines=[f"<@{r['user_id']}> • {r['date_from']} – {r['date_to']}" for r in rows]
                elif action=='inactive':lines=[f'<@{u}> • {d} dní' for u,d in panel_inactive(g)]
                elif action=='rewards':lines=[f"#{r['id']} • <@{r['u']}> • {money(r['amount'])} • {r['status']}" for r in db.execute('SELECT * FROM activity_rewards WHERE g=? ORDER BY id DESC LIMIT 20',(g.id,))]
                else:lines=[f"<@{r['u']}> • {r['kind']} • {r['points']:+d} bodů" for r in db.execute('SELECT * FROM activity_events WHERE g=? ORDER BY stamp DESC LIMIT 30',(g.id,))]
                await i.response.send_message(embed=panel_embed('VANILLA | PŘEHLED',panel_lines(lines)),ephemeral=True)
            b.callback=cb;self.add_item(b)

async def publish_activity_panels(g):
    async with activity_panel_lock:
        now=datetime.now(ZoneInfo('Europe/Prague')); start=int((now.replace(hour=0,minute=0,second=0,microsecond=0)-timedelta(days=now.weekday())).timestamp())
        users={e['u'] for e in panel_employees(g)}
        scores=[r for r in db.execute('SELECT u,SUM(points) n FROM activity_events WHERE g=? AND stamp>=? GROUP BY u ORDER BY n DESC,u',(g.id,start)) if r['u'] in users and r['n']>0]
        pending=db.execute("SELECT * FROM activity_rewards WHERE g=? AND status='pending' ORDER BY id",(g.id,)).fetchall()
        inactive=panel_inactive(g)
        history=db.execute('SELECT * FROM activity_events WHERE g=? ORDER BY stamp DESC LIMIT 10',(g.id,)).fetchall()
        week=f"Aktuální favorit: <@{scores[0]['u']}> • {scores[0]['n']} bodů" if scores else 'Zatím bez favorita.'
        panels=[(WEEK_CHANNEL,'week',panel_embed('🏆 VANILLA | ZAMĚSTNANEC TÝDNE',week+'\nOdměna: $75 000\nVyhodnocení v neděli od 20:00'),None),
        (REWARD_CHANNEL,'reward',panel_embed('🎁 VANILLA | SCHVALOVÁNÍ ODMĚN',f"Čekající žádosti: **{len(pending)}**\nCelkem: **{money(sum(r['amount'] for r in pending))}**\n\n"+panel_lines([f"#{r['id']} • <@{r['u']}> • {money(r['amount'])}" for r in pending[:20]])),ActivityPanelView('reward')),
        (INACTIVE_CHANNEL,'inactive',panel_embed('⚠️ VANILLA | NEAKTIVITA',f"3–6 dní: {sum(3<=d<7 for u,d in inactive)}\n7–13 dní: {sum(7<=d<14 for u,d in inactive)}\n14+ dní: {sum(d>=14 for u,d in inactive)}\n\n"+panel_lines([f'<@{u}> • {d} dní' for u,d in inactive[:20]])),ActivityPanelView('inactive')),
        (CAREER_CHANNEL,'career',panel_embed('📈 VANILLA | KARIÉRNÍ MANAGEMENT','Správa pozic, statistiky a historie zaměstnanců.'),CareerPanel()),
        (ACTIVITY_HISTORY_CHANNEL,'history',panel_embed('📜 VANILLA | HISTORIE AKTIVITY',panel_lines([f"<@{r['u']}> • {r['kind']} • {r['points']:+d} bodů" for r in history])),ActivityPanelView('history'))]
        errors=[]
        for channel,kind,em,view in panels:
            try:
                if not g.get_channel(channel):raise ValueError('Kanál nenalezen')
                await control_publish(g,channel,'activity_panel_'+kind,'current',em,view)
            except Exception:
                errors.append(kind);logging.exception('Panel aktivity %s',kind)
        return errors

@bot.tree.command(name='nastavit_aktivitu',description='Vytvoří nebo aktualizuje všech šest panelů aktivity')
async def setup_activity_panels(i:discord.Interaction):
    if not i.guild or i.guild.id!=SERVER_ID or not owner(i.user):return await respond(i,'Pouze vedení.')
    await defer(i)
    write("INSERT OR REPLACE INTO activity_config VALUES('panels_enabled',1)")
    errors=await publish_activity_panels(i.guild)
    try:
        # Existing leaderboard uses its own stored message ID.
        if not i.guild.get_channel(RANK_CHANNEL):raise ValueError('Kanál nenalezen')
        async with activity_panel_lock:
            await activity_public_update()
    except Exception:
        errors.append('rank');logging.exception('Žebříček')
    await respond(i,'Panely aktualizovány.' if not errors else 'Nepodařilo se aktualizovat: '+', '.join(errors))

@tasks.loop(minutes=10)
async def activity_panels_loop():
    g=bot.get_guild(SERVER_ID)
    if g and one("SELECT value FROM activity_config WHERE key='panels_enabled'"):
        await publish_activity_panels(g)

@bot.listen('on_ready')
async def activity_panels_ready():
    if not getattr(bot,'activity_panels_registered',False):
        for kind in ('reward','inactive','history'):bot.add_view(ActivityPanelView(kind))
        bot.activity_panels_registered=True
    if not activity_panels_loop.is_running():activity_panels_loop.start()


if __name__ == "__main__":
    
    token = os.getenv(
        "DISCORD_TOKEN", ""
    ).strip()

    if not token:
        raise RuntimeError(
            "Chybí DISCORD_TOKEN v Railway Variables"
        )

    bot.run(token)
