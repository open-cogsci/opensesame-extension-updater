"""This file is part of OpenSesame.

OpenSesame is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

OpenSesame is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with OpenSesame.  If not, see <http://www.gnu.org/licenses/>.
"""
from importlib import metadata

from libopensesame.oslogging import oslogger
from libqtopensesame.extensions import BaseExtension
from libqtopensesame.misc.config import cfg
from libqtopensesame.misc.translate import translation_context
from packaging.version import Version
from pyqt_code_editor.pypi_updater import UpdateController
from qtpy.QtCore import Qt
from qtpy.QtWidgets import QToolButton

_ = translation_context('updater', category='extension')
OPENSESAME_CORE = 'opensesame-core'
MANUAL_UPDATE_TEXT = _('''OpenSesame {latest_series} is available, but cannot be
installed automatically from OpenSesame {current_series}.

Automatic updates are only supported between patch releases in the same
major.minor series. Please visit https://osdoc.cogsci.nl to download
OpenSesame {latest_series} or any later version.
''')
DELAY = 5000


def _is_patch_update(current, latest):
    """Returns whether `latest` is newer but in the same major/minor series.

    Prereleases and postreleases within the same series are therefore also
    considered patch-level updates. The epoch is compared to avoid treating
    versions from different epochs as compatible.
    """
    current = Version(str(current))
    latest = Version(str(latest))
    return (
        latest > current
        and current.epoch == latest.epoch
        and current.release[:2] == latest.release[:2]
    )


def _series(version):
    """Returns the major.minor part of a version for display purposes."""
    return '.'.join(str(part) for part in version.release[:2])


class Updater(BaseExtension):
    """Checks, on startup, whether any packages can be updated through pip.
    If updates are available, a button is added to the toolbar, which opens a
    widget from which the update script can be run in the console.

    The actual update-checking logic is implemented by the
    `pyqt_code_editor.pypi_updater` module, which is shared with Sigmund
    Analyst.
    """

    def __init__(self, main_window, info=None):
        self._widget = None
        self._updates = []
        self._controller = None
        self._update_script = '# No updates available'
        super().__init__(main_window, info)

    def _packages(self):
        """Collects the packages that should be checked for updates from all
        extensions and plugins that define a `packages` attribute.
        """
        pkgs = []
        for pkg in self.unloaded_extension_manager.sub_packages + \
                self.plugin_manager.sub_packages:
            if 'packages' not in pkg.__dict__:
                continue
            if isinstance(pkg.packages, str):
                pkgs.append(pkg.packages)
            elif isinstance(pkg.packages, list):
                pkgs += pkg.packages
        return pkgs

    @BaseExtension.as_thread(DELAY)
    def event_startup(self):
        self._start_update_check()

    def _start_update_check(self):
        pkgs = self._packages()
        if not pkgs:
            oslogger.debug('no packages to check')
            return
        oslogger.debug('update check started')
        self._controller = UpdateController(
            pkgs, prereleases=cfg.updater_prereleases)
        self._controller.updates_found.connect(self._on_updates_found)
        self._controller.check_failed.connect(self._on_check_failed)
        self._controller.start()

    def _on_check_failed(self, msg):
        oslogger.warning(f'update check failed: {msg}')

    def _on_updates_found(self, updates):
        if not updates:
            oslogger.debug('no updates available')
            return
        oslogger.debug(f'{len(updates)} updates available')
        self._updates = updates
        # Only offer patch updates for OpenSesame itself. If a new major or
        # minor series is available, ask the user to update manually instead.
        # The installed version comes from opensesame-core, rather than from
        # a hard-coded maximum version.
        for info in updates:
            # UpdateInfo package names are canonicalized by UpdateChecker.
            if info.pkg != OPENSESAME_CORE:
                continue
            current = Version(metadata.version(OPENSESAME_CORE))
            latest = Version(info.latest)
            if latest <= current or _is_patch_update(current, latest):
                continue
            self._update_script = MANUAL_UPDATE_TEXT.format(
                current_series=_series(current), latest_series=_series(latest))
            break
        else:
            self._update_script = self._controller.update_script(prefix='!')
        self.extension_manager.fire(
            'notify',
            message=_('Some packages can be updated. Click the updater icon in the toolbar to see available updates'),
            always_show=True, timeout=10000)
        self.create_action()

    def create_action(self):
        if self._widget is not None or not self._updates:
            return
        # We create a custom tool button so that we can show text next to the
        # button without changing the toolbar style altogether
        self.action = self.qaction(self.icon(), _('Install updates …'),
                                   self._activate, tooltip=self.tooltip())
        self.tool_button = QToolButton()
        self.tool_button.setDefaultAction(self.action)
        self.tool_button.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        if 'OpensesameIde' not in self.extension_manager:
            self.main_toolbar.addWidget(self.tool_button)
            return
        self.extension_manager['OpensesameIde']._toolbar.addWidget(
            self.tool_button)

    def _show_updates(self):
        if self._widget is None:
            from .update_widget import UpdateWidget
            self._widget = UpdateWidget(self.main_window, self)
        self.tabwidget.add(
            self._widget, 'system-software-update',
            _('Some packages can be updated'), switch=True)
        self._widget.set_script(self._update_script)

    def activate(self):
        self._show_updates()
