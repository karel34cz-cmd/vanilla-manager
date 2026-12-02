
import os
import sqlite3
import discord
from discord.ext import commands
from datetime import datetime, timezone

# ============================================================
# VANILLA MANAGER - NASTAVENI
# ============================================================

TOKEN = os.getenv("DISCORD_TOKEN")
DB_PATH = os.getenv("DB_PATH", "/data/vanilla.db")

REGISTRATION_CHANNEL = "➕・vytvořit-složku"
APPROVAL_CHANNEL = "📋・schvalovani-zamestnancu"
EMPLOYEE_CATEGORY = "📁 Vanilla | Složky zaměstnanců"

OWNER_ROLES = ["Majitel", "Spolumajitel"]
ADMIN_ROLE = "Admin"

POSITIONS = [
    "Zk.security",
    "Zk.barman",
    "Tanečnice",
    "DJ",
    "Pokladník"
]

ROLE_ASSIGNMENTS = {
    "Zk.security": ["Zk.security", "Sekuriťáci", "Vanilla Tým"],
    "Zk.barman": ["Zk.barman", "Barman/ky", "Vanilla Tým"],
    "Tanečnice": ["Tanečnice", "Tanečnice.", "Vanilla Tým"],
    "DJ": ["DJ", "Vanilla Tým"],
    "Pokladník": ["Pokladník", "Vanilla Tým"]
}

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
    "Manažer": 70000
}

CLOTHING = {
    "Zk.security": "ogjejqLRPX",
    "Security": "ogjejqLRPX",
    "Vedení Security": "ogjejqLRPX",
    "Zk.barman": "2aaMh9eS-r",
    "Barman": "2aaMh9eS-r",
    "Hl. barman": "2aaMh9eS-r",
    "DJ": "mG87LK5-zf"
}

BADGES = {
    "Pokladník": "/stav ~q~Vanilla Unicorn~p~~n~POKLADNÍ~n~~w~{name}",
    "Vedení Security": "/stav ~q~Vanilla Unicorn~n~~p~HL.SECURITY~n~~w~{name}",
    "Security": "/stav ~q~Vanilla Unicorn~p~~n~SECURITY~w~~n~{name}",
    "Zk.security": "/stav ~q~Vanilla Unicorn~p~~n~ZK.SECURITY~n~~w~{name}",
    "Zk.barman": "/stav ~q~Vanilla Unicorn~p~~n~ZK.BARMAN~n~~w~{name}",
    "Barman": "/stav ~q~Vanilla Unicorn~p~~n~BARMAN~n~~w~{name}",
    "Hl. barman": "/stav ~q~Vanilla Unicorn~n~~p~HL.BARMAN~n~~w~{name}"
}

# ============================================================
# DISCORD
# ============================================================

intents = discord.Intents.default()
intents.members = True
intents.guilds = True
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

# ============================================================
# DATABASE
# ============================================================

db = sqlite3.connect(DB_PATH, check_same_thread=False)
db.row_factory = sqlite3.Row
cursor = db.cursor()

cursor.executescript("""
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    guild_id INTEGER NOT NULL,
    ooc_age TEXT,
    ic_name TEXT,
    ic_dob TEXT,
    ic_phone TEXT,
    position TEXT,
    status TEXT DEFAULT 'pending',
    created_at TEXT,
    reviewed_by TEXT
);

CREATE TABLE IF NOT EXISTS employees (
    user_id INTEGER NOT NULL,
    guild_id INTEGER NOT NULL,
    channel_id INTEGER,
    card_message_id INTEGER,
    ic_name TEXT,
    position TEXT,
    PRIMARY KEY (user_id, guild_id)
);

CREATE TABLE IF NOT EXISTS shifts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    guild_id INTEGER NOT NULL,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    hourly_rate INTEGER NOT NULL,
    paid_at TEXT
);

CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    guild_id INTEGER NOT NULL,
    paid_by INTEGER NOT NULL,
    paid_at TEXT NOT NULL,
    hours REAL NOT NULL,
    amount INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);
""")

