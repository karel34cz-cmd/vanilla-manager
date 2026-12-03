
import os
import time
import sqlite3
import asyncio
import logging
from pathlib import Path

import discord
from discord.ext import commands

# ==========================================
# VANILLA UNICORN | TRINITY RP
# ==========================================

SERVER_ID = 1577480704118489170
REGISTER_CHANNEL = 1577717059641544847
REVIEW_CHANNEL = 1577740370035474645

CATEGORY_NAME = "📁 Vanilla | Složky zaměstnanců"
COLOR = 0x9B59B6

ROOT = Path(__file__).resolve().parent
DATA = Path("/data")
DATA.mkdir(parents=True, exist_ok=True)

logging.basicConfig(level=logging.INFO)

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

RATES = {
    "Manažer": 70000,
    "Vedení Security": 60000,
    "Security": 50000,
    "Zk.security": 45000,
    "Hl.barman": 55000,
    "Hlavní barman": 55000,
    "Barman": 45000,
    "Zk.barman": 40000,
    "DJ": 50000,
    "Pokladník": 30000,
    "Tanečnice": 80000
}

POSITIONS = {
    "Zk.security": [
        "Zk.security", "Sekuriťáci", "Vanilla Tým"
    ],
    "Zk.barman": [
        "Zk.barman", "Barman/ky", "Vanilla Tým"
    ],
    "Tanečnice": [
        "Tanečnice", "Tanečnice.", "Vanilla Tým"
    ],
    "DJ": ["DJ", "Vanilla Tým"],
    "Pokladník": ["Pokladník", "Vanilla Tým"]
}

LOCKS = {}


def lock(user_id):
    return LOCKS.setdefault(user_id, asyncio.Lock())


def query(sql, args=()):
    return db.execute(sql, args).fetchone()


def save(sql, args=()):
    result = db.execute(sql, args)
    db.commit()
    return result


def employee(user_id):
    return query(
        "SELECT * FROM employees WHERE g=? AND u=?",
        (SERVER_ID, user_id)
    )


def is_owner(member):
    return any(
        r.name.casefold() in ["majitel", "spolumajitel"]
        for r in member.roles
    )


def get_role(guild, name):
    return next(
        (r for r in guild.roles
         if r.name.casefold() == name.casefold()),
        None
    )


def get_position(member):
    if not member or is_owner(member):
        return "Vedení", 0

    names = {r.name.casefold() for r in member.roles}

    for name, rate in RATES.items():
        if name.casefold() in names:
            return name, rate

    return "Bez pracovní pozice", 0


def money(amount):
    return f"{amount:,}".replace(",", " ") + " $"


def duration(seconds):
    return (
        f"{seconds // 3600} h "
        f"{seconds % 3600 // 60} min "
        f"{seconds % 60} s"
    )


def paid(user_id):
    return query(
        """SELECT COALESCE(SUM(amount),0) AS total
           FROM payments WHERE g=? AND u=?""",
        (SERVER_ID, user_id)
    )["total"]


def target(interaction):
    return query(
        "SELECT * FROM employees WHERE g=? AND channel=?",
        (SERVER_ID, interaction.channel_id)
    )


async def reply(interaction, text):
    if interaction.response.is_done():
        await interaction.followup.send(text, ephemeral=True)
    else:
        await interaction.response.send_message(
            text, ephemeral=True
        )


async def defer(interaction):
    await interaction.response.defer(
        ephemeral=True, thinking=True
    )


