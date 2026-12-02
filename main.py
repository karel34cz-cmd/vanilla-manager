import os
import sqlite3
import asyncio
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import discord
from discord import app_commands
from discord.ext import commands

# ============================================================
# VANILLA MANAGER - kompletní samostatná verze
# ============================================================

TOKEN = os.getenv("DISCORD_TOKEN")
DB_PATH = os.getenv("DB_PATH", "/data/vanilla.db")

REGISTRATION_CHANNEL_ID = 1577717059641544847
APPROVAL_CHANNEL_ID = 1577740370035474645
EMPLOYEE_CATEGORY_NAME = "📁 Vanilla | Složky zaměstnanců"

OWNER_ROLES = {"Majitel", "Spolumajitel"}
ADMIN_ROLE = "Admin"
TEAM_ROLE = "Vanilla Tým"

PRAGUE = ZoneInfo("Europe/Prague")

RATES = {
    "Vedení Security": 60000,
    "Security": 50000,
    "Zk.security": 45000,
    "Hl. barman": 55000,
    "Barman": 45000,
    "Zk.barman": 40000,
    "DJ": 50000,
    "Pokladník": 30000,
    "Tanečnice": 80000,
    "Manažer": 70000,
}

POSITIONS = {
    "Zk.security": ["Zk.security", "Sekuriťáci", TEAM_ROLE],
    "Zk.barman": ["Zk.barman", "Barman/ky", TEAM_ROLE],
    "Tanečnice": ["Tanečnice", "Tanečnice.", TEAM_ROLE],
    "DJ": ["DJ", TEAM_ROLE],
    "Pokladník": ["Pokladník", TEAM_ROLE],
}

CLOTHING_CODES = {
    "security": "ogjejqLRPX",
    "barman": "2aaMh9eS-r",
    "dj": "mG87LK5-zf",
}

BADGE_TEMPLATES = {
    "Pokladník": "/stav ~q~Vanilla Unicorn~p~~n~POKLADNÍ~n~~w~{name}",
    "Vedení Security": "/stav ~q~Vanilla Unicorn~n~~p~HL.SECURITY~n~~w~{name}",
    "Security": "/stav ~q~Vanilla Unicorn~p~~n~SECURITY~w~~n~{name}",
    "Zk.security": "/stav ~q~Vanilla Unicorn~p~~n~ZK.SECURITY~n~~w~{name}",
    "Zk.barman": "/stav ~q~Vanilla Unicorn~p~~n~ZK.BARMAN~n~~w~{name}",
    "Barman": "/stav ~q~Vanilla Unicorn~p~~n~BARMAN~n~~w~{name}",
    "Hl. barman": "/stav ~q~Vanilla Unicorn~n~~p~HL.BARMAN~n~~w~{name}",
}

