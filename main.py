
# ==========================================
# VANILLA UNICORN | TYDENNI ACTIVITY CHECK
# ==========================================

from discord.ext import tasks
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import io

ACTIVITY_CHANNEL = 1577758688339296377
ACTIVITY_RESULTS = 1577806944301748264

AC_TZ = ZoneInfo("Europe/Prague")
AC_LOCK = asyncio.Lock()

db.executescript("""
CREATE TABLE IF NOT EXISTS ac_weeks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    week TEXT UNIQUE,
    message_id INTEGER,
    created INTEGER,
    deadline INTEGER,
    closed INTEGER DEFAULT 0,
    results_id INTEGER
);

CREATE TABLE IF NOT EXISTS ac_members (
    check_id INTEGER,
    user_id INTEGER,
    name TEXT,
    PRIMARY KEY(check_id,user_id)
);

CREATE TABLE IF NOT EXISTS ac_votes (
    check_id INTEGER,
    user_id INTEGER,
    status TEXT,
    updated INTEGER,
    PRIMARY KEY(check_id,user_id)
);
""")

db.commit()


def ac_team_role(guild):

    return next(
        (
            role for role in guild.roles
            if role.name.casefold() == "vanilla tým"
        ),
        None
    )


def ac_week_key(now):

    year, week, _ = now.isocalendar()

    return f"{year}-W{week:02d}"


def ac_panel(check, closed=False):

    embed = discord.Embed(
        title="🦄 VANILLA UNICORN",
        description=(
            "━━━━━━━━━━━━━━━━━━━━\n"
            "**📊 TÝDENNÍ ACTIVITY CHECK**\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            "Vedení žádá všechny zaměstnance "
            "o potvrzení aktivity na tento týden.\n\n"
            "🟢 **AKTIVNÍ**\n"
            "Budu tento týden aktivní.\n\n"
            "🟡 **OMEZENÁ AKTIVITA**\n"
            "Budu mít omezený čas.\n\n"
            "🔴 **NEAKTIVNÍ**\n"
            "Nebudu tento týden aktivní.\n\n"
            f"📅 **Ukončení:** "
            f"<t:{check['deadline']}:F>\n"
            f"⏳ <t:{check['deadline']}:R>\n\n"
            + (
                "🔒 **HLASOVÁNÍ UKONČENO**"
                if closed else
                "**Vyber jednu z možností níže.**"
            )
        ),
        color=0x9B59B6
    )

    embed.set_footer(
        text=(
            "VANILLA MANAGEMENT • TRINITY RP"
            f" • {check['week']}"
        )
    )

    return embed


class ActivityCheckView(SafeView):

    def __init__(self, closed=False):

        super().__init__(timeout=None)

        if closed:
            for child in self.children:
                child.disabled = True

    async def vote(self, interaction, status):

        await defer(interaction)

        if interaction.guild_id != SERVER_ID:
            return await reply(
                interaction,
                "❌ Nesprávný server."
            )

        role = ac_team_role(interaction.guild)

        if not role or role not in interaction.user.roles:
            return await reply(
                interaction,
                "❌ Nejsi členem Vanilla Týmu."
            )

        async with AC_LOCK:

            check = query(
                """SELECT * FROM ac_weeks
                   WHERE message_id=?""",
                (interaction.message.id,)
            )

            if not check:
                return await reply(
                    interaction,
                    "❌ Activity Check nebyl nalezen."
                )

            if (
                check["closed"]
                or time.time() >= check["deadline"]
            ):
                return await reply(
                    interaction,
                    "🔒 Hlasování již bylo ukončeno."
                )

            member = query(
                """SELECT * FROM ac_members
                   WHERE check_id=? AND user_id=?""",
                (check["id"], interaction.user.id)
            )

            if not member:
                return await reply(
                    interaction,
                    "❌ Nejsi v seznamu zaměstnanců "
                    "tohoto týdne."
                )

            save(
                """INSERT INTO ac_votes
                   (check_id,user_id,status,updated)
                   VALUES(?,?,?,?)
                   ON CONFLICT(check_id,user_id)
                   DO UPDATE SET
                   status=excluded.status,
                   updated=excluded.updated""",
                (
                    check["id"],
                    interaction.user.id,
                    status,
                    int(time.time())
                )
            )

        labels = {
            "active": "🟢 AKTIVNÍ",
            "limited": "🟡 OMEZENÁ AKTIVITA",
            "inactive": "🔴 NEAKTIVNÍ"
        }

        await reply(
            interaction,
            "✅ Tvoje odpověď byla uložena.\n\n"
            f"**{labels[status]}**\n\n"
            "Do ukončení hlasování můžeš "
            "svou odpověď změnit."
        )

    @discord.ui.button(
        label="AKTIVNÍ",
        emoji="🟢",
        style=discord.ButtonStyle.success,
        custom_id="vanilla:ac:active"
    )
    async def active(self, interaction, button):

        await self.vote(interaction, "active")

    @discord.ui.button(
        label="OMEZENÁ AKTIVITA",
        emoji="🟡",
        style=discord.ButtonStyle.secondary,
        custom_id="vanilla:ac:limited"
    )
    async def limited(self, interaction, button):

        await self.vote(interaction, "limited")

    @discord.ui.button(
        label="NEAKTIVNÍ",
        emoji="🔴",
        style=discord.ButtonStyle.danger,
        custom_id="vanilla:ac:inactive"
    )
    async def inactive(self, interaction, button):

        await self.vote(interaction, "inactive")


