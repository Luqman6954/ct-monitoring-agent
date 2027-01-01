"""Run the monitoring agent after automatic administrator approval."""
import argparse
import logging
import logging.handlers
import time
from pathlib import Path

from agent.core.automatic_registration import StateStore, RegistrationError
from agent.core.registered_monitor import MonitorRunner, TelemetryQueue, Transport


def make_logger(directory):
    directory.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("ict-agent")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    file_handler = logging.handlers.RotatingFileHandler(
        directory / "monitor.log", maxBytes=1024 * 1024, backupCount=3,
        encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    stream = logging.StreamHandler()
    stream.setFormatter(formatter)
    logger.addHandler(stream)
    return logger


def main():
    parser = argparse.ArgumentParser(description="Run an approved ICT monitoring agent.")
    parser.add_argument("--profile", type=Path)
    parser.add_argument("--once", action="store_true", help="One heartbeat and collection cycle")
    args = parser.parse_args()
    store = StateStore(args.profile)
    try:
        state = store.load()
        if not state or state.get("status") != "APPROVED":
            print("Device is not approved. Run setup_agent.py with the same profile.")
            return 1
        # Import only when required, so setup and tests are independent of collector dependencies.
        from agent.core.telemetry import TelemetryCollector
        from agent.collectors.system_events import collect_system_events
        logger = make_logger(store.directory)
        with StateStore(store.directory / "monitor-worker").setup_lock():
            queue = TelemetryQueue(store.directory / "telemetry_queue.sqlite3")
            try:
                runner = MonitorRunner(
                    TelemetryCollector(),
                    Transport(state["backend_url"], state["device_token"]),
                    queue,
                    state["metadata"]["device_id"],
                    logger,
                    event_collector=collect_system_events
                )
                logger.info("Approved ICT monitoring agent started.")
                if args.once:
                    runner.step()
                    return 0 if (runner.authorized and runner.heartbeat_confirmed
                                 and runner.collected_count == 2
                                 and runner.delivered_count >= 2
                                 and runner.rejected_count == 0
                                 and queue.count() == 0) else 2
                while (
                    runner.authorized
                    and not (store.directory / "monitor.stop").exists()
                ):
                    runner.step()
                    time.sleep(1)
                return 0 if runner.authorized else 3
            finally:
                queue.close()
                logger.info("Monitoring stopped.")
    except KeyboardInterrupt:
        return 0
    except RegistrationError as error:
        print(str(error))
        return 1
    except Exception as error:
        # Avoid printing configuration values or request details.
        print("Monitoring startup failed:", type(error).__name__)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
