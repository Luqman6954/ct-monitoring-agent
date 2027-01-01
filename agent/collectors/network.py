import psutil


def collect_network_information():

    interfaces = psutil.net_if_addrs()
    statistics = psutil.net_if_stats()
    counters = psutil.net_io_counters(pernic=True)

    results = []

    for interface, addresses in interfaces.items():

        stats = statistics.get(interface)
        io = counters.get(interface)

        if io is None:
            continue

        ipv4_address = None

        for address in addresses:

            if address.family.name == "AF_INET":
                ipv4_address = address.address
                break

        results.append({

            "interface": interface,

            "is_up": (
                stats.isup if stats else None
            ),

            "speed_mbps": (
                stats.speed if stats else None
            ),

            "ipv4_address": ipv4_address,

            "bytes_sent": io.bytes_sent,
            "bytes_received": io.bytes_recv,

            "packets_sent": io.packets_sent,
            "packets_received": io.packets_recv,

            "errors_in": io.errin,
            "errors_out": io.errout,

            "drops_in": io.dropin,
            "drops_out": io.dropout

        })

    return results
