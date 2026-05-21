import sys

from bpyutil import cli
from bpyutil._logging import get_logger, setup_logging
from bpyutil.registry import discover


def main() -> int:
    log_path = setup_logging()
    log = get_logger("bpyutil.main")
    log.debug("=== bpyutil 시작 === argv=%r", sys.argv)

    try:
        argv = sys.argv[1:]
        log.debug("calling registry.discover()")
        registry = discover()
        log.debug("registry: %s", list(registry.keys()))

        if not argv:
            log.debug("no argv — GUI 모드 진입")
            from bpyutil.gui import run_gui

            rc = run_gui(registry)
            log.debug("run_gui 종료, rc=%s", rc)
            return rc

        log.debug("CLI 모드: %r", argv)
        rc = cli.dispatch(argv, registry)
        log.debug("cli.dispatch 종료, rc=%s", rc)
        return rc
    except SystemExit:
        # argparse --help 등 정상 흐름 — 그대로 빠져나간다
        raise
    except BaseException:
        log.exception("main() 최상위 예외")
        print(f"\n로그 파일: {log_path}\n", file=sys.stderr)
        raise


if __name__ == "__main__":
    sys.exit(main())