# Migrace starší databáze
columns = [row["name"] for row in cursor.execute("PRAGMA table_info(shifts)").fetchall()]
if "paid_at" not in columns:
    cursor.execute("ALTER TABLE shifts ADD COLUMN paid_at TEXT")

db.commit()


def now():
    return datetime.now(timezone.utc)


def now_text():
    return now().isoformat()


def get_employee(user_id, guild_id):
    return cursor.execute(
        "SELECT * FROM employees WHERE user_id=? AND guild_id=?",
        (user_id, guild_id)
    ).fetchone()


def is_management(member):
    return any(role.name in OWNER_ROLES for role in member.roles)


def find_role(guild, name):
    return discord.utils.get(guild.roles, name=name)


def current_position(member):
    names = [role.name for role in member.roles]
    priority = [
        "Vedení Security", "Security", "Zk.security",
        "Hl. barman", "Barman", "Zk.barman",
        "Tanečnice", "DJ", "Pokladník", "Manažer"
    ]
    for name in priority:
        if name in names:
            return name
    return "Zaměstnanec"


def current_rate(member):
    position = current_position(member)
    return RATES.get(position, 0)


def get_unpaid(user_id, guild_id):
    rows = cursor.execute("""
        SELECT * FROM shifts
        WHERE user_id=? AND guild_id=?
        AND ended_at IS NOT NULL AND paid_at IS NULL
    """, (user_id, guild_id)).fetchall()

    total_seconds = 0
    total_money = 0

    for row in rows:
        start = datetime.fromisoformat(row["started_at"])
        end = datetime.fromisoformat(row["ended_at"])
        seconds = max(0, (end - start).total_seconds())
        hours = seconds / 3600
        total_seconds += seconds
        total_money += hours * row["hourly_rate"]

    return rows, total_seconds / 3600, round(total_money)


def format_hours(hours):
    return f"{hours:.2f}".replace(".", ",")


def get_open_shift(user_id, guild_id):
    return cursor.execute("""
        SELECT * FROM shifts
        WHERE user_id=? AND guild_id=? AND ended_at IS NULL
        ORDER BY id DESC LIMIT 1
    """, (user_id, guild_id)).fetchone()


async def safe_followup(interaction, content=None, **kwargs):
    try:
        await interaction.followup.send(content=content, ephemeral=True, **kwargs)
    except Exception as error:
        print("Chyba odpovědi:", repr(error))


# ============================================================
# REGISTRACE
# ============================================================