def db():
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS vm_employees (
            user_id INTEGER PRIMARY KEY,
            guild_id INTEGER NOT NULL,
            ooc_age TEXT,
            ic_name TEXT,
            ic_dob TEXT,
            ic_phone TEXT,
            position TEXT,
            channel_id INTEGER,
            card_message_id INTEGER,
            approved_by INTEGER,
            created_at TEXT
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS vm_applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            guild_id INTEGER NOT NULL,
            ooc_age TEXT,
            ic_name TEXT,
            ic_dob TEXT,
            ic_phone TEXT,
            position TEXT,
            status TEXT DEFAULT 'pending',
            message_id INTEGER,
            created_at TEXT
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS vm_shifts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            started_at TEXT NOT NULL,
            ended_at TEXT,
            seconds INTEGER DEFAULT 0,
            earned INTEGER DEFAULT 0
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS vm_payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            amount INTEGER NOT NULL,
            paid_by INTEGER NOT NULL,
            paid_by_name TEXT NOT NULL,
            paid_at TEXT NOT NULL
        )""")
        c.commit()

def now_iso():
    return datetime.now(timezone.utc).isoformat()

def money(value):
    return f"{int(value):,}".replace(",", " ") + " $"

def is_owner(member):
    return any(r.name in OWNER_ROLES for r in getattr(member, "roles", []))

def has_role(member, role_name):
    return any(r.name == role_name for r in getattr(member, "roles", []))

def employee_row(user_id):
    with db() as c:
        return c.execute("SELECT * FROM vm_employees WHERE user_id=?", (user_id,)).fetchone()

def current_unpaid(user_id):
    with db() as c:
        earned = c.execute(
            "SELECT COALESCE(SUM(earned),0) AS total FROM vm_shifts WHERE user_id=?",
            (user_id,)
        ).fetchone()["total"]
        paid = c.execute(
            "SELECT COALESCE(SUM(amount),0) AS total FROM vm_payments WHERE user_id=?",
            (user_id,)
        ).fetchone()["total"]
    return max(0, int(earned) - int(paid))

def shift_totals(user_id):
    with db() as c:
        row = c.execute(
            "SELECT COALESCE(SUM(seconds),0) AS seconds, COALESCE(SUM(earned),0) AS earned "
            "FROM vm_shifts WHERE user_id=? AND ended_at IS NOT NULL",
            (user_id,)
        ).fetchone()
        active = c.execute(
            "SELECT id, started_at FROM vm_shifts WHERE user_id=? AND ended_at IS NULL "
            "ORDER BY id DESC LIMIT 1", (user_id,)
        ).fetchone()
    return int(row["seconds"]), int(row["earned"]), active

def fmt_duration(seconds):
    seconds = max(0, int(seconds))
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    return f"{hours} h {minutes} min"

def clothing_for(position):
    p = position.lower()
    if "security" in p:
        return CLOTHING_CODES["security"]
    if "barman" in p:
        return CLOTHING_CODES["barman"]
    if p == "dj":
        return CLOTHING_CODES["dj"]
    return None

def badge_for(position, name):
    template = BADGE_TEMPLATES.get(position)
    if not template:
        return None
    return template.format(name=name or "Jmeno")

def make_card_embed(user_id):
    emp = employee_row(user_id)
    if not emp:
        return discord.Embed(title="📋 PRACOVNÍ KARTA", description="Zaměstnanec nebyl nalezen.", color=discord.Color.red())
    seconds, earned, active = shift_totals(user_id)
    unpaid = current_unpaid(user_id)
    paid = 0
    with db() as c:
        paid = int(c.execute(
            "SELECT COALESCE(SUM(amount),0) AS total FROM vm_payments WHERE user_id=?",
            (user_id,)
        ).fetchone()["total"])
    embed = discord.Embed(
        title="📋 PRACOVNÍ KARTA",
        description=f"**Zaměstnanec:** {emp['ic_name'] or 'Neuvedeno'}\n"
                    f"**Pozice:** {emp['position'] or 'Neuvedeno'}",
        color=discord.Color.blurple()
    )
    embed.add_field(name="Pracovní doba", value=fmt_duration(seconds), inline=True)
    embed.add_field(name="Hodinová sazba", value=money(RATES.get(emp["position"], 0)), inline=True)
    embed.add_field(name="Stav směny", value="🟢 Probíhá" if active else "⚪ Nepracuje", inline=True)
    embed.add_field(name="Celkem vyděláno", value=money(earned), inline=True)
    embed.add_field(name="Vyplaceno celkem", value=money(paid), inline=True)
    embed.add_field(name="K vyplacení", value=f"**{money(unpaid)}**", inline=True)
    embed.set_footer(text=f"ID zaměstnance: {user_id} • údaje se ukládají automaticky")
    return embed

def make_payment_embed(user_id):
    emp = employee_row(user_id)
    amount = current_unpaid(user_id)
    embed = discord.Embed(title="💰 REKAPITULACE VÝPLATY", color=discord.Color.orange())
    embed.add_field(name="Zaměstnanec", value=emp["ic_name"] if emp else str(user_id), inline=False)
    embed.add_field(name="Částka k vyplacení", value=f"**{money(amount)}**", inline=False)
    embed.add_field(name="Stav", value="🔴 NEVYPLACENO", inline=False)
    embed.set_footer(text=f"Discord ID: {user_id}")
    return embed

async def get_employee_category(guild):
    category = discord.utils.get(guild.categories, name=EMPLOYEE_CATEGORY_NAME)
    if category is None:
        category = await guild.create_category(EMPLOYEE_CATEGORY_NAME, reason="Vanilla Manager – kategorie zaměstnanců")
    return category

async def create_or_repair_employee_channel(guild, user_id):
    """Vrátí existující kanál, nebo jej vytvoří, pokud byl smazán."""
    emp = employee_row(user_id)
    if not emp:
        return None
    existing = guild.get_channel(emp["channel_id"]) if emp["channel_id"] else None
    if isinstance(existing, discord.TextChannel):
        # Opraví přístupová práva i u existujícího kanálu.
        await set_channel_permissions(existing, guild.get_member(user_id))
        return existing

    member = guild.get_member(user_id)
    if member is None:
        try:
            member = await guild.fetch_member(user_id)
        except discord.NotFound:
            return None

    category = await get_employee_category(guild)
    channel_name = f"pracovni-karta-{member.name}".lower().replace(" ", "-")[:90]
    channel = await guild.create_text_channel(
        channel_name,
        category=category,
        overwrites=build_overwrites(guild, member),
        topic=f"Osobní pracovní složka zaměstnance {member} | ID {user_id}",
        reason="Vanilla Manager – vytvoření/obnovení osobní složky"
    )
    with db() as c:
        c.execute("UPDATE vm_employees SET channel_id=?, card_message_id=NULL WHERE user_id=?",
                  (channel.id, user_id))
        c.commit()
    await send_or_refresh_card(channel, user_id)
    return channel

def build_overwrites(guild, member):
    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
    }
    bot_member = guild.me
    if bot_member:
        overwrites[bot_member] = discord.PermissionOverwrite(
            view_channel=True, send_messages=True, read_message_history=True,
            manage_messages=True, attach_files=True, embed_links=True
        )
    if member:
        overwrites[member] = discord.PermissionOverwrite(
            view_channel=True, send_messages=False, read_message_history=True,
            add_reactions=False
        )
    for role in guild.roles:
        if role.name in OWNER_ROLES:
            overwrites[role] = discord.PermissionOverwrite(
                view_channel=True, send_messages=True, read_message_history=True,
                manage_messages=True, attach_files=True, embed_links=True
            )
        elif role.name == ADMIN_ROLE:
            overwrites[role] = discord.PermissionOverwrite(
                view_channel=True, send_messages=False, read_message_history=True
            )
    return overwrites

async def set_channel_permissions(channel, member):
    await channel.edit(overwrites=build_overwrites(channel.guild, member),
                       reason="Vanilla Manager – oprava přístupových práv")

async def send_or_refresh_card(channel, user_id):
    emp = employee_row(user_id)
    if not emp:
        return
    message = None
    if emp["card_message_id"]:
        try:
            message = await channel.fetch_message(emp["card_message_id"])
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            message = None
    view = EmployeeCardView(user_id)
    if message:
        await message.edit(embed=make_card_embed(user_id), view=view)
    else:
        message = await channel.send(embed=make_card_embed(user_id), view=view)
        with db() as c:
            c.execute("UPDATE vm_employees SET card_message_id=? WHERE user_id=?",
                      (message.id, user_id))
            c.commit()

async def refresh_card(user_id):
    emp = employee_row(user_id)
    if not emp:
        return
    guild = bot.get_guild(emp["guild_id"])
    if not guild:
        return
    channel = guild.get_channel(emp["channel_id"]) if emp["channel_id"] else None
    if not isinstance(channel, discord.TextChannel):
        channel = await create_or_repair_employee_channel(guild, user_id)
    if channel:
        await send_or_refresh_card(channel, user_id)

async def update_card_after_interaction(interaction, user_id):
    try:
        await interaction.message.edit(embed=make_card_embed(user_id), view=EmployeeCardView(user_id))
    except (discord.NotFound, discord.HTTPException):
        await refresh_card(user_id)

class RegistrationModal(discord.ui.Modal, title="Žádost o zaměstnání"):
    ooc_age = discord.ui.TextInput(label="OOC věk", placeholder="Např. 18", max_length=3)
    ic_name = discord.ui.TextInput(label="IC celé jméno", placeholder="Jméno a příjmení", max_length=80)
    ic_dob = discord.ui.TextInput(label="IC datum narození", placeholder="DD.MM.RRRR", max_length=20)
    ic_phone = discord.ui.TextInput(label="IC telefon", placeholder="Telefonní číslo", max_length=30)

    async def on_submit(self, interaction: discord.Interaction):
        with db() as c:
            existing_emp = c.execute("SELECT * FROM vm_employees WHERE user_id=?", (interaction.user.id,)).fetchone()
            pending = c.execute(
                "SELECT id FROM vm_applications WHERE user_id=? AND status='pending'",
                (interaction.user.id,)
            ).fetchone()
        if existing_emp:
            channel = await create_or_repair_employee_channel(interaction.guild, interaction.user.id)
            await interaction.response.send_message(
                f"Už jsi zaměstnanec. Tvoje osobní složka: {channel.mention if channel else 'nepodařilo se vytvořit kanál.'}",
                ephemeral=True
            )
            return
        if pending:
            await interaction.response.send_message("Už máš žádost čekající na schválení.", ephemeral=True)
            return
        await interaction.response.send_message(
            "Vyber si pracovní pozici:", view=PositionSelectView(
                str(self.ooc_age), str(self.ic_name), str(self.ic_dob), str(self.ic_phone)
            ), ephemeral=True
        )

class RegisterView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Vytvořit žádost", style=discord.ButtonStyle.success, custom_id="vm:register")
    async def register(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(RegistrationModal())

class PositionSelect(discord.ui.Select):
    def __init__(self, ooc_age, ic_name, ic_dob, ic_phone):
        self.data = (ooc_age, ic_name, ic_dob, ic_phone)
        options = [discord.SelectOption(label=x, value=x) for x in POSITIONS]
        super().__init__(placeholder="Vyber pracovní pozici", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        ooc_age, ic_name, ic_dob, ic_phone = self.data
        position = self.values[0]
        with db() as c:
            cur = c.execute(
                "INSERT INTO vm_applications (user_id,guild_id,ooc_age,ic_name,ic_dob,ic_phone,position,status,created_at) "
                "VALUES (?,?,?,?,?,?,?,'pending',?)",
                (interaction.user.id, interaction.guild_id, ooc_age, ic_name, ic_dob, ic_phone, position, now_iso())
            )
            app_id = cur.lastrowid
            c.commit()
        channel = interaction.guild.get_channel(APPROVAL_CHANNEL_ID)
        if channel is None:
            await interaction.response.send_message(
                f"Žádost byla uložena, ale nenašel jsem schvalovací kanál ID {APPROVAL_CHANNEL_ID}.",
                ephemeral=True
            )
            return
        embed = discord.Embed(title="📥 NOVÁ ŽÁDOST O ZAMĚSTNÁNÍ", color=discord.Color.gold())
        embed.add_field(name="OOC INFORMACE", value=f"Věk: {ooc_age}", inline=False)
        embed.add_field(name="IC INFORMACE", value=f"Jméno: {ic_name}\nDatum narození: {ic_dob}\nTelefon: {ic_phone}", inline=False)
        embed.add_field(name="Pozice", value=position, inline=False)
        embed.add_field(name="Uchazeč", value=f"{interaction.user.mention}\nID: `{interaction.user.id}`", inline=False)
        msg = await channel.send(embed=embed, view=ReviewView(app_id))
        with db() as c:
            c.execute("UPDATE vm_applications SET message_id=? WHERE id=?", (msg.id, app_id))
            c.commit()
        await interaction.response.send_message("Tvoje žádost byla odeslána ke schválení.", ephemeral=True)

class PositionSelectView(discord.ui.View):
    def __init__(self, ooc_age, ic_name, ic_dob, ic_phone):
        super().__init__(timeout=300)
        self.add_item(PositionSelect(ooc_age, ic_name, ic_dob, ic_phone))

class ReviewView(discord.ui.View):
    def __init__(self, app_id):
        super().__init__(timeout=None)
        self.app_id = app_id
        approve = discord.ui.Button(label="Schválit", style=discord.ButtonStyle.success,
                                    custom_id=f"vm:approve:{app_id}")
        reject = discord.ui.Button(label="Zamítnout", style=discord.ButtonStyle.danger,
                                   custom_id=f"vm:reject:{app_id}")
        approve.callback = self.approve
        reject.callback = self.reject
        self.add_item(approve)
        self.add_item(reject)

    async def interaction_check(self, interaction):
        if not is_owner(interaction.user):
            await interaction.response.send_message("Tuto akci může provést pouze Majitel nebo Spolumajitel.", ephemeral=True)
            return False
        return True

    async def approve(self, interaction):
        with db() as c:
            app = c.execute("SELECT * FROM vm_applications WHERE id=?", (self.app_id,)).fetchone()
        if not app or app["status"] != "pending":
            await interaction.response.send_message("Tato žádost už byla vyřízena.", ephemeral=True)
            return
        member = interaction.guild.get_member(app["user_id"])
        if member is None:
            try:
                member = await interaction.guild.fetch_member(app["user_id"])
            except discord.NotFound:
                await interaction.response.send_message("Uchazeč už není na serveru.", ephemeral=True)
                return
        missing = []
        for role_name in POSITIONS[app["position"]]:
            role = discord.utils.get(interaction.guild.roles, name=role_name)
            if role is None:
                missing.append(role_name)
        if missing:
            await interaction.response.send_message("Chybí role na serveru: " + ", ".join(missing), ephemeral=True)
            return
        roles = [discord.utils.get(interaction.guild.roles, name=n) for n in POSITIONS[app["position"]]]
        try:
            await member.add_roles(*roles, reason="Vanilla Manager – schválení žádosti")
        except discord.Forbidden:
            await interaction.response.send_message("Bot nemá právo přidělit role. Přesuň jeho roli výš než zaměstnanecké role.", ephemeral=True)
            return
        with db() as c:
            c.execute(
                "INSERT OR REPLACE INTO vm_employees "
                "(user_id,guild_id,ooc_age,ic_name,ic_dob,ic_phone,position,approved_by,created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (member.id, interaction.guild_id, app["ooc_age"], app["ic_name"], app["ic_dob"],
                 app["ic_phone"], app["position"], interaction.user.id, now_iso())
            )
            c.execute("UPDATE vm_applications SET status='approved' WHERE id=?", (self.app_id,))
            c.commit()
        channel = await create_or_repair_employee_channel(interaction.guild, member.id)
        embed = discord.Embed(title="✅ ŽÁDOST SCHVÁLENA", color=discord.Color.green())
        embed.description = f"Zaměstnanec: {member.mention}\nPozice: **{app['position']}**\nSchválil: {interaction.user.mention}"
        await interaction.response.edit_message(embed=embed, view=None)
        try:
            await member.send(f"Tvoje žádost ve Vanilla Unicorn byla schválena. Tvoje pracovní složka: {channel.mention}")
        except discord.Forbidden:
            pass

    async def reject(self, interaction):
        with db() as c:
            app = c.execute("SELECT * FROM vm_applications WHERE id=?", (self.app_id,)).fetchone()
            if not app or app["status"] != "pending":
                await interaction.response.send_message("Tato žádost už byla vyřízena.", ephemeral=True)
                return
            c.execute("UPDATE vm_applications SET status='rejected' WHERE id=?", (self.app_id,))
            c.commit()
        member = interaction.guild.get_member(app["user_id"])
        embed = discord.Embed(title="❌ ŽÁDOST ODMÍTNUTA", color=discord.Color.red())
        embed.description = f"Uchazeč: <@{app['user_id']}>\nPozice: **{app['position']}**\nZamítl: {interaction.user.mention}"
        await interaction.response.edit_message(embed=embed, view=None)
        if member:
            try:
                await member.send("Tvoje žádost ve Vanilla Unicorn byla zamítnuta.")
                await member.kick(reason="Vanilla Manager – žádost o zaměstnání zamítnuta")
            except discord.Forbidden:
                pass

class EmployeeCardView(discord.ui.View):
    def __init__(self, user_id):
        super().__init__(timeout=None)
        self.user_id = int(user_id)
        self.add_item(self._button("Začít pracovní dobu", discord.ButtonStyle.success, f"vm:start:{user_id}", self.start_shift))
        self.add_item(self._button("Ukončit pracovní dobu", discord.ButtonStyle.danger, f"vm:end:{user_id}", self.end_shift))
        self.add_item(self._button("Oblečení", discord.ButtonStyle.primary, f"vm:clothes:{user_id}", self.clothes))
        self.add_item(self._button("Visačka", discord.ButtonStyle.primary, f"vm:badge:{user_id}", self.badge))
        self.add_item(self._button("Výplata / vyplatit", discord.ButtonStyle.secondary, f"vm:pay:{user_id}", self.payment))

    def _button(self, label, style, custom_id, callback):
        b = discord.ui.Button(label=label, style=style, custom_id=custom_id)
        b.callback = callback
        return b

    async def _check_employee(self, interaction):
        if interaction.user.id == self.user_id or is_owner(interaction.user):
            return True
        await interaction.response.send_message("Tuto pracovní kartu můžeš používat pouze ve své složce.", ephemeral=True)
        return False

    async def start_shift(self, interaction):
        if not await self._check_employee(interaction):
            return
        if interaction.user.id != self.user_id and not is_owner(interaction.user):
            return
        _, _, active = shift_totals(self.user_id)
        if active:
            await interaction.response.send_message("Už máš spuštěnou pracovní dobu.", ephemeral=True)
            return
        with db() as c:
            c.execute("INSERT INTO vm_shifts (user_id,started_at) VALUES (?,?)", (self.user_id, now_iso()))
            c.commit()
        await interaction.response.edit_message(embed=make_card_embed(self.user_id), view=EmployeeCardView(self.user_id))

    async def end_shift(self, interaction):
        if not await self._check_employee(interaction):
            return
        _, _, active = shift_totals(self.user_id)
        if not active:
            await interaction.response.send_message("Nemáš spuštěnou pracovní dobu.", ephemeral=True)
            return
        start = datetime.fromisoformat(active["started_at"])
        end = datetime.now(timezone.utc)
        seconds = max(0, int((end - start).total_seconds()))
        emp = employee_row(self.user_id)
        rate = RATES.get(emp["position"], 0)
        earned = int((seconds / 3600) * rate)
        with db() as c:
            c.execute("UPDATE vm_shifts SET ended_at=?,seconds=?,earned=? WHERE id=?",
                      (end.isoformat(), seconds, earned, active["id"]))
            c.commit()
        await interaction.response.edit_message(embed=make_card_embed(self.user_id), view=EmployeeCardView(self.user_id))

    async def clothes(self, interaction):
        if not await self._check_employee(interaction):
            return
        emp = employee_row(self.user_id)
        code = clothing_for(emp["position"]) if emp else None
        if not code:
            await interaction.response.send_message("Pro tuto pozici není nastavený kód oblečení.", ephemeral=True)
            return
        await interaction.response.send_message(f"Kód oblečení:\n`{code}`", ephemeral=True)

    async def badge(self, interaction):
        if not await self._check_employee(interaction):
            return
        emp = employee_row(self.user_id)
        command = badge_for(emp["position"], emp["ic_name"]) if emp else None
        if not command:
            await interaction.response.send_message("Pro tuto pozici není tlačítko visačky dostupné.", ephemeral=True)
            return
        await interaction.response.send_message(f"```{command}```", ephemeral=True)

    async def payment(self, interaction):
        if not is_owner(interaction.user):
            await interaction.response.send_message(
                f"Aktuálně k vyplacení: **{money(current_unpaid(self.user_id))}**. Výplatu může potvrdit pouze Majitel nebo Spolumajitel.",
                ephemeral=True
            )
            return
        await interaction.response.send_message(
            embed=make_payment_embed(self.user_id),
            view=PaymentConfirmView(self.user_id),
            ephemeral=True
        )

class PaymentConfirmView(discord.ui.View):
    def __init__(self, user_id):
        super().__init__(timeout=300)
        self.user_id = int(user_id)

    async def interaction_check(self, interaction):
        if not is_owner(interaction.user):
            await interaction.response.send_message("Výplatu může potvrdit pouze Majitel nebo Spolumajitel.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="VYPLACENO", style=discord.ButtonStyle.success)
    async def paid(self, interaction, button):
        amount = current_unpaid(self.user_id)
        if amount <= 0:
            await interaction.response.edit_message(
                embed=discord.Embed(title="Výplata", description="Není co vyplatit.", color=discord.Color.green()),
                view=None
            )
            return
        with db() as c:
            c.execute(
                "INSERT INTO vm_payments (user_id,amount,paid_by,paid_by_name,paid_at) VALUES (?,?,?,?,?)",
                (self.user_id, amount, interaction.user.id, interaction.user.display_name, now_iso())
            )
            c.commit()
        emp = employee_row(self.user_id)
        embed = discord.Embed(title="✅ VÝPLATA POTVRZENA", color=discord.Color.green())
        embed.add_field(name="Zaměstnanec", value=emp["ic_name"] if emp else str(self.user_id), inline=False)
        embed.add_field(name="Vyplaceno", value=f"**{money(amount)}**", inline=False)
        embed.add_field(name="Stav", value="🟢 VYPLACENO", inline=False)
        embed.add_field(name="Vyplatil", value=interaction.user.display_name, inline=False)
        embed.add_field(name="Datum", value=datetime.now(PRAGUE).strftime("%d.%m.%Y %H:%M"), inline=False)
        await interaction.response.edit_message(embed=embed, view=None)
        await refresh_card(self.user_id)
        try:
            guild = interaction.guild
            member = guild.get_member(self.user_id) if guild else None
            if member:
                await member.send(
                    f"🟢 Byla ti potvrzena výplata **{money(amount)}**.\nVyplatil: **{interaction.user.display_name}**."
                )
        except discord.Forbidden:
            pass

    @discord.ui.button(label="NEVYPLACENO", style=discord.ButtonStyle.danger)
    async def unpaid(self, interaction, button):
        await interaction.response.edit_message(
            embed=make_payment_embed(self.user_id),
            view=None
        )

class VanillaBot(commands.Bot):
    async def setup_hook(self):
        init_db()
        self.add_view(RegisterView())
        with db() as c:
            apps = c.execute("SELECT id FROM vm_applications WHERE status='pending'").fetchall()
            employees = c.execute("SELECT user_id FROM vm_employees").fetchall()
        for row in apps:
            self.add_view(ReviewView(row["id"]))
        for row in employees:
            self.add_view(EmployeeCardView(row["user_id"]))
        await self.tree.sync()

intents = discord.Intents.default()
intents.members = True
bot = VanillaBot(command_prefix="!", intents=intents)

@bot.event
async def on_ready():
    print(f"Vanilla Manager přihlášen jako {bot.user}")

@bot.tree.command(name="nastavit_panel", description="Vytvoří registrační panel Vanilla Manageru")
async def nastavit_panel(interaction: discord.Interaction):
    if not is_owner(interaction.user):
        await interaction.response.send_message("Tento příkaz může použít pouze Majitel nebo Spolumajitel.", ephemeral=True)
        return
    channel = interaction.guild.get_channel(REGISTRATION_CHANNEL_ID)
    if channel is None:
        await interaction.response.send_message(f"Registrační kanál nebyl nalezen. ID: {REGISTRATION_CHANNEL_ID}", ephemeral=True)
        return
    embed = discord.Embed(
        title="🍸 VANILLA UNICORN – NÁBOR",
        description="Chceš se stát součástí našeho týmu? Klikni na tlačítko níže a vyplň žádost o zaměstnání.",
        color=discord.Color.purple()
    )
    await channel.send(embed=embed, view=RegisterView())
    await interaction.response.send_message("Registrační panel byl vytvořen.", ephemeral=True)

@bot.tree.command(name="obnovit_slozku", description="Obnoví nebo vytvoří tvoji osobní pracovní složku")
async def obnovit_slozku(interaction: discord.Interaction):
    emp = employee_row(interaction.user.id)
    if not emp:
        await interaction.response.send_message("V databázi nejsi vedený jako schválený zaměstnanec.", ephemeral=True)
        return
    channel = await create_or_repair_employee_channel(interaction.guild, interaction.user.id)
    if channel:
        await interaction.response.send_message(f"Tvoje pracovní složka je připravená: {channel.mention}", ephemeral=True)
    else:
        await interaction.response.send_message("Složku se nepodařilo vytvořit. Zkontroluj oprávnění bota.", ephemeral=True)

@bot.tree.command(name="opravit_slozky", description="Zkontroluje a obnoví složky všech zaměstnanců")
async def opravit_slozky(interaction: discord.Interaction):
    if not is_owner(interaction.user):
        await interaction.response.send_message("Tento příkaz může použít pouze Majitel nebo Spolumajitel.", ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True)
    with db() as c:
        rows = c.execute("SELECT user_id FROM vm_employees WHERE guild_id=?", (interaction.guild_id,)).fetchall()
    repaired = 0
    failed = 0
    for row in rows:
        try:
            ch = await create_or_repair_employee_channel(interaction.guild, row["user_id"])
            if ch:
                repaired += 1
        except Exception as e:
            print(f"Chyba při obnově složky {row['user_id']}: {e}")
            failed += 1
    await interaction.followup.send(f"Kontrola dokončena. Připravené složky: {repaired}. Chyby: {failed}.", ephemeral=True)

@bot.tree.command(name="vanilla_info", description="Zobrazí informace o Vanilla Manageru")
async def vanilla_info(interaction: discord.Interaction):
    await interaction.response.send_message(
        "Vanilla Manager běží. Pro obnovení vlastní složky použij `/obnovit_slozku`; vedení může použít `/opravit_slozky`.",
        ephemeral=True
    )

if not TOKEN:
    raise RuntimeError("Chybí proměnná DISCORD_TOKEN v Railway Variables.")

bot.run(TOKEN)
