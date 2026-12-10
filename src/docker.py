import docker
import docker.errors

client = docker.from_env()

def list_containers(all: bool = True) -> list[str]:
    """
    :return: names of all containers
    """
    return [c.name for c in client.containers.list(all=all)]

def get_global_info() -> dict:
    """
    :return: Ping, Version, Containers, ImagesLen, ContainersRunning, ContainersPaused, ContainersStopped, Images, MemTotal
    """
    props = client.info()
    return {
        "Ping": client.ping(),
        "Version": client.version()['Version'],
        "Containers": props.get("Containers"),
        "ImagesLen": len(client.images.list()),
        "ContainersRunning": props.get("ContainersRunning"),
        "ContainersPaused": props.get("ContainersPaused"),
        "ContainersStopped": props.get("ContainersStopped"),
        "Images": props.get("Images"),
        "MemTotal": props.get("MemTotal"),
    }

def get_container(name: str) -> dict[str]:
    """
    :return: id, status, image, created, state, RestartPolicy, cpu, mem, env, cmd, ports, mount
    - Raises docker.errors.NotFound if container does not exist
    """
    cont = client.containers.get(name)
    stats = cont.stats(stream=False)
    attrs = cont.attrs
    cpu_stats = stats.get("cpu_stats", {})
    precpu_stats = stats.get("precpu_stats", {})
    cpu_usage = cpu_stats.get("cpu_usage", {})
    precpu_usage = precpu_stats.get("cpu_usage", {})
    cpu_delta = (cpu_usage.get("total_usage") or 0) - (precpu_usage.get("total_usage") or 0)
    system_delta = (cpu_stats.get("system_cpu_usage") or 0) - (precpu_stats.get("system_cpu_usage") or 0)
    online_cpus = cpu_stats.get("online_cpus") or len(cpu_usage.get("percpu_usage") or [])
    cpu_percent = round(cpu_delta / system_delta * online_cpus * 100, 2) if system_delta > 0 else 0
    memory_stats = stats.get("memory_stats", {})
    memory_usage = memory_stats.get("usage")
    memory_limit = memory_stats.get("limit")
    memory = f"{memory_usage if memory_usage is not None else 'N/A'} / {memory_limit if memory_limit is not None else 'N/A'}"
    return {
        "id": cont.short_id,
        "status": cont.status,
        "image": cont.image.tags,
        "created": attrs["Created"],
        "state": attrs["State"],
        "RestartPolicy": attrs["HostConfig"].get("RestartPolicy"),
        "cpu": cpu_percent,
        "mem": memory,
        "env": attrs['Config'].get('Env'),
        "cmd": attrs['Config'].get('Cmd'),
        "ports": attrs['HostConfig'].get('PortBindings'),
        "mount": [(m.get('Source'), m.get('Destination')) for m in attrs.get('Mounts', [])]
    }

async def get_logs(container: str, tail: int) -> str:
    """
    - Raises docker.errors.NotFound if container does not exist
    """
    c = client.containers.get(container)
    to_return = ""
    for line in c.logs(tail=tail).decode().splitlines():
        to_return += f"{line}\n"
    return to_return

def get_images() -> list:
    """
    :return: short_id, tags, size
    """
    to_return = []
    for i in client.images.list():
        to_return += [i.short_id, str(i.tags), round((i.attrs.get('Size') or 0)/1e6)]
    return to_return

async def execute(container: str, cmd: str) -> dict[str, str, str]:
    """
    :return: exit code, stdout, stderr
    - Raises docker.errors.NotFound if container does not exist
    """
    c = client.containers.get(container)
    r = c.exec_run(cmd.split(), demux=True)
    
    return {
        "code": r.exit_code,
        "stdout": r.output[0].decode().splitlines()[:2],
        "stderr": r.output[1].decode().splitlines()[:2]
    }
