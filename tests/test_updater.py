"""Tests for the OpenSesame-specific update policy."""

from types import SimpleNamespace

import pytest
from packaging.version import Version
from pyqt_code_editor.pypi_updater import UpdateInfo

import opensesame_extensions.updater.updater.updater as updater_module

UPDATE_SCRIPT = '!python -m pip install updates'


class DummyController:

    def __init__(self):
        self.calls = []

    def update_script(self, prefix='!'):
        self.calls.append(prefix)
        return UPDATE_SCRIPT


def check_updates(monkeypatch, installed, updates):
    """Runs the update callback without constructing the GUI extension."""
    requested_packages = []

    def installed_version(pkg):
        requested_packages.append(pkg)
        return installed

    monkeypatch.setattr(
        updater_module.metadata, 'version', installed_version)
    monkeypatch.setattr(
        updater_module, 'oslogger',
        SimpleNamespace(debug=lambda msg: None, warning=lambda msg: None))
    updater = object.__new__(updater_module.Updater)
    updater._updates = []
    updater._update_script = '# No updates available'
    updater._controller = DummyController()
    updater.main_window = SimpleNamespace(
        extension_manager=SimpleNamespace(fire=lambda *args, **kwargs: None))
    monkeypatch.setattr(updater, 'create_action', lambda: None)
    updater._on_updates_found(updates)
    return updater, requested_packages


@pytest.mark.parametrize(('current', 'latest'), [
    ('4.1.0', '4.1.1'),
    ('4.1.0', '4.1.99'),
    ('5.0.0a1', '5.0.0'),
    ('5.0.0', '5.0.1a1'),
])
def test_patch_updates_use_update_script(monkeypatch, current, latest):
    updater, requested = check_updates(
        monkeypatch, current,
        [UpdateInfo('opensesame-core', current, latest)])

    assert updater._update_script == UPDATE_SCRIPT
    assert updater._controller.calls == ['!']
    assert requested == ['opensesame-core']


@pytest.mark.parametrize(('current', 'latest', 'latest_series'), [
    ('4.1.0', '4.2.0', '4.2'),
    ('4.1.99', '5.0.0', '5.0'),
    ('5.0.0', '5.1.0', '5.1'),
    ('5.0.0', '6.0.0', '6.0'),
])
def test_new_series_requires_manual_update(
        monkeypatch, current, latest, latest_series):
    updater, requested = check_updates(
        monkeypatch, current,
        [UpdateInfo('opensesame-core', current, latest)])

    assert f'OpenSesame {latest_series} is available' in \
        updater._update_script
    current_series = updater_module._series(Version(current))
    assert f'from OpenSesame {current_series}' in updater._update_script
    assert UPDATE_SCRIPT not in updater._update_script
    assert updater._controller.calls == []
    assert requested == ['opensesame-core']


def test_installed_core_version_is_authoritative(monkeypatch):
    # The current version in UpdateInfo must not replace the version obtained
    # from the installed opensesame-core distribution.
    updater, _ = check_updates(
        monkeypatch, '4.1.0',
        [UpdateInfo('opensesame-core', '3.0.0', '4.2.0')])

    assert 'from OpenSesame 4.1' in updater._update_script
    assert updater._controller.calls == []


def test_non_newer_core_version_does_not_require_manual_update(monkeypatch):
    updater, _ = check_updates(
        monkeypatch, '5.0.0',
        [UpdateInfo('opensesame-core', '4.1.0', '4.1.1')])

    assert updater._update_script == UPDATE_SCRIPT
    assert updater._controller.calls == ['!']


def test_other_packages_are_not_restricted(monkeypatch):
    updater, requested = check_updates(
        monkeypatch, '4.1.0',
        [UpdateInfo('some-extension', '1.0.0', '2.0.0')])

    assert updater._update_script == UPDATE_SCRIPT
    assert requested == []


def test_patch_update_comparison():
    assert updater_module._is_patch_update(
        Version('4.1.0'), Version('4.1.1'))
    assert not updater_module._is_patch_update(
        Version('4.1.0'), Version('4.2.0'))
    assert not updater_module._is_patch_update(
        Version('4.1.0'), Version('5.0.0'))
    assert not updater_module._is_patch_update(
        Version('4.1.1'), Version('4.1.0'))
    assert not updater_module._is_patch_update(
        Version('4.1.0'), Version('1!4.1.1'))
