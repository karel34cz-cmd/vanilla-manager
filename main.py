import os
import re
import sqlite3
import time
from datetime import datetime, timezone

import discord
from discord.ext import commands
from discord import app_commands


# =========================================================
# NASTAVENÍ
# =========================================================

TOKEN = os.getenv("DISCORD_TOKEN")

CATEGORY_NAME = "📁 Vanilla | Složky zaměstnanců"
APPROVAL_CHANNEL_NAME = "📋・schvalovani-zamestnancu"
PANEL_CHANNEL_NAME = "➕・vytvořit-složku"

OWNER_ROLES = ["Majitel", "Spolumajitel"]
ADMIN_ROLE = "Admin"
TEAM_ROLE = "Vanilla Tým"

# Sazby v herních dolarech za hodinu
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

# Vyšší pozice se kontrolují před nižšími
ROLE_PRIORITY = [
    "Vedení Security",
    "Security",
    "Zk.security",
    "Hl. barman",
    "Barman",
    "Zk.barman",
    "DJ",
    "Pokladník",
    "Tanečnice",
    "Manažer",
]

POSITIONS = {
    "security": {
        "label": "Security",
        "roles": ["Zk.security", "Security", TEAM_ROLE],
    },
    "barman": {
        "label": "Barman/ky",
        "roles": ["Zk.barman", "Barman/ky", TEAM_ROLE],
    },
    "dj": {
        "label": "DJ",
        "roles": ["DJ", TEAM_ROLE],
    },
    "tanecnice": {
        "label": "Tanečnice",
        "roles": ["Tanečnice", TEAM_ROLE],
    },
    "pokladnik": {
        "label": "Pokladník",
        "roles": ["Pokladník", TEAM_ROLE],
    },
    "manazer": {
        "label": "Manažer",
        "roles": ["Manažer", TEAM_ROLE],
    },
}

# Railway Volume doporučuji připojit do /data.
# Pokud /data neexistuje, použije se lokální databáze.
DB_PATH = "/data/vanilla.db" if os.path.isdir("/data") else "vanilla.db"


# =========================================================
# DATABÁZE
# =========================================================

db = sqlite3.connect(DB_PATH, check_same_thread=False)
db.row_factory = sqlite3.Row

db.execute("""
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    ooc_age TEXT NOT NULL,
    ic_name TEXT NOT NULL,
    ic_dob TEXT NOT NULL,
    ic_phone TEXT NOT NULL,
    position TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at INTEGER NOT NULL,
    approved_by INTEGER
)
""")

db.execute("""
CREATE TABLE IF NOT EXISTS shifts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    started_at INTEGER NOT NULL,
    ended_at INTEGER,
    rate INTEGER NOT NULL,
    paid INTEGER NOT NULL DEFAULT 0
)
""")

db.commit()


def db_commit():
    db.commit()


def get_application(application_id):
    return db.execute(
        "SELECT * FROM applications WHERE id = ?",
        (application_id,)
    ).fetchone()


def is_management(member):
    return any(
        discord.utils.get(member.roles, name=name)
        for name in OWNER_ROLES
    )


def has_role(member, role_name):
    return discord.utils.get(member.roles, name=role_name) is not None


def get_member_rate(member):
    for role_name in ROLE_PRIORITY:
        if has_role(member, role_name):
            return RATES[role_name], role_name
    return None, None


def format_money(value):
    return f"{value:,.0f}".replace(",", " ") + " $"


def format_hours(seconds):
    hours = seconds / 3600
    return f"{hours:.2f} h"


def get_pending_application(user_id):
    return db.execute(
        """
        SELECT * FROM applications
        WHERE user_id = ? AND status = 'pending'
        """,
        (user_id,)
    ).fetchone()


# =========================================================
# BOT
# =========================================================

intents = discord.Intents.default()
intents.members = True
intents.message_content = True


class VanillaBot(commands.Bot):
    async def setup_hook(self):
        self.add_view(RegistrationPanelView())
        self.add_view(ApprovalView())
        self.add_view(WorkCardView())

        await self.tree.sync()


