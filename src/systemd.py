from src.init import logger
from typing import Any
import json
import aiofiles
from pydbus import SystemBus

bus = SystemBus()
systemd = bus.get(".systemd1")

async def get_services() -> list[dict[str, Any]]:
    """
    Get a list of systemd services from services.json
    """
    try:
        async with aiofiles.open("services.json", mode="r") as f:
            content = await f.read()
            data = json.loads(content)
            if isinstance(data, list):
                return data
    except FileNotFoundError:
        pass
    except json.JSONDecodeError:
        logger.error("Error decoding services.json")
    return []

async def check_service(name: str) -> bool:
    """
    Check if service exist
    """
    if not name.endswith(".service"):
        name += ".service"
    try:
        systemd.GetUnit(name)
        return True
    except Exception:
        return False

async def get_service_info(name: str) -> dict[str, Any] | None:
    """
    Get info about systemd service
    """
    if not name.endswith(".service"):
        name += ".service"

    exists = await check_service(name)
    if not exists:
        return None

    path = systemd.GetUnit(name)
    unit = bus.get(".systemd1", path)
    props = unit.GetAll("")
    
    return {
        "Name": name,                                               # docker.service
        "ActiveState": props.get("ActiveState"),                    # active/inactive/failed
        "PID": props.get("MainPID"),                                # 124513
        "SubState": props.get("SubState"),                          # running/dead
        "ExecMainStatus": props.get("ExecMainStatus"),              # exit code (0, 126, 1, ...)
        "UnitFileState": props.get("UnitFileState"),                # autostart (enabled/disabled)
        "Restart": props.get("Restart"),                            # when restart (always/on-failure/no)
        "MemoryCurrent": props.get("MemoryCurrent"),                # RAM used now (bytes)
        "MemoryPeak": props.get("MemoryPeak"),                      # peak RAM since start (bytes)
        "CPUUsageNSec": props.get("CPUUsageNSec"),                  # total CPU time (nanoseconds)
        "TasksCurrent": props.get("TasksCurrent"),                  # threads count (15)
        "ActiveEnterTimestamp": props.get("ActiveEnterTimestamp"),  # started at ms (1785891863394357)
        "User": props.get("User"),                                  # runs as user
        "ExecStart": props.get("ExecStart"),                        # /usr/bin/node something.js
        "WorkingDirectory": props.get("WorkingDirectory"),          # /opt/project/dist
        "Environment": props.get("Environment")                     # ['PORT=8080', 'API_KEY=sk_...']
    }

async def add_service(name: str) -> bool:
    """
    Add service to services.json
    """
    if not name.endswith(".service"):
        name += ".service"
        
    if not await check_service(name):
        logger.debug("Service not exists")
        return False

    try:
        try:
            async with aiofiles.open("services.json", mode="r", encoding="utf-8") as f:
                content = await f.read()
                services = json.loads(content)
        except (FileNotFoundError, json.JSONDecodeError):
            services = []

        for s in services:
            if (isinstance(s, dict) and s.get("name") == name) or s == name:
                logger.debug("Service already in list")
                return False

        services.append({"name": name})

        async with aiofiles.open("services.json", mode="w", encoding="utf-8") as f:
            await f.write(json.dumps(services, ensure_ascii=False, indent=4))
        return True
    except Exception as e:
        logger.error(f"Unexpected error with services.json:\n{e}")
        return False

async def remove_service(name: str) -> bool:
    """
    Remove service from services.json
    """
    if not name.endswith(".service"):
        name += ".service"

    try:
        try:
            async with aiofiles.open("services.json", mode="r", encoding="utf-8") as f:
                content = await f.read()
                services = json.loads(content)
        except FileNotFoundError:
            return False
        except json.JSONDecodeError:
            logger.error("Failed to decode services.json while removing.")
            return False
        if not isinstance(services, list):
            return False

        original_length = len(services)
        services = [
            s for s in services 
            if not ((isinstance(s, dict) and s.get("name") == name) or s == name)
        ]
        if len(services) == original_length:
            return False

        async with aiofiles.open("services.json", mode="w", encoding="utf-8") as f:
            await f.write(json.dumps(services, ensure_ascii=False, indent=4))
        return True
        
    except Exception as e:
        logger.error(f"Unexpected error while removing from services.json:\n{e}")
        return False
