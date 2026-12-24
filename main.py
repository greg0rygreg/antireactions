import os,re,json

import discord
from discord.ext import commands
from dotenv import load_dotenv
import emoji

load_dotenv()

bot = commands.Bot(command_prefix="ar.", intents=discord.flags.Intents.all())

guilds: dict

if not os.path.exists("guilds.json"):
  with open("guilds.json", "w") as f:
    f.write(json.dumps({guilds["-1"]: {"normal": [], "custom": [], "allowed": []}}, indent=2))

with open("guilds.json", "r") as f:
  guilds = json.loads(f.read())

def get_data(guild_id: int, t: str) -> list:
  return guilds.get(str(guild_id), guilds["-1"]).get(t, [])

@bot.event
async def on_ready():
  bot.owners_id = [int(owner) for owner in os.getenv("OWNERS", "").split(",")]
  print(f"{bot.user} is ready")

@bot.event
async def on_raw_reaction_add(payload: discord.RawReactionActionEvent):
  if (
    payload.emoji.name in [emoji.emojize(f":{r}:") for r in get_data(payload.guild_id, "normal")] \
    or payload.emoji.id in get_data(payload.guild_id, "custom")
  ) and payload.user_id not in get_data(payload.guild_id, "allowed"):
    print(f"Reaction detected! {payload.message_id} {payload.user_id} {str(payload.emoji)}")
    chl = await bot.fetch_channel(payload.channel_id)
    msg: discord.PartialMessage = chl.get_partial_message(payload.message_id)
    await msg.clear_reaction(payload.emoji)

@bot.event
async def on_message(msg: discord.Message):
  if msg.author.bot: return
  if msg.author.id in get_data(msg.guild.id, "allowed"):
    await bot.process_commands(msg)
    return
  detected = False
  for e in get_data(msg.guild.id, "normal"):
    if emoji.emojize(f":{e}:") in msg.content:
      print(f"Emoji detected! {msg.id} {emoji.emojize(f":{e}:")}")
      detected = True
      await msg.delete()
      break
  if not detected:
    for e in get_data(msg.guild.id, "custom"):
      if re.match(f"<a?:.+:{e}>", msg.content):
        print(f"Custom emoji detected! {msg.id} {e}")
        await msg.delete()

  await bot.process_commands(msg)

@bot.command(name="recheck")
async def cmsg(ctx: commands.Context, msg_count: int = commands.param(default=50, description="Amount of messages to check in the channel")):
  """
  Re-checks the current channel and removes any disallowed reactions/emojis from current channel
  Server owner only
  """
  if ctx.guild == None:
    await ctx.reply("Not in a server")
    return
  if ctx.guild.owner == ctx.author or ctx.author.id in bot.owners_id: pass
  else:
    await ctx.reply("Not the server owner")
    return
  async with ctx.typing():
    cr = 0
    cmsg = 0
    async for msg in ctx.channel.history(limit=msg_count):
      print(f"Checking message {msg.id}")

      if msg.author.id in get_data(ctx.guild.id, "allowed"): continue

      rl = [r.emoji for r in msg.reactions]
      ridl = [r.emoji.id for r in msg.reactions]
      detected = False

      for e in get_data(ctx.guild.id, "normal"):
        if emoji.emojize(f":{e}:") in msg.content:
          print(f"Emoji detected! {emoji.emojize(f":{e}:")}")
          await msg.delete()
          detected = True
          cmsg += 1
          break

      if not detected:
        for e in get_data(ctx.guild.id, "custom"):
          if re.match(f"<a?:.+:{e}>", msg.content):
            print(f"Custom emoji detected! {e}")
            await msg.delete()
            detected = True
            cmsg += 1
            break

      if not detected:
        for r in get_data(ctx.guild.id, "normal"):
          if (dr := emoji.emojize(f":{r}:")) in rl:
            print(f"Reaction detected! {dr}")
            cr += rl.count(dr)
            await msg.clear_reaction(dr)
        for r in get_data(ctx.guild.id, "custom"):
          if r in ridl:
            print(f"Custom reaction detected! {r}")
            cr += ridl.count(r)
            await msg.clear_reaction(bot.get_emoji(r))

    await ctx.reply(f"Cleared {cr} reactions and deleted {cmsg} messages in this channel")

@bot.command(name="info")
async def info(ctx: commands.Context):
  """
  Bot info
  """
  e = discord.Embed(title="Anti Reactions", color=discord.Color.random())
  e.add_field(name="Latency", value=f"{round(bot.latency*1000, 2)}ms")
  e.add_field(name="Disabled emojis", value=" ".join([f":{e}:" for e in get_data(ctx.guild.id, "normal")]) or "(none)")
  e.add_field(name="Disabled custom emojis", value=" ".join([str(bot.get_emoji(e)) for e in get_data(ctx.guild.id, "custom")]) or "(none)")

  await ctx.reply(embed=e)