bot = VanillaBot(
    command_prefix="!",
    intents=intents
)


@bot.event
async def on_ready():
    print(f"Vanilla Manager běží jako {bot.user}")


# =========================================================
# POMOCNÉ FUNKCE
# =========================================================

async def find_text_channel(guild, channel_name):
    return discord.utils.get(guild.text_channels, name=channel_name)


async def get_required_role(guild, role_name):
    role = discord.utils.get(guild.roles, name=role_name)
    return role


async def create_employee_channels(member):
    guild = member.guild

    category = discord.utils.get(
        guild.categories,
        name=CATEGORY_NAME
    )

    if category is None:
        raise RuntimeError(
            f"Nenašel jsem kategorii {CATEGORY_NAME}"
        )

    bot_member = guild.me
    admin_role = discord.utils.get(guild.roles, name=ADMIN_ROLE)

    overwrites = {
        guild.default_role: discord.PermissionOverwrite(
            view_channel=False
        ),
        member: discord.PermissionOverwrite(
            view_channel=True,
            read_message_history=True,
            send_messages=False
        ),
        bot_member: discord.PermissionOverwrite(
            view_channel=True,
            send_messages=True,
            read_message_history=True,
            manage_channels=True,
            manage_messages=True
        ),
    }

    for role_name in OWNER_ROLES:
        role = discord.utils.get(guild.roles, name=role_name)
        if role:
            overwrites[role] = discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                manage_channels=True
            )

    if admin_role:
        overwrites[admin_role] = discord.PermissionOverwrite(
            view_channel=True,
            send_messages=False,
            read_message_history=True
        )

    safe_name = re.sub(
        r"[^a-z0-9-]",
        "-",
        member.name.lower()
    ).strip("-")[:35]

    card_channel = await guild.create_text_channel(
        name=f"pracovni-karta-{safe_name}-{member.id}",
        category=category,
        overwrites=overwrites,
        reason="Vytvoření osobní pracovní karty"
    )

    ooc_overwrites = dict(overwrites)
    ooc_overwrites[member] = discord.PermissionOverwrite(
        view_channel=True,
        send_messages=True,
        read_message_history=True
    )

    if admin_role:
        ooc_overwrites[admin_role] = discord.PermissionOverwrite(
            view_channel=True,
            send_messages=True,
            read_message_history=True
        )

    ooc_channel = await guild.create_text_channel(
        name=f"ooc-chat-{safe_name}-{member.id}",
        category=category,
        overwrites=ooc_overwrites,
        reason="Vytvoření OOC chatu zaměstnance"
    )

    embed = discord.Embed(
        title="📋 PRACOVNÍ KARTA",
        description=(
            f"Zaměstnanec: {member.mention}\n\n"
            "Pomocí tlačítek níže můžeš ovládat svou pracovní dobu "
            "a zobrazit si výplatu."
        ),
        color=discord.Color.gold()
    )

    embed.add_field(
        name="Docházka",
        value="Stiskni ZAČÍT při nástupu a UKONČIT při odchodu.",
        inline=False
    )

    embed.add_field(
        name="Výplata",
        value="Tlačítko MOJE VÝPLATA zobrazí odpracovaný čas a peníze.",
        inline=False
    )

    await card_channel.send(
        content=member.mention,
        embed=embed,
        view=WorkCardView(),
        allowed_mentions=discord.AllowedMentions(users=True)
    )

    await ooc_channel.send(
        f"Ahoj {member.mention}! Tohle je tvůj soukromý OOC chat.",
        allowed_mentions=discord.AllowedMentions(users=True)
    )

    return card_channel, ooc_channel


# =========================================================
# REGISTRACE – MODAL
# =========================================================

