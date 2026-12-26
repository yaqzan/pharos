# Pharos

Pharos sends push notifications from your scripts to your phone. Every script on the computer uses the same few lines,
the same credentials and the same rules, so you set up alerts once and each new project gets them by passing its name.
The pushes go through [Pushover](https://pushover.net).

- **Send from Python, PowerShell or the command line.** All three read the same settings and write the same title. The
  PowerShell version doesn't need Python, so it can tell you when Python is broken.
- **Get paged once per problem.** A check that runs every 30 minutes pushes when something breaks, when it changes and
  when it's fixed. In between it stays quiet.
- **Get through a network outage.** With `hold`, a push that couldn't go out waits up to 12 hours and arrives marked with
  how late it is.
- **Mute one project** without touching its code. Health alerts can't be muted.
- **Alerting never breaks the script.** `send` doesn't raise. It returns a status that says what happened.

You need a Pushover account and its phone app (free trial, then a one-time purchase), and Python 3.11, PowerShell or
both. There is nothing else to install: the Python side uses the standard library only.

## Install

**Have an agent do it.** Give this to Claude Code, or any coding agent that can run commands on your computer:

```text
Install Pharos from https://github.com/yaqzan/pharos on this computer. Clone it, then follow
INSTALL.md from the top. Run the check at the end of each step, and stop to ask me where it says to.
```

**Or do it yourself.** This works before you have an account, and sends nothing:

```powershell
git clone https://github.com/yaqzan/pharos
cd pharos
py -3.11 -m pharos --source backup --title "Hello" --message "it works" --dry-run
```

It prints the push it would send. To send it for real, copy `config.example.json` to `config.json` and put in your
Pushover user key and an app token. [INSTALL.md](INSTALL.md) has the steps, and how to make `import pharos` work from
any folder.

## Sending

`source` is the name of your project. It decides which mutes apply and which icon the push wears.

**Python:**

```python
import pharos

status, response = pharos.send("❌ Backup failed", "Disk full · last good one yesterday", source="backup", priority=1)
```

**PowerShell** (5.1 or 7):

```powershell
Import-Module C:\path\to\pharos\Pharos.psm1
$r = Send-Pharos -Source backup -Title 'Backup failed' -Message 'Disk full' -Priority 1
```

**Command line**, for scheduled tasks, batch files and hooks:

```powershell
py -3.11 -m pharos --source backup --title "Backup failed" --message-file C:\temp\body.txt
powershell -NoProfile -ExecutionPolicy Bypass -File C:\path\to\pharos\pharos.ps1 -Source backup -Title 'Backup failed' -Message 'Disk full'
```

Use a message file for anything with quotes or more than one line. Add `--dry-run` (or `-DryRun`, or `dry_run=True`) to
see a push without sending it. All parameters and priorities are in [docs/reference.md](docs/reference.md#sending).

## Writing a push

A push is read on a phone, and dealt with later at a computer. It looks like this:

```text
🛠 ❌ Backup failed
   Disk full · last good one yesterday
```

1. **Headline says what happened, in a few words.** `Update failed`, `Web server down`.
   Don't name the project; the content makes it obvious.
2. **One short body line.** The key fact and maybe a reason, joined with ` · `.
   Full detail goes in the project's own log, not the push.
3. **Times are relative.** Use `pharos.ago(ts)` / `Format-PharosAgo` ("25m ago",
   "yesterday", "Dec 26") and `pharos.span(secs)` / `Format-PharosSpan`
   ("2h 15m", "3 days"). Never a raw timestamp.
4. **No instructions or commands.** No "run X", no script names, no flags. The
   push flags a problem; fixing it happens at the computer.
5. **Event markers** go after the channel glyph: ❌ broken/failed, ⚠ degraded or
   skipped, ✅ recovered/done. Domain markers (🟢 🔻 💰 🛑) are the caller's own.
6. **Recoveries get a push too**, saying how long it was broken ("Down for 2h 15m").

The first glyph is the channel's. Pharos adds it, so never type it yourself. It also removes a leading
`"<source>: "` from the title.

## Channels

A channel is a kind of push, with its own glyph. They are listed in [`policy.json`](policy.json):

| channel | glyph | can be muted | for |
|---|---|---|---|
| `ops` | 🛠 | no | health checks, failures and recoveries. The default. |
| `digest` | 📋 | yes | scheduled summaries |
| `signal`, `trade` | 📈 💼 | yes | mine: alerts from a stock-trading project |

Pick one with `channel="digest"`. An unknown name falls back to the default. Adding a channel is one entry in
`policy.json`.

## Mutes

A mute silences one project's channels, for as long as you say. Yours go in `policy.local.json`, a file you make next to
`policy.json`:

```json
{
  "mutes": [
    { "source": "shop", "channels": ["digest"], "until": "2027-02-01", "override_env": "SHOP_PUSH", "reason": "on holiday" }
  ]
}
```

Pushes start again on the `until` date. `null` means until you remove the entry. [More on mutes](docs/reference.md#mutes).

## Incidents: one push per problem

For a check that runs on a timer, use `incident` instead of `send`. Give it everything that is wrong right now:

```python
pharos.incident("nightly", {"backup age": "last good backup 13 days ago"}, source="backup", noun="health check")
```

| what changed since the last run | push |
|---|---|
| a problem appeared, or a new one joined | ⚠ high priority |
| one of several was fixed | quiet update |
| nothing | none, then one reminder after 12 hours |
| everything is fixed | ✅ quiet, with how long it was failing |

Call it on every run, with `{}` when all is well, or it can't tell you about the recovery. Python only.

## Held pushes

With `hold=True` (`-Hold` on `Send-Pharos`, `--hold` on the Python command line), a push that fails because of the
network waits on disk. It goes out with the next push from any script, with its original time and a line like
`Held 2h 15m`. After 12 hours it's dropped. Don't use it in a script that retries by itself, or the push arrives twice.

If your scripts rarely push, run `py -3.11 -m pharos --flush` on a timer to deliver what is waiting.

## What `send` returns

`send` returns `(status, response)` and never raises:

| status | meaning |
|---|---|
| `sent` | Pushover accepted it |
| `muted` | a mute stopped it on purpose |
| `dry_run` | nothing was sent; the response shows the push |
| `disabled` | no credentials, so nothing was sent |
| `failed` | it didn't go out; the response says why |

A script can rely on `sent`. To mark an alert as done, use `pharos.delivered(status)`, which is true for `sent` and
`muted`. Otherwise a script that retries sends everything a mute stopped, all at once, on the day the mute ends.

On the command line, exit code 0 is sent, muted or dry run, 1 is failed and 2 is no credentials.

## Your data

| what | where it is |
|---|---|
| Pushover keys | `config.json`, or the variables `PHAROS_PUSHOVER_USER_KEY` and `PHAROS_PUSHOVER_APP_TOKEN` |
| Every push that was tried | `logs/pushes.jsonl`. `py -3.11 -m pharos --recent 20` prints the last 20. |
| Open incidents and held pushes | `state/` |
| Your mutes | `policy.local.json` |
| Channels | `policy.json` |

All but the last are gitignored. `policy.json` is tracked, so your changes to it show up in git.

## Layout

```text
pharos/             the Python package and its command line
Pharos.psm1         the PowerShell module
pharos.ps1          the PowerShell command line
policy.json         channels, shared by both languages; your own rules go in policy.local.json
config.example.json copy to config.json for your keys
install.ps1         makes `import pharos` work from any folder (dry run without -Apply)
docs/reference.md   parameters, environment variables, icons
icons/              icons for my own projects, and the scripts that draw them
tests/              py -3.11 -m pytest tests (needs pytest, sends nothing)
```

I build this with coding agents. [AGENTS.md](AGENTS.md) is where they start. The name is from the Pharos of Alexandria,
the lighthouse.

## License

MIT
