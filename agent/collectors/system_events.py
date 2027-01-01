import platform
import uuid

from datetime import datetime, timezone
from agent.os_adapters.windows import run_powershell


def collect_system_events(device_id):

    if platform.system() != "Windows":
        return []

    command = r"""
    $providers = @(
        'disk',
        'Ntfs',
        'Microsoft-Windows-Ntfs',
        'storahci',
        'stornvme',
        'storport',
        'Microsoft-Windows-Storage-Storport',
        'iaStorA',
        'iaStorAC',
        'iaStorVD',
        'Microsoft-Windows-WHEA-Logger',
        'Microsoft-Windows-Kernel-Power',
        'Microsoft-Windows-Kernel-Processor-Power',
        'Microsoft-Windows-Storage-ClassPnP'
    )

    $events = @(
        Get-WinEvent -FilterHashtable @{
            LogName = 'System'
            Level = @(1, 2, 3)
            StartTime = (Get-Date).AddMinutes(-20)
        } -ErrorAction SilentlyContinue |

        Where-Object {
            $_.ProviderName -in $providers
        } |

        Select-Object -First 100 |

        ForEach-Object {

            [PSCustomObject]@{
                record_id = $_.RecordId
                event_code = [string]$_.Id
                source = $_.ProviderName
                level = $_.Level
                occurred_at = $_.TimeCreated.ToUniversalTime().ToString("o")
            }
        }
    )

    ConvertTo-Json -InputObject $events -Compress
    """

    events = run_powershell(command)

    if not isinstance(events, list):
        return []

    severity_map = {
        1: "CRITICAL",
        2: "ERROR",
        3: "WARNING"
    }

    results = []

    for event in events:

        try:
            occurred_at = datetime.fromisoformat(
                event["occurred_at"].replace("Z", "+00:00")
            ).astimezone(timezone.utc).isoformat()

            event_identifier = (
                f"{device_id}:System:"
                f"{event['source']}:"
                f"{event['record_id']}:"
                f"{occurred_at}"
            )

            results.append({
                "event_id": str(
                    uuid.uuid5(
                        uuid.NAMESPACE_URL,
                        event_identifier
                    )
                ),
                "event_code": str(event["event_code"]),
                "source": event["source"],
                "severity": severity_map[event["level"]],
                "occurred_at": occurred_at
            })

        except (KeyError, ValueError, TypeError):
            continue

    return results
