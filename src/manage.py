#!/usr/bin/env python
"""
Django's command-line utility for administrative tasks.

Settings Resolution:
  - If DJANGO_SETTINGS_MODULE is set in the environment, it is used.
  - Otherwise, defaults to 'config.settings' which loads dev.py via __init__.py.
"""
import os
import sys

# Shim for pkg_resources missing in Python 3.12+
# Required by razorpay library
try:
    import pkg_resources
except ImportError:
    from types import ModuleType
    mock_pkg = ModuleType('pkg_resources')
    mock_pkg.DistributionNotFound = type('DistributionNotFound', (Exception,), {})
    mock_pkg.require = lambda x: [type('VersionObj', (object,), {'version': '1.4.2'})]
    sys.modules['pkg_resources'] = mock_pkg


def main():
    """Run administrative tasks."""
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