def work_embed(guild, e):
    member = guild.get_member(e["u"])
    position, rate = get_position(member)

    total_paid = paid(e["u"])
    balance = e["earned"] - total_paid

    embed = discord.Embed(
        title="🦄 VANILLA UNICORN",
        description=(
            "━━━━━━━━━━━━━━━━━━━━\n"
            "**PERSONÁLNÍ PRACOVNÍ KARTA**\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            f"👤 **{e['name']}**\n"
            f"Zaměstnanec: <@{e['u']}>"
        ),
        color=COLOR
    )

    embed.add_field(
        name="💼 Pracovní pozice",
        value=position,
        inline=True
    )

    embed.add_field(
        name="💵 Hodinová sazba",
        value=money(rate),
        inline=True
    )

    embed.add_field(
        name="📡 Pracovní stav",
        value=(
            f"🟢 VE SLUŽBĚ\nOd <t:{e['started']}:R>"
            if e["started"]
            else "🔴 MIMO SLUŽBU"
        ),
        inline=False
    )

    embed.add_field(
        name="⏱️ Odpracováno",
        value=duration(e["seconds"]),
        inline=True
    )

    embed.add_field(
        name="💰 Celkem vyděláno",
        value=money(e["earned"]),
        inline=True
    )

    embed.add_field(
        name="🏦 Celkem vyplaceno",
        value=money(total_paid),
        inline=True
    )

    embed.add_field(
        name="💳 Aktuální výplata",
        value=money(balance),
        inline=False
    )

    last = query(
        """SELECT * FROM payments
           WHERE g=? AND u=?
           ORDER BY id DESC LIMIT 1""",
        (SERVER_ID, e["u"])
    )

    status = (
        "🔴 NEVYPLACENO" if balance > 0
        else "🟢 VYPLACENO" if last
        else "⚪ Bez výplaty"
    )

    embed.add_field(
        name="📊 Stav výplaty",
        value=status,
        inline=False
    )

    if last:
        embed.add_field(
            name="🧾 Poslední výplata",
            value=(
                f"Částka: {money(last['amount'])}\n"
                f"Potvrdil: {last['reviewer']}\n"
                f"Datum: <t:{last['stamp']}:f>"
            ),
            inline=False
        )

    embed.set_footer(
        text="VANILLA MANAGEMENT • TRINITY ROLEPLAY"
    )

    return embed


async def refresh_card(guild, user_id):
    e = employee(user_id)

    if not e:
        return

    channel = guild.get_channel(e["channel"] or 0)

    if not channel:
        return

    view = WorkView()
    position, _ = get_position(guild.get_member(user_id))

    if position == "Tanečnice":
        for item in list(view.children):
            if item.custom_id in [
                "vm2:clothes", "vm2:badge"
            ]:
                view.remove_item(item)

    embed = work_embed(guild, e)

    if e["card"]:
        try:
            message = await channel.fetch_message(e["card"])
            await message.edit(embed=embed, view=view)
            return
        except discord.NotFound:
            pass

    message = await channel.send(embed=embed, view=view)

    save(
        "UPDATE employees SET card=? WHERE g=? AND u=?",
        (message.id, SERVER_ID, user_id)
    )


async def create_folder(guild, member, name):
    e = employee(member.id)

    category = discord.utils.get(
        guild.categories, name=CATEGORY_NAME
    )

    if not category:
        category = await guild.create_category(CATEGORY_NAME)

    permissions = {
        guild.default_role: discord.PermissionOverwrite(
            view_channel=False
        ),
        guild.me: discord.PermissionOverwrite(
            view_channel=True,
            send_messages=True,
            read_message_history=True,
            embed_links=True,
            attach_files=True
        ),
        member: discord.PermissionOverwrite(
            view_channel=True,
            send_messages=False,
            read_message_history=True
        )
    }

    for role in guild.roles:
        role_name = role.name.casefold()

        if role_name in ["majitel", "spolumajitel", "admin"]:
            permissions[role] = discord.PermissionOverwrite(
                view_channel=True,
                send_messages=role_name != "admin",
                read_message_history=True
            )

    channel = (
        guild.get_channel(e["channel"] or 0)
        if e else None
    )

    if not channel:
        channel = next(
            (
                c for c in category.text_channels
                if c.topic == f"vanilla:{member.id}"
            ),
            None
        )

    if not channel:
        channel = await guild.create_text_channel(
            name=f"📁・{member.display_name[:50]}",
            category=category,
            overwrites=permissions,
            topic=f"vanilla:{member.id}"
        )
    else:
        await channel.edit(overwrites=permissions)

    save(
        """INSERT INTO employees(g,u,name,channel)
           VALUES(?,?,?,?)
           ON CONFLICT(g,u) DO UPDATE SET
           name=excluded.name,
           channel=excluded.channel""",
        (SERVER_ID, member.id, name, channel.id)
    )

    await refresh_card(guild, member.id)

    return channel


