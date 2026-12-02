
import os
import io
import sqlite3
import discord
from discord.ext import commands
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from PIL import Image, ImageDraw, ImageFont

# ==========================================
# VANILLA MANAGER
# ==========================================

TOKEN = os.getenv("DISCORD_TOKEN")
DB_PATH = os.getenv("DB_PATH", "/data/vanilla.db")
TZ = ZoneInfo("Europe/Prague")

CATEGORY_NAME = "📁 Vanilla | Složky zaměstnanců"
APPROVAL_CHANNEL_NAME = "📋・schvalovani-zamestnancu"
REGISTRATION_CHANNEL_NAME = "➕・vytvořit-složku"

OWNER_ROLES = {"Majitel", "Spolumajitel"}
ADMIN_ROLE = "Admin"
TEAM_ROLE = "Vanilla Tým"

POSITION_ROLES = {
    "Zk.security": ["Zk.security", "Sekuriťáci", TEAM_ROLE],
    "Zk.barman": ["Zk.barman", "Barman/ky", TEAM_ROLE],
    "Tanečnice": ["Tanečnice", "Tanečnice.", TEAM_ROLE],
    "DJ": ["DJ", TEAM_ROLE],
    "Pokladník": ["Pokladník", TEAM_ROLE],
}

HOURLY_RATES = {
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

CLOTHING_CODES = {
    "security": "ogjejqLRPX",
    "barman": "2aaMh9eS-r",
    "dj": "mG87LK5-zf",
}

BADGE_TEXT = {
    "Pokladník": "/stav ~q~Vanilla Unicorn~p~~n~POKLADNÍ~n~~w~{name}",
    "Hl. barman": "/stav ~q~Vanilla Unicorn~n~~p~HL.BARMAN~n~~w~{name}",
    "Barman": "/stav ~q~Vanilla Unicorn~p~~n~BARMAN~n~~w~{name}",
    "Zk.barman": "/stav ~q~Vanilla Unicorn~p~~n~ZK.BARMAN~n~~w~{name}",
    "Vedení Security": "/stav ~q~Vanilla Unicorn~n~~p~HL.SECURITY~n~~w~{name}",
    "Security": "/stav ~q~Vanilla Unicorn~p~~n~SECURITY~w~~n~{name}",
    "Zk.security": "/stav ~q~Vanilla Unicorn~p~~n~ZK.SECURITY~n~~w~{name}",
}

INTENTS = discord.Intents.default()
INTENTS.members = True
INTENTS.message_content = True


# ==========================================
# DATABASE
# ==========================================

def db():
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as c:
        c.execute("""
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
                review_message_id INTEGER,
                created_at TEXT,
                reviewed_by INTEGER
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS employees (
                user_id INTEGER PRIMARY KEY,
                guild_id INTEGER NOT NULL,
                channel_id INTEGER,
                card_message_id INTEGER,
                ic_name TEXT,
                position TEXT,
                created_at TEXT
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS shifts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                started_at TEXT NOT NULL,
                ended_at TEXT,
                hourly_rate INTEGER NOT NULL
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)


def setting(key):
    with db() as c:
        row = c.execute(
            "SELECT value FROM settings WHERE key=?",
            (key,)
        ).fetchone()
        return row["value"] if row else None


def set_setting(key, value):
    with db() as c:
        c.execute(
            "INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)",
            (key, str(value))
        )


def get_employee(user_id):
    with db() as c:
        return c.execute(
            "SELECT * FROM employees WHERE user_id=?",
            (user_id,)
        ).fetchone()


def get_open_shift(user_id):
    with db() as c:
        return c.execute("""
            SELECT * FROM shifts
            WHERE user_id=? AND ended_at IS NULL
            ORDER BY id DESC LIMIT 1
        """, (user_id,)).fetchone()


def get_application(app_id):
    with db() as c:
        return c.execute(
            "SELECT * FROM applications WHERE id=?",
            (app_id,)
        ).fetchone()


# ==========================================
# GENERAL HELPERS
# ==========================================

def is_management(member):
    return any(role.name in OWNER_ROLES for role in member.roles)


def has_role(member, name):
    return any(role.name == name for role in member.roles)


def money(value):
    return f"{value:,.0f}".replace(",", " ") + " $"


def parse_dt(value):
    return datetime.fromisoformat(value)


def elapsed_hours(start, end):
    return max(0, (end - start).total_seconds() / 3600)


def current_rate(member):
    groups = [
        ["Vedení Security", "Security", "Zk.security"],
        ["Hl. barman", "Barman", "Zk.barman"],
        ["Tanečnice"],
        ["DJ"],
        ["Pokladník"],
        ["Manažer"],
    ]

    for group in groups:
        for role_name in group:
            if has_role(member, role_name):
                return HOURLY_RATES[role_name]

    return None


def current_badge(member, ic_name):
    order = [
        "Vedení Security",
        "Security",
        "Zk.security",
        "Hl. barman",
        "Barman",
        "Zk.barman",
        "Pokladník",
    ]

    for role_name in order:
        if has_role(member, role_name):
            template = BADGE_TEXT.get(role_name)
            if template:
                return template.format(name=ic_name)

    return None


def current_clothing(member):
    if any(has_role(member, r) for r in (
        "Vedení Security", "Security", "Zk.security"
    )):
        return CLOTHING_CODES["security"]

    if any(has_role(member, r) for r in (
        "Hl. barman", "Barman", "Zk.barman"
    )):
        return CLOTHING_CODES["barman"]

    if has_role(member, "DJ"):
        return CLOTHING_CODES["dj"]

    return None


def total_pay(user_id):
    total_seconds = 0
    total_money = 0

    with db() as c:
        rows = c.execute(
            "SELECT * FROM shifts WHERE user_id=? AND ended_at IS NOT NULL",
            (user_id,)
        ).fetchall()

    for row in rows:
        seconds = elapsed_hours(
            parse_dt(row["started_at"]),
            parse_dt(row["ended_at"])
        ) * 3600

        total_seconds += seconds
        total_money += seconds / 3600 * row["hourly_rate"]

    return total_seconds, round(total_money)


# ==========================================
# PAYROLL IMAGE
# ==========================================

def make_pay_image(hours, rate, total):
    img = Image.new("RGB", (900, 470), (22, 25, 35))
    draw = ImageDraw.Draw(img)

    try:
        title_font = ImageFont.truetype(
            "DejaVuSans-Bold.ttf", 42
        )
        font = ImageFont.truetype(
            "DejaVuSans.ttf", 28
        )
        big = ImageFont.truetype(
            "DejaVuSans-Bold.ttf", 48
        )
    except OSError:
        title_font = font = big = ImageFont.load_default()

    draw.rounded_rectangle(
        (25, 25, 875, 445),
        radius=28,
        fill=(35, 40, 55),
        outline=(120, 90, 180),
        width=4
    )

    draw.text(
        (65, 60), "VANILLA UNICORN",
        font=title_font, fill=(235, 220, 255)
    )

    draw.text(
        (65, 145), "ODPRACOVÁNO",
        font=font, fill=(180, 185, 205)
    )

    draw.text(
        (65, 190), hours,
        font=big, fill=(255, 255, 255)
    )

    draw.text(
        (65, 280), "HODINOVÁ SAZBA",
        font=font, fill=(180, 185, 205)
    )

    draw.text(
        (65, 320), money(rate),
        font=font, fill=(255, 255, 255)
    )

    draw.text(
        (490, 280), "CELKOVÁ VÝPLATA",
        font=font, fill=(180, 185, 205)
    )

    draw.text(
        (490, 320), money(total),
        font=big, fill=(130, 235, 165)
    )

    output = io.BytesIO()
    img.save(output, format="PNG")
    output.seek(0)
    return output


# ==========================================
# APPLICATION EMBEDS
# ==========================================

def make_application_embed(app, status=None, reviewer=None):
    status = status or app["status"]

    if status == "approved":
        title = "✅ ŽÁDOST SCHVÁLENA"
        color = discord.Color.green()
    elif status == "rejected":
        title = "❌ ŽÁDOST ODMÍTNUTA"
        color = discord.Color.red()
    else:
        title = "📋 NOVÁ ŽÁDOST O ZAMĚSTNÁNÍ"
        color = discord.Color.purple()

    embed = discord.Embed(
        title=title,
        color=color
    )

    embed.add_field(
        name="OOC INFORMACE",
        value=(
            f"**Discord ID:** `{app['user_id']}`\n"
            f"**OOC věk:** {app['ooc_age']}"
        ),
        inline=False
    )

    embed.add_field(
        name="IC INFORMACE",
        value=(
            f"**Jméno:** {app['ic_name']}\n"
            f"**Datum narození:** {app['ic_dob']}\n"
            f"**Telefon:** {app['ic_phone']}"
        ),
        inline=False
    )

    embed.add_field(
        name="POZICE",
        value=app["position"] or "Neuvedena",
        inline=False
    )

    if status == "rejected":
        embed.add_field(
            name="VÝSLEDEK",
            value="Žádost byla zamítnuta.",
            inline=False
        )

        if reviewer:
            embed.add_field(
                name="ZAMÍTL",
                value=reviewer.mention,
                inline=False
            )

        embed.set_footer(
            text="Interní informace – pouze Majitel a Spolumajitel"
        )

    elif status == "approved":
        if reviewer:
            embed.add_field(
                name="SCHVÁLIL",
                value=reviewer.mention,
                inline=False
            )

    embed.add_field(
        name="ID ŽÁDOSTI",
        value=str(app["id"]),
        inline=False
    )

    return embed


# ==========================================
# APPLICATION MODAL
# ==========================================

class ApplicationModal(discord.ui.Modal, title="Žádost o zaměstnaneckou složku"):

    ooc_age = discord.ui.TextInput(
        label="OOC věk",
        placeholder="Např. 18",
        max_length=3
    )

    ic_name = discord.ui.TextInput(
        label="IC celé jméno",
        placeholder="Jméno a příjmení",
        max_length=80
    )

    ic_dob = discord.ui.TextInput(
        label="IC datum narození",
        placeholder="DD.MM.RRRR",
        max_length=20
    )

    ic_phone = discord.ui.TextInput(
        label="IC telefonní číslo",
        placeholder="Telefonní číslo postavy",
        max_length=30
    )

    async def on_submit(self, interaction):
        await interaction.response.defer(
            ephemeral=True,
            thinking=True
        )

        with db() as c:
            pending = c.execute(
                """
                SELECT id FROM applications
                WHERE user_id=?
                AND status IN ('pending','choosing')
                """,
                (interaction.user.id,)
            ).fetchone()

            if pending:
                return await interaction.followup.send(
                    "Už máš jednu žádost ve schvalování.",
                    ephemeral=True
                )

            c.execute("""
                INSERT INTO applications
                (
                    user_id, guild_id, ooc_age, ic_name,
                    ic_dob, ic_phone, status, created_at
                )
                VALUES(?,?,?,?,?,?,?,?)
            """, (
                interaction.user.id,
                interaction.guild_id,
                str(self.ooc_age),
                str(self.ic_name),
                str(self.ic_dob),
                str(self.ic_phone),
                "choosing",
                datetime.now(timezone.utc).isoformat()
            ))

        await interaction.followup.send(
            "Údaje mám. Teď vyber pracovní pozici:",
            view=PositionSelectView(interaction.user.id),
            ephemeral=True
        )


# ==========================================
# POSITION SELECT
# ==========================================

class PositionSelect(discord.ui.Select):

    def __init__(self, user_id):
        self.user_id = user_id

        options = [
            discord.SelectOption(label=position, value=position)
            for position in (
                "Zk.security",
                "Zk.barman",
                "Tanečnice",
                "DJ",
                "Pokladník"
            )
        ]

        super().__init__(
            placeholder="Vyber pracovní pozici",
            options=options
        )

    async def callback(self, interaction):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message(
                "Tato žádost není tvoje.",
                ephemeral=True
            )

        await interaction.response.defer(
            ephemeral=True,
            thinking=True
        )

        position = self.values[0]

        with db() as c:
            c.execute("""
                UPDATE applications
                SET position=?, status='pending'
                WHERE user_id=? AND status='choosing'
            """, (position, self.user_id))

            app = c.execute("""
                SELECT * FROM applications
                WHERE user_id=? AND status='pending'
                ORDER BY id DESC LIMIT 1
            """, (self.user_id,)).fetchone()

        if not app:
            return await interaction.followup.send(
                "Žádost se nepodařilo najít. Zkus to znovu.",
                ephemeral=True
            )

        channel = interaction.guild.get_channel(
            int(setting("approval_channel_id") or 0)
        )

        if not channel:
            channel = discord.utils.get(
                interaction.guild.text_channels,
                name=APPROVAL_CHANNEL_NAME
            )

        if not channel:
            return await interaction.followup.send(
                "Nenašel jsem schvalovací kanál.",
                ephemeral=True
            )

        try:
            message = await channel.send(
                embed=make_application_embed(app),
                view=ReviewView(app["id"])
            )

            with db() as c:
                c.execute(
                    """
                    UPDATE applications
                    SET review_message_id=?
                    WHERE id=?
                    """,
                    (message.id, app["id"])
                )

        except discord.Forbidden:
            return await interaction.followup.send(
                "Bot nemá oprávnění posílat zprávy do schvalovacího kanálu.",
                ephemeral=True
            )

        except discord.HTTPException as e:
            return await interaction.followup.send(
                f"Chyba při odesílání žádosti: {e}",
                ephemeral=True
            )

        await interaction.followup.send(
            "Žádost byla odeslána vedení ke schválení.",
            ephemeral=True
        )


class PositionSelectView(discord.ui.View):

    def __init__(self, user_id):
        super().__init__(timeout=300)
        self.add_item(PositionSelect(user_id))


# ==========================================
# REGISTRATION PANEL
# ==========================================

class RegistrationView(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="VYTVOŘIT OSOBNÍ SLOŽKU",
        emoji="📁",
        style=discord.ButtonStyle.success,
        custom_id="vanilla:create_folder"
    )
    async def create_folder(self, interaction, button):
        await interaction.response.send_modal(ApplicationModal())


# ==========================================
# REVIEW VIEW
# ==========================================

class ReviewView(discord.ui.View):

    def __init__(self, app_id):
        super().__init__(timeout=None)
        self.app_id = app_id

        approve = discord.ui.Button(
            label="SCHVÁLIT",
            emoji="✅",
            style=discord.ButtonStyle.success,
            custom_id=f"vanilla:approve:{app_id}"
        )

        reject = discord.ui.Button(
            label="ZAMÍTNOUT",
            emoji="❌",
            style=discord.ButtonStyle.danger,
            custom_id=f"vanilla:reject:{app_id}"
        )

        approve.callback = self.approve
        reject.callback = self.reject

        self.add_item(approve)
        self.add_item(reject)

    async def update_review_message(
        self, interaction, app, status, reviewer
    ):
        try:
            await interaction.message.edit(
                embed=make_application_embed(
                    app,
                    status=status,
                    reviewer=reviewer
                ),
                view=None
            )
        except discord.HTTPException as e:
            print(f"Chyba při aktualizaci žádosti: {e}")

    async def approve(self, interaction):

        if not is_management(interaction.user):
            return await interaction.response.send_message(
                "Tuto akci může provést pouze Majitel nebo Spolumajitel.",
                ephemeral=True
            )

        await interaction.response.defer(
            ephemeral=True,
            thinking=True
        )

        app = get_application(self.app_id)

        if not app or app["status"] != "pending":
            return await interaction.followup.send(
                "Tato žádost už byla vyřízena.",
                ephemeral=True
            )

        guild = interaction.guild

        if not guild:
            return await interaction.followup.send(
                "Server nebyl nalezen.",
                ephemeral=True
            )

        try:
            member = guild.get_member(app["user_id"])

            if member is None:
                member = await guild.fetch_member(app["user_id"])

        except discord.NotFound:
            return await interaction.followup.send(
                "Uživatel už není na serveru.",
                ephemeral=True
            )

        except discord.HTTPException as e:
            return await interaction.followup.send(
                f"Nemohu načíst uživatele: {e}",
                ephemeral=True
            )

        if app["position"] not in POSITION_ROLES:
            return await interaction.followup.send(
                "Neznámá pracovní pozice v žádosti.",
                ephemeral=True
            )

        # ----------------------------------
        # CHECK BOT PERMISSIONS
        # ----------------------------------

        bot_member = guild.me

        if bot_member is None and bot.user:
            bot_member = guild.get_member(bot.user.id)

        if bot_member is None:
            return await interaction.followup.send(
                "Nemohu zjistit roli Vanilla Managera na serveru.",
                ephemeral=True
            )

        if not bot_member.guild_permissions.manage_roles:
            return await interaction.followup.send(
                "❌ Vanilla Manager nemá oprávnění **Spravovat role**.",
                ephemeral=True
            )

        if member.id == guild.owner_id:
            return await interaction.followup.send(
                "Vlastník serveru nemůže být tímto botem spravován.",
                ephemeral=True
            )

        if member.top_role >= bot_member.top_role:
            return await interaction.followup.send(
                "❌ Role uchazeče je stejně vysoko nebo výše než nejvyšší role bota. "
                "Přesuň roli Vanilla Manager nad role uchazeče.",
                ephemeral=True
            )

        # ----------------------------------
        # CHECK REQUIRED ROLES
        # ----------------------------------

        roles_to_add = []
        missing = []
        too_high = []
        managed = []

        for role_name in POSITION_ROLES[app["position"]]:
            role = discord.utils.get(
                guild.roles,
                name=role_name
            )

            if role is None:
                missing.append(role_name)
                continue

            if role.managed:
                managed.append(role_name)
                continue

            if role >= bot_member.top_role:
                too_high.append(role_name)
                continue

            roles_to_add.append(role)

        if missing:
            return await interaction.followup.send(
                "❌ Na serveru chybí tyto role:\n"
                + "\n".join(f"• {name}" for name in missing),
                ephemeral=True
            )

        if managed:
            return await interaction.followup.send(
                "❌ Tyto role jsou spravované jinou integrací a bot je nemůže přidělit:\n"
                + "\n".join(f"• {name}" for name in managed),
                ephemeral=True
            )

        if too_high:
            return await interaction.followup.send(
                "❌ Tyto role jsou výše než role Vanilla Managera:\n"
                + "\n".join(f"• {name}" for name in too_high)
                + "\n\nPřesuň roli Vanilla Manager nad uvedené role.",
                ephemeral=True
            )

        # ----------------------------------
        # CHECK CATEGORY
        # ----------------------------------

        category = discord.utils.get(
            guild.categories,
            name=CATEGORY_NAME
        )

        if category is None:
            return await interaction.followup.send(
                f"❌ Nemohu najít kategorii **{CATEGORY_NAME}**.",
                ephemeral=True
            )

        if not bot_member.guild_permissions.manage_channels:
            return await interaction.followup.send(
                "❌ Vanilla Manager nemá oprávnění **Spravovat kanály**.",
                ephemeral=True
            )

        # ----------------------------------
        # ASSIGN ROLES
        # ----------------------------------

        added_roles = []

        try:
            for role in roles_to_add:
                await member.add_roles(
                    role,
                    reason="Schválení žádosti Vanilla Managerem"
                )
                added_roles.append(role)

        except discord.Forbidden as e:
            print(
                f"CHYBA PŘIDĚLENÍ ROLE: {e} | "
                f"Uživatel: {member.id} | "
                f"Role: {role.name}"
            )

            try:
                if added_roles:
                    await member.remove_roles(
                        *added_roles,
                        reason="Vrácení neúspěšného schválení"
                    )
            except discord.HTTPException:
                pass

            return await interaction.followup.send(
                f"❌ Discord nedovolil přidělit roli **{role.name}**.\n"
                "Zkontroluj oprávnění Spravovat role a pořadí rolí bota. "
                "Žádná složka nebyla vytvořena.",
                ephemeral=True
            )

        except discord.HTTPException as e:
            print(f"CHYBA DISCORD API PŘI ROLÍCH: {e}")

            try:
                if added_roles:
                    await member.remove_roles(
                        *added_roles,
                        reason="Vrácení neúspěšného schválení"
                    )
            except discord.HTTPException:
                pass

            return await interaction.followup.send(
                f"❌ Discord vrátil chybu při přidávání role **{role.name}**.\n"
                f"Podrobnosti: `{e}`",
                ephemeral=True
            )

        # ----------------------------------
        # CREATE PRIVATE EMPLOYEE CHANNEL
        # ----------------------------------

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(
                view_channel=False
            ),
            member: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=False,
                read_message_history=True
            ),
            bot_member: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                manage_channels=True
            )
        }

        for server_role in guild.roles:
            if server_role.name in OWNER_ROLES:
                overwrites[server_role] = discord.PermissionOverwrite(
                    view_channel=True,
                    send_messages=True,
                    read_message_history=True
                )

            elif server_role.name == ADMIN_ROLE:
                overwrites[server_role] = discord.PermissionOverwrite(
                    view_channel=True,
                    send_messages=False,
                    read_message_history=True
                )

        channel = None

        try:
            channel = await guild.create_text_channel(
                name=(
                    f"pracovni-karta-{member.name[:15]}-"
                    f"{member.id % 10000}"
                ),
                category=category,
                overwrites=overwrites,
                topic=(
                    f"Osobní pracovní karta: {member} | "
                    f"IC: {app['ic_name']}"
                )
            )

        except discord.Forbidden as e:
            print(f"CHYBA VYTVOŘENÍ KANÁLU: {e}")

            try:
                await member.remove_roles(
                    *added_roles,
                    reason="Vrácení neúspěšného schválení"
                )
            except discord.HTTPException:
                pass

            return await interaction.followup.send(
                "❌ Role byly přiděleny, ale bot nemůže vytvořit osobní složku. "
                "Zkontroluj oprávnění Spravovat kanály a přístup ke kategorii.",
                ephemeral=True
            )

        except discord.HTTPException as e:
            print(f"CHYBA DISCORD API PŘI VYTVOŘENÍ KANÁLU: {e}")

            try:
                await member.remove_roles(
                    *added_roles,
                    reason="Vrácení neúspěšného schválení"
                )
            except discord.HTTPException:
                pass

            return await interaction.followup.send(
                f"❌ Nepodařilo se vytvořit osobní složku: `{e}`",
                ephemeral=True
            )

        # ----------------------------------
        # SAVE EMPLOYEE
        # ----------------------------------

        try:
            with db() as c:
                c.execute("""
                    INSERT OR REPLACE INTO employees
                    (
                        user_id, guild_id, channel_id,
                        card_message_id, ic_name, position, created_at
                    )
                    VALUES(?,?,?,?,?,?,?)
                """, (
                    member.id,
                    guild.id,
                    channel.id,
                    None,
                    app["ic_name"],
                    app["position"],
                    datetime.now(timezone.utc).isoformat()
                ))

        except sqlite3.Error as e:
            print(f"CHYBA DATABASE: {e}")

            try:
                await channel.delete(
                    reason="Chyba při ukládání zaměstnance"
                )
                await member.remove_roles(
                    *added_roles,
                    reason="Vrácení neúspěšného schválení"
                )
            except discord.HTTPException:
                pass

            return await interaction.followup.send(
                "❌ Nepodařilo se uložit zaměstnance do databáze.",
                ephemeral=True
            )

        # ----------------------------------
        # SEND EMPLOYEE CARD
        # ----------------------------------

        card = discord.Embed(
            title="📋 OSOBNÍ PRACOVNÍ KARTA",
            description=(
                f"**Zaměstnanec:** {member.mention}\n"
                f"**IC jméno:** {app['ic_name']}\n"
                f"**Pozice při nástupu:** {app['position']}\n\n"
                "Používej tlačítka níže pro evidenci pracovní doby a informace."
            ),
            color=discord.Color.purple()
        )

        try:
            view = EmployeeCardView(member.id)
            message = await channel.send(
                embed=card,
                view=view
            )

            with db() as c:
                c.execute(
                    """
                    UPDATE employees
                    SET card_message_id=?
                    WHERE user_id=?
                    """,
                    (message.id, member.id)
                )

        except discord.HTTPException as e:
            print(f"CHYBA PRACOVNÍ KARTY: {e}")

            try:
                await channel.delete(
                    reason="Nepodařilo se vytvořit pracovní kartu"
                )
                await member.remove_roles(
                    *added_roles,
                    reason="Vrácení neúspěšného schválení"
                )
            except discord.HTTPException:
                pass

            with db() as c:
                c.execute(
                    "DELETE FROM employees WHERE user_id=?",
                    (member.id,)
                )

            return await interaction.followup.send(
                "❌ Složka vznikla, ale nepodařilo se vložit pracovní kartu.",
                ephemeral=True
            )

        # ----------------------------------
        # COMPLETE APPROVAL
        # ----------------------------------

        with db() as c:
            c.execute(
                """
                UPDATE applications
                SET status='approved', reviewed_by=?
                WHERE id=?
                """,
                (interaction.user.id, self.app_id)
            )

        updated_app = get_application(self.app_id)

        await self.update_review_message(
            interaction,
            updated_app,
            "approved",
            interaction.user
        )

        try:
            await member.send(
                f"Tvoje žádost do Vanilla Unicorn byla schválena. "
                f"Osobní složku najdeš v kategorii **{CATEGORY_NAME}**."
            )
        except discord.Forbidden:
            pass

        await interaction.followup.send(
            f"✅ Žádost byla schválena a složka vytvořena pro {member.mention}.\n"
            "Všechny potřebné role byly přiděleny.",
            ephemeral=True
        )

    async def reject(self, interaction):

        if not is_management(interaction.user):
            return await interaction.response.send_message(
                "Tuto akci může provést pouze Majitel nebo Spolumajitel.",
                ephemeral=True
            )

        await interaction.response.defer(
            ephemeral=True,
            thinking=True
        )

        app = get_application(self.app_id)

        if not app or app["status"] != "pending":
            return await interaction.followup.send(
                "Tato žádost už byla vyřízena.",
                ephemeral=True
            )

        with db() as c:
            c.execute(
                """
                UPDATE applications
                SET status='rejected', reviewed_by=?
                WHERE id=?
                """,
                (interaction.user.id, self.app_id)
            )

        updated_app = get_application(self.app_id)

        # Interní výsledek je zapsán pouze ve schvalovacím kanálu.
        # Přístup do tohoto kanálu musí mít pouze Majitel a Spolumajitel.
        await self.update_review_message(
            interaction,
            updated_app,
            "rejected",
            interaction.user
        )

        member = interaction.guild.get_member(app["user_id"])

        if member is None:
            try:
                member = await interaction.guild.fetch_member(
                    app["user_id"]
                )
            except discord.NotFound:
                member = None
            except discord.HTTPException as e:
                print(f"CHYBA NAČTENÍ UCHAZEČE: {e}")
                member = None

        kick_error = None

        if member:
            # Uchazeč nedostane jméno osoby, která žádost zamítla.
            try:
                await member.send(
                    "Tvoje žádost do Vanilla Unicorn byla zamítnuta. "
                    "Můžeš se znovu připojit a podat novou žádost."
                )
            except discord.Forbidden:
                pass

            try:
                await member.kick(
                    reason=(
                        "Žádost o zaměstnání ve Vanilla Unicorn "
                        "byla zamítnuta."
                    )
                )
            except discord.Forbidden:
                kick_error = (
                    "Žádost byla zamítnuta, ale bot nemá oprávnění "
                    "Vyhodit členy nebo je jeho role příliš nízko."
                )
            except discord.HTTPException as e:
                kick_error = f"Nepodařilo se vyhodit uchazeče: {e}"

        if kick_error:
            return await interaction.followup.send(
                f"❌ Žádost byla zamítnuta.\n{kick_error}",
                ephemeral=True
            )

        await interaction.followup.send(
            "❌ Žádost byla zamítnuta. Uchazeč byl vyhozen ze serveru.",
            ephemeral=True
        )


# ==========================================
# EMPLOYEE CARD
# ==========================================

class EmployeeCardView(discord.ui.View):

    def __init__(self, user_id):
        super().__init__(timeout=None)
        self.user_id = int(user_id)

        buttons = [
            (
                "ZAČÍT PRACOVNÍ DOBU",
                "▶",
                discord.ButtonStyle.success,
                "start",
                0
            ),
            (
                "UKONČIT PRACOVNÍ DOBU",
                "⏹",
                discord.ButtonStyle.danger,
                "end",
                0
            ),
        ]

        with db() as c:
            employee = c.execute(
                "SELECT position FROM employees WHERE user_id=?",
                (user_id,)
            ).fetchone()

        if employee and employee["position"] != "Tanečnice":
            buttons.extend([
                (
                    "OBLEČENÍ",
                    "👕",
                    discord.ButtonStyle.primary,
                    "clothes",
                    1
                ),
                (
                    "VISAČKA",
                    "🪪",
                    discord.ButtonStyle.secondary,
                    "badge",
                    1
                ),
            ])

        buttons.append(
            (
                "MOJE VÝPLATA",
                "💰",
                discord.ButtonStyle.success,
                "pay",
                2
            )
        )

        for label, emoji, style, action, row in buttons:
            button = discord.ui.Button(
                label=label,
                emoji=emoji,
                style=style,
                custom_id=f"vanilla:{action}:{user_id}",
                row=row
            )

            button.callback = self.dispatch
            self.add_item(button)

    async def interaction_check(self, interaction):
        if (
            interaction.user.id == self.user_id
            or is_management(interaction.user)
        ):
            return True

        await interaction.response.send_message(
            "Tato pracovní karta není tvoje.",
            ephemeral=True
        )
        return False

    async def dispatch(self, interaction):
        action = interaction.data["custom_id"].split(":")[1]
        member = interaction.guild.get_member(self.user_id)

        if member is None:
            return await interaction.response.send_message(
                "Zaměstnanec nebyl nalezen.",
                ephemeral=True
            )

        if action == "start":
            if get_open_shift(self.user_id):
                return await interaction.response.send_message(
                    "Pracovní dobu už máš spuštěnou.",
                    ephemeral=True
                )

            rate = current_rate(member)

            if rate is None:
                return await interaction.response.send_message(
                    "Nemáš přiřazenou platovou roli. Kontaktuj vedení.",
                    ephemeral=True
                )

            now = datetime.now(timezone.utc).isoformat()

            with db() as c:
                c.execute(
                    """
                    INSERT INTO shifts(user_id,started_at,hourly_rate)
                    VALUES(?,?,?)
                    """,
                    (self.user_id, now, rate)
                )

            return await interaction.response.send_message(
                f"✅ Pracovní doba zahájena. "
                f"Sazba: **{money(rate)} / hod.**",
                ephemeral=True
            )

        if action == "end":
            shift = get_open_shift(self.user_id)

            if not shift:
                return await interaction.response.send_message(
                    "Nemáš spuštěnou pracovní dobu.",
                    ephemeral=True
                )

            now = datetime.now(timezone.utc)

            with db() as c:
                c.execute(
                    "UPDATE shifts SET ended_at=? WHERE id=?",
                    (now.isoformat(), shift["id"])
                )

            duration = elapsed_hours(
                parse_dt(shift["started_at"]),
                now
            )

            return await interaction.response.send_message(
                f"⏹ Pracovní doba ukončena. "
                f"Odpracováno: **{duration:.2f} h**.",
                ephemeral=True
            )

        if action == "clothes":
            code = current_clothing(member)

            if not code:
                return await interaction.response.send_message(
                    "Pro tvoji aktuální pozici není oblečení nastavené.",
                    ephemeral=True
                )

            return await interaction.response.send_message(
                f"👕 **KÓD OBLEČENÍ**\n```{code}```",
                ephemeral=True
            )

        if action == "badge":
            employee = get_employee(self.user_id)

            badge = current_badge(
                member,
                employee["ic_name"] if employee else "Jméno"
            )

            if not badge:
                return await interaction.response.send_message(
                    "Pro tvoji aktuální pozici není visačka nastavena.",
                    ephemeral=True
                )

            return await interaction.response.send_message(
                f"🪪 **TVOJE VISAČKA**\n```{badge}```",
                ephemeral=True
            )

        if action == "pay":
            seconds, total = total_pay(self.user_id)
            hours = f"{seconds / 3600:.2f} h"
            rate = current_rate(member) or 0

            image_file = discord.File(
                make_pay_image(hours, rate, total),
                filename="vyplata.png"
            )

            return await interaction.response.send_message(
                file=image_file,
                ephemeral=True
            )


# ==========================================
# BOT
# ==========================================

class VanillaBot(commands.Bot):

    async def setup_hook(self):
        init_db()

        self.add_view(RegistrationView())

        with db() as c:
            employees = c.execute(
                "SELECT user_id FROM employees"
            ).fetchall()

            applications = c.execute(
                """
                SELECT id FROM applications
                WHERE status='pending'
                """
            ).fetchall()

        for employee in employees:
            self.add_view(
                EmployeeCardView(employee["user_id"])
            )

        for application in applications:
            self.add_view(
                ReviewView(application["id"])
            )

        await self.tree.sync()


bot = VanillaBot(
    command_prefix="!",
    intents=INTENTS
)


@bot.event
async def on_ready():
    print(f"Vanilla Manager přihlášen jako {bot.user}")


# ==========================================
# COMMAND: SETUP PANEL
# ==========================================

@bot.tree.command(
    name="nastavit_panel",
    description="Vytvoří panel pro žádosti o zaměstnání."
)
async def nastavit_panel(interaction):

    if not is_management(interaction.user):
        return await interaction.response.send_message(
            "Tento příkaz může použít pouze Majitel nebo Spolumajitel.",
            ephemeral=True
        )

    channel = discord.utils.get(
        interaction.guild.text_channels,
        name=REGISTRATION_CHANNEL_NAME
    )

    approval = discord.utils.get(
        interaction.guild.text_channels,
        name=APPROVAL_CHANNEL_NAME
    )

    if not channel:
        return await interaction.response.send_message(
            f"Nenašel jsem kanál **{REGISTRATION_CHANNEL_NAME}**.",
            ephemeral=True
        )

    if not approval:
        return await interaction.response.send_message(
            f"Nenašel jsem kanál **{APPROVAL_CHANNEL_NAME}**.",
            ephemeral=True
        )

    set_setting("approval_channel_id", approval.id)

    embed = discord.Embed(
        title="📁 VANILLA UNICORN | NÁBOR",
        description=(
            "Chceš se stát součástí našeho týmu? "
            "Klikni na tlačítko níže a vyplň žádost "
            "o vytvoření osobní složky."
        ),
        color=discord.Color.purple()
    )

    await channel.send(
        embed=embed,
        view=RegistrationView()
    )

    await interaction.response.send_message(
        "Panel byl vytvořen.",
        ephemeral=True
    )


# ==========================================
# COMMAND: INFO
# ==========================================

@bot.tree.command(
    name="vanilla_info",
    description="Zobrazí základní informace o Vanilla Managerovi."
)
async def vanilla_info(interaction):

    await interaction.response.send_message(
        "Vanilla Manager běží. "
        "Panel vytvoří vedení příkazem `/nastavit_panel`.",
        ephemeral=True
    )


# ==========================================
# START
# ==========================================

if not TOKEN:
    raise RuntimeError(
        "Chybí proměnná prostředí DISCORD_TOKEN. "
        "Nastav ji v Railway."
    )

bot.run(TOKEN)