async def ac_create(guild, scheduled=None):

    async with AC_LOCK:

        now = datetime.now(AC_TZ)

        week = ac_week_key(now)

        existing = query(
            "SELECT * FROM ac_weeks WHERE week=?",
            (week,)
        )

        if existing:
            return False

        channel = guild.get_channel(
            ACTIVITY_CHANNEL
        )

        role = ac_team_role(guild)

        if not channel:
            raise RuntimeError(
                "Activity Check kanál nenalezen."
            )

        if not role:
            raise RuntimeError(
                "Role Vanilla Tým nenalezena."
            )

        if not guild.chunked:
            await guild.chunk()

        members = [
            member for member in role.members
            if not member.bot
        ]

        created = int(now.timestamp())

        start = scheduled or now

        deadline = int(
            (start + timedelta(hours=24)).timestamp()
        )

        check_id = save(
            """INSERT INTO ac_weeks
               (week,created,deadline)
               VALUES(?,?,?)""",
            (week, created, deadline)
        ).lastrowid

        for member in members:

            e = employee(member.id)

            name = (
                e["name"] if e
                else member.display_name
            )

            save(
                """INSERT INTO ac_members
                   (check_id,user_id,name)
                   VALUES(?,?,?)""",
                (check_id, member.id, name)
            )

        check = query(
            "SELECT * FROM ac_weeks WHERE id=?",
            (check_id,)
        )

        try:

            message = await channel.send(
                content=role.mention,
                embed=ac_panel(check),
                view=ActivityCheckView(),
                allowed_mentions=discord.AllowedMentions(
                    roles=[role],
                    users=False,
                    everyone=False
                )
            )

        except Exception:

            save(
                "DELETE FROM ac_members WHERE check_id=?",
                (check_id,)
            )

            save(
                "DELETE FROM ac_weeks WHERE id=?",
                (check_id,)
            )

            raise

        save(
            """UPDATE ac_weeks
               SET message_id=? WHERE id=?""",
            (message.id, check_id)
        )

        logging.info(
            "VANILLA | Activity Check odeslán."
        )

        return True


def ac_get_results(check):

    rows = db.execute(
        """SELECT m.user_id,m.name,v.status
           FROM ac_members m
           LEFT JOIN ac_votes v
           ON m.check_id=v.check_id
           AND m.user_id=v.user_id
           WHERE m.check_id=?
           ORDER BY m.name""",
        (check["id"],)
    ).fetchall()

    groups = {
        "active": [],
        "limited": [],
        "inactive": [],
        "missing": []
    }

    excused = []

    absence_table = query(
        """SELECT name FROM sqlite_master
           WHERE type='table' AND name='absences'"""
    )

    week_start = datetime.fromtimestamp(
        check["created"], AC_TZ
    ).date()

    week_end = week_start + timedelta(days=6)

    for row in rows:

        status = row["status"] or "missing"

        person = (
            f"{row['name']} — "
            f"<@{row['user_id']}>"
        )

        groups[status].append(person)

        if absence_table:

            absences = db.execute(
                """SELECT date_from,date_to
                   FROM absences
                   WHERE user_id=?
                   AND status='approved'""",
                (row["user_id"],)
            ).fetchall()

            for absence in absences:

                try:

                    start = datetime.strptime(
                        absence["date_from"],
                        "%d.%m.%Y"
                    ).date()

                    end = datetime.strptime(
                        absence["date_to"],
                        "%d.%m.%Y"
                    ).date()

                    if (
                        start <= week_end
                        and end >= week_start
                    ):
                        excused.append(
                            f"{person} | "
                            f"{absence['date_from']} – "
                            f"{absence['date_to']}"
                        )

                except ValueError:
                    continue

    return rows, groups, excused


