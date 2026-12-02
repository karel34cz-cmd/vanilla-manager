
import os
import re
import sqlite3
import discord
from discord import app_commands
from discord.ext import commands

TOKEN = os.getenv("DISCORD_TOKEN")
CATEGORY_NAME = "Vanilla, složky zaměstnanců"
STAFF_ROLES = ["Majitel", "Admin", "Spolumajitel"]
DB_PATH = os.getenv("DB_PATH", "vanilla.db")

if not TOKEN:
    raise RuntimeError("Chybí proměnná DISCORD_TOKEN!")

os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)

db = sqlite3.connect(DB_PATH)
db.execute("""
CREATE TABLE IF NOT EXISTS folders (
    guild_id INTEGER,
    user_id INTEGER,
    channel_id INTEGER,
    PRIMARY KEY (guild_id, user_id)
)
""")
db.commit()

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)


def is_management(member):
    return any(role.name in STAFF_ROLES for role in member.roles)


class FolderButton(discord.ui.View):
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
        guild = interaction.guild
        member = interaction.user

        if guild is None or not isinstance(member, discord.Member):
            return

        existing = db.execute(
            "SELECT channel_id FROM folders WHERE guild_id=? AND user_id=?",
            (guild.id, member.id)
        ).fetchone()

        if existing:
            channel = guild.get_channel(existing[0])
            if channel:
                await interaction.response.send_message(
                    f"Už máš svou složku: {channel.mention}",
                    ephemeral=True
                )
                return

            db.execute(
                "DELETE FROM folders WHERE guild_id=? AND user_id=?",
                (guild.id, member.id)
            )
            db.commit()

        category = discord.utils.get(
            guild.categories,
            name=CATEGORY_NAME
        )

        if category is None:
            await interaction.response.send_message(
                f"Nemohu najít kategorii **{CATEGORY_NAME}**. "
                "Zkontroluj její přesný název.",
                ephemeral=True
            )
            return

        staff_roles = [
            role for role in guild.roles
            if role.name in STAFF_ROLES
        ]

        if len(staff_roles) != len(STAFF_ROLES):
            await interaction.response.send_message(
                "Některá z rolí vedení nebyla nalezena. "
                "Zkontroluj názvy rolí na Discordu.",
                ephemeral=True
            )
            return

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(
                view_channel=False
            ),
            member: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True
            )
        }

        for role in staff_roles:
            overwrites[role] = discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True
            )

        if guild.me:
            overwrites[guild.me] = discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                manage_channels=True
            )

        safe_name = re.sub(
            r"[^a-z0-9-]",
            "-",
            member.display_name.lower()
        ).strip("-") or "zamestnanec"

        channel = await category.create_text_channel(
            name=f"📁・{safe_name}-{member.id % 10000:04d}",
            overwrites=overwrites,
            topic=f"Osobní složka zaměstnance: {member.display_name}"
        )

        db.execute(
            "INSERT OR REPLACE INTO folders VALUES (?, ?, ?)",
            (guild.id, member.id, channel.id)
        )
        db.commit()

        await interaction.response.send_message(
            f"Hotovo! Tvoje osobní složka je {channel.mention}",
            ephemeral=True
        )


@bot.tree.command(
    name="panel-slozek",
    description="Vytvoří panel pro zakládání osobních složek."
)
async def panel_slozek(interaction: discord.Interaction):
    if not isinstance(interaction.user, discord.Member):
        return

    if not is_management(interaction.user):
        await interaction.response.send_message(
            "Tento příkaz může použít pouze vedení.",
            ephemeral=True
        )
        return

    embed = discord.Embed(
        title="🍦 Vanilla | Osobní složky",
        description=(
            "Klikni na tlačítko níže a vytvoř si svou "
            "osobní zaměstnaneckou složku.\n\n"
            "Každý zaměstnanec může mít pouze jednu složku."
        ),
        color=discord.Color.orange()
    )

    await interaction.response.send_message(
        embed=embed,
        view=FolderButton()
    )


@bot.event
async def on_ready():
    bot.add_view(FolderButton())
    await bot.tree.sync()
    print(f"Vanilla Manager běží jako {bot.user}")


bot.run(TOKEN)
