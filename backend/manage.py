#!/usr/bin/env python
import os
import sys


def main() -> None:
    from config.environment import load_environment

    environment = load_environment()
    os.environ.setdefault(
        "DJANGO_SETTINGS_MODULE",
        "config.settings.development"
        if environment == "development"
        else "config.settings.production",
    )
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