async def ac_finish(guild, check):

    async with AC_LOCK:

        current = query(
            "SELECT * FROM ac_weeks WHERE id=?",
            (check["id"],)
        )

        if not current or current["closed"]:
            return

        channel = guild.get_channel(
            ACTIVITY_CHANNEL
        )

        results = guild.get_channel(
            ACTIVITY_RESULTS
        )

        if not results:
            raise RuntimeError(
                "Kanál výsledků nebyl nalezen."
            )

        rows, groups, excused = ac_get_results(check)

        total = len(rows)

        active = len(groups["active"])
        limited = len(groups["limited"])
        inactive = len(groups["inactive"])
        missing = len(groups["missing"])

        percentage = (
            round(active / total * 100)
            if total else 0
        )

        response_rate = (
            round((total - missing) / total * 100)
            if total else 0
        )

        embed = discord.Embed(
            title="🦄 VANILLA | VÝSLEDKY ACTIVITY CHECKU",
            description=(
                "━━━━━━━━━━━━━━━━━━━━\n"
                "**📊 TÝDENNÍ PŘEHLED AKTIVITY**\n"
                "━━━━━━━━━━━━━━━━━━━━\n\n"
                f"👥 **Celkem zaměstnanců:** {total}\n"
                f"📈 **Plně aktivních:** {percentage}%\n"
                f"📋 **Odpovědělo:** {response_rate}%\n\n"
                f"🟢 Aktivní: **{active}**\n"
                f"🟡 Omezená aktivita: **{limited}**\n"
                f"🔴 Neaktivní: **{inactive}**\n"
                f"⚪ Neodpověděli: **{missing}**\n"
                f"📝 Zaměstnanci s omluvenkou: "
                f"**{len(set(x.split(' | ')[0] for x in excused))}**"
            ),
            color=0x9B59B6
        )

        sections = [
            ("🟢 AKTIVNÍ", groups["active"]),
            ("🟡 OMEZENÁ AKTIVITA", groups["limited"]),
            ("🔴 NEAKTIVNÍ", groups["inactive"]),
            ("⚪ NEODPOVĚDĚLI", groups["missing"]),
            ("📝 SCHVÁLENÉ OMLUVENKY", excused)
        ]

        full_report = [
            f"VANILLA ACTIVITY CHECK | {check['week']}",
            f"Celkem zaměstnanců: {total}",
            f"Plně aktivních: {percentage}%",
            f"Odpovědělo: {response_rate}%"
        ]

        for title, people in sections:

            value = "\n".join(people) or "Nikdo"

            full_report.extend(
                ["", title, value]
            )

            if len(value) > 800:
                value = (
                    value[:750]
                    + "\n... celý seznam v příloze."
                )

            embed.add_field(
                name=title,
                value=value,
                inline=False
            )

        embed.add_field(
            name="🔒 STAV",
            value="HLASOVÁNÍ UKONČENO",
            inline=False
        )

        embed.set_footer(
            text=(
                "VANILLA MANAGEMENT • TRINITY RP"
                f" • {check['week']}"
            )
        )

        roles = [
            role for role in guild.roles
            if role.name.casefold() in [
                "majitel", "spolumajitel"
            ]
        ]

        mentions = " ".join(
            role.mention for role in roles
        )

        report = discord.File(
            io.BytesIO(
                "\n".join(full_report).encode("utf-8")
            ),
            filename=f"activity-{check['week']}.txt"
        )

        result_message = await results.send(
            content=mentions,
            embed=embed,
            file=report,
            allowed_mentions=discord.AllowedMentions(
                roles=roles,
                users=False,
                everyone=False
            )
        )

        save(
            """UPDATE ac_weeks
               SET closed=1,results_id=?
               WHERE id=?""",
            (result_message.id, check["id"])
        )

        if channel and check["message_id"]:

            try:

                message = await channel.fetch_message(
                    check["message_id"]
                )

                await message.edit(
                    embed=ac_panel(check, closed=True),
                    view=ActivityCheckView(closed=True)
                )

            except discord.HTTPException:

                logging.exception(
                    "Activity Check: chyba úpravy panelu."
                )

        logging.info(
            "VANILLA | Activity Check ukončen."
        )


