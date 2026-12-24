# Updater extension for OpenSesame/ Rapunzel

Copyright 2023-2026 Sebastiaan Mathôt (@smathot)


## About

An extension that automatically checks for updates to extensions and plugins for OpenSesame and Rapunzel.

The extension first collects all packages that need to be checked by inspecting all implicit namespace packages within `opensesame_extensions` and `opensesame_plugins`, which can define a `packages` list in `__init__.py` (see also `opensesame_extensions\updater\__init__.py`).

Next, the current version of each of these packages is checked through `importlib.metadata`, and the latest available version is checked through the PyPI JSON API. If updates are available, an update script is generated that installs the updates through `pip`, using the Python interpreter of OpenSesame itself. The actual update-checking logic is implemented by the `pyqt_code_editor.pypi_updater` module of the `pyqt_code_editor` package, which is shared with Sigmund Analyst.

Updates to `opensesame-core` are only installed automatically when the major and minor versions remain unchanged. If a new major or minor series is available, the updater instead shows instructions for downloading it manually.


## License

This code is distributed under the terms of the GNU General Public License 3. The full license should be included in the file COPYING, or can be obtained from:

- <http://www.gnu.org/licenses/gpl.txt>