class RegistrationModal(discord.ui.Modal, title="Registrace zaměstnance"):
    age = discord.ui.TextInput(
        label="OOC věk",
        placeholder="Například 18",
        max_length=3
    )
    ic_name = discord.ui.TextInput(
        label="IC jméno a příjmení",
        placeholder="Například John Smith",
        max_length=60
    )
    ic_dob = discord.ui.TextInput(
        label="IC datum narození",
        placeholder="DD.MM.RRRR",
        max_length=20
    )
    phone = discord.ui.TextInput(
        label="IC telefon",
        placeholder="Telefonní číslo postavy",
        max_length=30
    )

    async def on_submit(self, interaction):
        if not interaction.guild:
            return await interaction.response.send_message(
                "Registrace musí proběhnout na serveru.",
                ephemeral=True
            )

        pending = cursor.execute("""
            SELECT id FROM applications
            WHERE user_id=? AND guild_id=? AND status='pending'
        """, (interaction.user.id, interaction.guild.id)).fetchone()

        if pending:
            return await interaction.response.send_message(
                "Už máš podanou žádost, která čeká na schválení.",
                ephemeral=True
            )

        cursor.execute("""
            INSERT INTO applications
            (user_id, guild_id, ooc_age, ic_name, ic_dob, ic_phone, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            interaction.user.id,
            interaction.guild.id,
            str(self.age),
            str(self.ic_name),
            str(self.ic_dob),
            str(self.phone),
            now_text()
        ))
        db.commit()

        application_id = cursor.lastrowid

        await interaction.response.send_message(
            "Vyber si pozici, o kterou žádáš:",
            view=PositionView(application_id),
            ephemeral=True
        )


class PositionView(discord.ui.View):
    def __init__(self, application_id):
        super().__init__(timeout=300)
        self.application_id = application_id

        select = discord.ui.Select(
            placeholder="Vyber pracovní pozici",
            options=[
                discord.SelectOption(label=position, value=position)
                for position in POSITIONS
            ],
            custom_id=f"vanilla:position:{application_id}"
        )
        select.callback = self.select_position
        self.add_item(select)

    async def select_position(self, interaction):
        await interaction.response.defer(ephemeral=True)

        selected = interaction.data["values"][0]

        cursor.execute(
            "UPDATE applications SET position=? WHERE id=? AND user_id=?",
            (selected, self.application_id, interaction.user.id)
        )
        db.commit()

        app = cursor.execute(
            "SELECT * FROM applications WHERE id=?",
            (self.application_id,)
        ).fetchone()

        if not app:
            return await safe_followup(interaction, "Žádost nebyla nalezena.")

        channel = discord.utils.get(
            interaction.guild.text_channels,
            name=APPROVAL_CHANNEL
        )

        if not channel:
            return await safe_followup(
                interaction,
                f"Nemohu najít kanál {APPROVAL_CHANNEL}. Zkontroluj jeho název."
            )

        embed = discord.Embed(
            title="NOVÁ ŽÁDOST O ZAMĚSTNÁNÍ",
            color=discord.Color.gold(),
            timestamp=now()
        )
        embed.add_field(
            name="OOC INFORMACE",
            value=f"Věk: {app['ooc_age']}",
            inline=False
        )
        embed.add_field(
            name="IC INFORMACE",
            value=(
                f"Jméno: {app['ic_name']}\n"
                f"Datum narození: {app['ic_dob']}\n"
                f"Telefon: {app['ic_phone']}\n"
                f"Pozice: {selected}"
            ),
            inline=False
        )
        embed.add_field(
            name="ŽADATEL",
            value=f"<@{app['user_id']}>",
            inline=False
        )

        message = await channel.send(
            embed=embed,
            view=ReviewView(self.application_id)
        )

        cursor.execute(
            "UPDATE applications SET review_message_id=? WHERE id=?",
            (message.id, self.application_id)
        )
        db.commit()

        await safe_followup(
            interaction,
            "Tvoje žádost byla odeslána vedení k posouzení."
        )


class RegistrationPanel(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="VYTVOŘIT OSOBNÍ SLOŽKU",
        emoji="📁",
        style=discord.ButtonStyle.success,
        custom_id="vanilla:registration"
    )
    async def register(self, interaction, button):
        await interaction.response.send_modal(RegistrationModal())


# ============================================================
# SCHVALOVANI ZADOSTI
# ============================================================

class ReviewView(discord.ui.View):
    def __init__(self, application_id):
        super().__init__(timeout=None)
        self.application_id = application_id

        approve = discord.ui.Button(
            label="SCHVÁLIT",
            emoji="✅",
            style=discord.ButtonStyle.success,
            custom_id=f"vanilla:approve:{application_id}"
        )
        reject = discord.ui.Button(
            label="ZAMÍTNOUT",
            emoji="❌",
            style=discord.ButtonStyle.danger,
            custom_id=f"vanilla:reject:{application_id}"
        )

        approve.callback = self.approve
        reject.callback = self.reject
        self.add_item(approve)
        self.add_item(reject)

    async def approve(self, interaction):
        await interaction.response.defer(ephemeral=True)

        if not is_management(interaction.user):
            return await safe_followup(
                interaction,
                "Tuto akci může provést pouze Majitel nebo Spolumajitel."
            )

        app = cursor.execute(
            "SELECT * FROM applications WHERE id=?",
            (self.application_id,)
        ).fetchone()

        if not app or app["status"] != "pending":
            return await safe_followup(interaction, "Tato žádost už byla vyřízena.")

        guild = interaction.guild
        member = guild.get_member(app["user_id"])

        if not member:
            try:
                member = await guild.fetch_member(app["user_id"])
            except discord.NotFound:
                return await safe_followup(interaction, "Uživatel už není na serveru.")

        role_names = ROLE_ASSIGNMENTS.get(app["position"], [])
        roles = []

        for name in role_names:
            role = find_role(guild, name)
            if not role:
                return await safe_followup(
                    interaction,
                    f"Na serveru chybí role **{name}**. Vytvoř ji a zkus to znovu."
                )
            if role >= guild.me.top_role:
                return await safe_followup(
                    interaction,
                    f"Role **{name}** je výše než role bota. Přesuň roli bota nad ni."
                )
            roles.append(role)

        try:
            await member.add_roles(*roles, reason="Schválení žádosti Vanilla Manager")
        except discord.Forbidden:
            return await safe_followup(
                interaction,
                "Bot nemá oprávnění přidělit role. Zkontroluj Manage Roles a pořadí rolí."
            )

        category = discord.utils.get(
            guild.categories,
            name=EMPLOYEE_CATEGORY
        )

        if not category:
            category = await guild.create_category(EMPLOYEE_CATEGORY)

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            member: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                attach_files=True
            ),
            guild.me: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                manage_channels=True,
                attach_files=True
            )
        }

        for role_name in OWNER_ROLES:
            role = find_role(guild, role_name)
            if role:
                overwrites[role] = discord.PermissionOverwrite(
                    view_channel=True,
                    send_messages=True,
                    read_message_history=True,
                    manage_channels=True
                )

        admin_role = find_role(guild, ADMIN_ROLE)
        if admin_role:
            overwrites[admin_role] = discord.PermissionOverwrite(
                view_channel=True,
                send_messages=False,
                read_message_history=True
            )

        channel_name = f"📁-{member.display_name}".lower().replace(" ", "-")[:90]

        employee_channel = await guild.create_text_channel(
            channel_name,
            category=category,
            overwrites=overwrites,
            reason="Osobní složka zaměstnance"
        )

        cursor.execute("""
            INSERT OR REPLACE INTO employees
            (user_id, guild_id, channel_id, ic_name, position)
            VALUES (?, ?, ?, ?, ?)
        """, (
            member.id,
            guild.id,
            employee_channel.id,
            app["ic_name"],
            app["position"]
        ))
        cursor.execute(
            "UPDATE applications SET status='approved', reviewed_by=? WHERE id=?",
            (interaction.user.display_name, self.application_id)
        )
        db.commit()

        await employee_channel.send(
            content=f"{member.mention}",
            embed=discord.Embed(
                title="VANILLA UNICORN | ZAMĚSTNANECKÁ KARTA",
                description=(
                    f"**IC jméno:** {app['ic_name']}\n"
                    f"**Pozice:** {app['position']}\n\n"
                    "Zde najdeš svou pracovní kartu a ovládání směn."
                ),
                color=discord.Color.gold()
            ),
            view=EmployeeCardView(member.id)
        )

        cursor.execute("""
            UPDATE employees SET card_message_id=(
                SELECT MAX(id) FROM employees
            ) WHERE user_id=? AND guild_id=?
        """, (member.id, guild.id))
        db.commit()

        await safe_followup(
            interaction,
            f"Žádost byla schválena. Složka: {employee_channel.mention}"
        )

        try:
            await member.send(
                f"Tvoje žádost do Vanilla Unicorn byla schválena. "
                f"Tvoje osobní složka je {employee_channel.mention}."
            )
        except discord.Forbidden:
            pass

        try:
            await interaction.message.edit(view=None)
        except Exception:
            pass

    async def reject(self, interaction):
        await interaction.response.defer(ephemeral=True)

        if not is_management(interaction.user):
            return await safe_followup(
                interaction,
                "Tuto akci může provést pouze Majitel nebo Spolumajitel."
            )

        app = cursor.execute(
            "SELECT * FROM applications WHERE id=?",
            (self.application_id,)
        ).fetchone()

        if not app or app["status"] != "pending":
            return await safe_followup(interaction, "Tato žádost už byla vyřízena.")

        cursor.execute(
            "UPDATE applications SET status='rejected', reviewed_by=? WHERE id=?",
            (interaction.user.display_name, self.application_id)
        )
        db.commit()

        member = interaction.guild.get_member(app["user_id"])

        if member:
            try:
                await member.send(
                    "Tvoje žádost do Vanilla Unicorn byla zamítnuta. "
                    "Děkujeme za zájem."
                )
            except discord.Forbidden:
                pass

            try:
                await member.kick(reason="Žádost o zaměstnání byla zamítnuta.")
            except discord.Forbidden:
                pass

        await safe_followup(interaction, "Žádost byla zamítnuta.")

        try:
            await interaction.message.edit(view=None)
        except Exception:
            pass


# ============================================================
# ZAMESTNANECKA KARTA A TLACITKA
# ============================================================

class EmployeeCardView(discord.ui.View):
    def __init__(self, employee_id):
        super().__init__(timeout=None)
        self.employee_id = employee_id

        self.add_button(
            "ZAČÍT PRACOVNÍ DOBU", "▶", discord.ButtonStyle.success,
            "start", 0
        )
        self.add_button(
            "UKONČIT PRACOVNÍ DOBU", "⏹", discord.ButtonStyle.danger,
            "end", 0
        )

        employee = None
        for row in cursor.execute(
            "SELECT * FROM employees WHERE user_id=?",
            (employee_id,)
        ).fetchall():
            employee = row
            break

        position = employee["position"] if employee else ""

        if position != "Tanečnice":
            self.add_button(
                "OBLEČENÍ", "👕", discord.ButtonStyle.secondary,
                "clothes", 1
            )
            self.add_button(
                "VISAČKA", "🪪", discord.ButtonStyle.secondary,
                "badge", 1
            )

        self.add_button(
            "MOJE VÝPLATA", "💰", discord.ButtonStyle.primary,
            "pay", 2
        )
        self.add_button(
            "VYPLATIT", "💸", discord.ButtonStyle.success,
            "payout", 2
        )

    def add_button(self, label, emoji, style, action, row):
        button = discord.ui.Button(
            label=label,
            emoji=emoji,
            style=style,
            row=row,
            custom_id=f"vanilla:employee:{action}:{self.employee_id}"
        )

        async def callback(interaction):
            await self.dispatch(interaction, action)

        button.callback = callback
        self.add_item(button)

    async def dispatch(self, interaction, action):
        # Odpověď se potvrdí ihned, aby Discord nehlásil timeout.
        await interaction.response.defer(ephemeral=True, thinking=True)

        guild = interaction.guild
        member = guild.get_member(self.employee_id)

        if not member:
            try:
                member = await guild.fetch_member(self.employee_id)
            except discord.NotFound:
                return await safe_followup(interaction, "Zaměstnanec nebyl nalezen.")

        manager = is_management(interaction.user)

        if action == "payout":
            if not manager:
                return await safe_followup(
                    interaction,
                    "Výplatu může provádět pouze Majitel nebo Spolumajitel."
                )

            rows, hours, amount = get_unpaid(member.id, guild.id)

            if amount <= 0 or not rows:
                return await safe_followup(
                    interaction,
                    "Tento zaměstnanec momentálně nemá žádnou nevyplacenou výplatu."
                )

            await safe_followup(
                interaction,
                f"**Výplata pro {member.mention}**\n"
                f"Odpracováno: **{format_hours(hours)} hodin**\n"
                f"K vyplacení: **{amount:,} $**".replace(",", " "),
                view=ConfirmPayoutView(member.id, guild.id, interaction.user.id, amount, hours)
            )
            return

        if interaction.user.id != self.employee_id and not manager:
            return await safe_followup(
                interaction,
                "Tuto zaměstnaneckou kartu může používat pouze její majitel."
            )

        if action == "start":
            if get_open_shift(member.id, guild.id):
                return await safe_followup(
                    interaction,
                    "Pracovní dobu už máš spuštěnou."
                )

            rate = current_rate(member)
            if rate <= 0:
                return await safe_followup(
                    interaction,
                    "Nepodařilo se zjistit hodinovou mzdu. Zkontroluj pracovní roli."
                )

            cursor.execute("""
                INSERT INTO shifts (user_id, guild_id, started_at, hourly_rate)
                VALUES (?, ?, ?, ?)
            """, (member.id, guild.id, now_text(), rate))
            db.commit()

            return await safe_followup(
                interaction,
                f"✅ Pracovní doba byla zahájena.\nHodinová mzda: **{rate:,} $**".replace(",", " ")
            )

        if action == "end":
            shift = get_open_shift(member.id, guild.id)

            if not shift:
                return await safe_followup(
                    interaction,
                    "Nemáš spuštěnou pracovní dobu."
                )

            end = now()
            start = datetime.fromisoformat(shift["started_at"])
            hours = (end - start).total_seconds() / 3600
            amount = round(hours * shift["hourly_rate"])

            cursor.execute(
                "UPDATE shifts SET ended_at=? WHERE id=?",
                (end.isoformat(), shift["id"])
            )
            db.commit()

            return await safe_followup(
                interaction,
                f"⏹ Pracovní doba byla ukončena.\n"
                f"Odpracováno: **{format_hours(hours)} hodin**\n"
                f"Výdělek za směnu: **{amount:,} $**".replace(",", " ")
            )

        if action == "pay":
            rows, hours, amount = get_unpaid(member.id, guild.id)

            open_shift = get_open_shift(member.id, guild.id)
            extra = "\n⚠️ Aktuálně máš spuštěnou směnu, která zatím není započítána." if open_shift else ""

            return await safe_followup(
                interaction,
                f"💰 **MOJE VÝPLATA**\n"
                f"Odpracováno: **{format_hours(hours)} hodin**\n"
                f"K vyplacení: **{amount:,} $**"
                f"{extra}".replace(",", " ")
            )

        if action == "clothes":
            position = current_position(member)
            code = CLOTHING.get(position)

            if not code:
                return await safe_followup(
                    interaction,
                    "Pro tvoji aktuální pozici není nastavený kód oblečení."
                )

            return await safe_followup(
                interaction,
                f"👕 **KÓD OBLEČENÍ – {position}**\n```{code}```"
            )

        if action == "badge":
            position = current_position(member)
            template = BADGES.get(position)

            if not template:
                return await safe_followup(
                    interaction,
                    "Pro tvoji aktuální pozici není nastavená visačka."
                )

            employee = get_employee(member.id, guild.id)
            ic_name = employee["ic_name"] if employee else member.display_name
            command = template.format(name=ic_name)

            return await safe_followup(
                interaction,
                f"🪪 **TVOJE VISAČKA**\n```{command}```"
            )


# ============================================================
# POTVRZENI VYPLATY
# ============================================================

class ConfirmPayoutView(discord.ui.View):
    def __init__(self, employee_id, guild_id, manager_id, amount, hours):
        super().__init__(timeout=120)
        self.employee_id = employee_id
        self.guild_id = guild_id
        self.manager_id = manager_id
        self.amount = amount
        self.hours = hours

    @discord.ui.button(
        label="POTVRDIT VYPLACENÍ",
        emoji="✅",
        style=discord.ButtonStyle.success,
        custom_id="vanilla:payout:confirm"
    )
    async def confirm(self, interaction, button):
        await interaction.response.defer(ephemeral=True, thinking=True)

        if not is_management(interaction.user):
            return await safe_followup(
                interaction,
                "Výplatu může potvrdit pouze Majitel nebo Spolumajitel."
            )

        rows, hours, amount = get_unpaid(self.employee_id, self.guild_id)

        if not rows or amount <= 0:
            return await safe_followup(
                interaction,
                "Tato výplata už byla zpracována nebo nemá žádnou částku."
            )

        # Vždy použijeme aktuální částku, ne starou částku z otevřeného okna.
        paid_at = now_text()

        cursor.execute("""
            UPDATE shifts SET paid_at=?
            WHERE user_id=? AND guild_id=?
            AND ended_at IS NOT NULL AND paid_at IS NULL
        """, (paid_at, self.employee_id, self.guild_id))

        cursor.execute("""
            INSERT INTO payments
            (user_id, guild_id, paid_by, paid_at, hours, amount)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            self.employee_id,
            self.guild_id,
            interaction.user.id,
            paid_at,
            hours,
            amount
        ))
        db.commit()

        employee = interaction.guild.get_member(self.employee_id)

        await safe_followup(
            interaction,
            f"✅ Výplata pro {employee.mention if employee else 'zaměstnance'} "
            f"byla označena jako vyplacená.\n"
            f"**Vyplaceno: {amount:,} $**".replace(",", " ")
        )

        if employee:
            try:
                await employee.send(
                    f"✅ **Tvoje výplata byla úspěšně vyplacena!**\n"
                    f"Částka: **{amount:,} $**\n"
                    f"Odpracováno: **{format_hours(hours)} hodin**".replace(",", " ")
                )
            except discord.Forbidden:
                pass

        button.disabled = True
        try:
            await interaction.message.edit(view=self)
        except Exception:
            pass