class RegistrationModal(discord.ui.Modal):
    def __init__(self):
        super().__init__(title="Žádost o zaměstnání")

        self.ooc_age = discord.ui.TextInput(
            label="OOC věk",
            placeholder="Například 18",
            max_length=3
        )

        self.ic_name = discord.ui.TextInput(
            label="IC celé jméno postavy",
            placeholder="Například Jan Novák",
            max_length=80
        )

        self.ic_dob = discord.ui.TextInput(
            label="IC datum narození",
            placeholder="DD.MM.RRRR",
            max_length=20
        )

        self.ic_phone = discord.ui.TextInput(
            label="IC telefonní číslo",
            placeholder="Například 555123456",
            max_length=30
        )

        self.add_item(self.ooc_age)
        self.add_item(self.ic_name)
        self.add_item(self.ic_dob)
        self.add_item(self.ic_phone)

    async def on_submit(self, interaction: discord.Interaction):
        age = str(self.ooc_age.value).strip()

        if not age.isdigit() or not 1 <= int(age) <= 99:
            await interaction.response.send_message(
                "Zadej platný OOC věk.",
                ephemeral=True
            )
            return

        draft = {
            "ooc_age": age,
            "ic_name": str(self.ic_name.value).strip(),
            "ic_dob": str(self.ic_dob.value).strip(),
            "ic_phone": str(self.ic_phone.value).strip(),
        }

        await interaction.response.send_message(
            "Vyber si pracovní pozici:",
            view=PositionSelectView(draft),
            ephemeral=True
        )


class PositionSelect(discord.ui.Select):
    def __init__(self, draft):
        self.draft = draft

        options = [
            discord.SelectOption(
                label=data["label"],
                value=key
            )
            for key, data in POSITIONS.items()
        ]

        super().__init__(
            placeholder="Vyber pracovní pozici",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="vanilla:position"
        )

    async def callback(self, interaction: discord.Interaction):
        if get_pending_application(interaction.user.id):
            await interaction.response.send_message(
                "Už máš jednu žádost, která čeká na schválení.",
                ephemeral=True
            )
            return

        position_key = self.values[0]
        position = POSITIONS[position_key]["label"]

        cursor = db.execute(
            """
            INSERT INTO applications
            (user_id, ooc_age, ic_name, ic_dob, ic_phone,
             position, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)
            """,
            (
                interaction.user.id,
                self.draft["ooc_age"],
                self.draft["ic_name"],
                self.draft["ic_dob"],
                self.draft["ic_phone"],
                position,
                int(time.time())
            )
        )

        application_id = cursor.lastrowid
        db_commit()

        approval_channel = await find_text_channel(
            interaction.guild,
            APPROVAL_CHANNEL_NAME
        )

        if approval_channel is None:
            db.execute(
                "UPDATE applications SET status = 'error' WHERE id = ?",
                (application_id,)
            )
            db_commit()

            await interaction.response.send_message(
                f"Nemohu najít kanál {APPROVAL_CHANNEL_NAME}. "
                "Kontaktuj vedení.",
                ephemeral=True
            )
            return

        embed = discord.Embed(
            title="📨 NOVÁ ŽÁDOST O ZAMĚSTNÁNÍ",
            color=discord.Color.orange(),
            timestamp=datetime.now(timezone.utc)
        )

        embed.add_field(
            name="Uchazeč",
            value=f"{interaction.user.mention}\nID: `{interaction.user.id}`",
            inline=False
        )

        embed.add_field(
            name="OOC INFORMACE",
            value=f"Věk: {self.draft['ooc_age']}",
            inline=False
        )

        embed.add_field(
            name="IC INFORMACE",
            value=(
                f"Jméno: {self.draft['ic_name']}\n"
                f"Datum narození: {self.draft['ic_dob']}\n"
                f"Telefon: {self.draft['ic_phone']}"
            ),
            inline=False
        )

        embed.add_field(
            name="Požadovaná pozice",
            value=position,
            inline=False
        )

        embed.set_footer(text=f"Žádost ID: {application_id}")

        await approval_channel.send(
            embed=embed,
            view=ApprovalView()
        )

        await interaction.response.send_message(
            "✅ Tvoje žádost byla odeslána vedení. "
            "Počkej na její vyřízení.",
            ephemeral=True
        )