class SafeView(discord.ui.View):

    async def on_error(self, interaction, error, item):
        logging.error(
            "Chyba tlačítka",
            exc_info=(type(error), error, error.__traceback__)
        )

        await reply(
            interaction,
            "❌ Operace selhala. Zkontroluj Railway Deploy Logs."
        )


# ==========================================
# REGISTRACE ZAMĚSTNANCŮ
# ==========================================

class RegistrationModal(
    discord.ui.Modal,
    title="Vanilla Unicorn | Registrace"
):

    age = discord.ui.TextInput(
        label="OOC věk",
        max_length=3
    )

    name = discord.ui.TextInput(
        label="IC jméno a příjmení",
        max_length=80
    )

    birth = discord.ui.TextInput(
        label="IC datum narození",
        max_length=40
    )

    phone = discord.ui.TextInput(
        label="IC telefonní číslo",
        max_length=40
    )

    async def on_submit(self, interaction):

        if not str(self.age).isdigit():
            return await reply(
                interaction, "Věk musí být číslo."
            )

        details = (
            "**👤 OOC INFORMACE**\n"
            f"Věk: {self.age}\n\n"
            "**📋 IC INFORMACE**\n"
            f"Jméno: {self.name}\n"
            f"Datum narození: {self.birth}\n"
            f"Telefon: {self.phone}"
        )

        await interaction.response.send_message(
            "Vyber si pracovní pozici:",
            view=PositionView(
                interaction.user.id,
                str(self.name),
                details
            ),
            ephemeral=True
        )


class RegisterView(SafeView):

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="VYTVOŘIT SLOŽKU",
        emoji="➕",
        style=discord.ButtonStyle.success,
        custom_id="vm2:register"
    )
    async def register(self, interaction, button):

        e = employee(interaction.user.id)

        if e:
            await defer(interaction)

            async with lock(interaction.user.id):
                if interaction.guild.get_channel(
                    e["channel"] or 0
                ):
                    return await reply(
                        interaction,
                        "❌ Svou složku již máš vytvořenou."
                    )

                channel = await create_folder(
                    interaction.guild,
                    interaction.user,
                    e["name"]
                )

                return await reply(
                    interaction,
                    f"✅ Složka obnovena: {channel.mention}"
                )

        await interaction.response.send_modal(
            RegistrationModal()
        )


class PositionView(SafeView):

    def __init__(self, user_id, name, details):
        super().__init__(timeout=300)
        self.user_id = user_id
        self.name = name
        self.details = details

    @discord.ui.select(
        placeholder="Vyber pracovní pozici",
        options=[
            discord.SelectOption(
                label="Zk.security", emoji="🛡️"
            ),
            discord.SelectOption(
                label="Zk.barman", emoji="🍸"
            ),
            discord.SelectOption(
                label="Tanečnice", emoji="💃"
            ),
            discord.SelectOption(
                label="DJ", emoji="🎧"
            ),
            discord.SelectOption(
                label="Pokladník", emoji="💵"
            )
        ]
    )
    async def select(self, interaction, select):

        await defer(interaction)

        if interaction.user.id != self.user_id:
            return await reply(
                interaction, "Toto není tvoje žádost."
            )

        async with lock(self.user_id):

            existing = query(
                """SELECT id FROM applications
                   WHERE g=? AND u=? AND status='pending'""",
                (SERVER_ID, self.user_id)
            )

            if existing or employee(self.user_id):
                return await reply(
                    interaction,
                    "❌ Již máš žádost nebo pracovní složku."
                )

            channel = interaction.guild.get_channel(
                REVIEW_CHANNEL
            )

            if not channel:
                return await reply(
                    interaction,
                    "❌ Schvalovací kanál nebyl nalezen."
                )

            app_id = save(
                """INSERT INTO applications
                   (g,u,name,position,details)
                   VALUES(?,?,?,?,?)""",
                (
                    SERVER_ID,
                    self.user_id,
                    self.name,
                    select.values[0],
                    self.details
                )
            ).lastrowid

            app = query(
                "SELECT * FROM applications WHERE id=?",
                (app_id,)
            )

            try:
                message = await channel.send(
                    embed=application_embed(app),
                    view=ReviewView(app_id)
                )
            except Exception:
                save(
                    "DELETE FROM applications WHERE id=?",
                    (app_id,)
                )
                raise

            save(
                "UPDATE applications SET message=? WHERE id=?",
                (message.id, app_id)
            )

            await reply(
                interaction,
                "✅ Žádost byla odeslána vedení Vanilla."
            )


