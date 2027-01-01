# How ZenTune changes a profile, and how it undoes it

## How Zen reads prefs

Zen is built on Firefox, so it reads prefs the way Gecko's `modules/libpref/Preferences.cpp`
does. Every time it starts:

1. Defaults load first: Firefox's, then Zen's own (from `browser/app/profile/zen.js` and Zen's
   static prefs).
2. **prefs.js** is read: Zen's own record of every pref that differs from its default.
3. **user.js** is read last, so its values win.

While Zen runs it rewrites prefs.js about half a second after any pref changes, and again on
exit, from what it has in memory. Three things follow:

- **prefs.js can only be edited while Zen is closed.** Otherwise Zen overwrites the edit when
  it exits.
- **Deleting a line from user.js does not undo it.** The value has already been saved into
  prefs.js and stays there until something resets it. This is the trap in "just paste this
  user.js": removing it later leaves every value behind.
- **A value equal to the default is never written to prefs.js,** and a value whose type
  differs from the default's type (for example `"3"` instead of `3`) is ignored. Prefs that
  Zen locks (such as its telemetry prefs) cannot be changed from user.js at all.

## What `zentune apply` does

1. **Checks that Zen is not using the profile.** On Windows it tries to open `parent.lock`,
   which a running Zen holds with no sharing. On Linux and macOS it tests the POSIX lock on
   `.parentlock` and the `lock` symlink's PID. If Zen is running, it stops.
2. **Builds a plan** from your user.js, prefs.js and the Zen defaults snapshot, and shows it.
   A pref you already set yourself, in user.js or in Settings/about:config, is a *conflict*.
   ZenTune keeps your value and tells you, unless you pass `--override`. Locked prefs,
   prefs for another OS and wrong-type values are skipped.
3. **Backs up** user.js, prefs.js and its own state into
   `<profile>/zentune/backups/<UTC time>-apply-<preset>/`.
4. **Writes one marked block** at the end of user.js, between
   `// ==== ZenTune managed block: begin ====` and `... end ====`. Everything else in user.js,
   including a Betterfox or arkenfox file, is left byte-for-byte as it was. If there was no
   user.js, ZenTune creates one and remembers that it did.
5. **Records in `<profile>/zentune/state.json`** what prefs.js held for each pref beforehand:
   a value, or "no entry". This is saved before the block is written, so that restore works even
   if applying was cut off halfway.

Zen picks the values up the next time it starts.

Applying a different preset first rolls prefs.js back to how it was before ZenTune, then
writes the new block. Prefs that only the old preset set do not linger.

## What `zentune restore` does

1. Checks that Zen is closed, and backs up the current files (so a restore can itself be
   undone).
2. Removes ZenTune's block from user.js. It deletes user.js only if ZenTune created it and
   nothing else is in it.
3. For each pref ZenTune set, puts prefs.js back exactly as `state.json` recorded it: it
   deletes the entry if there was none, or sets the old value again.
4. **Leaves alone any pref whose prefs.js value no longer matches what ZenTune set.** That
   means something else changed it (you, an extension, a Zen update), and that change is
   kept. Restore lists these.

`zentune restore --backup latest` (or a name from `zentune backups`) is the blunt option. It
copies user.js and prefs.js from a backup back over the current files, verbatim, and loses
any setting changed since. `latest` is the backup the last apply made. Restoring makes one too,
of the files it replaces, and to go back to that you give its name.

If the block in user.js has lost its first or last line, ZenTune can't tell its lines from yours.
It then changes nothing and says which line is missing. Applying
also stops when the block is there but the record of step 5 isn't, and asks you to restore first.

## Uninstalling ZenTune

1. Run `zentune restore` for every profile you applied it to (`zentune profiles` shows which).
2. Uninstall the package: `pipx uninstall zentune`, or `pip uninstall zentune`.
3. If you want, delete the `zentune` folder inside each profile. It only holds backups and
   state, and Zen ignores it.

ZenTune installs nothing else: no background process, no service, no scheduled task and no
registry entries. It needs no administrator rights.

## The Zen defaults snapshot

`src/zentune/data/zen-defaults.json.gz` holds the default value, and whether it is locked,
for each of the 6,144 prefs of Zen 1.24.1b on Windows. It was read from the running browser
with `Services.prefs.getDefaultBranch("")`, which includes Firefox's compiled-in static prefs.

`zentune audit` uses it to say which lines in your user.js:
- do nothing (same as the default, or locked),
- are the wrong type,
- or name a pref this build doesn't define. Usually that pref is obsolete or misspelled, but
  a few prefs are only ever user values.

When your Zen version or OS differs from the snapshot, apply writes a preset value even if
the snapshot says it is already the default, to be safe. Refresh the snapshot for a new
Zen release with `zentune bench defaults -o src/zentune/data/zen-defaults.json.gz`.
