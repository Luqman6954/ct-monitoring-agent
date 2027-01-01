import time


class MonitoringScheduler:

    def __init__(self):

        self.fast_interval = 30
        self.health_interval = 600

        self.last_fast_collection = float("-inf")
        self.last_health_collection = float("-inf")

    def should_collect_fast(self):

        current_time = time.monotonic()

        if (
            current_time - self.last_fast_collection
            >= self.fast_interval
        ):

            self.last_fast_collection = current_time
            return True

        return False

    def should_collect_health(self):

        current_time = time.monotonic()

        if (
            current_time - self.last_health_collection
            >= self.health_interval
        ):

            self.last_health_collection = current_time
            return True

        return False