def application_embed(app):

    embed = discord.Embed(
        title="🦄 VANILLA | NOVÁ ŽÁDOST",
        description=(
            f"Uchazeč: <@{app['u']}>\n\n"
            f"{app['details']}\n\n"
            f"💼 **Pozice:** {app['position']}"
        ),
        color=0xF1C40F
    )

    embed.set_footer(
        text=f"PERSONÁLNÍ ODDĚLENÍ • ŽÁDOST #{app['id']}"
    )

    return embed


class ReviewView(SafeView):

    def __init__(self, app_id):

        super().__init__(timeout=None)
        self.app_id = app_id

        for label, style, action in [
            ("SCHVÁLIT", discord.ButtonStyle.success, "approve"),
            ("NEPROŠEL", discord.ButtonStyle.danger, "reject")
        ]:

            button = discord.ui.Button(
                label=label,
                style=style,
                custom_id=f"vm2:{action}:{app_id}"
            )

            async def callback(interaction, action=action):
                await self.review(interaction, action)

            button.callback = callback
            self.add_item(button)

    async def review(self, interaction, action):

        await defer(interaction)

        if not is_owner(interaction.user):
            return await reply(
                interaction,
                "⛔ Pouze majitel a spolumajitel."
            )

        app = query(
            "SELECT * FROM applications WHERE id=?",
            (self.app_id,)
        )

        if not app:
            return await reply(
                interaction, "Žádost nebyla nalezena."
            )

        async with lock(app["u"]):

            app = query(
                "SELECT * FROM applications WHERE id=?",
                (self.app_id,)
            )

            if app["status"] != "pending":
                return await reply(
                    interaction, "Žádost již byla vyřízena."
                )

            member = interaction.guild.get_member(app["u"])

            if action == "approve":

                if not member:
                    return await reply(
                        interaction, "Uchazeč není na serveru."
                    )

                names = POSITIONS[app["position"]]

                missing = [
                    n for n in names
                    if not get_role(interaction.guild, n)
                ]

                if missing:
                    return await reply(
                        interaction,
                        "❌ Chybějící role: " + ", ".join(missing)
                    )

                roles = [
                    get_role(interaction.guild, n)
                    for n in names
                ]

                await member.add_roles(
                    *roles,
                    reason="Vanilla Manager | Schváleno"
                )

                await create_folder(
                    interaction.guild,
                    member,
                    app["name"]
                )

                status = "approved"
                color = 0x2ECC71
                label = "✅ SCHVÁLIL"

                try:
                    await member.send(
                        "🦄 Vítej v týmu Vanilla Unicorn! "
                        "Tvoje žádost byla schválena."
                    )
                except discord.HTTPException:
                    pass

            else:

                if member:
                    try:
                        await member.send(
                            "Tvoje žádost do Vanilla "
                            "Unicorn byla zamítnuta."
                        )
                    except discord.HTTPException:
                        pass

                    await member.kick(
                        reason="Vanilla | Zamítnutá žádost"
                    )

                status = "rejected"
                color = 0xE74C3C
                label = "❌ ZAMÍTL"

            save(
                "UPDATE applications SET status=? WHERE id=?",
                (status, self.app_id)
            )

            embed = application_embed(app)
            embed.color = color

            embed.add_field(
                name=label,
                value=interaction.user.mention,
                inline=False
            )

            await interaction.message.edit(
                embed=embed, view=None
            )

            await reply(interaction, "✅ Žádost vyřízena.")


