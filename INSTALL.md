# Installing Pharos

Written so that a coding agent can follow it from top to bottom, and a person can too. Each step ends with a check. Don't
go on until it passes.

**If you are an agent, first:**

- Work in the folder you cloned, and pick a place where it can stay: other scripts will point at it.
- The user's keys go in `config.json`, which is gitignored. Don't put them in any other file, and don't print them.
  `--check` shows only the last four characters.
- `AGENTS.md` is for changing the code, and describes the author's own computer.
- **Ask user** marks a step that needs their account, their choice or their phone. Do the rest without asking.
- Only step 5 sends a push. Until then, use `--dry-run` or `--check`.

Steps 1 to 5 give a working push. The rest are optional.

## 1. Check what's there

| need | check | if it's missing |
|---|---|---|
| Git | `git --version` | https://git-scm.com/downloads |
| Python 3.11 | `py -3.11 --version` | https://www.python.org/downloads/. 3.13 works too, see step 4. |
| PowerShell 5.1 or 7 | comes with Windows | Only for the PowerShell module and the installer |
| A Pushover account, and its app on the phone | **Ask user** | https://pushover.net. Free trial, then a one-time purchase. |

I run it on Windows. The Python side is standard library only, so it should work on macOS and Linux too: write `python3`
where this says `py -3.11`, and skip the installer in step 4. The PowerShell module needs no Python at all.

## 2. Get it, and try it without an account

```powershell
git clone https://github.com/yaqzan/pharos
cd pharos
py -3.11 -m pharos --source backup --title "Hello" --message "it works" --dry-run
powershell -NoProfile -ExecutionPolicy Bypass -File pharos.ps1 -Source backup -Title Hello -Message 'it works' -DryRun
```

**Check:** both lines start with `[dry_run]` and have `"title"` with `Hello` in it. An old console may show the glyph
before it as `?`, which is only the console.

## 3. Add the Pushover keys

```powershell
Copy-Item config.example.json config.json
```

**Ask user** to:

1. Sign in at https://pushover.net and copy the **user key** at the top of the page.
2. Create an application at https://pushover.net/apps/build, with any name, and copy its **API token**. This is the
   default app, used for every project that has none of its own.
3. Open `config.json` and paste both in, as `user_key` and `app_token`. Replace the `apps` part with `"apps": {}`.

**Check:**

```powershell
py -3.11 -m pharos --check
```

It says `"enabled": true`, and `user_key` and `app_token` end in the last four characters of the user's own keys. Compare
them: the example text also counts as `enabled`, and shows as `...ard)` and `...this`.

## 4. Make `import pharos` work from any folder

The first command only shows what it would do: write one small file, `pharos.pth`, into Python 3.11's `site-packages`
folder. The second one does it. **Ask user** before the second, because that file is outside this folder.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File install.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File install.ps1 -Apply
```

**Check:** it ends with `Both bindings resolve credentials.`, and this prints a path in the folder you cloned:

```powershell
Push-Location $HOME; py -3.11 -c "import pharos; print(pharos.__file__)"; Pop-Location
```

For another Python, or one that isn't covered:

- **Another version**, such as 3.13: add `-PythonRoot (py -3.13 -c "import sys; print(sys.base_prefix)")` to both commands.
- **A virtual environment** doesn't see that file. Give it one of its own:

  ```powershell
  Set-Content <venv>\Lib\site-packages\pharos.pth 'C:\path\to\pharos' -Encoding ASCII
  ```
- **macOS and Linux:** add the folder to `PYTHONPATH`, for example in the shell profile:
  `export PYTHONPATH="/path/to/pharos:$PYTHONPATH"`

PowerShell scripts need no installing. They load the module by its path: `Import-Module C:\path\to\pharos\Pharos.psm1`.

## 5. Send one

**Ask user** to have their phone at hand, then:

```powershell
py -3.11 -m pharos --source test --title "Hello" --message "it works"
```

**Check:** it prints `[sent]`, and the user sees the push. `[failed] HTTPError: 400` means Pushover didn't accept a key:
go back to step 3. `[disabled]` means `config.json` wasn't found or is empty.

## 6. Optional: use it in the user's scripts

**Ask user** which scripts should send pushes, and about what. Then read [Writing a push](README.md#writing-a-push) and
follow it for every title and message. For a check that runs on a timer, use
[`incident`](README.md#incidents-one-push-per-problem).

**Check:** run each new call once with `dry_run=True` (`-DryRun`, `--dry-run`) and show the user the title and message.

## 7. Optional: channels and mutes

`policy.json` has the channels and mutes. The `signal` and `trade` channels and the mute for `trader` are from my own
setup, and do nothing unless a script uses those names. To keep changes out of git's way when updating, copy the file
somewhere else and point Pharos at it:

```powershell
[Environment]::SetEnvironmentVariable('PHAROS_POLICY', 'C:\path\to\my-policy.json', 'User')
```

**Check:** in a new terminal, `py -3.11 -m pharos --check` shows that path as `policy_file`, and the right channels and
`active_mutes`.

## 8. Optional: an icon for each project

Pushover shows one icon per app. **Ask user** to create an app with an icon for each project that should have one. The
token goes in `config.json` under `apps`: see [the reference](docs/reference.md#an-icon-for-each-project).

**Check:** `py -3.11 -m pharos --check` lists the project under `project_apps`.

## Updating

```powershell
git pull
```

Nothing to rebuild. Scripts that are already running keep the old version until they restart. If you edited `policy.json`
in the folder, git may ask you to commit or stash that first.

## Removing it

1. Delete `pharos.pth` from every `site-packages` folder you added it to. For Python 3.11, this shows which one:
   `py -3.11 -c "import sys; print(sys.base_prefix)"`, then `Lib\site-packages\pharos.pth`.
2. Remove the `PHAROS_` environment variables, if you set any.
3. Delete the folder. It holds the keys, the log of past pushes and any held ones. Scripts that still use Pharos will fail
   at the import.
4. The applications on pushover.net stay until the user deletes them there.
