import csv
import sys
import time
from datetime import datetime, timezone

import psutil


def sample(writer, output):
    disk = psutil.disk_io_counters()
    writer.writerow((
        datetime.now(timezone.utc).isoformat(),
        psutil.cpu_percent(),
        psutil.virtual_memory().available,
        psutil.disk_usage(".").free,
        disk.read_bytes if disk else "",
        disk.write_bytes if disk else "",
    ))
    output.flush()


with open(sys.argv[1], "w", newline="") as output:
    writer = csv.writer(output)
    writer.writerow(("utc", "cpu_percent", "available_ram_bytes", "free_disk_bytes",
                     "disk_read_bytes_total", "disk_write_bytes_total"))
    psutil.cpu_percent()
    while True:
        time.sleep(1)
        sample(writer, output)