# ==========================================
# PRACOVNÍ KARTA A DOCHÁZKA
# ==========================================

class WorkView(SafeView):

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Začít pracovní dobu",
        emoji="🟢",
        style=discord.ButtonStyle.success,
        custom_id="vm2:start"
    )
    async def start(self, interaction, button):

        await defer(interaction)

        e = target(interaction)

        if not e or e["u"] != interaction.user.id:
            return await reply(
                interaction,
                "Směnu může zahájit pouze zaměstnanec."
            )

        async with lock(e["u"]):

            e = employee(e["u"])

            if e["started"]:
                return await reply(
                    interaction, "Směna již běží."
                )

            position, rate = get_position(interaction.user)

            if rate <= 0:
                return await reply(
                    interaction, "Nemáš placenou pracovní roli."
                )

            save(
                """UPDATE employees SET started=?,rate=?
                   WHERE g=? AND u=?""",
                (
                    int(time.time()),
                    rate,
                    SERVER_ID,
                    e["u"]
                )
            )

            await refresh_card(
                interaction.guild, e["u"]
            )

            await reply(
                interaction,
                f"🟢 Směna zahájena!\n"
                f"Hodinová sazba: {money(rate)}"
            )

    @discord.ui.button(
        label="Ukončit pracovní dobu",
        emoji="🔴",
        style=discord.ButtonStyle.danger,
        custom_id="vm2:stop"
    )
    async def stop(self, interaction, button):

        await defer(interaction)

        e = target(interaction)

        if not e or e["u"] != interaction.user.id:
            return await reply(
                interaction,
                "Směnu může ukončit pouze zaměstnanec."
            )

        async with lock(e["u"]):

            e = employee(e["u"])

            if not e["started"]:
                return await reply(
                    interaction, "Nemáš aktivní směnu."
                )

            seconds = max(
                0, int(time.time()) - e["started"]
            )

            amount = seconds * e["rate"] // 3600

            save(
                """UPDATE employees SET
                   started=NULL,
                   seconds=seconds+?,
                   earned=earned+?
                   WHERE g=? AND u=?""",
                (seconds, amount, SERVER_ID, e["u"])
            )

            await refresh_card(
                interaction.guild, e["u"]
            )

            await reply(
                interaction,
                f"🔴 Směna ukončena!\n"
                f"Odpracováno: {duration(seconds)}\n"
                f"Výdělek: {money(amount)}"
            )

    @discord.ui.button(
        label="Oblečení",
        emoji="👕",
        style=discord.ButtonStyle.secondary,
        custom_id="vm2:clothes"
    )
    async def clothes(self, interaction, button):

        await defer(interaction)

        e = target(interaction)

        if not e or (
            e["u"] != interaction.user.id
            and not is_owner(interaction.user)
        ):
            return await reply(
                interaction, "⛔ Nemáš oprávnění."
            )

        member = interaction.guild.get_member(e["u"])
        position, _ = get_position(member)

        if "security" in position.lower():
            code = "ogjejqLRPX"
            image = "security.png"

        elif "barman" in position.lower():
            code = "2aaMh9eS-r"
            image = "barman.png"

        elif position == "DJ":
            code = "mG87LK5-zf"
            image = "dj.png"

        else:
            return await reply(
                interaction,
                "Pro tuto pozici není nastaveno oblečení."
            )

        embed = discord.Embed(
            title="👕 VANILLA | PRACOVNÍ UNIFORMA",
            description=(
                f"**Pozice:** {position}\n\n"
                f"**Kód oblečení:**\n```{code}```"
            ),
            color=COLOR
        )

        embed.set_footer(
            text="VANILLA UNICORN • DRESS CODE"
        )

        path = ROOT / "assets" / image

        if path.exists():

            embed.set_image(
                url=f"attachment://{image}"
            )

            await interaction.followup.send(
                embed=embed,
                file=discord.File(path, filename=image),
                ephemeral=True
            )

        else:

            embed.add_field(
                name="Fotografie",
                value="Fotografie zatím nebyla nahrána."
            )

            await interaction.followup.send(
                embed=embed,
                ephemeral=True
            )

    @discord.ui.button(
        label="Visačka",
        emoji="🪪",
        style=discord.ButtonStyle.secondary,
        custom_id="vm2:badge"
    )
    async def badge(self, interaction, button):

        e = target(interaction)

        if not e or (
            e["u"] != interaction.user.id
            and not is_owner(interaction.user)
        ):
            return await reply(
                interaction, "⛔ Nemáš oprávnění."
            )

        position, _ = get_position(
            interaction.guild.get_member(e["u"])
        )

        labels = {
            "Pokladník": "POKLADNÍ",
            "Vedení Security": "HL.SECURITY",
            "Security": "SECURITY",
            "Zk.security": "ZK.SECURITY",
            "Zk.barman": "ZK.BARMAN",
            "Barman": "BARMAN",
            "Hl.barman": "HL.BARMAN",
            "Hlavní barman": "HL.BARMAN",
            "DJ": "DJ",
            "Manažer": "MANAŽER"
        }

        if position not in labels:
            return await reply(
                interaction,
                "Pro tuto pozici není nastavena visačka."
            )

        label = labels[position]

        if label in ["HL.SECURITY", "HL.BARMAN"]:
            command = (
                f"/stav ~q~Vanilla Unicorn~n~~p~"
                f"{label}~n~~w~{e['name']}"
            )
        elif label == "SECURITY":
            command = (
                f"/stav ~q~Vanilla Unicorn~p~~n~"
                f"{label}~w~~n~{e['name']}"
            )
        else:
            command = (
                f"/stav ~q~Vanilla Unicorn~p~~n~"
                f"{label}~n~~w~{e['name']}"
            )

        await reply(
            interaction,
            f"🪪 **TVOJE PRACOVNÍ VISAČKA**\n"
            f"```{command}```"
        )

    @discord.ui.button(
        label="Moje výplata",
        emoji="💰",
        style=discord.ButtonStyle.primary,
        custom_id="vm2:payinfo",
        row=1
    )
    async def payinfo(self, interaction, button):

        e = target(interaction)

        if not e or (
            e["u"] != interaction.user.id
            and not is_owner(interaction.user)
        ):
            return await reply(
                interaction, "⛔ Nemáš oprávnění."
            )

        await interaction.response.send_message(
            embed=work_embed(interaction.guild, e),
            ephemeral=True
        )

    @discord.ui.button(
        label="VYPLATIT",
        emoji="💳",
        style=discord.ButtonStyle.success,
        custom_id="vm2:pay",
        row=1
    )
    async def payout(self, interaction, button):

        if not is_owner(interaction.user):
            return await reply(
                interaction,
                "⛔ Vyplácet může pouze vedení."
            )

        e = target(interaction)

        if not e:
            return await reply(
                interaction, "Zaměstnanec nenalezen."
            )

        previous = paid(e["u"])
        amount = e["earned"] - previous

        if amount <= 0:
            return await reply(
                interaction, "Žádná nevyplacená částka."
            )

        embed = discord.Embed(
            title="💳 VANILLA | POTVRZENÍ VÝPLATY",
            description=(
                f"**Zaměstnanec:** {e['name']}\n"
                f"**Částka:** {money(amount)}\n\n"
                "🔴 **NEVYPLACENO**"
            ),
            color=0xE74C3C
        )

        await interaction.response.send_message(
            embed=embed,
            view=PayView(e["u"], amount, previous),
            ephemeral=True
        )


