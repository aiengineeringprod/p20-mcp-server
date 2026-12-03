"""Resource registry: static resources, URI templates and reads. One module per resource group."""

from . import cases, governance

RESOURCE_MODULES = [cases, governance]


def list_resources() -> list:
    return [resource for module in RESOURCE_MODULES for resource in module.RESOURCES]


def list_templates() -> list:
    return [template for module in RESOURCE_MODULES for template in module.TEMPLATES]


async def read(services, principal, uri: str) -> str:
    for module in RESOURCE_MODULES:
        if module.matches(uri):
            return await module.read(services, principal, uri)
    raise LookupError("Unknown resource")