class PositionSelectView(discord.ui.View):
    def __init__(self, draft):
        super().__init__(timeout=300)
        self.add_item(PositionSelect(draft))


class RegistrationPanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Vytvořit osobní složku",
        emoji="📁",
        style=discord.ButtonStyle.success,
        custom_id="vanilla:create_folder"
    )
    async def create_folder(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button
    ):
        await interaction.response.send_modal(RegistrationModal())


# =========================================================
# SCHVALOVÁNÍ ŽÁDOSTÍ
# =========================================================

class ApprovalView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    async def process_application(self, interaction, approved):
        if not is_management(interaction.user):
            await interaction.response.send_message(
                "Tuto žádost může schválit nebo zamítnout pouze Majitel "
                "nebo Spolumajitel.",
                ephemeral=True
            )
            return

        footer = interaction.message.embeds[0].footer.text
        application_id = int(footer.split(":")[-1].strip())
        application = get_application(application_id)

        if not application or application["status"] != "pending":
            await interaction.response.send_message(
                "Tato žádost už byla vyřízena.",
                ephemeral=True
            )
            return

        member = interaction.guild.get_member(application["user_id"])

        if approved:
            if member is None:
                await interaction.response.send_message(
                    "Uchazeč už není na serveru. Žádost nelze schválit.",
                    ephemeral=True
                )
                return

            position_key = next(
                (
                    key for key, data in POSITIONS.items()
                    if data["label"] == application["position"]
                ),
                None
            )

            if position_key is None:
                await interaction.response.send_message(
                    "Neznámá pracovní pozice.",
                    ephemeral=True
                )
                return

            missing_roles = []
            roles_to_add = []

            for role_name in POSITIONS[position_key]["roles"]:
                role = discord.utils.get(
                    interaction.guild.roles,
                    name=role_name
                )

                if role is None:
                    missing_roles.append(role_name)
                else:
                    roles_to_add.append(role)

            if missing_roles:
                await interaction.response.send_message(
                    "Na serveru chybí tyto role: "
                    + ", ".join(missing_roles)
                    + ". Vytvoř je přesně podle názvu a zkus to znovu.",
                    ephemeral=True
                )
                return

            await interaction.response.defer(ephemeral=True)

            try:
                await member.add_roles(
                    *roles_to_add,
                    reason="Schválená žádost Vanilla Manager"
                )

                await create_employee_channels(member)

            except Exception as error:
                print(f"Chyba při schvalování: {error}")
                await interaction.followup.send(
                    "Nepodařilo se dokončit vytvoření složky. "
                    "Zkontroluj oprávnění bota a názvy kategorií a rolí.",
                    ephemeral=True
                )
                return

            db.execute(
                """
                UPDATE applications
                SET status = 'approved', approved_by = ?
                WHERE id = ?
                """,
                (interaction.user.id, application_id)
            )
            db_commit()

            result = discord.Embed(
                title="✅ ŽÁDOST SCHVÁLENA",
                description=(
                    f"Uchazeč: {member.mention}\n"
                    f"Pozice: **{application['position']}**\n"
                    f"Schválil: {interaction.user.mention}"
                ),
                color=discord.Color.green()
            )

            await interaction.message.edit(
                embed=result,
                view=None
            )

            try:
                await member.send(
                    "✅ Tvoje žádost do Vanilla byla schválena! "
                    "Na serveru máš vytvořenou osobní složku."
                )
            except discord.Forbidden:
                pass

            await interaction.followup.send(
                "Žádost byla schválena a složka vytvořena.",
                ephemeral=True
            )

        else:
            await interaction.response.defer(ephemeral=True)

            db.execute(
                """
                UPDATE applications
                SET status = 'rejected', approved_by = ?
                WHERE id = ?
                """,
                (interaction.user.id, application_id)
            )
            db_commit()

            result = discord.Embed(
                title="❌ ŽÁDOST ZAMÍTNUTA",
                description=(
                    f"Uchazeč: <@{application['user_id']}>\n"
                    f"Pozice: **{application['position']}**\n"
                    f"Zamítl: {interaction.user.mention}"
                ),
                color=discord.Color.red()
            )

            await interaction.message.edit(
                embed=result,
                view=None
            )

            if member:
                try:
                    await member.send(
                        "Tvoje žádost do Vanilla byla zamítnuta. "
                        "Můžeš se znovu připojit na server a podat novou žádost."
                    )
                except discord.Forbidden:
                    pass

                try:
                    await member.kick(
                        reason="Zamítnutá žádost o zaměstnání Vanilla"
                    )
                except discord.Forbidden:
                    await interaction.followup.send(
                        "Žádost byla zamítnuta, ale bota se nepodařilo "
                        "oprávnit k vykopnutí uchazeče.",
                        ephemeral=True
                    )
                    return

            await interaction.followup.send(
                "Žádost byla zamítnuta.",
                ephemeral=True
            )

    @discord.ui.button(
        label="PROŠEL",
        style=discord.ButtonStyle.success,
        custom_id="vanilla:approve"
    )
    async def approve(self, interaction, button):
        await self.process_application(interaction, True)

    @discord.ui.button(
        label="NEPROŠEL",
        style=discord.ButtonStyle.danger,
        custom_id="vanilla:reject"
    )
    async def reject(self, interaction, button):
        await self.process_application(interaction, False)


