"""Entry point of the engine executable embedded in the native VideoShadows.app.

videoshadows-engine --bridge [--db PATH]      JSON-lines bridge for the SwiftUI app
videoshadows-engine --worker-task REQUEST     supervised worker (spawned by the bridge itself)
videoshadows-engine --background-queue DB     LaunchAgent entry point
videoshadows-engine <cli arguments>           the regular ``videoshadows`` CLI
"""

import sys


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--bridge"]:
        from .bridge import main as bridge_main

        return bridge_main(argv[1:])
    if argv[:1] == ["--worker-task"] and len(argv) == 2:
        from .cli import main as cli_main
        from .runtime import configure_tool_path

        configure_tool_path()

        return cli_main(["_task", argv[1]])
    if argv[:1] == ["--background-queue"] and len(argv) == 2:
        from .background import run
        from .runtime import configure_tool_path

        configure_tool_path()
        run(argv[1])
        return 0
    from .cli import main as cli_main

    return cli_main(argv)


if __name__ == "__main__":
    sys.exit(main())
