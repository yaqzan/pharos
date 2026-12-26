# Pharos reference

The short version of everything here is in the [README](../README.md).

- [Sending](#sending)
- [Titles](#titles)
- [Channels](#channels)
- [Mutes](#mutes)
- [Incidents](#incidents)
- [Held pushes](#held-pushes)
- [Log of pushes](#log-of-pushes)
- [Settings and environment variables](#settings-and-environment-variables)
- [An icon for each project](#an-icon-for-each-project)

## Sending

| Python `send()` | `python -m pharos` | `Send-Pharos` and `pharos.ps1` | what it does |
|---|---|---|---|
| `title` | `--title` | `-Title` | The headline. Required. |
| `message` | `--message`, `--message-file` | `-Message`, `-MessageFile` (`pharos.ps1` only) | The body. Pushover refuses an empty one. |
| `source` | `--source` | `-Source` | Your project's name, for mutes, the log and the icon. |
| `channel` | `--channel` | `-Channel` | A name from `policy.json`. Default: `default_channel` there, `ops`. |
| `priority` | `--priority` | `-Priority` | -2 to 2, see below. Default 0. |
| `url`, `url_title` | `--url`, `--url-title` | `-Url`, `-UrlTitle` | A link under the message. |
| `html` | `--html` | `-Html` | Pushover's few HTML tags in the message. |
| `sound` | `--sound` | `-Sound` | A Pushover sound name. |
| `retry`, `expire` | | `-Retry`, `-Expire` (`Send-Pharos` only) | Seconds, for priority 2. |
| `timeout` | | `-TimeoutSec` (`Send-Pharos` only) | Seconds to wait for Pushover. Default 15. |
| `dry_run` | `--dry-run` | `-DryRun` | Show the push, send nothing. |
| `hold` | `--hold` | `-Hold` (`Send-Pharos` only) | Keep it through a network outage. |

In Python, everything after `title` and `message` is a keyword argument.

| priority | what the phone does |
|---|---|
| `-2` | no notification at all, only in the app |
| `-1` | shows quietly |
| `0` | normal |
| `1` | gets through quiet hours |
| `2` | repeats until you acknowledge it: every 60 seconds for an hour, unless you set `retry` and `expire` |

Message files are read as UTF-8. Both command lines exit with 0 for sent, muted or dry run, 1 for failed and 2 for no
credentials.

`Send-Pharos` returns an object with `Status` and `Response`.

Other commands: `--check` (`-Check`) prints the settings with the keys hidden, `--recent N` the last N pushes, and
`--flush` delivers held pushes. The last two are only in the Python command line. In PowerShell, `Invoke-PharosFlush` does
the flush.

## Titles

Every title is `<channel glyph> <your title>`. Pharos adds the glyph from `policy.json`, and a title that already has one
doesn't get a second. If the title starts with `<source>:`, that label is removed.

```text
🛠 ❌ Web server down
   Last online 25m ago
📋 Monday's summary
   3 new, 1 leaving on Friday
```

`pharos.ago(when)` takes a datetime or an ISO string and gives "just now", "25m ago", "3h ago", "yesterday", "4 days ago",
then a date. `pharos.span(seconds)` gives "40s", "25m", "2h 15m" or "3 days". In PowerShell they are
`Format-PharosAgo` and `Format-PharosSpan`.

## Channels

```json
"digest": { "glyph": "📋", "mutable": true, "about": "scheduled summaries" }
```

`mutable: false` means no mute can silence it. Keep one channel like that for failures, and make it the
`default_channel`. If `policy.json` is missing or broken, pushes still go out, on `ops`.

The tests check that Python and PowerShell agree, using the channels that come with the repo. If you remove those,
`tests/test_pharos.py` needs the same change.

## Mutes

Put them in `policy.local.json`, next to `policy.json`. It's gitignored, and both languages read it on every push. Its
`mutes` are added to the ones in `policy.json`. Any other key in it replaces the one in `policy.json`, so to change the
channels there, copy the whole `channels` block.

| key | meaning |
|---|---|
| `source` | The project to mute. `""`, or no `source` at all, mutes the channels for every project. |
| `channels` | The channels to silence. One that isn't `mutable` keeps sending. |
| `until` | `YYYY-MM-DD`: pushes start again on that day. `null`: until you remove the entry. |
| `override_env` | An environment variable that lifts the mute when it is set to `1`. |
| `reason` | Shown in the response and the log. |

A muted push returns `muted` and is written to the log. `--check` lists the active mutes. If it says that the local file
is `empty or broken, ignored`, none of the mutes in it apply.

## Incidents

```python
pharos.incident(key, problems, source=None, noun="check", channel="ops", remind_hours=12)
```

- `key` names the check, so one project can have several.
- `problems` maps the name of each failing thing to a short detail. Details are cut at 60 characters.
- `noun` is what the titles count: "⚠ 2 health checks failing".

It returns the result of the push, or `None` when it stayed quiet. If the push fails, nothing is remembered, so the next
run tries again.

| what changed | title | priority |
|---|---|---|
| a problem appeared | ⚠ 2 health checks failing | 1 |
| one of several was fixed | ⚠ 1 health check failing, with "✅ backup age fixed" below | -1 |
| nothing for 12 hours | ⚠ 1 health check still failing | 0 |
| everything is fixed | ✅ All health checks passing, "Failing for 2h 30m" below | -1 |

What it remembers is one small file per project and key in `state/`.

## Held pushes

A push sent with `hold` that fails at the network level (no DNS, refused, a timeout, an error 5xx from Pushover) goes into
`state/outbox.jsonl`. Its status is still `failed`, and the response starts with `held for retry`.

- Every later send, from Python or PowerShell, first delivers what is waiting. So do `pharos.flush()`,
  `Invoke-PharosFlush` and `--flush`.
- It arrives with its original time and one extra line, like `Held 2h 15m`.
- An error 4xx is never held. Pushover rejected the message itself, and it would fail again.
- After 12 hours it's dropped, and logged as `expired`.

## Log of pushes

Every real attempt from either language is one line in `logs/pushes.jsonl`: time, language, source, channel, priority,
status, title, message and the reason if it wasn't sent. Dry runs aren't logged. At 5 MB the file is renamed to
`pushes.jsonl.1`, replacing the older one, and a new one starts.

## Settings and environment variables

Credentials come from the environment if they are set there, and otherwise from `config.json`. A project's own token under
`apps` wins over both default tokens.

| variable | what it replaces |
|---|---|
| `PHAROS_PUSHOVER_USER_KEY` | `user_key` in `config.json` |
| `PHAROS_PUSHOVER_APP_TOKEN` | `app_token` in `config.json` |
| `PHAROS_CONFIG` | the path of `config.json` |
| `PHAROS_POLICY` | the path of `policy.json`. `policy.local.json` is then read from the same folder. |
| `PHAROS_LOG` | the path of `logs/pushes.jsonl` |
| `PHAROS_STATE_DIR` | the `state/` folder |
| `PHAROS_ENDPOINT` | Pushover's address, for testing against a server of your own |

There is no variable for a dry run. To test a script that pushes, set `PHAROS_CONFIG` to a file that doesn't exist: every
send then returns `disabled` (or `muted`), unless the keys are set in the environment.

## An icon for each project

Pushover shows one icon per app, so a project gets its own icon by having its own Pushover app:

1. Create an application at https://pushover.net/apps/build and upload an icon. Pushover shows it at 128 by 128 pixels.
2. Add its token to `config.json`, under the name you pass as `source`:

   ```json
   { "pushover": { "user_key": "...", "app_token": "<your default app>", "apps": { "backup": "<the new app>" } } }
   ```

A source without an app of its own uses the default one. Pass the project a push is about as `source`, even if another
script noticed the problem, and it wears the right icon.

The files in `icons/` are for my own projects. `icons/build_icons.py` reads the icons from my folders, so it won't run
elsewhere without changing the list at the top.