# ==========================================
# VÝPLATY
# ==========================================

class PayView(SafeView):

    def __init__(self, user_id, amount, previous):
        super().__init__(timeout=180)
        self.user_id = user_id
        self.amount = amount
        self.previous = previous

    @discord.ui.button(
        label="VYPLACENO",
        emoji="✅",
        style=discord.ButtonStyle.success
    )
    async def yes(self, interaction, button):

        await defer(interaction)

        if not is_owner(interaction.user):
            return await reply(
                interaction, "⛔ Pouze vedení."
            )

        async with lock(self.user_id):

            e = employee(self.user_id)
            total = paid(self.user_id)

            if (
                total != self.previous
                or e["earned"] - total < self.amount
            ):
                return await reply(
                    interaction,
                    "Výplata se změnila. Otevři nový přehled."
                )

            save(
                """INSERT INTO payments
                   (g,u,amount,reviewer,stamp)
                   VALUES(?,?,?,?,?)""",
                (
                    SERVER_ID,
                    self.user_id,
                    self.amount,
                    (
                        f"{interaction.user.display_name} "
                        f"(<@{interaction.user.id}>)"
                    ),
                    int(time.time())
                )
            )

            await refresh_card(
                interaction.guild, self.user_id
            )

            embed = discord.Embed(
                title="✅ VÝPLATA POTVRZENA",
                description=(
                    f"Zaměstnanec: {e['name']}\n"
                    f"Částka: {money(self.amount)}\n"
                    f"Potvrdil: {interaction.user.mention}\n\n"
                    "🟢 **VYPLACENO**"
                ),
                color=0x2ECC71
            )

            await interaction.followup.send(
                embed=embed,
                ephemeral=True
            )

    @discord.ui.button(
        label="NEVYPLACENO",
        emoji="❌",
        style=discord.ButtonStyle.danger
    )
    async def no(self, interaction, button):

        if not is_owner(interaction.user):
            return await reply(
                interaction, "⛔ Pouze vedení."
            )

        await interaction.response.edit_message(
            embed=discord.Embed(
                title="🔴 NEVYPLACENO",
                description="Částka zůstává zaměstnanci dlužná.",
                color=0xE74C3C
            ),
            view=None
        )


