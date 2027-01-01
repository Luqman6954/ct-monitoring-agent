import json
import subprocess


def collect_smart_information(device):

    try:
        result = subprocess.run(
            ["smartctl", "-j", "-a", device],
            capture_output=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            text=True,
            timeout=30
        )

        if not result.stdout:
            return {
                "device": device,
                "status": "collection_error",
                "error": result.stderr.strip()
            }

        data = json.loads(result.stdout)

        if result.returncode < 0 or result.returncode & 3:
            return {
                "device": device,
                "status": "collection_error",
                "smartctl_exit_status": result.returncode
            }


        # Extract ATA SMART attributes
        attributes = []

        ata_data = data.get("ata_smart_attributes", {})
        
        for attribute in ata_data.get("table", []):

            attributes.append({
                "id": attribute.get("id"),
                "name": attribute.get("name"),
                "value": attribute.get("value"),
                "worst": attribute.get("worst"),
                "threshold": attribute.get("thresh"),
                "raw_value": attribute.get("raw", {}).get("value"),
                "when_failed": attribute.get("when_failed")
            })

        # Extract temperature when available
        temperature = (
            data.get("temperature", {}).get("current")
        )

        # Extract general SMART health
        smart_status = data.get(
            "smart_status", {}
        ).get("passed")

        return {
            "device": device,
            "model": data.get("model_name"),
            "protocol": data.get("device", {}).get("protocol"),
            "smart_passed": smart_status,
            "temperature_celsius": temperature,
            "power_on_hours": data.get(
                "power_on_time", {}
            ).get("hours"),
            "attributes": attributes,
            "smartctl_exit_status": data.get("smartctl", {}).get(
                "exit_status"
            ),
            "status": "collected"
        }

    except FileNotFoundError:
        return {
            "device": device,
            "status": "unsupported",
            "error": "smartctl is not installed"
        }

    except subprocess.TimeoutExpired:
        return {
            "device": device,
            "status": "collection_error",
            "error": "SMART collection timed out"
        }

    except json.JSONDecodeError:
        return {
            "device": device,
            "status": "collection_error",
            "error": "Unable to parse SMART JSON output"
        }

    except Exception as error:
        return {
            "device": device,
            "status": "collection_error",
            "error": str(error)
        }