# ============================================================
# PANEL A OBNOVENI PO RESTARTU
# ============================================================

async def ensure_registration_panel(guild):
    channel = discord.utils.get(
        guild.text_channels,
        name=REGISTRATION_CHANNEL
    )

    if not channel:
        print(f"CHYBA: Není nalezen kanál {REGISTRATION_CHANNEL}")
        return

    saved = cursor.execute(
        "SELECT value FROM settings WHERE key=?",
        (f"panel_{guild.id}",)
    ).fetchone()

    if saved:
        try:
            await channel.fetch_message(int(saved["value"]))
            return
        except (discord.NotFound, discord.HTTPException, ValueError):
            pass

    embed = discord.Embed(
        title="VANILLA UNICORN | NÁBOR",
        description=(
            "Chceš se stát součástí našeho týmu?\n\n"
            "Klikni na tlačítko níže a vyplň registrační formulář.\n"
            "Po odeslání bude tvoje žádost předána vedení."
        ),
        color=discord.Color.gold()
    )
    message = await channel.send(embed=embed, view=RegistrationPanel())

    cursor.execute(
        "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
        (f"panel_{guild.id}", str(message.id))
    )
    db.commit()


@bot.event
async def on_ready():
    print(f"Vanilla Manager přihlášen jako {bot.user}")

    # Trvalé tlačítko registračního panelu
    bot.add_view(RegistrationPanel())

    # Obnovení tlačítek schvalování a zaměstnaneckých karet
    for app in cursor.execute(
        "SELECT id FROM applications WHERE status='pending'"
    ).fetchall():
        bot.add_view(ReviewView(app["id"]))

    employees = cursor.execute(
        "SELECT user_id FROM employees"
    ).fetchall()

    for employee in employees:
        bot.add_view(EmployeeCardView(employee["user_id"]))

    for guild in bot.guilds:
        try:
            await ensure_registration_panel(guild)
        except Exception as error:
            print("Chyba při vytváření registračního panelu:", repr(error))


@bot.event
async def on_member_remove(member):
    # Zaměstnanecké záznamy se nemažou, aby zůstala zachována historie.
    pass


@bot.event
async def on_error(event, *args, **kwargs):
    import traceback
    print(f"CHYBA V EVENTU {event}")
    traceback.print_exc()


# ============================================================
# START
# ============================================================

if not TOKEN:
    raise RuntimeError(
        "Chybí proměnná DISCORD_TOKEN. Nastav ji v Railway Variables."
    )

bot.run(TOKEN)