# ==========================================
# AUTOMATICKÝ REGISTRAČNÍ PANEL
# ==========================================

async def ensure_panel(guild):

    channel = guild.get_channel(REGISTER_CHANNEL)

    if not channel:
        raise RuntimeError(
            "Registrační kanál nebyl nalezen."
        )

    embed = discord.Embed(
        title="🦄 VANILLA UNICORN",
        description=(
            "━━━━━━━━━━━━━━━━━━━━\n"
            "**PERSONÁLNÍ ODDĚLENÍ**\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            "Chceš se stát součástí našeho týmu?\n\n"
            "🛡️ Security\n"
            "🍸 Barman\n"
            "💃 Tanečnice\n"
            "🎧 DJ\n"
            "💵 Pokladník\n\n"
            "Klikni na tlačítko níže, vyplň "
            "registraci a vyčkej na schválení vedením."
        ),
        color=COLOR
    )

    embed.set_footer(
        text="VANILLA MANAGEMENT • TRINITY RP"
    )

    async for message in channel.history(limit=100):

        if message.author.id != bot.user.id:
            continue

        buttons = [
            child
            for row in message.components
            for child in row.children
        ]

        if any(
            getattr(b, "custom_id", None) == "vm2:register"
            for b in buttons
        ):
            await message.edit(
                embed=embed,
                view=RegisterView()
            )
            return

    await channel.send(
        embed=embed,
        view=RegisterView()
    )


# ==========================================
# BOT A REGISTRACE PŘÍKAZŮ
# ==========================================

GUILD = discord.Object(id=SERVER_ID)