# =========================================================
# DOCHÁZKA A VÝPLATY
# =========================================================

class WorkCardView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="ZAČÍT PRACOVNÍ DOBU",
        emoji="▶️",
        style=discord.ButtonStyle.success,
        custom_id="vanilla:shift_start"
    )
    async def start_shift(self, interaction, button):
        member = interaction.user

        if is_management(member):
            await interaction.response.send_message(
                "Majitel a Spolumajitel nemají docházku ani výplatu.",
                ephemeral=True
            )
            return

        active = db.execute(
            """
            SELECT * FROM shifts
            WHERE user_id = ? AND ended_at IS NULL
            """,
            (member.id,)
        ).fetchone()

        if active:
            await interaction.response.send_message(
                "Už máš zapnutou pracovní dobu.",
                ephemeral=True
            )
            return

        rate, role_name = get_member_rate(member)

        if rate is None:
            await interaction.response.send_message(
                "Nemáš žádnou pracovní pozici se stanovenou hodinovou sazbou. "
                "Kontaktuj vedení.",
                ephemeral=True
            )
            return

        db.execute(
            """
            INSERT INTO shifts (user_id, started_at, rate)
            VALUES (?, ?, ?)
            """,
            (member.id, int(time.time()), rate)
        )
        db_commit()

        await interaction.response.send_message(
            f"▶️ Pracovní doba zahájena!\n"
            f"Pozice: **{role_name}**\n"
            f"Sazba: **{format_money(rate)} / hod.**",
            ephemeral=True
        )

    @discord.ui.button(
        label="UKONČIT PRACOVNÍ DOBU",
        emoji="⏹️",
        style=discord.ButtonStyle.danger,
        custom_id="vanilla:shift_end"
    )
    async def end_shift(self, interaction, button):
        member = interaction.user

        active = db.execute(
            """
            SELECT * FROM shifts
            WHERE user_id = ? AND ended_at IS NULL
            ORDER BY started_at DESC LIMIT 1
            """,
            (member.id,)
        ).fetchone()

        if not active:
            await interaction.response.send_message(
                "Nemáš právě zapnutou pracovní dobu.",
                ephemeral=True
            )
            return

        ended_at = int(time.time())
        seconds = max(0, ended_at - active["started_at"])
        earnings = int(seconds / 3600 * active["rate"])

        db.execute(
            """
            UPDATE shifts
            SET ended_at = ?, paid = ?
            WHERE id = ?
            """,
            (ended_at, earnings, active["id"])
        )
        db_commit()

        await interaction.response.send_message(
            "⏹️ Pracovní doba ukončena!\n"
            f"Odpracováno: **{format_hours(seconds)}**\n"
            f"Výdělek za směnu: **{format_money(earnings)}**",
            ephemeral=True
        )

    @discord.ui.button(
        label="MOJE VÝPLATA",
        emoji="💰",
        style=discord.ButtonStyle.primary,
        custom_id="vanilla:my_pay"
    )
    async def my_pay(self, interaction, button):
        member = interaction.user

        if is_management(member):
            await interaction.response.send_message(
                "Majitel a Spolumajitel nemají docházku ani výplatu.",
                ephemeral=True
            )
            return

        shifts = db.execute(
            """
            SELECT * FROM shifts
            WHERE user_id = ? AND ended_at IS NOT NULL
            """,
            (member.id,)
        ).fetchall()

        total_seconds = sum(
            row["ended_at"] - row["started_at"]
            for row in shifts
        )

        total_money = sum(row["paid"] for row in shifts)

        active = db.execute(
            """
            SELECT * FROM shifts
            WHERE user_id = ? AND ended_at IS NULL
            """,
            (member.id,)
        ).fetchone()

        if active:
            current_seconds = max(
                0,
                int(time.time()) - active["started_at"]
            )
            total_seconds += current_seconds
            total_money += int(
                current_seconds / 3600 * active["rate"]
            )

        embed = discord.Embed(
            title="💰 MOJE VÝPLATA",
            description=f"Zaměstnanec: {member.mention}",
            color=discord.Color.gold()
        )

        embed.add_field(
            name="Odpracovaný čas",
            value=f"**{format_hours(total_seconds)}**",
            inline=True
        )

        embed.add_field(
            name="Celkový výdělek",
            value=f"**{format_money(total_money)}**",
            inline=True
        )

        embed.add_field(
            name="Počet dokončených směn",
            value=str(len(shifts)),
            inline=False
        )

        if active:
            embed.add_field(
                name="Aktuální směna",
                value="🟢 Právě pracuješ",
                inline=False
            )

        await interaction.response.send_message(
            embed=embed,
            ephemeral=True
        )


