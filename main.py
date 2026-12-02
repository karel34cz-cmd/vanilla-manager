import discord
from discord.ext import commands
from discord import app_commands
import sqlite3
import os
import re
import unicodedata
import time

# ---------------- CONFIG ----------------

TOKEN = os.getenv("DISCORD_TOKEN")

REGISTRATION_CHANNEL = "➕・vytvořit-složku"
APPROVAL_CHANNEL = "📋・schvalovani-zamestnancu"
EMPLOYEE_CATEGORY = "📁 Vanilla | Složky zaměstnanců"

OWNER_ROLES = ["Majitel", "Spolumajitel"]
ADMIN_ROLE = "Admin"
TEAM_ROLE = "Vanilla Tým"

# Výdělky za hodinu
DEFAULT_RATES = {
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

# Role při přijetí
POSITION_ROLES = {
    "Security": ["Zk.security", "Security", TEAM_ROLE],
    "Barman/ky": ["Zk.barman", TEAM_ROLE],
    "Tanečnice": ["Tanečnice", TEAM_ROLE],
    "DJ": ["DJ", TEAM_ROLE],
    "Pokladník": ["Pokladník", TEAM_ROLE],
    "Manažer": ["Manažer", TEAM_ROLE],
}

intents = discord.Intents.default()
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)
db = None


# ---------------- DATABASE ----------------

def init_database():
    global db
    path = os.getenv("DB_PATH", "vanilla.db")
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)

    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row

    db.executescript("""
    CREATE TABLE IF NOT EXISTS applications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        data TEXT,
        position TEXT,
        message_id INTEGER,
        status TEXT DEFAULT 'pending'
    );

    CREATE TABLE IF NOT EXISTS employees (
        user_id INTEGER PRIMARY KEY,
        work_channel_id INTEGER,
        ooc_channel_id INTEGER,
        position TEXT,
        character_name TEXT
    );

    CREATE TABLE IF NOT EXISTS shifts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        started REAL,
        ended REAL,
        rate INTEGER,
        role_name TEXT,
        amount INTEGER DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS rates (
        role_id INTEGER PRIMARY KEY,
        amount INTEGER
    );
    """)
    db.commit()


def is_management(member):
    return any(role.name in OWNER_ROLES for role in member.roles)


def has_owner(member):
    return any(role.name == "Majitel" for role in member.roles)


def find_role(guild, name):
    return discord.utils.get(guild.roles, name=name)


def current_rate(member):
    found = []

    for role in member.roles:
        custom = db.execute(
            "SELECT amount FROM rates WHERE role_id=?",
            (role.id,)
        ).fetchone()

        if custom:
            found.append((custom["amount"], role.name))
        elif role.name in DEFAULT_RATES:
            found.append((DEFAULT_RATES[role.name], role.name))

    if not found:
        return None, None

    # Při více hodnostních rolích použije nejvyšší sazbu.
    return max(found, key=lambda x: x[0])


def slug(value):
    value = unicodedata.normalize("NFKD", value)
    value = value.encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value.lower())
    return value.strip("-")[:65]


# ---------------- REGISTRATION ----------------

class RegistrationModal(discord.ui.Modal):
    def __init__(self):
        super().__init__(title="Vanilla – Registrace")

        self.age = discord.ui.TextInput(
            label="OOC věk",
            placeholder="Kolik ti je let?",
            max_length=3
        )

        self.character = discord.ui.TextInput(
            label="IC jméno a příjmení",
            placeholder="Jméno tvé herní postavy",
            max_length=80
        )

        self.birth = discord.ui.TextInput(
            label="IC datum narození",
            placeholder="Například 15. 5. 1998",
            max_length=30
        )

        self.phone = discord.ui.TextInput(
            label="IC telefonní číslo",
            placeholder="Telefon tvé herní postavy",
            max_length=30
        )

        self.add_item(self.age)
        self.add_item(self.character)
        self.add_item(self.birth)
        self.add_item(self.phone)

    async def on_submit(self, interaction):
        if not self.age.value.isdigit():
            return await interaction.response.send_message(
                "OOC věk musí být číslo.",
                ephemeral=True
            )

        data = {
            "age": self.age.value,
            "character": self.character.value,
            "birth": self.birth.value,
            "phone": self.phone.value
        }

        await interaction.response.send_message(
            "Vyber si pracovní pozici:",
            view=PositionView(data, interaction.user.id),
            ephemeral=True
        )