@bot.command(aliases=["add_emoji"])
async def add(ctx: commands.Context, em: str = commands.param(description="Emoji to add")):
  """
  Add prohibited emojis
  """
  if ctx.guild == None:
    await ctx.reply("Not in a server")
    return
  if ctx.guild.owner == ctx.author or ctx.author.id in bot.owners_id: pass
  else:
    await ctx.reply("Not the server owner")
    return

  if not guilds.get(str(ctx.guild.id)):
    guilds[str(ctx.guild.id)] = {"normal": [], "custom": [], "allowed": []}

  match = re.search(f"<a?:.+:([0-9]+)>", em)
  if emoji.is_emoji(em):
    emj = emoji.demojize(em).strip(":")
    if emj in get_data(ctx.guild.id, "normal"):
      await ctx.send(f"{ctx.author.mention} Emoji already disallowed: {em}")
      return
    guilds[str(ctx.guild.id)]["normal"].append(emj)
  elif match:
    emj = int(match.group(1))
    if emj in get_data(ctx.guild.id, "custom"):
      await ctx.send(f"{ctx.author.mention} Emoji already disallowed: {em}")
      return
    guilds[str(ctx.guild.id)]["custom"].append(emj)
  else:
    await ctx.reply("Not a valid emoji")
    return

  with open("guilds.json", "w") as f:
    f.write(json.dumps(guilds, indent=2))

  await ctx.reply("Added emoji")

@bot.command(aliases=["remove_emoji", "remove"])
async def rem(ctx: commands.Context, em: str = commands.param(description="Emoji to remove")):
  """
  Remove prohibited emojis
  """
  if ctx.guild == None:
    await ctx.reply("Not in a server")
    return
  if ctx.guild.owner == ctx.author or ctx.author.id in bot.owners_id: pass
  else:
    await ctx.reply("Not the server owner")
    return

  if not guilds.get(str(ctx.guild.id)):
    guilds[str(ctx.guild.id)] = {"normal": [], "custom": [], "allowed": []}

  match = re.search(f"<a?:.+:([0-9]+)>", em)

  if emoji.is_emoji(em):
    emj = emoji.demojize(em).strip(":")
    if emj not in get_data(ctx.guild.id, "normal"):
      await ctx.reply("Not found in list")
      return
    else:
      guilds[str(ctx.guild.id)]["normal"].remove(emj)
  elif match:
    emj = int(match.group(1))
    if emj not in get_data(ctx.guild.id, "custom"):
      await ctx.reply("Not found in list")
      return
    guilds[str(ctx.guild.id)]["custom"].remove(emj)
  else:
    await ctx.reply("Not a valid emoji")
    return

  with open("guilds.json", "w") as f:
    f.write(json.dumps(guilds, indent=2))

  await ctx.send(f"{ctx.author.mention} Removed emoji: {em}")

@bot.command(aliases=["add_allowed"])
async def adda(ctx: commands.Context, member: discord.Member = commands.param(description="User to allow")):
  """
  Add users allowed to use disabled emojis
  """
  if ctx.guild == None:
    await ctx.reply("Not in a server")
    return
  if ctx.guild.owner == ctx.author or ctx.author.id in bot.owners_id: pass
  else:
    await ctx.reply("Not the server owner")
    return

  if not guilds.get(str(ctx.guild.id)):
    guilds[str(ctx.guild.id)] = {"normal": [], "custom": [], "allowed": []}

  if member.id in get_data(ctx.guild.id, "allowed"):
    await ctx.reply("User already allowed")
    return

  guilds[str(ctx.guild.id)]["allowed"].append(member.id)

  with open("guilds.json", "w") as f:
    f.write(json.dumps(guilds, indent=2))

  await ctx.reply("Added user")

@bot.command(aliases=["remove_allowed", "rem_allowed", "removea"])
async def rema(ctx: commands.Context, member: discord.Member = commands.param(description="User to disallow")):
  """
  Remove users allowed to use disabled emojis
  """
  if ctx.guild == None:
    await ctx.reply("Not in a server")
    return
  if ctx.guild.owner == ctx.author or ctx.author.id in bot.owners_id: pass
  else:
    await ctx.reply("Not the server owner")
    return

  if not guilds.get(str(ctx.guild.id)):
    guilds[str(ctx.guild.id)] = {"normal": [], "custom": [], "allowed": []}

  if member.id not in get_data(ctx.guild.id, "allowed"):
    await ctx.reply("User already disallowed")
    return

  guilds[str(ctx.guild.id)]["allowed"].remove(member.id)

  with open("guilds.json", "w") as f:
    f.write(json.dumps(guilds, indent=2))

  await ctx.reply("Removed user")

bot.run(os.getenv("TOKEN"))