@tasks.loop(seconds=15)
async def ac_scheduler():

    guild = bot.get_guild(SERVER_ID)

    if not guild:
        return

    now = datetime.now(AC_TZ)

    try:

        expired = db.execute(
            """SELECT * FROM ac_weeks
               WHERE closed=0 AND deadline<=?""",
            (int(now.timestamp()),)
        ).fetchall()

        for check in expired:
            await ac_finish(guild, check)


    except Exception:

        logging.exception(
            "VANILLA | Chyba Activity Checku."
        )


@ac_scheduler.before_loop
async def ac_before_scheduler():

    await bot.wait_until_ready()


@bot.tree.command(
    name="activity_check",
    description="Ručně spustí týdenní Activity Check"
)
async def ac_manual(interaction: discord.Interaction):

    await defer(interaction)

    if interaction.guild_id != SERVER_ID:
        return await reply(
            interaction,
            "❌ Nesprávný server."
        )

    if not is_owner(interaction.user):
        return await reply(
            interaction,
            "⛔ Pouze majitel a spolumajitel."
        )

    try:

        created = await ac_create(interaction.guild)

        if created:

            await reply(
                interaction,
                "✅ Activity Check byl spuštěn.\n"
                "Hlasování potrvá 24 hodin."
            )

        else:

            await reply(
                interaction,
                "❌ Activity Check pro tento týden "
                "již existuje."
            )

    except Exception:

        logging.exception(
            "Ruční Activity Check selhal."
        )

        await reply(
            interaction,
            "❌ Activity Check se nepodařilo spustit. "
            "Zkontroluj Railway logy."
        )


ac_initialized = False


@bot.listen("on_ready")
async def ac_startup():

    global ac_initialized

    if not ac_initialized:

        bot.add_view(ActivityCheckView())

        ac_initialized = True

    if not ac_scheduler.is_running():

        ac_scheduler.start()

    logging.info(
        "VANILLA | Týdenní Activity Check připraven."
    )

# ==========================================
# KONEC ACTIVITY CHECKU
# ==========================================



# ==========================================
# VANILLA MANAGER - SYSTEM OMLUVENEK
# ==========================================

import sqlite3
import discord
from datetime import datetime as AbsenceDate
from pathlib import Path

ABSENCE_CHANNEL = 1577482904509095946
ABSENCE_REVIEW_CHANNEL = 1577805724187238460

Path("/data").mkdir(parents=True, exist_ok=True)

absence_db = sqlite3.connect("/data/omluvenky.db")
absence_db.row_factory = sqlite3.Row

