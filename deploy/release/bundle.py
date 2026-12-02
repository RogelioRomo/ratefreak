#!/usr/bin/env python3
"""Read-only validation of online installers and separate dependency sources."""
from pathlib import Path
import argparse
import sys
sys.dont_write_bytecode = True
import tarfile
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'self-host'))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for command in ('verify-sources', 'verify-online', 'verify-online-publication'):
        sub = commands.add_parser(command)
        sub.add_argument('directory', type=Path)
        if command == 'verify-online-publication':
            sub.add_argument('--downloads-directory', required=True, type=Path)
            sub.add_argument('--online-directory', required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == 'verify-sources':
            from source_delivery import validate_sources
            validate_sources(args.directory)
            print('Dependency sources verified against declared inventories; this does not independently inspect image binaries.')
        elif args.command == 'verify-online':
            from online import validate_online
            validate_online(args.directory)
            print('Online metadata, tooling and qualification evidence verified. Verify download provenance separately.')
        else:
            from distribution import validate_online_publication
            print(__import__('json').dumps(validate_online_publication(
                args.directory, args.downloads_directory, args.online_directory), sort_keys=True, indent=2))
    except (ValueError, OSError, tarfile.TarError) as error:
        parser.exit(1, str(error) + '\n')


if __name__ == '__main__':
    main()
