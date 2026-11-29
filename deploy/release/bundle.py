#!/usr/bin/env python3
"""Read-only offline verification of installation and source delivery."""
from pathlib import Path
import argparse
import sys
import tarfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'self-host'))
from release_bundle import validate_bundle
from source_delivery import validate_sources, validate_release


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='command',required=True)
    for command in ('verify','verify-sources','verify-release','verify-publication'):
        sub=commands.add_parser(command);sub.add_argument('directory',type=Path)
        if command=='verify-release':sub.add_argument('--sources-directory',type=Path)
        if command=='verify-publication':sub.add_argument('--downloads-directory',required=True,type=Path)
    args=parser.parse_args(argv)
    try:
        if args.command=='verify':
            validate_bundle(args.directory)
            print('Installation checksums, evidence and complete image inventory verified. Verify download provenance separately.')
        elif args.command=='verify-sources':
            validate_sources(args.directory)
            print('Dependency sources verified against declared inventories; this does not independently inspect image binaries.')
        elif args.command=='verify-publication':
            from distribution import validate_publication
            print(__import__('json').dumps(validate_publication(args.directory,args.downloads_directory),sort_keys=True,indent=2))
        else:
            validate_release(args.directory,args.sources_directory)
            print('Full release installation and matching dependency source delivery verified.')
    except (ValueError,OSError,tarfile.TarError) as error:parser.exit(1,str(error)+'\n')


if __name__=='__main__':main()
