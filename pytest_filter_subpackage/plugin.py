# Licensed under a 3-clause BSD style license - see LICENSE.rst

"""
This plugin provides support for specifying the -P option to test both
code and docs for a specific sub-package.
"""

import os

import pytest
from packaging.version import Version

_pytest_version = Version(pytest.__version__)
PYTEST_GE_8_0 = any([_pytest_version.is_devrelease,
                     _pytest_version.is_prerelease,
                     _pytest_version >= Version('8.0')])


def pytest_addoption(parser):

    parser.addoption("--package", "-P", action="store",
                     help="The name of a specific package to test, e.g. "
                          "'io.fits' or 'utils'. Accepts comma separated "
                          "string to specify multiple packages.")
    parser.addoption("--exclude-package", action="store",
                     help="Comma separated sub-packages to skip, including their children.")


def _matches(path, packages):
    for package in packages.split(','):
        parts = package.strip().split('.')
        if path[:len(parts)] == parts:
            return True
    return False


def _ignore_collect(path, config):
    selected = config.getvalue('package')
    excluded = config.getvalue('exclude_package')
    if selected is None and excluded is None:
        return None
    if os.path.isdir(path):
        return None

    # Otherwise ignore filename for remainder of checks
    path = os.path.dirname(path)

    # Split path into components
    path = path.split(os.path.sep)

    # Now cycle through and find the top level of the package - this is the
    # last one that contains an ``__init__.py`` or ``index.rst`` file. We need
    # to make sure that at least one of these files was found before escaping.
    found_prev = False
    for i in range(len(path), -1, -1):
        subpath = os.path.sep.join(path[:i])
        found = (os.path.exists(os.path.join(subpath, '__init__.py')) or
                 os.path.exists(os.path.join(subpath, 'index.rst')))
        if found_prev and not found:
            break
        found_prev = found

    subpackage_path = path[i+1:]

    if excluded and _matches(subpackage_path, excluded):
        return True
    if selected is not None and not _matches(subpackage_path, selected):
        return True

    # Let other plugins such as pytest-doctestplus decide whether to collect.
    return None


if PYTEST_GE_8_0:

    @pytest.hookimpl(tryfirst=True)
    def pytest_ignore_collect(collection_path, config):
        return _ignore_collect(str(collection_path), config)

else:

    @pytest.hookimpl(tryfirst=True)
    def pytest_ignore_collect(path, config):
        return _ignore_collect(str(path), config)