class RegisterView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Vytvořit složku",
        emoji="📁",
        style=discord.ButtonStyle.success,
        custom_id="vanilla:register"
    )
    async def register(self, interaction, button):
        await interaction.response.send_modal(RegistrationModal())


class PositionSelect(discord.ui.Select):
    def __init__(self, data, user_id):
        self.data = data
        self.user_id = user_id

        options = [
            discord.SelectOption(label=name)
            for name in POSITION_ROLES
        ]

        super().__init__(
            placeholder="Vyber pracovní pozici",
            options=options,
            custom_id="vanilla:position"
        )

    async def callback(self, interaction):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message(
                "Tento formulář patří jinému uživateli.",
                ephemeral=True
            )

        position = self.values[0]

        channel = discord.utils.get(
            interaction.guild.text_channels,
            name=APPROVAL_CHANNEL
        )

        if channel is None:
            return await interaction.response.send_message(
                "Nenašel jsem schvalovací kanál.",
                ephemeral=True
            )

        application_data = dict(self.data)
        application_data["user_id"] = self.user_id

        import json

        cursor = db.execute(
            "INSERT INTO applications (user_id, data, position) VALUES (?, ?, ?)",
            (self.user_id, json.dumps(application_data, ensure_ascii=False), position)
        )
        db.commit()
        application_id = cursor.lastrowid

        embed = discord.Embed(
            title="📋 NOVÁ ŽÁDOST O PŘIJETÍ",
            color=discord.Color.orange()
        )

        embed.add_field(
            name="OOC INFORMACE",
            value=f"Věk: {self.data['age']}",
            inline=False
        )

        embed.add_field(
            name="IC INFORMACE",
            value=(
                f"Jméno: {self.data['character']}\n"
                f"Datum narození: {self.data['birth']}\n"
                f"Telefon: {self.data['phone']}\n"
                f"Pozice: {position}"
            ),
            inline=False
        )

        embed.add_field(
            name="Žadatel",
            value=f"<@{self.user_id}>",
            inline=False
        )

        message = await channel.send(
            embed=embed,
            view=ApprovalView()
        )

        db.execute(
            "UPDATE applications SET message_id=? WHERE id=?",
            (message.id, application_id)
        )
        db.commit()

        await interaction.response.send_message(
            "Žádost byla úspěšně odeslána vedení. Vyčkej na rozhodnutí.",
            ephemeral=True
        )


class PositionView(discord.ui.View):
    def __init__(self, data, user_id):
        super().__init__(timeout=180)
        self.add_item(PositionSelect(data, user_id))


# ---------------- APPROVAL ----------------

async def create_employee_channels(guild, member, position, character):
    category = discord.utils.get(
        guild.categories,
        name=EMPLOYEE_CATEGORY
    )

    if category is None:
        raise ValueError("Kategorie zaměstnanců nebyla nalezena.")

    base = f"{slug(position)}-{slug(character)}"

    work_name = f"{base}-dochazka"[:100]
    ooc_name = f"{base}-ooc"[:100]

    everyone = guild.default_role
    admin = find_role(guild, ADMIN_ROLE)
    owner = find_role(guild, "Majitel")
    coowner = find_role(guild, "Spolumajitel")

    work_permissions = {
        everyone: discord.PermissionOverwrite(view_channel=False)
    }

    ooc_permissions = {
        everyone: discord.PermissionOverwrite(view_channel=False)
    }

    # Vedení má plný přístup.
    for role in [owner, coowner]:
        if role:
            work_permissions[role] = discord.PermissionOverwrite(
                view_channel=True,
                read_message_history=True,
                send_messages=True,
                manage_messages=True,
                manage_channels=True
            )
            ooc_permissions[role] = work_permissions[role]

    # Admin vidí všechny složky, ale píše pouze do OOC.
    if admin:
        work_permissions[admin] = discord.PermissionOverwrite(
            view_channel=True,
            read_message_history=True,
            send_messages=False,
            send_messages_in_threads=False
        )
        ooc_permissions[admin] = discord.PermissionOverwrite(
            view_channel=True,
            read_message_history=True,
            send_messages=True,
            send_messages_in_threads=True
        )

    # Zaměstnanec vidí pouze své kanály.
    work_permissions[member] = discord.PermissionOverwrite(
        view_channel=True,
        read_message_history=True,
        send_messages=False
    )

    ooc_permissions[member] = discord.PermissionOverwrite(
        view_channel=True,
        read_message_history=True,
        send_messages=True
    )

    work_channel = await guild.create_text_channel(
        work_name,
        category=category,
        overwrites=work_permissions
    )

    ooc_channel = await guild.create_text_channel(
        ooc_name,
        category=category,
        overwrites=ooc_permissions
    )

    db.execute(
        """INSERT OR REPLACE INTO employees
        (user_id, work_channel_id, ooc_channel_id, position, character_name)
        VALUES (?, ?, ?, ?, ?)""",
        (member.id, work_channel.id, ooc_channel.id, position, character)
    )
    db.commit()

    embed = discord.Embed(
        title="🍦 VANILLA – PRACOVNÍ KARTA",
        description=(
            f"**Zaměstnanec:** {character}\n"
            f"**Pozice:** {position}\n\n"
            "Zde můžeš evidovat svou pracovní dobu a výplatu."
        ),
        color=discord.Color.gold()
    )

    await work_channel.send(
        embed=embed,
        view=EmployeeView()
    )

    await ooc_channel.send(
        f"💬 OOC komunikace zaměstnance **{character}** s vedením."
    )

    return work_channel, ooc_channel