absence_db.execute("""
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
absence_db.commit()


def absence_owner(member):
    return any(
        role.name.casefold() in ("majitel", "spolumajitel")
        for role in member.roles
    )


def absence_employee(member):
    return any(
        role.name.casefold() == "vanilla tým"
        for role in member.roles
    )


class AbsenceModal(discord.ui.Modal, title="Vytvořit omluvenku"):

    date_from = discord.ui.TextInput(
        label="Datum od",
        placeholder="DD.MM.RRRR",
        max_length=10,
        required=True
    )

    date_to = discord.ui.TextInput(
        label="Datum do",
        placeholder="DD.MM.RRRR",
        max_length=10,
        required=True
    )

    reason = discord.ui.TextInput(
        label="Důvod omluvenky",
        placeholder="Napiš důvod své nepřítomnosti...",
        style=discord.TextStyle.paragraph,
        max_length=1000,
        required=True
    )

    async def on_submit(self, interaction):

        await interaction.response.defer(
            ephemeral=True,
            thinking=True
        )

        if not absence_employee(interaction.user):
            return await interaction.followup.send(
                "❌ Nejsi zaměstnanec Vanilla Unicorn.",
                ephemeral=True
            )

        try:
            start = AbsenceDate.strptime(
                self.date_from.value, "%d.%m.%Y"
            )
            end = AbsenceDate.strptime(
                self.date_to.value, "%d.%m.%Y"
            )

            if end < start:
                raise ValueError

        except ValueError:
            return await interaction.followup.send(
                "❌ Zkontroluj datum. Použij DD.MM.RRRR.",
                ephemeral=True
            )

        pending = absence_db.execute(
            """
            SELECT id FROM omluvenky
            WHERE user_id = ? AND status = 'pending'
            """,
            (interaction.user.id,)
        ).fetchone()

        if pending:
            return await interaction.followup.send(
                "⚠️ Již máš omluvenku čekající na schválení.",
                ephemeral=True
            )

        channel = interaction.guild.get_channel(
            ABSENCE_REVIEW_CHANNEL
        )

        if channel is None:
            return await interaction.followup.send(
                "❌ Schvalovací místnost nebyla nalezena.",
                ephemeral=True
            )

        cursor = absence_db.execute(
            """
            INSERT INTO omluvenky
            (user_id, name, date_from, date_to, reason)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                interaction.user.id,
                interaction.user.display_name,
                self.date_from.value,
                self.date_to.value,
                self.reason.value
            )
        )

        absence_id = cursor.lastrowid
        absence_db.commit()

        embed = discord.Embed(
            title="📋 VANILLA | NOVÁ OMLUVENKA",
            color=0x9B59B6
        )

        embed.add_field(
            name="👤 Zaměstnanec",
            value=interaction.user.mention,
            inline=False
        )

        embed.add_field(
            name="📅 Datum od",
            value=self.date_from.value,
            inline=True
        )

        embed.add_field(
            name="📅 Datum do",
            value=self.date_to.value,
            inline=True
        )

        embed.add_field(
            name="📝 Důvod",
            value=self.reason.value,
            inline=False
        )

        embed.add_field(
            name="📌 Stav",
            value="⏳ Čeká na schválení",
            inline=False
        )

        embed.set_footer(
            text=f"Vanilla Manager | Omluvenka #{absence_id}"
        )

        roles = [
            role for role in interaction.guild.roles
            if role.name.casefold() in (
                "majitel", "spolumajitel"
            )
        ]

        mentions = " ".join(
            role.mention for role in roles
        )

        try:
            message = await channel.send(
                content=mentions or None,
                embed=embed,
                view=AbsenceReviewView(),
                allowed_mentions=discord.AllowedMentions(
                    roles=roles,
                    users=False,
                    everyone=False
                )
            )

        except discord.HTTPException:
            absence_db.execute(
                "DELETE FROM omluvenky WHERE id = ?",
                (absence_id,)
            )
            absence_db.commit()

            return await interaction.followup.send(
                "❌ Bot nemůže odeslat omluvenku vedení. "
                "Zkontroluj oprávnění místnosti.",
                ephemeral=True
            )

        absence_db.execute(
            "UPDATE omluvenky SET message_id = ? WHERE id = ?",
            (message.id, absence_id)
        )
        absence_db.commit()

        await interaction.followup.send(
            "✅ Omluvenka byla odeslána vedení.",
            ephemeral=True
        )


class AbsencePanelView(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="VYTVOŘIT OMLUVENKU",
        emoji="📝",
        style=discord.ButtonStyle.success,
        custom_id="vanilla_absence_create"
    )
    async def create_absence(self, interaction, button):

        if not absence_employee(interaction.user):
            return await interaction.response.send_message(
                "❌ Nejsi zaměstnanec Vanilla Unicorn.",
                ephemeral=True
            )

        await interaction.response.send_modal(
            AbsenceModal()
        )


