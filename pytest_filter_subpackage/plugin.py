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


def pytest_configure(config):
    if config.getvalue('package') is not None:
        config._filter_subpackage_matched = set()


def _parse_selected(config):
    return [pkg.strip() for pkg in config.getvalue('package').strip().split(',') if pkg.strip()]


def _should_ignore(path_str, config):
    # Split path into components
    path = path_str.split(os.path.sep)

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

    subpackage_path = path[i + 1:]

    # Find selected sub-packages
    selected = _parse_selected(config)

    # Check every selected target so overlapping specs like -P c,c.d all get recorded
    matched = False
    for subpackage_target in selected:
        for i, target in enumerate(subpackage_target.split('.')):
            if i >= len(subpackage_path) or target != subpackage_path[i]:
                break
        else:
            config._filter_subpackage_matched.add(subpackage_target)
            matched = True

    return None if matched else True


def pytest_collection_finish(session):
    config = session.config
    if config.getvalue('package') is None:
        return
    selected = _parse_selected(config)
    if not selected:
        raise pytest.UsageError("Option -P/--package requires at least one sub-package name")
    matched = getattr(config, '_filter_subpackage_matched', set())
    missing = [pkg for pkg in selected if pkg not in matched]
    if missing:
        raise pytest.UsageError(
            f"Sub-package(s) specified with -P/--package not found: {', '.join(missing)}"
        )


if PYTEST_GE_8_0:

    @pytest.hookimpl(tryfirst=True)
    def pytest_ignore_collect(collection_path, config):

        # NOTE: it is important that when we don't want to skip a file we return
        # None and not False - if we return False pytest will not call any other
        # pytest_ignore_collect function in other plugins, e.g. pytest-doctestplus.

        # If the --package/-P option wasn't specified, don't do anything
        if config.getvalue('package') is None:
            return None

        # If the path is a directory, never skip - just do the filtering on a file
        # by file basis.
        if collection_path.is_dir():
            return None

        return _should_ignore(str(collection_path.parent), config)

else:

    @pytest.hookimpl(tryfirst=True)
    def pytest_ignore_collect(path, config):

        # NOTE: it is important that when we don't want to skip a file we return
        # None and not False - if we return False pytest will not call any other
        # pytest_ignore_collect function in other plugins, e.g. pytest-doctestplus.

        # If the --package/-P option wasn't specified, don't do anything
        if config.getvalue('package') is None:
            return None

        # If the path is a directory, never skip - just do the filtering on a file
        # by file basis.
        if os.path.isdir(path):
            return None

        return _should_ignore(os.path.dirname(path), config)