class ApprovalView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    async def check_manager(self, interaction):
        if not is_management(interaction.user):
            await interaction.response.send_message(
                "Žádosti mohou schvalovat pouze Majitel a Spolumajitel.",
                ephemeral=True
            )
            return False
        return True

    @discord.ui.button(
        label="PROŠEL",
        style=discord.ButtonStyle.success,
        custom_id="vanilla:approve"
    )
    async def approve(self, interaction, button):
        if not await self.check_manager(interaction):
            return

        row = db.execute(
            "SELECT * FROM applications WHERE message_id=?",
            (interaction.message.id,)
        ).fetchone()

        if not row or row["status"] != "pending":
            return await interaction.response.send_message(
                "Tato žádost už byla vyřízena.",
                ephemeral=True
            )

        import json
        data = json.loads(row["data"])
        guild = interaction.guild
        member = guild.get_member(row["user_id"])

        if member is None:
            member = await guild.fetch_member(row["user_id"])

        position = row["position"]
        role_names = POSITION_ROLES[position]

        missing = [
            name for name in role_names
            if find_role(guild, name) is None
        ]

        # Barman/ky může být samostatná skupinová role.
        if position == "Barman/ky":
            missing = [
                name for name in missing
                if name != "Barman/ky"
            ]

        if missing:
            return await interaction.response.send_message(
                "Chybí tyto Discord role: " + ", ".join(missing),
                ephemeral=True
            )

        roles = [
            find_role(guild, name)
            for name in role_names
            if find_role(guild, name)
        ]

        try:
            await member.add_roles(*roles, reason="Schválení žádosti Vanilla")
            await create_employee_channels(
                guild, member, position, data["character"]
            )
        except Exception as error:
            return await interaction.response.send_message(
                f"Vytvoření zaměstnance se nepodařilo: {error}",
                ephemeral=True
            )

        db.execute(
            "UPDATE applications SET status='approved' WHERE id=?",
            (row["id"],)
        )
        db.commit()

        embed = interaction.message.embeds[0]
        embed.color = discord.Color.green()
        embed.add_field(
            name="Výsledek",
            value=f"✅ PROŠEL – schválil {interaction.user.mention}",
            inline=False
        )

        await interaction.response.edit_message(
            embed=embed,
            view=None
        )

        try:
            await member.send(
                "🍦 Tvoje žádost do Vanilla byla schválena! "
                "Byla ti vytvořena osobní složka."
            )
        except discord.Forbidden:
            pass

    @discord.ui.button(
        label="NEPROŠEL",
        style=discord.ButtonStyle.danger,
        custom_id="vanilla:reject"
    )
    async def reject(self, interaction, button):
        if not await self.check_manager(interaction):
            return

        row = db.execute(
            "SELECT * FROM applications WHERE message_id=?",
            (interaction.message.id,)
        ).fetchone()

        if not row or row["status"] != "pending":
            return await interaction.response.send_message(
                "Tato žádost už byla vyřízena.",
                ephemeral=True
            )

        member = interaction.guild.get_member(row["user_id"])

        if member:
            try:
                await member.send(
                    "Tvoje žádost do Vanilla nebyla schválena. "
                    "Byl/a jsi odebrán/a ze serveru."
                )
            except discord.Forbidden:
                pass

        db.execute(
            "UPDATE applications SET status='rejected' WHERE id=?",
            (row["id"],)
        )
        db.commit()

        embed = interaction.message.embeds[0]
        embed.color = discord.Color.red()
        embed.add_field(
            name="Výsledek",
            value=f"❌ NEPROŠEL – rozhodl {interaction.user.mention}",
            inline=False
        )

        await interaction.response.edit_message(
            embed=embed,
            view=None
        )

        if member:
            await member.kick(reason="Žádost do Vanilla nebyla schválena.")