class AbsenceReviewView(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=None)

    async def process(self, interaction, approved):

        if not absence_owner(interaction.user):
            return await interaction.response.send_message(
                "❌ Omluvenky může schvalovat pouze vedení.",
                ephemeral=True
            )

        await interaction.response.defer(
            ephemeral=True,
            thinking=True
        )

        row = absence_db.execute(
            """
            SELECT * FROM omluvenky
            WHERE message_id = ?
            """,
            (interaction.message.id,)
        ).fetchone()

        if row is None or row["status"] != "pending":
            return await interaction.followup.send(
                "⚠️ Omluvenka již byla vyřízena nebo neexistuje.",
                ephemeral=True
            )

        status = "approved" if approved else "rejected"

        result = absence_db.execute(
            """
            UPDATE omluvenky
            SET status = ?, reviewer = ?
            WHERE id = ? AND status = 'pending'
            """,
            (status, interaction.user.id, row["id"])
        )
        absence_db.commit()

        if result.rowcount != 1:
            return await interaction.followup.send(
                "⚠️ Omluvenka již byla vyřízena.",
                ephemeral=True
            )

        result_text = (
            "✅ SCHVÁLENA" if approved
            else "❌ ZAMÍTNUTA"
        )

        color = 0x2ECC71 if approved else 0xE74C3C

        embed = discord.Embed(
            title=f"OMLUVENKA | {result_text}",
            color=color
        )

        embed.add_field(
            name="👤 Zaměstnanec",
            value=f"<@{row['user_id']}>",
            inline=False
        )

        embed.add_field(
            name="📅 Datum od",
            value=row["date_from"],
            inline=True
        )

        embed.add_field(
            name="📅 Datum do",
            value=row["date_to"],
            inline=True
        )

        embed.add_field(
            name="📝 Důvod",
            value=row["reason"],
            inline=False
        )

        embed.add_field(
            name="👑 Vyřídil",
            value=interaction.user.mention,
            inline=False
        )

        embed.set_footer(text="Vanilla Manager")

        edited = True

        try:
            await interaction.message.edit(
                embed=embed,
                view=None
            )
        except discord.HTTPException:
            edited = False

        dm_sent = False

        try:
            member = await bot.fetch_user(row["user_id"])

            await member.send(
                embed=discord.Embed(
                    title=f"🦄 VANILLA | {result_text}",
                    description=(
                        f"Tvoje omluvenka byla vyřízena.\n\n"
                        f"📅 Od: {row['date_from']}\n"
                        f"📅 Do: {row['date_to']}\n"
                        f"📌 Výsledek: {result_text}"
                    ),
                    color=color
                )
            )
            dm_sent = True

        except discord.HTTPException:
            pass

        notice = f"Omluvenka byla vyřízena: {result_text}"

        if not dm_sent:
            notice += "\n⚠️ Zaměstnanci nešlo odeslat DM."

        if not edited:
            notice += "\n⚠️ Původní zprávu nešlo upravit."

        await interaction.followup.send(
            notice,
            ephemeral=True
        )

    @discord.ui.button(
        label="SCHVÁLIT",
        emoji="✅",
        style=discord.ButtonStyle.success,
        custom_id="vanilla_absence_approve"
    )
    async def approve(self, interaction, button):
        await self.process(interaction, True)

    @discord.ui.button(
        label="ZAMÍTNOUT",
        emoji="❌",
        style=discord.ButtonStyle.danger,
        custom_id="vanilla_absence_reject"
    )
    async def reject(self, interaction, button):
        await self.process(interaction, False)


@bot.tree.command(
    name="nastavit_omluvenky",
    description="Vytvoří panel omluvenek Vanilla Unicorn."
)
async def nastavit_omluvenky(
    interaction: discord.Interaction
):

    if not absence_owner(interaction.user):
        return await interaction.response.send_message(
            "❌ Tento příkaz je pouze pro vedení.",
            ephemeral=True
        )

    await interaction.response.defer(
        ephemeral=True,
        thinking=True
    )

    channel = interaction.guild.get_channel(
        ABSENCE_CHANNEL
    )

    if channel is None:
        return await interaction.followup.send(
            "❌ Místnost omluvenek nebyla nalezena.",
            ephemeral=True
        )

    embed = discord.Embed(
        title="🦄 VANILLA UNICORN | OMLUVENKY",
        description=(
            "Nemůžeš se dostavit do práce?\n\n"
            "Klikni na tlačítko níže a vyplň omluvenku.\n\n"
            "📅 Datum začátku nepřítomnosti\n"
            "📅 Datum konce nepřítomnosti\n"
            "📝 Důvod nepřítomnosti\n\n"
            "O výsledku tě bude informovat Vanilla Manager."
        ),
        color=0x9B59B6
    )

    embed.set_footer(
        text="Vanilla Unicorn | Personální systém"
    )

    try:
        await channel.send(
            embed=embed,
            view=AbsencePanelView()
        )
    except discord.HTTPException:
        return await interaction.followup.send(
            "❌ Bot nemá oprávnění odeslat panel.",
            ephemeral=True
        )

    await interaction.followup.send(
        "✅ Panel omluvenek byl vytvořen.",
        ephemeral=True
    )


absence_views_loaded = False


@bot.listen("on_ready")
async def absence_startup():

    global absence_views_loaded

    if not absence_views_loaded:

        bot.add_view(AbsencePanelView())
        bot.add_view(AbsenceReviewView())

        absence_views_loaded = True

        print("Vanilla Manager: Omluvenky aktivní.")

# ==========================================
# KONEC SYSTEMU OMLUVENEK
# ==========================================