class VanillaBot(commands.Bot):

    async def setup_hook(self):

        self.add_view(RegisterView())
        self.add_view(WorkView())

        for app in db.execute(
            """SELECT id,message FROM applications
               WHERE status='pending'"""
        ):
            self.add_view(
                ReviewView(app["id"]),
                message_id=app["message"]
            )

        self.tree.copy_global_to(guild=GUILD)

        synced = await self.tree.sync(guild=GUILD)

        logging.info(
            "Synchronizováno %s příkazů na server %s",
            len(synced),
            SERVER_ID
        )


intents = discord.Intents.default()
intents.members = True

bot = VanillaBot(
    command_prefix="!",
    intents=intents
)

startup_done = False


@bot.event
async def on_ready():

    global startup_done

    logging.info(
        "Vanilla Manager online: %s", bot.user
    )

    await bot.change_presence(
        activity=discord.Game(
            name="🦄 Vanilla Unicorn | Trinity RP"
        )
    )

    if startup_done:
        return

    guild = bot.get_guild(SERVER_ID)

    if not guild:
        logging.error("Server nebyl nalezen.")
        return

    try:
        await ensure_panel(guild)
        startup_done = True
        logging.info("Registrační panel je připraven.")
    except Exception:
        logging.exception("Chyba registračního panelu")


@bot.tree.command(
    name="nastavit_panel",
    description="Vytvoří nebo aktualizuje registrační panel"
)
async def panel(interaction: discord.Interaction):

    await defer(interaction)

    if not is_owner(interaction.user):
        return await reply(
            interaction, "⛔ Pouze vedení."
        )

    await ensure_panel(interaction.guild)

    await reply(
        interaction, "✅ Registrační panel připraven."
    )


@bot.tree.command(
    name="obnovit_slozku",
    description="Obnoví pracovní složku zaměstnance"
)
async def restore(
    interaction: discord.Interaction,
    clen: discord.Member
):

    await defer(interaction)

    if not is_owner(interaction.user):
        return await reply(
            interaction, "⛔ Pouze vedení."
        )

    async with lock(clen.id):

        e = employee(clen.id)

        if not e:
            return await reply(
                interaction,
                "Zaměstnanec není v evidenci."
            )

        channel = await create_folder(
            interaction.guild,
            clen,
            e["name"]
        )

        await reply(
            interaction,
            f"✅ Složka obnovena: {channel.mention}"
        )


@bot.tree.command(
    name="pridat_zamestnance",
    description="Přidá stávajícího zaměstnance do evidence"
)
async def add_employee(
    interaction: discord.Interaction,
    clen: discord.Member,
    ic_jmeno: str
):

    await defer(interaction)

    if not is_owner(interaction.user):
        return await reply(
            interaction, "⛔ Pouze vedení."
        )

    if not get_position(clen)[1]:
        return await reply(
            interaction,
            "Nejdříve přiděl zaměstnanci pracovní roli."
        )

    async with lock(clen.id):

        channel = await create_folder(
            interaction.guild,
            clen,
            ic_jmeno
        )

        await reply(
            interaction,
            f"✅ Zaměstnanec zaevidován: {channel.mention}"
        )


@bot.event
async def on_member_update(before, after):

    if before.roles != after.roles:

        if employee(after.id):

            try:
                async with lock(after.id):
                    await refresh_card(
                        after.guild, after.id
                    )
            except Exception:
                logging.exception(
                    "Chyba aktualizace pracovní karty"
                )


@bot.tree.error
async def command_error(interaction, error):

    logging.error(
        "Chyba příkazu",
        exc_info=(type(error), error, error.__traceback__)
    )

    await reply(
        interaction,
        "❌ Chyba příkazu. Podrobnosti jsou v Railway logách."
    )
# ==========================================
# SPUŠTĚNÍ VANILLA MANAGERU
# ==========================================
# ==========================================
# VANILLA UNICORN | OMLUVENKY
# ==========================================
if __name__ == "__main__":




    token = os.getenv("DISCORD_TOKEN", "").strip()

    if not token:
        raise RuntimeError(
            "Chybí DISCORD_TOKEN v Railway Variables."
        )

    bot.run(token)