# ---------------- WORK TIME AND PAYROLL ----------------

class EmployeeView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    def authorized(self, interaction):
        if interaction.user.id == interaction.client.user.id:
            return False

        employee = db.execute(
            "SELECT user_id FROM employees WHERE work_channel_id=?",
            (interaction.channel_id,)
        ).fetchone()

        if not employee:
            return False

        return (
            interaction.user.id == employee["user_id"]
            or is_management(interaction.user)
        )

    async def employee(self, interaction):
        if not self.authorized(interaction):
            await interaction.response.send_message(
                "Nemáš oprávnění používat tuto pracovní kartu.",
                ephemeral=True
            )
            return None

        return db.execute(
            "SELECT * FROM employees WHERE work_channel_id=?",
            (interaction.channel_id,)
        ).fetchone()

    @discord.ui.button(
        label="ZAČÍT PRACOVNÍ DOBU",
        emoji="▶",
        style=discord.ButtonStyle.success,
        custom_id="vanilla:shift_start"
    )
    async def start(self, interaction, button):
        employee = await self.employee(interaction)
        if not employee:
            return

        member = interaction.guild.get_member(employee["user_id"])
        rate, role_name = current_rate(member)

        if not rate:
            return await interaction.response.send_message(
                "Nemáš žádnou rozpoznanou pracovní roli s hodinovou sazbou.",
                ephemeral=True
            )

        open_shift = db.execute(
            "SELECT id FROM shifts WHERE user_id=? AND ended IS NULL",
            (member.id,)
        ).fetchone()

        if open_shift:
            return await interaction.response.send_message(
                "Pracovní dobu už máš zapnutou.",
                ephemeral=True
            )

        db.execute(
            "INSERT INTO shifts (user_id, started, rate, role_name) VALUES (?, ?, ?, ?)",
            (member.id, time.time(), rate, role_name)
        )
        db.commit()

        await interaction.response.send_message(
            f"✅ Pracovní doba zahájena. Sazba: **{rate:,} $/hod.** (role {role_name})",
            ephemeral=True
        )

    @discord.ui.button(
        label="UKONČIT PRACOVNÍ DOBU",
        emoji="■",
        style=discord.ButtonStyle.danger,
        custom_id="vanilla:shift_end"
    )
    async def end(self, interaction, button):
        employee = await self.employee(interaction)
        if not employee:
            return

        member = interaction.guild.get_member(employee["user_id"])

        shift = db.execute(
            "SELECT * FROM shifts WHERE user_id=? AND ended IS NULL",
            (member.id,)
        ).fetchone()

        if not shift:
            return await interaction.response.send_message(
                "Nemáš zapnutou pracovní dobu.",
                ephemeral=True
            )

        now = time.time()
        seconds = now - shift["started"]
        amount = int(shift["rate"] * seconds / 3600)

        db.execute(
            "UPDATE shifts SET ended=?, amount=? WHERE id=?",
            (now, amount, shift["id"])
        )
        db.commit()

        await interaction.response.send_message(
            f"⏹ Směna ukončena.\n"
            f"Odpracováno: **{seconds / 3600:.2f} hodin**\n"
            f"Výdělek: **{amount:,} $**",
            ephemeral=True
        )

    @discord.ui.button(
        label="MOJE VÝPLATA",
        emoji="💰",
        style=discord.ButtonStyle.primary,
        custom_id="vanilla:pay"
    )
    async def pay(self, interaction, button):
        employee = await self.employee(interaction)
        if not employee:
            return

        member = interaction.guild.get_member(employee["user_id"])
        rate, role_name = current_rate(member)

        total = db.execute(
            "SELECT COALESCE(SUM(amount), 0) AS total FROM shifts WHERE user_id=?",
            (member.id,)
        ).fetchone()["total"]

        open_shift = db.execute(
            "SELECT * FROM shifts WHERE user_id=? AND ended IS NULL",
            (member.id,)
        ).fetchone()

        if open_shift:
            total += int(
                open_shift["rate"] * (time.time() - open_shift["started"]) / 3600
            )

        await interaction.response.send_message(
            f"💰 **Tvoje výplata**\n"
            f"Aktuální hodinová sazba: **{rate:,} $**\n"
            f"Aktuální hodnost: **{role_name}**\n"
            f"Celkem vyděláno: **{total:,} $**",
            ephemeral=True
        )

    @discord.ui.button(
        label="ODPRACOVANÉ HODINY",
        emoji="🕒",
        style=discord.ButtonStyle.secondary,
        custom_id="vanilla:hours"
    )
    async def hours(self, interaction, button):
        employee = await self.employee(interaction)
        if not employee:
            return

        member = interaction.guild.get_member(employee["user_id"])

        row = db.execute(
            "SELECT COALESCE(SUM(ended-started), 0) AS seconds "
            "FROM shifts WHERE user_id=? AND ended IS NOT NULL",
            (member.id,)
        ).fetchone()

        seconds = row["seconds"]

        open_shift = db.execute(
            "SELECT started FROM shifts WHERE user_id=? AND ended IS NULL",
            (member.id,)
        ).fetchone()

        if open_shift:
            seconds += time.time() - open_shift["started"]

        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)

        await interaction.response.send_message(
            f"🕒 Celkem odpracováno: **{hours} hodin a {minutes} minut**",
            ephemeral=True
        )