# =========================================================
# VYTVOŘENÍ PANELU
# =========================================================

@bot.tree.command(
    name="nastavit-panel",
    description="Vytvoří panel pro žádosti o zaměstnání Vanilla."
)
async def setup_panel(interaction: discord.Interaction):
    if not is_management(interaction.user):
        await interaction.response.send_message(
            "Tento příkaz může použít pouze Majitel nebo Spolumajitel.",
            ephemeral=True
        )
        return

    channel = await find_text_channel(
        interaction.guild,
        PANEL_CHANNEL_NAME
    )

    if channel is None:
        await interaction.response.send_message(
            f"Nemohu najít kanál {PANEL_CHANNEL_NAME}.",
            ephemeral=True
        )
        return

    embed = discord.Embed(
        title="📁 VANILLA – ŽÁDOST O ZAMĚSTNÁNÍ",
        description=(
            "Chceš se stát součástí našeho týmu?\n\n"
            "Klikni na tlačítko **Vytvořit osobní složku** a vyplň "
            "své OOC a IC informace. Následně si vybereš pracovní pozici.\n\n"
            "Tvoje údaje budou použity pro vyřízení žádosti a budou "
            "přístupné pouze vedení a oprávněným osobám.\n\n"
            "Po odeslání žádosti vyčkej na rozhodnutí vedení."
        ),
        color=discord.Color.gold()
    )

    await channel.send(
        embed=embed,
        view=RegistrationPanelView()
    )

    await interaction.response.send_message(
        "✅ Registrační panel byl vytvořen.",
        ephemeral=True
    )


# =========================================================
# SPUŠTĚNÍ
# =========================================================

if not TOKEN:
    raise RuntimeError(
        "Chybí proměnná DISCORD_TOKEN v nastavení Railway."
    )

bot.run(TOKEN)
