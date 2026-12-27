"""python -m bootstrap.cli "Bluetooth: Mesh: provisioning fails on nrf52840dk" """

import argparse
import asyncio
import sys

from bootstrap.container import open_container
from bootstrap.env import get_settings
from domain.entities.issue_entity import Issue
from presentation.cli.triage_cli import run_triage


async def run(args: argparse.Namespace) -> None:
    async with open_container(get_settings()) as container:
        if args.number:
            issue = await container.tools.get_issue(args.number)
        else:
            issue = Issue(title=args.title, body=args.body)
        await run_triage(container.workflow, issue, review=sys.stdin.isatty())


def main() -> None:
    parser = argparse.ArgumentParser(description="Triage one Zephyr issue.")
    parser.add_argument("title", nargs="?", default="")
    parser.add_argument("--body", default="")
    parser.add_argument("--number", type=int, help="read a live issue from GitHub instead")
    args = parser.parse_args()
    if not args.title and not args.number:
        parser.error("give a title or --number")
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