# ---------------- COMMANDS ----------------

@bot.tree.command(
    name="nastavit-panel",
    description="Vytvoří registrační panel Vanilla."
)
async def set_panel(interaction: discord.Interaction):
    if not is_management(interaction.user):
        return await interaction.response.send_message(
            "Tento příkaz může použít pouze vedení.",
            ephemeral=True
        )

    if interaction.channel.name != REGISTRATION_CHANNEL:
        return await interaction.response.send_message(
            f"Tento příkaz použij v kanálu {REGISTRATION_CHANNEL}.",
            ephemeral=True
        )

    embed = discord.Embed(
        title="🍦 VANILLA – REGISTRACE ZAMĚSTNANCŮ",
        description=(
            "Chceš se stát součástí našeho týmu?\n\n"
            "Klikni na tlačítko **Vytvořit složku** a vyplň registrační formulář.\n\n"
            "Odesláním formuláře souhlasíš s použitím údajů pro správu zaměstnanců Vanilla. "
            "Údaje uvidí pouze oprávněné vedení."
        ),
        color=discord.Color.gold()
    )

    await interaction.channel.send(
        embed=embed,
        view=RegisterView()
    )

    await interaction.response.send_message(
        "Registrační panel byl vytvořen.",
        ephemeral=True
    )


@bot.tree.command(
    name="nastavit-sazbu",
    description="Majitel nastaví hodinovou sazbu Discord role."
)
@app_commands.describe(
    role="Role, které chceš nastavit sazbu",
    castka="Výdělek za hodinu v herních dolarech"
)
async def set_rate(
    interaction: discord.Interaction,
    role: discord.Role,
    castka: app_commands.Range[int, 1, 10000000]
):
    if not has_owner(interaction.user):
        return await interaction.response.send_message(
            "Tento příkaz může použít pouze Majitel.",
            ephemeral=True
        )

    db.execute(
        "INSERT OR REPLACE INTO rates (role_id, amount) VALUES (?, ?)",
        (role.id, castka)
    )
    db.commit()

    await interaction.response.send_message(
        f"Sazba role **{role.name}** byla nastavena na **{castka:,} $/hod.**",
        ephemeral=True
    )


# ---------------- START ----------------

class VanillaBot(commands.Bot):
    async def setup_hook(self):
        init_database()

        self.add_view(RegisterView())
        self.add_view(ApprovalView())
        self.add_view(EmployeeView())

        await self.tree.sync()


@bot.event
async def on_ready():
    print(f"Vanilla Manager je online jako {bot.user}")


if not TOKEN:
    raise RuntimeError("V Railway chybí proměnná DISCORD_TOKEN.")

bot.setup_hook = VanillaBot.setup_hook.__get__(bot, commands.Bot)
bot.run(TOKEN)
