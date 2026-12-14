# FamilySearch Sync for Gramps

A [Gramps](https://gramps-project.org/) 6 addon that compares and links the
persons of a family tree with the [FamilySearch](https://www.familysearch.org/)
Family Tree, and imports FamilySearch data and relatives into Gramps without
duplicating anybody. It only reads FamilySearch: nothing is ever written to
the FamilySearch tree.

**Public beta.** Back up your tree and tell us what you find:
[issues](https://github.com/antarias/gramps-familysearch-sync/issues) for bugs and
suggestions, [Discussions](https://github.com/antarias/gramps-familysearch-sync/discussions)
for questions. Not made, endorsed or supported by FamilySearch.

![The FS People view and the FamilySearch gramplet (fictitious sample tree)](docs/images/fs-people-and-gramplet.png)

- Tools: **Compare** tags what differs; **Import Ancestors** and **Import
  Descendants** bring a whole branch, or only link the persons already in
  Gramps.
- Gramplet **FamilySearch**: a person side by side with FamilySearch; search
  and link, copy names, events, dates, places and sources, add relatives,
  review record hints and possible duplicates.
- Views **FS People** and **FS Grouped People**, with an FSID column.

The user guide is [FamilySearchSync/README.md](FamilySearchSync/README.md);
what changed in each version is in
[FamilySearchSync/CHANGELOG.md](FamilySearchSync/CHANGELOG.md).

## Install from Gramps

1. In Gramps open the **Addon Manager** (*Edit → Preferences → Addons*) and add
   a project:
   - Name: `FamilySearch Sync`
   - URL: `https://raw.githubusercontent.com/antarias/gramps-familysearch-sync/main`
2. Check for updates and install **FamilySearch Sync**, then restart Gramps.

Installed before from `antarias/gramps-addons`? Add this project and remove
that one: the addon is the same and keeps all its settings and data.

## Layout

- `FamilySearchSync/`: the addon (code, tests, user guide,
  [ARCHITECTURE.md](FamilySearchSync/ARCHITECTURE.md)).
- `download/FamilySearchSync.addon.tgz` and `listings/addons-en.json`: what
  the Addon Manager downloads, built with `python dev/build_fssync.py`.
- `dev/`: development scripts (packaging, FamilySearch capture, anonymised
  fixtures, reports).
- `make.py`: the Gramps addon tool, for translations.

## History

FamilySearch Sync is a fork of **PersonFS** by Jean Michault, from
[jmichault/gramps-kromprogramoj](https://github.com/jmichault/gramps-kromprogramoj)
(`fontoj/PersonFS`, branch `gramps60`). PersonFS was imported with its history
into [antarias/gramps-addons](https://github.com/antarias/gramps-addons),
rewritten there as FamilySearch Sync, and moved to this repository with the
whole history (PersonFS lives on in it, up to commit `5fb0a07`). Many thanks
to Jean Michault and the PersonFS contributors.

## License

GNU General Public License v3, see [LICENSE](LICENSE).
