# Failed approaches (don't repeat)

- Running `perl -pi` over a zsh variable holding a newline-separated file list: zsh does not word-split unquoted variables, so the whole list became one filename. Use `tr '\n' '\0' | xargs -0`.
- Monkeypatching `shutil.copytree` with a 2-argument wrapper: the real implementation recurses through the patched global with 7 positional args.
- Considered opening the VideoBot database read-only (`?mode=ro`) to copy it with the SQLite backup API: rejected, because a read-only open of a WAL database can still create `-shm`/`-wal` files in the source folder. File copy + hash compare + integrity check on the copy never touches the source.
- Considered migrating preferences by copying the `.plist` file: rejected; cfprefsd caches domains, so `defaults export/import` is the safe path.
