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
    return {
        "id": cont.short_id,
        "status": cont.status,
        "image": cont.image.tags,
        "created": attrs["Created"],
        "state": attrs["State"],
        "RestartPolicy": attrs["HostConfig"].get("RestartPolicy"),
        "cpu": round((stats["cpu_stats"]["cpu_usage"]["total_usage"] / (stats["cpu_stats"]["system_cpu_usage"] or 1)) * 100, 2),
        "mem": f"{stats['memory_stats']['usage']} / {stats['memory_stats']['limit']}",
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